import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import undefer

from ..config import get_settings
from ..deps import DB, CurrentUser
from ..limiter import limiter, user_or_ip
from ..models import HealthProfile, Scan, ScanImage, User
from ..schemas import ScanList, ScanPatch, ScanSummary
from ..services.ai import AIError, get_provider
from ..services.images import ImageError, prepare
from ..services.nutrition import per_100, traffic_lights
from ..services.personalize import detect_allergens, may_contain, personal_alerts
from ..services.scoring import compute_score

router = APIRouter(prefix="/api/scans", tags=["scans"])


def _profile_dict(h: HealthProfile | None) -> dict | None:
    if not h:
        return None
    return {"allergies": h.allergies, "diet": h.diet, "conditions": h.conditions, "avoid_ingredients": h.avoid_ingredients}


def _own_scan(db: DB, user: User, scan_id: uuid.UUID) -> Scan:
    scan = db.get(Scan, scan_id)
    # 404 (not 403) for other users' scans, so ids can't be probed.
    if not scan or scan.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scan not found")
    return scan


def serialize(scan: Scan, user: User, has_image: bool) -> dict:
    """Full result: stored AI output + deterministic layers recomputed on read."""
    profile = _profile_dict(user.health)
    nutrition = scan.extraction.get("nutrition")
    score, band, breakdown = compute_score(scan.analysis, nutrition)
    ingredients = scan.analysis.get("ingredients", [])
    return {
        "id": str(scan.id),
        "source": scan.source,
        "product_name": scan.product_name,
        "brand": scan.brand,
        "saved": scan.saved,
        "created_at": scan.created_at,
        "has_image": has_image,
        "ai_model": scan.ai_model,
        "score": score,
        "band": band,
        "score_breakdown": breakdown,
        "nova_group": scan.nova_group,
        "summary": scan.analysis.get("summary", ""),
        "positives": scan.analysis.get("positives", []),
        "concerns": scan.analysis.get("concerns", []),
        "recommendations": scan.analysis.get("recommendations", []),
        "healthier_alternatives": scan.analysis.get("healthier_alternatives", []),
        "ingredients": ingredients,
        "ingredients_text": scan.extraction.get("ingredients_text", ""),
        "additives": [i for i in ingredients if i.get("is_additive")],
        "allergens": sorted(detect_allergens(ingredients, scan.extraction.get("ingredients_text", ""))),
        "may_contain": sorted(may_contain(scan.extraction.get("allergen_statements", []))),
        "allergen_statements": scan.extraction.get("allergen_statements", []),
        "nutrition": nutrition,
        "nutrition_per_100": per_100(nutrition),
        "traffic_lights": traffic_lights(nutrition),
        "personal_alerts": personal_alerts(scan.analysis, scan.extraction, profile),
        "profile_set": bool(profile and (profile["allergies"] or profile["conditions"] or profile["diet"] != "none" or profile["avoid_ingredients"])),
    }


def _check_quota(db: DB, user: User) -> None:
    since = datetime.now(UTC) - timedelta(days=1)
    used = db.scalar(select(func.count()).select_from(Scan).where(Scan.user_id == user.id, Scan.created_at >= since)) or 0
    if used >= get_settings().scan_daily_limit:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Daily limit of {get_settings().scan_daily_limit} scans reached. Try again tomorrow.")


@router.post("", status_code=201)
@limiter.limit("10/minute", key_func=user_or_ip)
async def create_scan(
    request: Request,
    user: CurrentUser,
    db: DB,
    image: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str | None, Form(max_length=6000)] = None,
    product_name: Annotated[str | None, Form(max_length=160)] = None,
) -> dict:
    text = (text or "").strip()
    product_name = (product_name or "").strip() or None
    if not image and len(text) < 3:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Upload a photo of the label or paste the ingredients list.")
    _check_quota(db, user)
    ai = get_provider()
    stored: bytes | None = None
    try:
        if image:
            raw = await image.read(get_settings().max_upload_mb * 1024 * 1024 + 1)
            if len(raw) > get_settings().max_upload_mb * 1024 * 1024:
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Image must be under {get_settings().max_upload_mb} MB")
            try:
                for_ai, stored = prepare(raw)
            except ImageError as e:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
            result = await ai.analyse_image(for_ai, "image/jpeg", product_name)
        else:
            result = await ai.analyse_text(text, product_name)
    except AIError as e:
        raise HTTPException(e.status, e.message if hasattr(e, "message") else str(e), headers={"X-Error-Code": e.code}) from e

    a = result.analysis
    if not a.is_food_label:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "This doesn't look like a food label. Photograph the ingredients list on the pack.")
    if not a.readable or not a.ingredients:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Couldn't read an ingredients list. Try a sharper, well-lit photo of the ingredients panel, or paste the text.")

    analysis = a.model_dump(include={"ingredients", "nova_group", "summary", "positives", "concerns", "recommendations", "healthier_alternatives"})
    extraction = a.model_dump(include={"ingredients_text", "allergen_statements", "nutrition"})
    score, band, _ = compute_score(analysis, extraction.get("nutrition"))
    scan = Scan(
        user_id=user.id,
        source="image" if image else "text",
        product_name=(product_name or a.product_name or "Unnamed product")[:160],
        brand=(a.brand or None) and a.brand[:120],
        raw_text=text or None,
        ingredients=[i.name for i in a.ingredients],
        extraction=extraction,
        analysis=analysis,
        score=score,
        band=band,
        nova_group=a.nova_group,
        ai_model=result.model,
    )
    if stored:
        scan.image = ScanImage(mime_type="image/jpeg", data=stored)
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return serialize(scan, user, has_image=stored is not None)


@router.get("", response_model=ScanList)
def list_scans(
    user: CurrentUser,
    db: DB,
    q: Annotated[str | None, Query(max_length=100)] = None,
    saved: bool | None = None,
    band: str | None = None,
    sort: Literal["newest", "oldest", "score_desc", "score_asc"] = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 24,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ScanList:
    stmt = select(Scan).where(Scan.user_id == user.id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Scan.product_name.ilike(like), Scan.brand.ilike(like), func.array_to_string(Scan.ingredients, " ").ilike(like)))
    if saved is not None:
        stmt = stmt.where(Scan.saved == saved)
    if band:
        stmt = stmt.where(Scan.band == band)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "newest": Scan.created_at.desc(),
        "oldest": Scan.created_at.asc(),
        "score_desc": Scan.score.desc(),
        "score_asc": Scan.score.asc(),
    }[sort]
    rows = db.scalars(stmt.order_by(order, Scan.id).limit(limit).offset(offset)).all()
    with_image = set(db.scalars(select(ScanImage.scan_id).where(ScanImage.scan_id.in_([r.id for r in rows])))) if rows else set()
    profile = _profile_dict(user.health)
    items = [
        ScanSummary(
            id=r.id, product_name=r.product_name, brand=r.brand, source=r.source, score=r.score, band=r.band,
            nova_group=r.nova_group, saved=r.saved, has_image=r.id in with_image,
            alert_count=sum(1 for a in personal_alerts(r.analysis, r.extraction, profile) if a["severity"] == "danger"),
            created_at=r.created_at,
        )
        for r in rows
    ]
    return ScanList(items=items, total=total)


@router.get("/{scan_id}")
def get_scan(scan_id: uuid.UUID, user: CurrentUser, db: DB) -> dict:
    scan = _own_scan(db, user, scan_id)
    has_image = db.scalar(select(func.count()).select_from(ScanImage).where(ScanImage.scan_id == scan.id)) == 1
    return serialize(scan, user, has_image)


@router.get("/{scan_id}/image")
def get_image(scan_id: uuid.UUID, user: CurrentUser, db: DB) -> Response:
    scan = _own_scan(db, user, scan_id)
    img = db.scalar(select(ScanImage).options(undefer(ScanImage.data)).where(ScanImage.scan_id == scan.id))
    if not img:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No image for this scan")
    return Response(img.data, media_type=img.mime_type, headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.patch("/{scan_id}")
def update_scan(scan_id: uuid.UUID, body: ScanPatch, user: CurrentUser, db: DB) -> dict:
    scan = _own_scan(db, user, scan_id)
    data = body.model_dump(exclude_unset=True)
    if "product_name" in data and data["product_name"]:
        scan.product_name = data["product_name"]
    if data.get("saved") is not None:
        scan.saved = data["saved"]
    db.commit()
    db.refresh(scan)
    return get_scan(scan_id, user, db)


@router.delete("/{scan_id}", status_code=204)
def delete_scan(scan_id: uuid.UUID, user: CurrentUser, db: DB) -> None:
    db.delete(_own_scan(db, user, scan_id))
    db.commit()

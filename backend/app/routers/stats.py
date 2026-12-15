from collections import Counter

from fastapi import APIRouter
from sqlalchemy import select

from ..deps import DB, CurrentUser
from ..models import Scan
from ..services.personalize import personal_alerts

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("")
def stats(user: CurrentUser, db: DB) -> dict:
    scans = list(db.scalars(select(Scan).where(Scan.user_id == user.id).order_by(Scan.created_at)))
    if not scans:
        return {"total": 0, "average_score": None, "bands": {}, "trend": [], "top_flagged": [], "nova": {}, "danger_alerts": 0, "best": None, "worst": None}
    profile = None
    if user.health:
        h = user.health
        profile = {"allergies": h.allergies, "diet": h.diet, "conditions": h.conditions, "avoid_ingredients": h.avoid_ingredients}
    flagged: Counter[str] = Counter()
    danger = 0
    for s in scans:
        for i in s.analysis.get("ingredients", []):
            if i.get("rating") in ("avoid", "caution"):
                flagged[(i.get("plain_name") or i.get("name", "")).strip().title()] += 1
        danger += sum(1 for a in personal_alerts(s.analysis, s.extraction, profile) if a["severity"] == "danger")
    best = max(scans, key=lambda s: s.score)
    worst = min(scans, key=lambda s: s.score)
    return {
        "total": len(scans),
        "average_score": round(sum(s.score for s in scans) / len(scans)),
        "bands": dict(Counter(s.band for s in scans)),
        "nova": {str(k): v for k, v in Counter(s.nova_group for s in scans if s.nova_group).items()},
        "trend": [{"id": str(s.id), "name": s.product_name, "score": s.score, "date": s.created_at} for s in scans[-30:]],
        "top_flagged": [{"name": n, "count": c} for n, c in flagged.most_common(8)],
        "danger_alerts": danger,
        "best": {"id": str(best.id), "name": best.product_name, "score": best.score},
        "worst": {"id": str(worst.id), "name": worst.product_name, "score": worst.score},
    }

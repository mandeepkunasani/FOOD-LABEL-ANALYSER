from fastapi import APIRouter, HTTPException, Response, status

from ..deps import DB, CurrentUser
from ..models import HealthProfile
from ..schemas import DeleteAccountIn, HealthIn, HealthOut, ProfileIn, UserOut
from ..security import REFRESH_COOKIE, verify_password
from ..vocab import ALLERGENS, CONDITIONS, DIETS

router = APIRouter(prefix="/api", tags=["profile"])


@router.get("/meta")
def meta() -> dict:
    """Vocabularies for the health-profile form."""
    return {
        "allergens": [{"code": k, "label": v} for k, v in ALLERGENS.items()],
        "diets": [{"code": k, "label": v} for k, v in DIETS.items()],
        "conditions": [{"code": k, "label": v} for k, v in CONDITIONS.items()],
    }


@router.get("/me", response_model=UserOut)
def get_me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileIn, user: CurrentUser, db: DB) -> UserOut:
    for field, value in body.model_dump(exclude_unset=True).items():
        if field == "full_name" and not value:
            continue
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.get("/me/health", response_model=HealthOut)
def get_health(user: CurrentUser, db: DB) -> HealthOut:
    if not user.health:
        user.health = HealthProfile(allergies=[], diet="none", conditions=[], avoid_ingredients=[])
        db.commit()
    return HealthOut.model_validate(user.health)


@router.put("/me/health", response_model=HealthOut)
def put_health(body: HealthIn, user: CurrentUser, db: DB) -> HealthOut:
    h = user.health or HealthProfile(user_id=user.id)
    h.allergies, h.diet, h.conditions, h.avoid_ingredients = body.allergies, body.diet, body.conditions, body.avoid_ingredients
    user.health = h
    db.commit()
    return HealthOut.model_validate(h)


@router.delete("/me", status_code=204)
def delete_me(body: DeleteAccountIn, response: Response, user: CurrentUser, db: DB) -> None:
    if not verify_password(user.password_hash, body.password):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password is incorrect")
    db.delete(user)  # cascades to scans, images, chats, tokens
    db.commit()
    response.delete_cookie(REFRESH_COOKIE, path="/api/auth")

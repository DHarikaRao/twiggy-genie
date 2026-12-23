import uuid
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models import User
from app.auth.security import create_access_token, hash_password
from app.auth.dependencies import get_db
from app.schemas.eval import EvalTokenRequest, EvalTokenResponse
from app.services.location_service import city_center


router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"],
)


EVAL_TOKEN_EXPIRE_DAYS = 14


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db),
):
    latitude, longitude = city_center(db, data.city)

    user = User(
        id=str(uuid.uuid4()),
        name="Evaluation User",
        email=f"eval_{uuid.uuid4().hex}@twiggy.local",
        hashed_password=hash_password(uuid.uuid4().hex),
        city=data.city,
        address=f"{data.city} city centre",
        lat=latitude,
        lng=longitude,
        diet=data.diet,
        allergens=data.allergens,
        default_budget=data.budget,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user.id,
        expires_delta=timedelta(days=EVAL_TOKEN_EXPIRE_DAYS),
    )

    return EvalTokenResponse(token=token)
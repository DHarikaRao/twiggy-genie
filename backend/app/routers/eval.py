from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.models import User
from app.auth.security import create_access_token, hash_password
from app.auth.dependencies import get_db
from app.schemas.eval import EvalTokenRequest, EvalTokenResponse

import uuid

router = APIRouter(
    prefix="/api/eval",
    tags=["Evaluation"]
)


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(
    data: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    user = User(
        id=str(uuid.uuid4()),
        name="Evaluation User",
        email=f"eval_{uuid.uuid4().hex}@twiggy.local",
        hashed_password=hash_password(uuid.uuid4().hex),
        city=data.city.strip(),
        diet=data.diet,
        allergens=data.allergens,
        default_budget=data.budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return EvalTokenResponse(token=token)
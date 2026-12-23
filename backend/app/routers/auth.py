from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models import User

from app.schemas.auth import (
    SignupRequest,
    LoginRequest,
    UserResponse,
    TokenResponse,
)

from app.auth.dependencies import get_db, get_current_user

from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
)

from app.services.location_service import city_center


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


@router.post("/signup", response_model=TokenResponse)
def signup(
    data: SignupRequest,
    db: Session = Depends(get_db),
):
    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        )

    default_lat, default_lng = city_center(db, data.city)

    address = (
        data.address.strip()
        if data.address and data.address.strip()
        else f"{data.city} city centre"
    )

    new_user = User(
        name=data.name.strip(),
        email=data.email,
        hashed_password=hash_password(data.password),
        city=data.city,
        address=address,
        lat=data.lat if data.lat is not None else default_lat,
        lng=data.lng if data.lng is not None else default_lng,
        diet=data.diet,
        allergens=data.allergens,
        default_budget=data.default_budget,
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    token = create_access_token(new_user.id)

    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(
    data: LoginRequest,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if (
        not user
        or not verify_password(data.password, user.hashed_password)
        or not user.is_active
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    token = create_access_token(user.id)

    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    user: User = Depends(get_current_user),
):
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        city=user.city,
        address=user.address,
        lat=user.lat,
        lng=user.lng,
        diet=user.diet,
        allergens=user.allergens,
        default_budget=user.default_budget,
        is_active=user.is_active,
    )
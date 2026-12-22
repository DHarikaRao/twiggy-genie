
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.profile_normalizer import (
    normalize_diet,
    normalize_allergens,
    normalize_city,
)


DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str
    password: str = Field(min_length=8, max_length=128)
    city: str = Field(min_length=2, max_length=100)
    address: str | None = None

    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = Field(default=500, ge=1, le=20000)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().lower()

        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("Enter a valid email address")

        return value

    @field_validator("diet", mode="before")
    @classmethod
    def clean_diet(cls, value):
        if not isinstance(value, str):
            return value

        return normalize_diet(value)

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, value):
        return normalize_allergens(value)

    @field_validator("city")
    @classmethod
    def clean_city(cls, value):
        return normalize_city(value)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    city: str
    address: str | None
    lat: float | None
    lng: float | None
    diet: str
    allergens: list[str]
    default_budget: int
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

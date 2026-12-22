
from pydantic import BaseModel, Field, field_validator

from app.services.profile_normalizer import (
    normalize_diet,
    normalize_allergens,
    normalize_city,
)


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=100)
    budget: int = Field(default=500, ge=1, le=20000)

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


class EvalTokenResponse(BaseModel):
    token: str

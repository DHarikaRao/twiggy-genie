
import uuid

from sqlalchemy import (
    Column,
    String,
    Integer,
    Boolean,
    JSON,
    DateTime,
    Float,
)
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(
        String,
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )

    name = Column(String, nullable=False)

    email = Column(
        String,
        unique=True,
        index=True,
        nullable=False,
    )

    hashed_password = Column(String, nullable=False)

    city = Column(String, nullable=False)

    address = Column(String, nullable=True)

    # Optional geographic coordinates for delivery ETA
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)

    diet = Column(String, default="veg", nullable=False)

    allergens = Column(JSON, default=list, nullable=False)

    default_budget = Column(Integer, default=500)

    is_active = Column(Boolean, default=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

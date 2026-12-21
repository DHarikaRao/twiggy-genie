from sqlalchemy import (
    Column,
    String,
    Float,
    Integer,
    Boolean,
    ForeignKey,
    JSON
)
from sqlalchemy.orm import relationship

from app.database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False, index=True)
    cuisine = Column(String, nullable=False)
    description = Column(String)
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)

    dishes = relationship(
        "Dish",
        back_populates="restaurant"
    )


class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True)
    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False,
        index=True
    )

    name = Column(String, nullable=False)
    veg_type = Column(String, nullable=False)
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)
    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer)
    rating = Column(Float)

    restaurant = relationship(
        "Restaurant",
        back_populates="dishes"
    )
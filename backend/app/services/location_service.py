from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Restaurant


CITY_CENTER_FALLBACKS = {
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
}


def city_center(db: Session, city: str) -> tuple[float, float]:
    """
    Return representative delivery coordinates for a city.

    Prefer the average coordinates of restaurants in that city.
    Use a known city-centre fallback when restaurant data is unavailable.
    """

    result = (
        db.query(
            func.avg(Restaurant.lat),
            func.avg(Restaurant.lng),
        )
        .filter(Restaurant.city == city)
        .one()
    )

    latitude, longitude = result

    if latitude is not None and longitude is not None:
        return float(latitude), float(longitude)

    fallback = CITY_CENTER_FALLBACKS.get(city)

    if fallback is None:
        raise ValueError(
            f"No delivery coordinates available for city: {city}"
        )

    return fallback
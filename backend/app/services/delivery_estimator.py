import math

AVERAGE_SPEED_KMPH = 30
EARTH_RADIUS_KM = 6371.0


def calculate_distance_km(lat1, lng1, lat2, lng2):
    """Calculate straight-line distance using the Haversine formula."""

    lat1, lng1, lat2, lng2 = map(
        math.radians,
        (lat1, lng1, lat2, lng2),
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    a = max(0.0, min(1.0, a))

    return (
        2
        * EARTH_RADIUS_KM
        * math.asin(math.sqrt(a))
    )


def calculate_travel_minutes(user_lat, user_lng, restaurant):
    """Estimate travel time at an average speed of 30 km/h."""

    distance_km = calculate_distance_km(
        user_lat,
        user_lng,
        restaurant.lat,
        restaurant.lng,
    )

    travel_minutes = (
        distance_km / AVERAGE_SPEED_KMPH
    ) * 60

    return round(travel_minutes)


def calculate_delivery_eta(user_lat, user_lng, restaurant, dish):
    """Calculate preparation time plus estimated travel time."""

    preparation_minutes = dish.prep_minutes or 0

    travel_minutes = calculate_travel_minutes(
        user_lat,
        user_lng,
        restaurant,
    )

    return preparation_minutes + travel_minutes
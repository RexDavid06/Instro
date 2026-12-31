from math import asin, cos, isfinite, radians, sin, sqrt


def valid_coordinates(latitude, longitude):
    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except (TypeError, ValueError):
        return None
    if not isfinite(latitude) or not isfinite(longitude):
        return None
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        return None
    return latitude, longitude


def haversine_km(latitude_a, longitude_a, latitude_b, longitude_b):
    """Return great-circle distance in kilometres, or None for missing data."""
    origin = valid_coordinates(latitude_a, longitude_a)
    target = valid_coordinates(latitude_b, longitude_b)
    if origin is None or target is None:
        return None

    lat_a, lon_a = map(radians, origin)
    lat_b, lon_b = map(radians, target)
    delta_lat = lat_b - lat_a
    delta_lon = lon_b - lon_a
    haversine = sin(delta_lat / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin(delta_lon / 2) ** 2
    return 6371.0088 * 2 * asin(sqrt(min(1, haversine)))

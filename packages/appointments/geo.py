import math

from appointments.models import GeoPoint

_EARTH_RADIUS_KM = 6371.0088


def round_point(p: GeoPoint, digits: int = 3) -> GeoPoint:
    return GeoPoint(lat=round(p.lat, digits), lon=round(p.lon, digits))


def haversine_km(a: GeoPoint, b: GeoPoint) -> float:
    la1, la2 = math.radians(a.lat), math.radians(b.lat)
    dlat = la2 - la1
    dlon = math.radians(b.lon - a.lon)
    h = math.sin(dlat / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlon / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(h))

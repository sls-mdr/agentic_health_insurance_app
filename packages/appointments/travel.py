"""Travel-time clients (Transitous, OSRM), planner and in-memory cache.

Transport or shape errors never raise out of ``leg()``: they yield
``TravelLeg(status="unavailable")``. There is never an estimated value.
Nothing that contains coordinates is logged.
"""

import math
import time
from collections.abc import Callable
from datetime import datetime

import httpx

from appointments.geo import round_point
from appointments.models import GeoPoint, Mode, TravelLeg
from appointments.ports import TravelProvider

USER_AGENT = "krankenkassen-prototyp/1.0 (training project)"
TIMEOUT_S = 10.0
_OSRM_PROFILE: dict[str, str] = {"car": "routed-car", "bike": "routed-bike", "foot": "routed-foot"}
_NON_TRANSIT_MODES = {"WALK", "BIKE", "CAR", "RENTAL", "BIKE_RENTAL", "CAR_PARKING", "FLEX"}


def make_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S)


def _unavailable(mode: Mode) -> TravelLeg:
    return TravelLeg(mode=mode, status="unavailable")


def transitous_params(origin: GeoPoint, dest: GeoPoint, depart_at: datetime) -> dict[str, str]:
    return {
        "fromPlace": f"{origin.lat},{origin.lon}",
        "toPlace": f"{dest.lat},{dest.lon}",
        "time": depart_at.isoformat(),
        "arriveBy": "false",
    }


def osrm_path(origin: GeoPoint, dest: GeoPoint, mode: Mode) -> str:
    profile = _OSRM_PROFILE[mode]
    return (
        f"/{profile}/route/v1/driving/{origin.lon},{origin.lat};{dest.lon},{dest.lat}"
        "?overview=false"
    )


class TransitousClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str = "https://api.transitous.org"):
        self._http = http
        self._base = base_url.rstrip("/")

    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg:
        if mode != "transit":
            return _unavailable(mode)
        try:
            resp = await self._http.get(
                f"{self._base}/api/v1/plan", params=transitous_params(origin, dest, depart_at)
            )
            if resp.status_code >= 400:
                return _unavailable(mode)
            itineraries = resp.json().get("itineraries") or []
            if not itineraries:
                return _unavailable(mode)
            best = min(itineraries, key=lambda it: it["duration"])
            lines = [
                leg["routeShortName"]
                for leg in best.get("legs", [])
                if leg.get("mode") not in _NON_TRANSIT_MODES and leg.get("routeShortName")
            ]
            return TravelLeg(
                mode=mode,
                status="ok",
                duration_min=math.ceil(best["duration"] / 60),
                transfers=int(best["transfers"]),
                lines=lines,
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            return _unavailable(mode)


class OsrmClient:
    def __init__(self, http: httpx.AsyncClient, base_url: str = "https://routing.openstreetmap.de"):
        self._http = http
        self._base = base_url.rstrip("/")

    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg:
        if mode not in _OSRM_PROFILE:
            return _unavailable(mode)
        try:
            resp = await self._http.get(self._base + osrm_path(origin, dest, mode))
            if resp.status_code >= 400:
                return _unavailable(mode)
            data = resp.json()
            routes = data.get("routes") or []
            if data.get("code") != "Ok" or not routes:
                return _unavailable(mode)
            route = routes[0]
            return TravelLeg(
                mode=mode,
                status="ok",
                duration_min=math.ceil(route["duration"] / 60),
                distance_km=round(route["distance"] / 1000, 1),
            )
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            return _unavailable(mode)


class TravelPlanner:
    def __init__(self, transit: TravelProvider, road: TravelProvider):
        self._transit = transit
        self._road = road

    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg:
        o, d = round_point(origin), round_point(dest)
        provider = self._transit if mode == "transit" else self._road
        return await provider.leg(o, d, mode, depart_at)


class CachedTravel:
    def __init__(
        self,
        inner: TravelProvider,
        ttl_s: float = 3600,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._inner = inner
        self._ttl = ttl_s
        self._clock = clock
        self._cache: dict[tuple, tuple[float, TravelLeg]] = {}

    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg:
        key = (
            round_point(origin),
            round_point(dest),
            mode,
            depart_at.replace(minute=0, second=0, microsecond=0),
        )
        now = self._clock()
        hit = self._cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
        result = await self._inner.leg(origin, dest, mode, depart_at)
        if result.status == "ok":
            self._cache[key] = (now + self._ttl, result)
        return result

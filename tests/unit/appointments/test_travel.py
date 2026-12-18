import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from appointments.models import GeoPoint, TravelLeg
from appointments.travel import (
    CachedTravel,
    OsrmClient,
    TransitousClient,
    TravelPlanner,
    make_http_client,
)

pytestmark = pytest.mark.unit

FIXTURES = Path(__file__).parents[2] / "fixtures" / "travel"
A = GeoPoint(lat=53.574, lon=9.953)
B = GeoPoint(lat=53.541, lon=9.995)
DEP = datetime(2026, 12, 21, 9, 5, tzinfo=ZoneInfo("Europe/Berlin"))


def recording(seen: list[httpx.Request], fixture: str) -> httpx.AsyncClient:
    body = json.loads((FIXTURES / fixture).read_text())

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=body)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


class CountingProvider:
    def __init__(self, status: str = "ok"):
        self.calls = 0
        self.status = status

    async def leg(self, origin, dest, mode, depart_at):
        self.calls += 1
        return TravelLeg(mode=mode, status=self.status, duration_min=5)


async def test_planner_rounds_before_sending():
    seen: list[httpx.Request] = []
    planner = TravelPlanner(
        transit=TransitousClient(recording([], "transitous_plan.json")),
        road=OsrmClient(recording(seen, "osrm_car.json")),
    )
    await planner.leg(GeoPoint(lat=53.575123, lon=9.951987), B, "car", DEP)
    assert "9.952,53.575" in str(seen[0].url)
    assert "routed-car" in str(seen[0].url)


async def test_planner_rounds_transit_and_dispatches():
    seen: list[httpx.Request] = []
    road: list[httpx.Request] = []
    planner = TravelPlanner(
        transit=TransitousClient(recording(seen, "transitous_plan.json")),
        road=OsrmClient(recording(road, "osrm_car.json")),
    )
    leg = await planner.leg(GeoPoint(lat=53.575123, lon=9.951987), B, "transit", DEP)
    assert leg.status == "ok" and not road
    assert seen[0].url.params["fromPlace"] == "53.575,9.952"
    assert seen[0].url.params["arriveBy"] == "false"


async def test_osrm_profile_paths():
    seen: list[httpx.Request] = []
    client = OsrmClient(recording(seen, "osrm_bike.json"))
    await client.leg(A, B, "bike", DEP)
    await client.leg(A, B, "foot", DEP)
    assert "/routed-bike/" in seen[0].url.path and "/routed-foot/" in seen[1].url.path


def test_user_agent_has_no_personal_data():
    client = make_http_client()
    assert client.headers["user-agent"] == "krankenkassen-prototyp/1.0 (training project)"
    assert client.timeout.read == 10.0


async def test_cache_hits_once_per_hour():
    inner = CountingProvider()
    c = CachedTravel(inner)
    await c.leg(A, B, "car", DEP)
    await c.leg(A, B, "car", DEP + timedelta(minutes=20))
    assert inner.calls == 1
    await c.leg(A, B, "car", DEP + timedelta(hours=1))
    await c.leg(A, B, "bike", DEP)
    assert inner.calls == 3


async def test_cache_expires_and_skips_failures():
    now = [0.0]
    inner = CountingProvider()
    c = CachedTravel(inner, ttl_s=3600, clock=lambda: now[0])
    await c.leg(A, B, "car", DEP)
    now[0] = 3601
    await c.leg(A, B, "car", DEP)
    assert inner.calls == 2
    bad = CountingProvider("unavailable")
    c2 = CachedTravel(bad)
    await c2.leg(A, B, "car", DEP)
    await c2.leg(A, B, "car", DEP)
    assert bad.calls == 2

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from appointments.models import GeoPoint
from appointments.travel import OsrmClient, TransitousClient

pytestmark = pytest.mark.contract

FIXTURES = Path(__file__).parents[1] / "fixtures" / "travel"
A = GeoPoint(lat=53.574, lon=9.953)
B = GeoPoint(lat=53.541, lon=9.995)
DEP = datetime(2026, 12, 21, 9, 0, tzinfo=ZoneInfo("Europe/Berlin"))


def mock(name: str) -> httpx.AsyncClient:
    body = json.loads((FIXTURES / name).read_text())
    return httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))
    )


def mock_status(code: int) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(code)))


def mock_timeout() -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout")

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_transitous_parses_fastest_itinerary():
    leg = await TransitousClient(mock("transitous_plan.json")).leg(A, B, "transit", DEP)
    assert leg.status == "ok" and leg.duration_min == 29
    assert leg.transfers == 1 and leg.lines == ["U4", "U2"]


@pytest.mark.parametrize(
    ("name", "mode"),
    [("osrm_car.json", "car"), ("osrm_bike.json", "bike"), ("osrm_foot.json", "foot")],
)
async def test_osrm_parses_duration_and_distance(name, mode):
    leg = await OsrmClient(mock(name)).leg(A, B, mode, DEP)
    assert leg.status == "ok" and leg.duration_min > 0 and leg.distance_km > 0


async def test_empty_is_unavailable():
    leg = await TransitousClient(mock("transitous_empty.json")).leg(A, B, "transit", DEP)
    assert leg.status == "unavailable"


@pytest.mark.parametrize("make", [lambda: mock_status(503), mock_timeout])
async def test_errors_are_unavailable(make):
    assert (await OsrmClient(make()).leg(A, B, "car", DEP)).status == "unavailable"
    assert (await TransitousClient(make()).leg(A, B, "transit", DEP)).status == "unavailable"


async def test_garbage_json_is_unavailable():
    http = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=["x"]))
    )
    assert (await OsrmClient(http).leg(A, B, "car", DEP)).status == "unavailable"
    assert (await TransitousClient(http).leg(A, B, "transit", DEP)).status == "unavailable"


async def test_transit_mode_on_osrm_is_unavailable():
    assert (
        await OsrmClient(mock("osrm_car.json")).leg(A, B, "transit", DEP)
    ).status == "unavailable"

"""Smoke test for the travel clients: PR-GP-01 <-> P101 work (Am Kaiserkai).

P101 home is only ~0.5 km from the practice, so Transitous returns no itinerary.
Default: print one line per mode. ``--record DIR``: write the raw response
JSONs (used as test fixtures). Coordinates are rounded to 3 decimals.
"""

import argparse
import asyncio
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from appointments.geo import round_point
from appointments.models import GeoPoint
from appointments.seed_hamburg import DEMO_PERSONS, PRACTICES
from appointments.travel import (
    CachedTravel,
    OsrmClient,
    TransitousClient,
    TravelPlanner,
    make_http_client,
    osrm_path,
    transitous_params,
)

TRANSITOUS = "https://api.transitous.org"
OSRM = "https://routing.openstreetmap.de"


def _points() -> tuple[GeoPoint, GeoPoint]:
    practice = next(p for p in PRACTICES if p.id == "PR-GP-01")
    work = next(p for p in DEMO_PERSONS if p["id"] == "P101")["work"]
    return (
        round_point(GeoPoint(lat=work["lat"], lon=work["lon"])),
        round_point(practice.location),
    )


def _depart() -> datetime:
    day = datetime.now(ZoneInfo("Europe/Berlin")) + timedelta(days=3)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.replace(hour=9, minute=0, second=0, microsecond=0)


async def record(out: Path) -> None:
    origin, dest = _points()
    out.mkdir(parents=True, exist_ok=True)
    async with make_http_client() as http:
        r = await http.get(
            f"{TRANSITOUS}/api/v1/plan", params=transitous_params(origin, dest, _depart())
        )
        r.raise_for_status()
        plan = r.json()
        # keep the real structure, trim bulk (debug output, geometry, 2 itineraries)
        plan.pop("debugOutput", None)
        plan["itineraries"] = plan["itineraries"][:2]
        for it in plan["itineraries"]:
            it.pop("id", None)
            for leg in it["legs"]:
                leg.pop("legGeometry", None)
                leg.pop("intermediateStops", None)
        (out / "transitous_plan.json").write_text(json.dumps(plan, indent=1))
        for mode in ("car", "bike", "foot"):
            r = await http.get(OSRM + osrm_path(origin, dest, mode))
            r.raise_for_status()
            (out / f"osrm_{mode}.json").write_text(json.dumps(r.json(), indent=1))
    (out / "transitous_empty.json").write_text('{"itineraries": []}\n')
    print(f"recorded fixtures in {out}")


async def smoke() -> None:
    origin, dest = _points()
    async with make_http_client() as http:
        planner = CachedTravel(TravelPlanner(transit=TransitousClient(http), road=OsrmClient(http)))
        for mode in ("transit", "car", "bike", "foot"):
            leg = await planner.leg(origin, dest, mode, _depart())
            print(
                f"{mode:8} {leg.status:12} duration_min={leg.duration_min} "
                f"distance_km={leg.distance_km} transfers={leg.transfers} lines={leg.lines}"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--record", type=Path, metavar="DIR")
    args = parser.parse_args()
    asyncio.run(record(args.record) if args.record else smoke())


if __name__ == "__main__":
    main()

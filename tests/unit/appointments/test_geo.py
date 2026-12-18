from datetime import datetime

import pytest

from appointments.geo import haversine_km, round_point
from appointments.models import AppointmentError, GeoPoint, Slot

pytestmark = pytest.mark.unit


def test_round_point_three_digits():
    assert round_point(GeoPoint(lat=53.575123, lon=9.951987)) == GeoPoint(lat=53.575, lon=9.952)


def test_haversine_known_distance():  # Hamburg Hbf -> Altona
    d = haversine_km(GeoPoint(lat=53.5530, lon=10.0069), GeoPoint(lat=53.5520, lon=9.9350))
    assert 3.5 < d < 5.0


def test_slot_id_format():
    assert Slot.make("p1", datetime(2026, 12, 21, 8, 30)).id == "p1-202612210830"


def test_error_code_is_message_and_validated():
    with pytest.raises(AppointmentError, match="slot_taken"):
        raise AppointmentError("slot_taken")
    with pytest.raises(ValueError):
        AppointmentError("nope")

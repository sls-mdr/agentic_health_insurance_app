import sqlite3

import pytest

from appointment_lite.feedback import FeedbackStore

pytestmark = pytest.mark.unit


def test_feedback_summary(tmp_path):
    f = FeedbackStore(tmp_path / "a.db")
    f.add("t", "m1", 1, "m")
    f.add("t", "m2", -1, "m")
    assert f.summary()["share_positive"] == 0.5
    assert f.summary()["count"] == 2


def test_feedback_is_keyed_by_thread_and_message(tmp_path):
    f = FeedbackStore(tmp_path / "a.db")
    f.add("t", "m1", -1, "a")
    f.add("t", "m1", 1, "a")  # changed mind: replaces the rating
    f.add("t2", "m1", 1, "b")
    s = f.summary()
    assert s["count"] == 2 and s["share_positive"] == 1.0
    assert s["by_model"] == {
        "a": {"count": 1, "share_positive": 1.0},
        "b": {"count": 1, "share_positive": 1.0},
    }


def test_feedback_empty_and_invalid(tmp_path):
    f = FeedbackStore(tmp_path / "sub" / "a.db")
    assert f.summary() == {"count": 0, "share_positive": None, "by_model": {}}
    with pytest.raises(ValueError):
        f.add("t", "m", 0, "m")  # type: ignore[arg-type]


def test_feedback_table_lives_in_the_app_database(tmp_path):
    db = tmp_path / "app.db"
    FeedbackStore(db).add("t", "m", 1, "x")
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT rating FROM feedback").fetchone() == (1,)

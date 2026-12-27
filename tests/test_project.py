import os
import sys
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).parent.parent))
from generate_dataset import generate  # noqa: E402
from helpers import SCHEMA, engine, load, queries, run  # noqa: E402
from model.propensity import first_trips  # noqa: E402

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (Path(__file__).parent.parent / ".env").exists(),
                              reason="needs DATABASE_URL (Neon)")
TEST_SCHEMA = f"{SCHEMA}_scenarios"


def test_data_reproduces():
    assert generate().read_text() == generate().read_text()


def test_fares_match_public_average():
    # $1.60 B / 141.5 M tickets = $11.31, about ₹960 at ₹85 per $
    assert abs(pd.read_csv(generate()).fare.mean() - 960) < 30


def test_queries_are_named():
    assert queries(), "sql/queries.sql has no '-- name:' queries"


@needs_db
def test_every_query_runs_on_neon():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


@needs_db
def test_sql_scorecard_matches_python():
    """The SQL segments and the model's Python segments must agree, traveller for traveller."""
    sql = run("segment_scorecard").set_index("segment")
    py = first_trips().groupby("segment").repeat_90.agg(["size", "mean"])
    for seg, row in py.iterrows():
        assert sql.loc[seg, "travellers"] == row["size"]
        assert abs(float(sql.loc[seg, "repeat_90_pct"]) - 100 * row["mean"]) < 0.06


def _run_on(bookings: list[dict], travellers: list[dict], name: str) -> pd.DataFrame:
    """Run a named query against a small hand-made dataset in a separate schema."""
    eng = engine()
    with eng.begin() as con:
        con.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{TEST_SCHEMA}"'))
        pd.DataFrame(bookings).to_sql("bookings", con, schema=TEST_SCHEMA, if_exists="replace", index=False)
        pd.DataFrame(travellers).to_sql("travellers", con, schema=TEST_SCHEMA, if_exists="replace", index=False)
        con.execute(text(f'SET LOCAL search_path TO "{TEST_SCHEMA}"'))
        return pd.read_sql(text(queries()[name]), con)


def _b(bid, uid, booked, travel, status="completed", refund=0, primo=0):
    return {"booking_id": bid, "user_id": uid, "booking_date": booked, "travel_date": travel, "route_type": "metro_town",
            "is_primo": primo, "fare": 1000, "days_ahead": 0, "status": status, "refund_issue": refund}


@needs_db
def test_scenario_no_trouble():
    """A cohort with no cancellations or refund issues: only the clean segments, no division by zero."""
    b = [_b(1, 1, "2026-02-01", "2026-02-02", primo=1), _b(2, 2, "2026-02-01", "2026-02-03"),
         _b(3, 3, "2026-02-01", "2026-02-03"), _b(4, 1, "2026-03-01", "2026-03-02")]
    t = [{"user_id": 1, "origin_tier": "metro"}, {"user_id": 2, "origin_tier": "smaller_town"},
         {"user_id": 3, "origin_tier": "metro"}]
    s = _run_on(b, t, "segment_scorecard").set_index("segment")
    assert set(s.index) == {"Primo, no trouble", "Smaller town, no trouble", "Metro, no trouble"}
    assert float(s.loc["Primo, no trouble", "repeat_90_pct"]) == 100
    assert float(s.loc["Metro, no trouble", "repeat_90_pct"]) == 0
    assert pd.isna(s.loc["Metro, no trouble", "gmv_1pp_per_lakh_new"])


@needs_db
def test_scenario_every_first_trip_cancelled():
    """Operator cancellation wins over refund trouble, Primo and origin."""
    b = [_b(1, 1, "2026-02-01", "2026-02-02", "operator_cancelled", refund=1, primo=1),
         _b(2, 2, "2026-02-01", "2026-02-02", "operator_cancelled")]
    t = [{"user_id": 1, "origin_tier": "smaller_town"}, {"user_id": 2, "origin_tier": "metro"}]
    s = _run_on(b, t, "segment_scorecard")
    assert list(s.segment) == ["Operator cancelled"] and s.travellers[0] == 2


@needs_db
def test_scenario_day_90_counts_day_91_does_not():
    b = [_b(1, 1, "2026-01-01", "2026-01-01"), _b(2, 1, "2026-04-01", "2026-04-02"),   # day 90
         _b(3, 2, "2026-01-01", "2026-01-01"), _b(4, 2, "2026-04-02", "2026-04-03")]   # day 91
    t = [{"user_id": 1, "origin_tier": "metro"}, {"user_id": 2, "origin_tier": "metro"}]
    c = _run_on(b, t, "scorecard_cells")
    assert c.travellers.sum() == 2 and c.repeat_90.sum() == 1 and c.repeat_60.sum() == 0
    curve = _run_on(b, t, "repeat_curve")
    assert float(curve.repeat_pct.max()) == 50.0

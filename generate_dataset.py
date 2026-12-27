"""Synthetic first-time bus travellers and every booking they make, Jan–Sep 2026. Fixed seed, so it reproduces.

SYNTHETIC: shaped to public facts from RESEARCH.md, not redBus data.
- 62% of journeys start in smaller cities and towns (redBus BusTrack, Oct 2025–Mar 2026).
- Average ticket ≈ ₹960: $1.60 B bus gross bookings / 141.5 M tickets in FY26 = $11.31, at an assumed ₹85 per $.
- Primo, operator cancellations and refund trouble are the product features and review themes in RESEARCH.md.
The rates below (cancellation, refund trouble, repeat) are my assumptions, written next to each number.

Run: python generate_dataset.py  (also trains the propensity model in model/propensity.py)
"""
import csv
from datetime import date, timedelta
from pathlib import Path

import numpy as np

SEED = 42
DATA = Path(__file__).parent / "data"
N_TRAVELLERS = 15_000
START, FIRST_TRIPS_DAYS, DATA_END = date(2026, 1, 1), 181, date(2026, 9, 30)  # first trips Jan–Jun, data to 30 Sep
FARE = {"metro_metro": 1250, "metro_town": 930, "town_town": 680}  # mean fare by route type, ₹ (assumed)


def p_repeat(tier, route, primo, status, refund_issue, days_ahead):
    """Chance of a second booking within 90 days, given the first trip (all assumptions)."""
    p = 0.36 if tier == "metro" else 0.31
    if primo:
        p *= 1.30
    if route == "town_town":
        p *= 0.92
    if status == "operator_cancelled":
        p *= 0.40 * (0.75 if refund_issue else 1)
    elif status == "user_cancelled":
        p *= 0.55 if refund_issue else 0.90
    if days_ahead >= 3:  # planners come back a little more often
        p *= 1.10
    return p


def generate(n: int = N_TRAVELLERS) -> Path:
    rng = np.random.default_rng(SEED)
    DATA.mkdir(exist_ok=True)
    travellers, bookings = [], []

    def trip(uid, travel, tier, route=None, primo=None):
        route = route or (rng.choice(["town_town", "metro_town"], p=[.45, .55]) if tier == "smaller_town"
                          else rng.choice(["metro_metro", "metro_town"], p=[.5, .5]))
        if primo is None:
            primo = rng.random() < {"metro_metro": .18, "metro_town": .12, "town_town": .05}[route]
        fare = round(FARE[route] * (1.25 if primo else 1) * rng.lognormal(0, .25) / 1.03)
        days_ahead = int(min(rng.geometric(.3) - 1, 30))
        cancel = .01 if primo else {"metro_metro": .035, "metro_town": .045, "town_town": .065}[route]  # assumed
        u = rng.random()
        status = "operator_cancelled" if u < cancel else "user_cancelled" if u < cancel + .05 else "completed"
        refund_issue = status != "completed" and rng.random() < (.35 if status == "operator_cancelled" else .30)
        bookings.append([uid, travel - timedelta(days=days_ahead), travel, route, int(primo), fare, days_ahead,
                         status, int(refund_issue)])
        return route, primo, status, refund_issue, days_ahead

    for uid in range(1, n + 1):
        tier = "smaller_town" if rng.random() < .62 else "metro"
        travellers.append([uid, tier])
        first = START + timedelta(days=int(rng.integers(FIRST_TRIPS_DAYS)))
        route, primo, status, issue, ahead = trip(uid, first, tier)
        if rng.random() < p_repeat(tier, route, primo, status, issue, ahead):
            # second booking 1–90 days after the first travel date, earlier days more likely
            day = 1 + int(-30 * np.log(1 - rng.random() * (1 - np.exp(-3))))  # exponential, mean 30, cut at 90
            extra = 1 + rng.poisson(.4)
        elif rng.random() < .25:  # some come back after the window, if the data still covers it
            day, extra = int(rng.integers(91, 150)), 1
        else:
            continue
        for k in range(extra):
            booked = first + timedelta(days=day + 12 * k)
            if booked > DATA_END:
                break
            travel = booked + timedelta(days=int(rng.geometric(.3) - 1))
            trip(uid, travel, tier, route if rng.random() < .7 else None, primo if rng.random() < .8 else None)
            bookings[-1][1] = booked  # the booking date is when they came back, not travel minus days ahead
            bookings[-1][6] = (travel - booked).days

    bookings.sort(key=lambda b: (b[1], b[0]))
    with (DATA / "travellers.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "origin_tier"])
        w.writerows(travellers)
    out = DATA / "bookings.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["booking_id", "user_id", "booking_date", "travel_date", "route_type", "is_primo", "fare",
                    "days_ahead", "status", "refund_issue"])
        w.writerows([i, *b] for i, b in enumerate(bookings, 1))
    return out


if __name__ == "__main__":
    print(f"wrote {generate()}")
    from model.propensity import train
    print(train())

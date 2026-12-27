"""Repeat-propensity score: will a new traveller book again within 90 days of trip one?

Baseline: the traveller's segment's repeat rate (the scorecard itself, learned on the training months).
Model: logistic regression on what is known when trip one ends. Time split: first trips Jan–Apr train,
May–Jun test, so the model is judged on months it never saw. Writes data/model_metrics.csv and
data/propensity_deciles.csv (loaded into Postgres with the rest of data/).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

DATA = Path(__file__).resolve().parent.parent / "data"


def segment(f: pd.DataFrame) -> pd.Series:
    """Same priority as the CASE in sql/queries.sql."""
    return np.select(
        [f.status == "operator_cancelled", f.refund_issue == 1, f.is_primo == 1, f.origin_tier == "smaller_town"],
        ["Operator cancelled", "Refund trouble", "Primo, no trouble", "Smaller town, no trouble"],
        "Metro, no trouble")


def first_trips() -> pd.DataFrame:
    b = pd.read_csv(DATA / "bookings.csv", parse_dates=["booking_date", "travel_date"])
    b = b.merge(pd.read_csv(DATA / "travellers.csv"), on="user_id").sort_values(["user_id", "booking_date", "booking_id"])
    f = b.groupby("user_id").head(1).copy()
    later = b[~b.booking_id.isin(f.booking_id)].merge(f[["user_id", "travel_date"]], on="user_id", suffixes=("", "_first"))
    back = later[later.booking_date <= later.travel_date_first + pd.Timedelta(days=90)].user_id.unique()
    f["repeat_90"] = f.user_id.isin(back).astype(int)
    f["segment"] = segment(f)
    return f


def features(f: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "smaller_town": (f.origin_tier == "smaller_town").astype(int),
        "town_town": (f.route_type == "town_town").astype(int),
        "metro_metro": (f.route_type == "metro_metro").astype(int),
        "primo": f.is_primo,
        "operator_cancelled": (f.status == "operator_cancelled").astype(int),
        "user_cancelled": (f.status == "user_cancelled").astype(int),
        "refund_issue": f.refund_issue,
        "booked_3plus_days_ahead": (f.days_ahead >= 3).astype(int),
        "log_fare": np.log(f.fare),
    })


def top_share(y: np.ndarray, score: np.ndarray, top: float = .2) -> float:
    """Share of all repeaters found in the top `top` of travellers by score (ties broken by order)."""
    k = int(len(y) * top)
    return float(y[np.argsort(-score, kind="stable")[:k]].sum() / y.sum())


def train() -> dict:
    f = first_trips()
    test = f.travel_date >= "2026-05-01"
    tr, te = f[~test], f[test]
    seg_rate = tr.groupby("segment").repeat_90.mean()
    base = te.segment.map(seg_rate).to_numpy()
    model = LogisticRegression(max_iter=1000).fit(features(tr), tr.repeat_90)
    score = model.predict_proba(features(te))[:, 1]
    y = te.repeat_90.to_numpy()
    m = {"train_travellers": len(tr), "test_travellers": len(te), "test_repeat_rate": round(float(y.mean()), 4),
         "auc_segment_baseline": round(roc_auc_score(y, base), 3), "auc_model": round(roc_auc_score(y, score), 3),
         "top20_share_baseline": round(top_share(y, base), 3), "top20_share_model": round(top_share(y, score), 3)}
    pd.DataFrame([{"metric": k, "value": v} for k, v in m.items()]).to_csv(DATA / "model_metrics.csv", index=False)
    dec = pd.DataFrame({"y": y, "score": score})
    dec["decile"] = 10 - pd.qcut(dec.score.rank(method="first"), 10, labels=False)  # 1 = highest score
    dec.groupby("decile").agg(travellers=("y", "size"), repeat_rate=("y", "mean"), mean_score=("score", "mean")) \
       .round(4).reset_index().to_csv(DATA / "propensity_deciles.csv", index=False)
    return m


if __name__ == "__main__":
    print(train())

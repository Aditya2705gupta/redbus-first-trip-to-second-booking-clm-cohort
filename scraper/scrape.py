"""Scrape public ratings and reviews for redBus and rival bus apps into data/live/*.csv.

Sources (robots.txt checked by polite.get; Apple's RSS review feed is now disallowed, so we read the public
App Store reviews page instead):
- App Store India reviews page per app: star histogram and the reviews shown on the page.
- Vouchmeter redBus page: dated 2026 reviews from its review cards.
Reviewer names are dropped. Run: .venv/bin/python scraper/scrape.py
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

try:
    from scraper import polite
except ImportError:  # run as a script
    import polite

OUT = Path(__file__).resolve().parent.parent / "data" / "live"
APPS = {  # App Store ids, from the "similar apps" links on the redBus product page
    "redBus": "733712604",
    "AbhiBus": "778605614",
    "IntrCity SmartBus": "1493367638",
    "zingbus": "1600049529",
    "NueGo": "1643122909",
}
VOUCHMETER = "https://www.vouchmeter.com/brand/redbus.in"


def save(name: str, rows: list[dict]) -> Path:
    """Write rows to data/live/<name>.csv with a fetched_at column."""
    if not rows:
        raise SystemExit(f"{name}: no rows scraped; the page may have changed")
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path = OUT / f"{name}.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[*rows[0].keys(), "fetched_at"])
        w.writeheader()
        w.writerows({**r, "fetched_at": stamp} for r in rows)
    return path


def find_kind(o, kind: str, out: list) -> list:
    """Collect every dict with $kind == kind from Apple's embedded page JSON."""
    if isinstance(o, dict):
        if o.get("$kind") == kind:
            out.append(o)
        for v in o.values():
            find_kind(v, kind, out)
    elif isinstance(o, list):
        for v in o:
            find_kind(v, kind, out)
    return out


def clean(text: str) -> str:
    return " ".join((text or "").split())


def app_store(app: str, app_id: str) -> tuple[dict, list[dict]]:
    url = f"https://apps.apple.com/in/app/{app_id}?see-all=reviews&platform=iphone"
    soup = BeautifulSoup(polite.get(url).text, "html.parser")
    data = json.loads(soup.find("script", id="serialized-server-data").string)
    r = find_kind(data, "Ratings", [])[0]
    s5, s4, s3, s2, s1 = r["ratingCounts"]
    rating = {"app": app, "app_id": app_id, "rating_avg": r["ratingAverage"],
              "ratings_total": r["totalNumberOfRatings"],
              "stars_5": s5, "stars_4": s4, "stars_3": s3, "stars_2": s2, "stars_1": s1, "url": url}
    seen, reviews = set(), []
    for rv in find_kind(data, "Review", []):  # each review appears twice (card + detail page)
        if rv["id"] in seen:
            continue
        seen.add(rv["id"])
        reviews.append({"source": "app_store_in", "app": app, "review_id": rv["id"], "date": rv["date"][:10],
                        "rating": rv["rating"], "title": clean(rv["title"]), "text": clean(rv["contents"]),
                        "has_company_reply": bool(rv.get("response"))})
    return rating, reviews


def vouchmeter() -> list[dict]:
    soup = BeautifulSoup(polite.get(VOUCHMETER).text, "html.parser")
    rows = []
    for art in soup.select("article"):  # JSON-LD lists only 10; the cards show all of them
        link = art.select_one("h3 a")
        rating = art.select_one("svg[aria-label^=Rated]")["aria-label"].split()[1]  # "Rated 1.0 out of 5"
        rows.append({"source": "vouchmeter", "app": "redBus", "review_id": link["href"].rsplit("/", 1)[-1],
                     "date": art.time["datetime"][:10], "rating": int(float(rating)),
                     "title": clean(link.text), "text": clean(art.select_one("h3 + p").text),
                     "has_company_reply": False})
    return rows


def main() -> None:
    ratings, reviews = [], []
    for app, app_id in APPS.items():
        rating, rv = app_store(app, app_id)
        ratings.append(rating)
        reviews += rv
    reviews += vouchmeter()
    assert all(1 <= int(r["rating"]) <= 5 for r in reviews)
    print(save("app_ratings", ratings), len(ratings))
    print(save("reviews", reviews), len(reviews))


if __name__ == "__main__":
    main()

"""Headline numbers, Tableau extracts and the static scorecard chart, all from the named SQL queries on Neon.
Run after helpers.py has loaded the data: python analysis.py"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from helpers import engine, run  # noqa: E402

ROOT = Path(__file__).parent
TAKE_RATE = 0.102  # FY26 bus take rate (RESEARCH.md)


def main() -> None:
    eng = engine()
    s = run("segment_scorecard", eng).set_index("segment")
    cells = run("scorecard_cells", eng)
    for name, df in [("segment_scorecard", s.reset_index()), ("scorecard_cells", cells),
                     ("repeat_curve", run("repeat_curve", eng))]:
        df.to_csv(ROOT / "tableau" / f"{name}.csv", index=False)

    clean = cells[~cells.segment.isin(["Operator cancelled", "Refund trouble"])]
    clean_rate = 100 * clean.repeat_90.sum() / clean.travellers.sum()
    all_rate = 100 * cells.repeat_90.sum() / cells.travellers.sum()
    c = s.loc["Operator cancelled"]
    print(f"travellers: {cells.travellers.sum()}, repeat 90 all: {all_rate:.1f}%, no trouble: {clean_rate:.1f}%")
    print(f"operator cancelled: {c.repeat_90_pct}% ({c.travellers} travellers, {c.share_pct}%), "
          f"{clean_rate / float(c.repeat_90_pct):.1f}x lower than no trouble")
    for seg, r in s.iterrows():
        g = float(r.gmv_1pp_per_lakh_new)
        print(f"{seg}: +1 pp per lakh new = {round(g / 1000 * 1000)} ₹ GMV ≈ ₹{g / 1e5:.2f} lakh, "
              f"redBus revenue ₹{g * TAKE_RATE / 1e5:.2f} lakh")
    # Closing the cancelled segment's gap to "no trouble", per lakh new travellers
    extra = 1e5 * float(c.share_pct) / 100 * (clean_rate - float(c.repeat_90_pct)) / 100
    print(f"close the cancellation gap: {extra:.0f} more second bookers per lakh new, "
          f"₹{extra * float(c.gmv_per_repeater) / 1e5:.1f} lakh GMV")

    order = s.sort_values("repeat_90_pct")
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    colors = ["#b3112e" if seg in ("Operator cancelled", "Refund trouble") else "#a4b0bc" for seg in order.index]
    ax.barh(order.index, order.repeat_90_pct.astype(float), color=colors)
    for y, v in enumerate(order.repeat_90_pct.astype(float)):
        ax.text(v + 0.6, y, f"{v:.1f}%", va="center", fontsize=9)
    ax.set_xlabel("Booked again within 90 days of the first trip (%)")
    ax.set_title("90-day second-booking rate by first-trip segment (synthetic sample)", fontsize=10, loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, float(order.repeat_90_pct.max()) * 1.18)
    fig.tight_layout()
    fig.savefig(ROOT / "report" / "scorecard.png")


if __name__ == "__main__":
    main()

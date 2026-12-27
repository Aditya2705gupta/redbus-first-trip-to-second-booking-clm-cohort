# Tableau dashboard spec: second-booking scorecard

Aditya publishes this on Tableau Public from the extracts in this folder. `python analysis.py` rewrites them
from the SQL in `sql/queries.sql` (synthetic data).

## Data source
- `scorecard_cells.csv`: one row per first-trip month × origin × segment (`travellers`, `repeat_30`,
  `repeat_60`, `repeat_90`, `gmv_90`). The main source; no joins.
- `segment_scorecard.csv`: one row per segment with its `campaign`. Relate to the cells on `segment`.
- `repeat_curve.csv`: segment × week (1–13), cumulative `repeat_pct`.

Calculated fields (on `scorecard_cells`):
- `Repeat rate` = `SUM([repeat_90]) / SUM([travellers])` (swap in `repeat_30` / `repeat_60` with a parameter *Window*).
- `Spend per traveller` = `SUM([gmv_90]) / SUM([travellers])`
- `Share` = `SUM([travellers]) / TOTAL(SUM([travellers]))`
- `Worth of lift` = `100000 * [Share] * [Lift pp] / 100 * SUM([gmv_90]) / SUM([repeat_90])`, with a parameter
  *Lift pp* (integer 1–5, default 1).

## Sheets
1. **Scorecard** (text table): rows `segment`; columns `SUM(travellers)`, `Repeat rate`, gap to best
   (`[Repeat rate] - WINDOW_MAX([Repeat rate])`), `Spend per traveller`, `Worth of lift`, `campaign`.
   Sort by `Repeat rate` descending. Colour: `Operator cancelled` red, `Refund trouble` amber, the rest grey.
2. **Repeat rate bars** (horizontal bar): rows `segment`, columns `Repeat rate`, label the value.
3. **Repeat curve** (line): columns `week`, rows `repeat_pct`, colour `segment`, label the last point.
4. **Cohort trend** (line): columns `cohort_month`, rows `Repeat rate`.

## Dashboard layout
- Top: one big number, the operator-cancelled segment's 90-day repeat rate (12.0%), with "against 34.4% when the
  first trip went fine" under it.
- Left column: filters `cohort_month`, `origin_tier` (single value, with All), parameters *Window* and *Lift pp*.
- Middle: Scorecard, then Repeat rate bars.
- Bottom: Repeat curve (left) and Cohort trend (right).

## Click steps
1. Connect → Text file → `scorecard_cells.csv`; add `segment_scorecard.csv` and relate on `segment`.
2. Create the parameters *Window* (30, 60, 90) and *Lift pp* (1–5), then the calculated fields above.
3. Build the four sheets, then a 1200 × 900 dashboard in the layout above; show filters and parameters on it.
4. Apply the filters to all sheets using this data source. Add `repeat_curve.csv` as a second source for sheet 3.
5. Publish to Tableau Public and paste the link below.

## Published link
Not published yet. Until then the README shows `report/scorecard.png`.

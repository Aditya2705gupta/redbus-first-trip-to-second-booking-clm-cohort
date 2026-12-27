# Plan: first trip to second booking

## Who uses it
redBus's CLM (customer lifecycle) analyst and the marketing analytics team that runs post-trip campaigns.
Product (post-booking: cancellations, refunds) reads the same screen to see which first-trip experiences
cost the most second bookings. The open CLM Analyst role (Bengaluru, 1–3 years: SQL, Tableau, Python,
cohort and RFM analysis, A/B tests) is the reader this is written for.

## The one question
Which first-trip experience predicts whether a new traveller books a second trip within 90 days, and which
segment is worth a campaign rupee?

## Data model
Synthetic, fixed seed, shaped to public facts (RESEARCH.md): 141.5 M tickets and $1.60 B bus gross
bookings in FY26 (≈ ₹960 average ticket at an assumed ₹85 per $), 62% of journeys from smaller towns,
10.2% take rate.

- `data/travellers.csv`: one row per new traveller. `user_id, first_trip_date, origin_tier (metro | smaller_town)`.
- `data/bookings.csv`: every booking by those travellers, Jan–Sep 2026. `booking_id, user_id, travel_date,
  route_type (metro_metro | metro_town | town_town), is_primo, fare, days_ahead, status (completed |
  operator_cancelled), refund_issue (refund late or partial)`.
- First trips fall in Jan–Jun 2026, data ends 30 Sep 2026, so every traveller has a full 90-day window.
- Live data (`data/live/`): App Store India star counts for redBus and 4 rivals, and 70 public reviews
  (App Store + Vouchmeter). Used for the evidence: which review themes are about first-trip trouble.

## Analysis
- **SQL (`sql/queries.sql`)**: first trip per traveller with `ROW_NUMBER`, one segment per traveller by
  priority (operator cancelled → refund trouble → Primo → smaller town → metro), 90-day repeat and revenue
  per user, gap to the best segment (window), cells by first-trip month × origin for the filters, the
  cumulative repeat curve (running sum), month-over-month change (`LAG`), RFM with `NTILE`, live review
  themes and app ratings with `RANK`.
- **Python (`model/propensity.py`)**: a repeat-propensity score. Baseline = the segment's own repeat rate
  (the scorecard). Model = logistic regression on what is known when trip one ends. Time split: train on
  Jan–Apr first trips, test on May–Jun. Report AUC and "share of repeaters in the top 20% by score".
- **Sizing**: per 1 lakh first-time travellers in a segment, +1 pp repeat = 1,000 more second bookers ×
  their 90-day trips × average fare = GMV, × 10.2% = redBus revenue.

## Prototype screen
Customer view: the post-trip email the traveller gets. Pick a first-trip story (5 segments); "Today" shows
one generic coupon to everyone, "With the scorecard" shows that segment's campaign. Tapping the email's
button shows the second trip booked. Team view: the scorecard (5 segments, users, 90-day repeat, revenue per
user, gap, campaign), filters for first-trip month and origin that recompute it, a lift slider that sizes
+N pp in rupees, the repeat curve, the model card, live review themes, and "Check the numbers".

## Three test scenarios (different from the main data)
1. **No trouble at all**: a cohort where nobody had a cancellation or refund issue → the two trouble
   segments are empty and the scorecard still returns the other three without dividing by zero.
2. **Every first trip cancelled**: all travellers land in "operator cancelled", whatever else is true
   (segment priority holds).
3. **Repeat on day 91**: a second booking on day 91 is not counted; day 90 is (in the cells and the curve).

## Headline number
The 90-day second-booking rate of travellers whose first bus was cancelled by the operator, against
travellers whose first trip went fine: 12.0% vs 34.4% in the synthetic sample. Sizing: +1 pp in smaller-town
starts is worth ₹5.40 lakh of bookings per lakh first-time travellers.

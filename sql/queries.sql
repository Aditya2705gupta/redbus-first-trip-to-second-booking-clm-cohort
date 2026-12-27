-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- Synthetic tables: travellers, bookings. Live tables: reviews, app_ratings. Model output: model_metrics, propensity_deciles.
-- Segment priority (one per traveller, from the first trip): operator cancelled > refund trouble > Primo > smaller town > metro.
-- "Repeat" = any later booking made within 90 days of the first travel date.

-- name: segment_scorecard
WITH ranked AS (
  SELECT b.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY booking_date, booking_id) AS n
  FROM bookings b
), first_trip AS (
  SELECT r.user_id, r.travel_date::date AS first_travel,
         CASE WHEN r.status = 'operator_cancelled' THEN 'Operator cancelled'
              WHEN r.refund_issue = 1 THEN 'Refund trouble'
              WHEN r.is_primo = 1 THEN 'Primo, no trouble'
              WHEN t.origin_tier = 'smaller_town' THEN 'Smaller town, no trouble'
              ELSE 'Metro, no trouble' END AS segment
  FROM ranked r JOIN travellers t USING (user_id)
  WHERE r.n = 1
), outcome AS (
  SELECT f.user_id, f.segment, COUNT(r.booking_id) AS trips_90,
         COALESCE(SUM(r.fare) FILTER (WHERE r.status = 'completed'), 0) AS gmv_90
  FROM first_trip f
  LEFT JOIN ranked r ON r.user_id = f.user_id AND r.n > 1 AND r.booking_date::date <= f.first_travel + 90
  GROUP BY f.user_id, f.segment
), seg AS (
  SELECT segment, COUNT(*) AS travellers, COUNT(*) FILTER (WHERE trips_90 > 0) AS repeaters,
         SUM(gmv_90) AS gmv_90
  FROM outcome GROUP BY segment
)
SELECT segment, travellers,
       ROUND(100.0 * travellers / SUM(travellers) OVER (), 1) AS share_pct,
       ROUND(100.0 * repeaters / travellers, 1) AS repeat_90_pct,
       ROUND(gmv_90::numeric / travellers) AS gmv_per_traveller,
       ROUND(100.0 * repeaters / travellers - MAX(100.0 * repeaters / travellers) OVER (), 1) AS gap_to_best_pp,
       RANK() OVER (ORDER BY 1.0 * repeaters / travellers DESC) AS repeat_rank,
       ROUND(gmv_90::numeric / NULLIF(repeaters, 0)) AS gmv_per_repeater,
       -- +1 pp repeat in this segment, per 1 lakh first-time travellers overall:
       -- 1 lakh x segment share x 1 pp more repeaters, each worth this segment's 90-day GMV per repeater
       ROUND(1000.0 * travellers / SUM(travellers) OVER () * gmv_90 / NULLIF(repeaters, 0)) AS gmv_1pp_per_lakh_new,
       CASE segment
         WHEN 'Operator cancelled' THEN 'Apology and a safer second trip: refund status, then Primo buses on the same route with free cancellation'
         WHEN 'Refund trouble' THEN 'Close the refund first: confirm the money landed, no offer until it has'
         WHEN 'Primo, no trouble' THEN 'Route reminder, no discount: they come back anyway'
         WHEN 'Smaller town, no trouble' THEN 'Return-trip reminder 3 days after arrival, same boarding point saved'
         ELSE 'Try Primo on your route: punctual, hand-picked buses'
       END AS campaign
FROM seg
ORDER BY repeat_rank;

-- name: scorecard_cells
-- One row per first-trip month x origin x segment, so the prototype's filters can re-add them.
WITH ranked AS (
  SELECT b.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY booking_date, booking_id) AS n
  FROM bookings b
), first_trip AS (
  SELECT r.user_id, r.travel_date::date AS first_travel, t.origin_tier,
         CASE WHEN r.status = 'operator_cancelled' THEN 'Operator cancelled'
              WHEN r.refund_issue = 1 THEN 'Refund trouble'
              WHEN r.is_primo = 1 THEN 'Primo, no trouble'
              WHEN t.origin_tier = 'smaller_town' THEN 'Smaller town, no trouble'
              ELSE 'Metro, no trouble' END AS segment
  FROM ranked r JOIN travellers t USING (user_id)
  WHERE r.n = 1
), outcome AS (
  SELECT f.user_id, f.first_travel, f.origin_tier, f.segment,
         MIN(r.booking_date::date) - f.first_travel AS days_to_second,
         COUNT(r.booking_id) AS trips_90,
         COALESCE(SUM(r.fare) FILTER (WHERE r.status = 'completed'), 0) AS gmv_90
  FROM first_trip f
  LEFT JOIN ranked r ON r.user_id = f.user_id AND r.n > 1 AND r.booking_date::date <= f.first_travel + 90
  GROUP BY f.user_id, f.first_travel, f.origin_tier, f.segment
)
SELECT TO_CHAR(DATE_TRUNC('month', first_travel), 'YYYY-MM') AS cohort_month, origin_tier, segment,
       COUNT(*) AS travellers,
       COUNT(*) FILTER (WHERE days_to_second <= 30) AS repeat_30,
       COUNT(*) FILTER (WHERE days_to_second <= 60) AS repeat_60,
       COUNT(*) FILTER (WHERE trips_90 > 0) AS repeat_90,
       SUM(gmv_90) AS gmv_90
FROM outcome
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;

-- name: repeat_curve
-- Cumulative share of each segment that has booked again, week by week after the first trip.
WITH ranked AS (
  SELECT b.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY booking_date, booking_id) AS n
  FROM bookings b
), first_trip AS (
  SELECT r.user_id, r.travel_date::date AS first_travel,
         CASE WHEN r.status = 'operator_cancelled' THEN 'Operator cancelled'
              WHEN r.refund_issue = 1 THEN 'Refund trouble'
              WHEN r.is_primo = 1 THEN 'Primo, no trouble'
              WHEN t.origin_tier = 'smaller_town' THEN 'Smaller town, no trouble'
              ELSE 'Metro, no trouble' END AS segment
  FROM ranked r JOIN travellers t USING (user_id)
  WHERE r.n = 1
), second AS (
  SELECT f.segment, CEIL((MIN(r.booking_date::date) - f.first_travel) / 7.0)::int AS week
  FROM first_trip f JOIN ranked r ON r.user_id = f.user_id AND r.n > 1 AND r.booking_date::date <= f.first_travel + 90
  GROUP BY f.user_id, f.segment, f.first_travel
), size AS (
  SELECT segment, COUNT(*) AS travellers FROM first_trip GROUP BY segment
), grid AS (
  SELECT s.segment, s.travellers, w.week FROM size s CROSS JOIN generate_series(1, 13) AS w(week)
)
SELECT g.segment, g.week,
       ROUND(100.0 * SUM(COUNT(x.week)) OVER (PARTITION BY g.segment ORDER BY g.week) / g.travellers, 1) AS repeat_pct
FROM grid g LEFT JOIN second x ON x.segment = g.segment AND x.week = g.week
GROUP BY g.segment, g.week, g.travellers
ORDER BY g.segment, g.week;

-- name: cohort_month_repeat
-- 90-day repeat by first-trip month, with the change from the month before.
WITH ranked AS (
  SELECT b.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY booking_date, booking_id) AS n
  FROM bookings b
), first_trip AS (
  SELECT user_id, travel_date::date AS first_travel FROM ranked WHERE n = 1
), outcome AS (
  SELECT f.user_id, DATE_TRUNC('month', f.first_travel) AS cohort, COUNT(r.booking_id) > 0 AS came_back
  FROM first_trip f
  LEFT JOIN ranked r ON r.user_id = f.user_id AND r.n > 1 AND r.booking_date::date <= f.first_travel + 90
  GROUP BY f.user_id, f.first_travel
), monthly AS (
  SELECT cohort, COUNT(*) AS travellers, ROUND(100.0 * AVG(came_back::int), 1) AS repeat_90_pct
  FROM outcome GROUP BY cohort
)
SELECT TO_CHAR(cohort, 'YYYY-MM') AS cohort_month, travellers, repeat_90_pct,
       repeat_90_pct - LAG(repeat_90_pct) OVER (ORDER BY cohort) AS change_pp
FROM monthly ORDER BY cohort;

-- name: trouble_by_route
-- How often the first trip goes wrong, by where it starts and the kind of route.
WITH ranked AS (
  SELECT b.*, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY booking_date, booking_id) AS n
  FROM bookings b
)
SELECT t.origin_tier, r.route_type, COUNT(*) AS first_trips,
       ROUND(100.0 * AVG((r.status = 'operator_cancelled')::int), 1) AS operator_cancelled_pct,
       ROUND(100.0 * AVG(r.refund_issue), 1) AS refund_trouble_pct,
       ROUND(100.0 * AVG(r.is_primo), 1) AS primo_pct
FROM ranked r JOIN travellers t USING (user_id)
WHERE r.n = 1
GROUP BY t.origin_tier, r.route_type
ORDER BY operator_cancelled_pct DESC;

-- name: rfm_segments
-- RFM as of the last data day (30 Sep 2026). Monetary in quartiles with NTILE.
WITH per_user AS (
  SELECT user_id, DATE '2026-09-30' - MAX(booking_date::date) AS recency_days,
         COUNT(*) AS frequency, SUM(fare) AS monetary
  FROM bookings GROUP BY user_id
), scored AS (
  SELECT *, NTILE(4) OVER (ORDER BY monetary) AS m_quartile,
         CASE WHEN frequency >= 2 AND recency_days <= 60 THEN 'Repeat, recent'
              WHEN frequency >= 2 THEN 'Repeat, lapsing'
              WHEN recency_days <= 90 THEN 'One trip, recent'
              ELSE 'One trip, gone quiet' END AS rfm_group
  FROM per_user
)
SELECT rfm_group, COUNT(*) AS travellers, ROUND(AVG(recency_days)) AS avg_recency_days,
       ROUND(AVG(frequency), 2) AS avg_bookings, ROUND(AVG(monetary)) AS avg_spend,
       ROUND(100.0 * AVG((m_quartile = 4)::int), 1) AS top_spend_quartile_pct
FROM scored GROUP BY rfm_group ORDER BY travellers DESC;

-- name: review_themes
-- Live: public redBus reviews (App Store India + Vouchmeter), tagged by the first theme they mention.
WITH tagged AS (
  SELECT rating, fetched_at,
         CASE WHEN LOWER(title || ' ' || text) ~ 'cancel' THEN 'Cancellation'
              WHEN LOWER(title || ' ' || text) ~ 'refund' THEN 'Refund'
              WHEN LOWER(title || ' ' || text) ~ 'boarding|pick ?up|location|left me' THEN 'Boarding point'
              WHEN LOWER(title || ' ' || text) ~ 'customer (care|service|support)|support|no response' THEN 'Support'
              WHEN LOWER(title || ' ' || text) ~ 'seat|ac |broke|driver|conductor|bus quality' THEN 'Bus and crew'
              ELSE 'Other' END AS theme
  FROM reviews WHERE app = 'redBus'
)
SELECT theme, COUNT(*) AS reviews, ROUND(AVG(rating), 1) AS avg_rating,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM tagged GROUP BY theme ORDER BY reviews DESC, theme;

-- name: app_ratings_compare
-- Live: App Store India star counts for redBus and rival bus apps, ranked by share of 1-star ratings.
SELECT app, rating_avg, ratings_total,
       ROUND(100.0 * stars_1 / ratings_total, 1) AS one_star_pct,
       RANK() OVER (ORDER BY 1.0 * stars_1 / ratings_total) AS one_star_rank,
       fetched_at
FROM app_ratings ORDER BY one_star_rank;

-- name: model_card
-- Python output (model/propensity.py): segment baseline against logistic regression on May–Jun first trips.
SELECT metric, value FROM model_metrics;

-- name: propensity_deciles
SELECT decile, travellers, repeat_rate, mean_score FROM propensity_deciles ORDER BY decile;

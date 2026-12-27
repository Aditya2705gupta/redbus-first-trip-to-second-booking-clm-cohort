# A cancelled first bus costs the second booking: a CLM cohort scorecard for redBus

An independent project on **redBus**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by redBus.

**Live prototype:** https://redbus-first-trip-to-second-booking.vercel.app  ·  **Report:** [report/report.pdf](report/report.pdf)

> Synthetic traveller data, generated to match public facts. Findings are illustrative, not the company's real
> numbers. The reviews and app ratings are live public data.

![90-day second-booking rate by first-trip segment](report/scorecard.png)

## Problem

redBus sold 141.5 million bus tickets in FY26 ([CapitalVia](https://www.capitalvia.com/explained/how-makemytrip-makes-money-explained/))
and is hiring a CLM Analyst in Bengaluru for SQL, Tableau, Python, cohort and RFM analysis and A/B tests
([Naukri](https://www.naukri.com/job-listings-clm-analyst-redbus-bengaluru-1-to-3-years-281026008783)). Repeat
behaviour is the job. But the moments that decide whether a new traveller comes back happen after booking:
last-minute operator cancellations, slow or partial refunds and hard-to-reach support
([Top5India](https://www.top5india.com/travel-sites/reviews/redbus/), [Vouchmeter](https://www.vouchmeter.com/brand/redbus.in)).
In the live sample of 30 public redBus reviews, 15 mention a cancellation first and 4 a refund. A lifecycle team
that sends every new traveller the same coupon treats a traveller whose bus was cancelled the same as one whose
trip went fine.

## The customer

A first-time traveller, often from a smaller town (62% of redBus journeys start in one,
[BusTrack summary](https://www.linkedin.com/posts/realtynxt_news-realtynxt-busgrowth-activity-7415643850930606080-FEvT)):

1. Searches a route, picks a bus and a seat, pays.
2. Hours before departure, the operator cancels.
3. The refund starts, sometimes late or partial; support passes them between redBus and the operator.
4. Two days later, a "₹100 off your next bus" email arrives. It opens a blank search.
5. They don't book again.

> "Almost every time I book a bus through the app, it ends up getting cancelled at the last minute — sometimes
> just hours before departure." ([App Store review](https://apps.apple.com/us/app/733712604?see-all=reviews&platform=iphone))

> "They tell you a location and it's really another one, or it's a different [bus] than it says"
> ([App Store review](https://apps.apple.com/us/app/733712604?see-all=reviews&platform=iphone))

This traveller doesn't need a discount code. They need the refund closed and a reason to trust trip two.

## Product thinking

- **Why this first:** it is the CLM Analyst job description turned into one piece of work, and it links review pain
  to repeat revenue instead of treating them apart.
- **Success metric:** second booking within 90 days of the first trip, per first-trip segment.
  **Guardrail:** discount spend per extra second booking, and unsubscribes from post-trip messages.
- **Smallest version worth shipping:** one scorecard, five segments, one campaign per segment. No new data
  sources: every segment comes from the first booking row.
- **Trade-off:** a readable cohort view over a churn model. The logistic model scores AUC 0.578 against 0.573 for
  the segment alone, so the extra complexity buys little and the CLM team can't argue with a model it can't read.
- **Test next:** a 90-day holdout per segment; then whether the cancelled segment responds better to a Primo
  suggestion or to free cancellation on trip two.

## Business questions

- Which first-trip experience predicts a second booking within 90 days?
- How big is each segment, and what is +1 pp of repeat worth in rupees?
- Which campaign fits each segment, and which segment needs a product fix instead of a campaign?
- How fast do travellers come back, and when should the campaign go out?
- Does a propensity model beat the simple segment view?

## Findings

From 15,000 synthetic first-time travellers (first trips January to June 2026, followed to 30 September):

1. **A cancelled first bus cuts the second booking by about two thirds.** 12.0% of travellers whose first bus the
   operator cancelled booked again within 90 days, against 34.4% when the first trip had no trouble. Refund trouble:
   21.3%.
2. **The biggest rupee prize is the biggest segment.** Smaller-town starts with no trouble are 52.3% of new travellers
   and repeat at 30.8%. +1 pp there is worth ₹5.40 lakh of bookings per lakh new travellers, against ₹0.51 lakh in
   the cancelled segment.
3. **The cancelled segment needs a product fix.** Closing its gap to 34.4% would add 985 second bookers and about
   ₹11.3 lakh of bookings per lakh new travellers. 6.0% of town-to-town first trips are cancelled by the operator,
   against 3.2% of metro-to-metro trips, and only 5.3% of town-to-town first trips are on Primo.
4. **Second bookings come early.** By week 4, 23.5% of metro travellers have booked again, out of 36.6% by week 13.
5. **A model adds little.** On May–June first trips it never saw, the segment alone scores AUC 0.573 and logistic
   regression 0.578; the top 20% by score hold 24.5% and 25.7% of repeaters.
6. **RFM, as of 30 September:** 7,946 travellers have one trip and have gone quiet; 6,027 are repeaters whose last
   booking was over 60 days ago.

## Recommendations

1. **One campaign per segment instead of one coupon.** Owner: CLM. The cancelled and refund-trouble segments get no
   offer until the refund is confirmed closed, then an apology and Primo buses on the same route. Test: a 50/50
   holdout per segment for 90 days of first trips; decide on the 90-day second-booking rate, with discount cost per
   extra booking as the guardrail.
2. **Put the campaign budget on smaller-town starts.** Owner: CLM with marketing analytics. A return-trip reminder
   in the first week with the boarding point saved. Expected: about ₹5.4 lakh of bookings (≈ ₹0.55 lakh redBus
   revenue at the 10.2% FY26 take rate) per +1 pp, per lakh new travellers. Test: A/B against today's coupon.
3. **Make first-trip cancellations a product metric.** Owner: post-booking product. Track operator cancellations on
   first trips by route type and steer first-time travellers on town-to-town routes towards Primo or reliable
   operators. Test in shadow mode first: rank, log, compare.

## SQL queries

All in [sql/queries.sql](sql/queries.sql), Postgres on Neon.

| Query | Purpose | Rows |
|---|---|---|
| `segment_scorecard` | Five segments: travellers, share, 90-day repeat, spend, gap to best, rank, +1 pp worth, campaign | 5 |
| `scorecard_cells` | Month × origin × segment with 30/60/90-day repeat, for the prototype's filters | 48 |
| `repeat_curve` | Cumulative share booked again by week, per segment (running total) | 65 |
| `cohort_month_repeat` | 90-day repeat by first-trip month, change vs last month (`LAG`) | 6 |
| `trouble_by_route` | Cancellation, refund trouble and Primo share of first trips by origin and route type | 4 |
| `rfm_segments` | Recency, frequency and spend groups as of 30 Sep 2026 (`NTILE`) | 3 |
| `review_themes` | Live redBus reviews tagged by first theme | 5 |
| `app_ratings_compare` | Live App Store star counts, redBus and 4 rivals, ranked by 1-star share | 5 |
| `model_card` | Segment baseline vs logistic regression on the test months | 7 |
| `propensity_deciles` | Repeat rate by model score decile | 10 |

## Walkthrough

Tap **Guide me** for the step-by-step version.

1. **Customer view.** The email a traveller gets after a cancelled first bus: the refund status, an apology and Primo
   buses on the same route. Tap "See Primo buses to Jaipur": the second trip is booked.
2. Switch to **Today's message**: the same ₹100 coupon everyone gets. "Book now" opens a blank search.
3. Pick another first trip, for example "Smaller-town start, no trouble". Each row shows its sample size and repeat rate.
4. Flip to the **redBus team view.** Filter by first-trip month and origin, change the window to 30 or 60 days, and drag
   the lift slider: the scorecard, the rupee sizing and the headline metrics recompute.
5. Below: when travellers come back (week by week), what live reviews complain about, the model card, and
   **Check the numbers** with links to the SQL lines and CSVs.

## Tested with

`python -m pytest -q` runs these on Neon, each in its own schema with hand-made data:

1. **No trouble at all:** only the three clean segments appear, rates are right (100% and 0%), and a segment with no
   repeaters gets an empty rupee value instead of a divide-by-zero. Passes.
2. **Every first trip cancelled:** an operator-cancelled trip lands in "Operator cancelled" even with a refund issue,
   Primo and a smaller-town origin. Passes.
3. **Day 90 vs day 91:** a second booking on day 90 counts, on day 91 it does not, in both the cells and the curve.
   Passes.

Also: the data reproduces from the seed, the average fare is within ₹30 of the public ₹960, every query returns rows,
and the SQL segments match the Python model's segments traveller for traveller.

## How I used AI

Claude wrote the first drafts of the generator, the SQL, the model, the prototype and this README. I checked by
hand: the segment counts in SQL against the Python model (now a test), the 90-day boundary with hand-made cases, and
every number here against the query output. One correction: the first generator clamped late second bookings to
day 90, which made a false jump in the last week of the repeat curve. I changed it to a cut-off exponential.

## Decisions

- Live data comes from the public App Store India reviews page, not Apple's review RSS feed: on 2026-12-27
  `itunes.apple.com/robots.txt` disallows `/*/rss/*` and `/search*`. The page gives the full star histogram
  but only the 10 reviews Apple shows, so Vouchmeter's 20 dated redBus reviews are added. Reviewer names are dropped.
- Rival apps (AbhiBus, IntrCity SmartBus, zingbus, NueGo) are the ones Apple links from the redBus page.
- Traveller cohorts are synthetic: redBus booking data is not public. The live data is used as evidence only.
- A "repeat" is any later booking made within 90 days of the first travel date, whatever its status: the CLM goal
  is the booking. Spend counts only completed trips.
- One segment per traveller, in priority order (operator cancelled, refund trouble, Primo, smaller town, metro), so the
  segments add up to 100% and a traveller with both a cancellation and a refund issue is counted once.
- Rupee sizing is per 1 lakh first-time travellers, because the number of first-time redBus travellers is not public.
  Average fare ₹960 uses an assumed ₹85 per dollar.
- The customer-view mock is an email, not a phone screen: the campaign is what the traveller meets.
- The "Today" coupon (₹100, code BUS100) is illustrative, not a real redBus offer.
- The model is plain logistic regression with a time split, kept because it shows the scorecard is enough.

## Limitations

- Synthetic data: the segment gaps reflect my assumed rates; real numbers will differ.
- Segments use only the first booking. Real data adds searches, app opens and acquisition channel.
- No phone walk-through was used; the journey comes from public reviews and help pages in RESEARCH.md.
- The live review sample is small (30 redBus reviews) and skews negative, so it shows themes, not their frequency.
- Correlation, not cause: only the holdout test proves a campaign moves the second-booking rate.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed) and trains the model
python helpers.py               # loads the CSVs into Postgres and runs every query in sql/queries.sql
python -m pytest -q
python analysis.py              # headline numbers, Tableau extracts in tableau/, report/scorecard.png
```

Tableau: see [tableau/dashboard_spec.md](tableau/dashboard_spec.md).

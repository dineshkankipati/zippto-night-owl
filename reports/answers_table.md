# Zippto Night Owl — Official 12 Business Questions & Verified Answers

**Definitions Applied Across All Questions:**
- **Night:** Orders placed between `00:00` and `03:59:59 IST`. Everything else (`04:00–23:59 IST`) is **Day**.
- **Since launch:** Orders placed on or after `2026-09-28 00:00:00 IST` (Weeks 9–16, 56 nights through `2026-11-22`).
- **Cleaned data:** `DELIVERED` orders only (`316,981` orders), duplicates removed by `order_id` (`app` preferred over `legacy_pos`), test orders removed (`is_test == True` / `C_TEST_QA`), city spellings standardized (13 → 4 cities), timestamps converted to `Asia/Kolkata` (IST). Refunds (`-R` negative rows) are linked back to the parent `order_id` so refund timing never shifts an order across day/night or launch boundaries.
- **Cost model:** From `cost_sheet.json` (`22%` gross margin on `GMV - discount`, `+ delivery_fee`, `₹7` packaging/order, `₹2,300` per night-enabled store per night) and `cost_rider_by_hour.csv` (`₹58/order` for 00–03 IST, `₹42` for 04–05 & 22–23 IST, `₹34` for 06–21 IST).

| # | Question | Verified Answer | Exact Logic / Query (`orders_clean.parquet`) |
|---|---|---|---|
| **1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `len(df)` where `status == 'DELIVERED'`, after dedup by `order_id` and removing `is_test` |
| **2** | Net GMV (GMV − refunds) by city since launch (ranked) | **1. Bengaluru:** ₹3,21,23,771.74<br>**2. Mumbai:** ₹2,91,64,027.49<br>**3. Gurugram:** ₹1,70,17,372.66<br>**4. Hyderabad:** ₹1,68,15,852.52 | `df[df.since_launch].groupby('city_clean')['net_gmv'].sum().sort_values(ascending=False)` |
| **3** | Share of orders since launch that are night orders (%) | **16.89%** (29,343 / 173,726) | `df[df.since_launch]['is_night'].mean() * 100` |
| **4** | Average order value (GMV) since launch (night vs day) | **Night:** ₹475.08<br>**Day:** ₹575.30 | `df[df.since_launch].groupby('is_night')['gmv'].mean()` |
| **5** | On-time % (delivered ≤ promised) since launch | **Night:** 80.31% (15-min SLA)<br>**Day:** 66.58% (10-min SLA) | `df[df.since_launch].groupby('is_night')['is_on_time'].mean() * 100` |
| **6** | Contribution margin per order since launch | **Night:** **−₹21.52 / order** (−₹6,31,513 total)<br>**Day:** **+₹97.17 / order** (+₹1,40,30,314 total)<br>*(Sensitivity incl. refund GMV deduction: Night −₹24.36, Day +₹94.88)* | `Night: (sum(net_rev) - sum(rider) - sum(pkg) - 896*2300) / n_night`<br>`Day: (sum(net_rev) - sum(rider) - sum(pkg)) / n_day` |
| **7** | City with most negative CM per night order | **Hyderabad:** **−₹52.14 / order** (total −₹2,63,896)<br>*(Runner-up: Gurugram −₹50.65, Mumbai −₹9.41, Bengaluru −₹1.77)* | `city_night['total_cm'] / city_night['night_orders']` (each city has 4 night stores × 56 nights × ₹2,300 = ₹5,15,200 fixed cost) |
| **8** | Night repeat rate (% with ≥ 2 night orders since launch) | **85.72%** (7,687 / 8,968 customers) | `(sl_night.groupby('customer_id').size() >= 2).mean() * 100` |
| **9** | Refund rate (refunded GMV as % of GMV) since launch | **Night:** 2.72%<br>**Day:** 1.81% | `groupby('is_night').apply(lambda g: g.refund_gmv.sum() / g.gmv.sum() * 100)` |
| **10** | Duplicate order rows removed | **3,702** total (`3,477` DELIVERED, `123` REFUNDED, `102` CANCELLED; `17` were test rows → `3,685` non-test dupes) | `raw.sort_values(['order_id','_src_priority']).duplicated('order_id').sum()` |
| **11** | Raw rows stamped in UTC | **102,224** (`source_system == 'legacy_pos'`, all end with `'Z'`) | `(orders_raw['source_system'] == 'legacy_pos').sum()` |
| **12** | Experiment: night orders per assigned user & % lift | **Free delivery:** **0.7467** (15,754 / 21,098)<br>**Control:** **0.6501** (13,589 / 20,902)<br>**Lift:** **+14.85%** (*z* = 6.391, *p* = 1.64e-10) | `exp.merge(sl_night.groupby('customer_id').size(), how='left').fillna(0).groupby('experiment_group')['night_orders'].mean()` |

## Critical Nuance on Q6 (Night Store Fixed Cost)
- All **16 night-enabled stores** (`4 per city × 56 nights = 896 store-nights`) were included at **₹2,300/store-night = ₹20,60,800**.
- Active store-nights verified: **896 / 896** (zero store-nights had 0 orders; 0 night orders occurred at non-night-enabled stores).
- Variable CM per night order before store fixed cost is **+₹48.71** (`₹113.71 net rev − ₹58.00 rider − ₹7.00 packaging`). Spreading **₹70.23/order** of fixed store cost turns night delivery negative (**−₹21.52/order**).

## Critical Nuance on Q12 (A/B Experiment Profitability Trap)
- Free delivery drove **+14.85%** more night orders/user, **but destroyed ₹25/order of delivery fee revenue**.
- Contribution margin **before store cost** per assigned user dropped from **₹40.30** (control, ₹8.42L total) to **₹27.82** (free delivery, ₹5.87L total) — a **−31.0% profit decline** (**−₹2.55L** lost in 8 weeks on the treatment group alone).

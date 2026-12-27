"""
Zippto Night Owl - Business Questions & Deep-Dive Analysis
Answers all 12 official questions plus city, store, weekly, hourly,
promo, and A/B experiment statistical analyses.
"""

from pathlib import Path
import json
import math
import pandas as pd
import numpy as np


def run_analysis(data_dir: str | Path, out_dir: str | Path | None = None) -> dict:
    data_dir = Path(data_dir)
    df = pd.read_parquet(data_dir / "orders_clean.parquet")
    stores = pd.read_csv(data_dir / "stores.csv")
    exp = pd.read_csv(data_dir / "experiment_assignment.csv")
    with open(data_dir / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(data_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    night_store_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    num_launch_nights = int(audit["num_launch_nights"])
    total_store_nights = int(audit["total_store_nights_since_launch"])
    total_night_store_cost = float(audit["total_night_store_cost_inr"])

    sl = df[df["since_launch"]].copy()
    sl_night = sl[sl["is_night"]].copy()
    sl_day = sl[~sl["is_night"]].copy()
    pre_launch = df[~df["since_launch"]].copy()

    # Verify night orders by store night_enabled flag
    non_night_store_orders = int((~sl_night["night_enabled"]).sum())

    # Q1: Delivered orders after cleaning (all 16 weeks)
    q1_delivered_all = int(len(df))

    # Q2: Net GMV (GMV minus refunds) by city since launch, ranked
    city_gmv = (
        sl.groupby("city_clean", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            night_orders=("is_night", "sum"),
        )
        .sort_values("net_gmv", ascending=False)
        .reset_index(drop=True)
    )
    city_gmv["rank"] = city_gmv.index + 1
    city_gmv["night_share_pct"] = city_gmv["night_orders"] / city_gmv["orders"] * 100

    # Q3: Share of orders since launch that are night orders (%)
    q3_night_share_pct = float(len(sl_night) / len(sl) * 100)

    # Q4: AOV (GMV) of night and day orders since launch
    q4_night_aov = float(sl_night["gmv"].mean())
    q4_day_aov = float(sl_day["gmv"].mean())

    # Q5: On-time % (delivered <= promised) for night and day since launch
    q5_night_ontime_pct = float(sl_night["is_on_time"].mean() * 100)
    q5_day_ontime_pct = float(sl_day["is_on_time"].mean() * 100)

    # Q6: Contribution margin per order for night and day since launch
    # Formula from cost_sheet.json:
    # Net revenue = 22% of (GMV - discount) + delivery fee
    # Contribution margin = Net revenue - rider_cost - packaging_cost - night_store_cost
    # Include all night-enabled store-nights (even if 0 orders)
    night_net_rev = float(sl_night["net_revenue"].sum())
    night_rider_cost = float(sl_night["rider_cost_per_order"].sum())
    night_pkg_cost = float(sl_night["packaging_cost"].sum())
    night_cm_total = night_net_rev - night_rider_cost - night_pkg_cost - total_night_store_cost
    q6_night_cm_per_order = float(night_cm_total / len(sl_night))

    day_net_rev = float(sl_day["net_revenue"].sum())
    day_rider_cost = float(sl_day["rider_cost_per_order"].sum())
    day_pkg_cost = float(sl_day["packaging_cost"].sum())
    day_cm_total = day_net_rev - day_rider_cost - day_pkg_cost
    q6_day_cm_per_order = float(day_cm_total / len(sl_day))

    # Also compute CM if refunds are deducted from goods revenue (sensitivity check)
    night_net_rev_post_ref = float((0.22 * (sl_night["net_gmv"] - sl_night["discount"]) + sl_night["delivery_fee"]).sum())
    night_cm_post_ref_per_order = float((night_net_rev_post_ref - night_rider_cost - night_pkg_cost - total_night_store_cost) / len(sl_night))
    day_net_rev_post_ref = float((0.22 * (sl_day["net_gmv"] - sl_day["discount"]) + sl_day["delivery_fee"]).sum())
    day_cm_post_ref_per_order = float((day_net_rev_post_ref - day_rider_cost - day_pkg_cost) / len(sl_day))

    # Q7: City with most negative contribution margin per night order
    night_stores_per_city = (
        stores[stores["night_enabled"]]
        .groupby("city")
        .size()
        .reset_index(name="night_stores")
        .rename(columns={"city": "city_clean"})
    )
    city_night = (
        sl_night.groupby("city_clean", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost_per_order", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            avg_aov=("gmv", "mean"),
            ontime_pct=("is_on_time", lambda s: float(s.mean() * 100)),
            avg_delivered_min=("delivered_minutes", "mean"),
            avg_promised_min=("promised_minutes", "mean"),
            unique_customers=("customer_id", "nunique"),
        )
        .merge(night_stores_per_city, on="city_clean", how="left")
    )
    city_night["night_store_cost"] = city_night["night_stores"] * num_launch_nights * night_store_cost
    city_night["cm_before_store"] = city_night["net_revenue"] - city_night["rider_cost"] - city_night["packaging_cost"]
    city_night["total_cm"] = city_night["cm_before_store"] - city_night["night_store_cost"]
    city_night["cm_per_order"] = city_night["total_cm"] / city_night["night_orders"]
    city_night["cm_before_store_per_order"] = city_night["cm_before_store"] / city_night["night_orders"]
    city_night["store_cost_per_order"] = city_night["night_store_cost"] / city_night["night_orders"]
    city_night["refund_rate_pct"] = city_night["refund_gmv"] / city_night["gross_gmv"] * 100
    city_night = city_night.sort_values("cm_per_order", ascending=True).reset_index(drop=True)
    q7_worst_city = str(city_night.iloc[0]["city_clean"])
    q7_worst_cm = float(city_night.iloc[0]["cm_per_order"])

    # Q8: Night repeat rate (% of customers with >= 1 night order who placed >= 2)
    cust_night_counts = sl_night.groupby("customer_id").size()
    q8_unique_night_cust = int(len(cust_night_counts))
    q8_repeat_night_cust = int((cust_night_counts >= 2).sum())
    q8_repeat_rate_pct = float(q8_repeat_night_cust / q8_unique_night_cust * 100)

    # Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
    q9_night_refund_pct = float(sl_night["refund_gmv"].sum() / sl_night["gmv"].sum() * 100)
    q9_day_refund_pct = float(sl_day["refund_gmv"].sum() / sl_day["gmv"].sum() * 100)

    # Q10: Duplicate order rows removed
    q10_duplicates_removed = int(audit["duplicates_removed_total"])

    # Q11: Raw rows stamped in UTC
    q11_utc_rows = int(audit["raw_utc_rows"])

    # Q12: Experiment: night orders per assigned user (free_delivery vs control) & % lift
    exp_users = exp.groupby("experiment_group")["customer_id"].nunique().to_dict()
    user_night = (
        sl_night.groupby("customer_id")
        .size()
        .reset_index(name="night_orders")
    )
    exp_df = exp[["customer_id", "experiment_group"]].merge(user_night, on="customer_id", how="left")
    exp_df["night_orders"] = exp_df["night_orders"].fillna(0).astype(int)

    # Also compute CM & revenue per assigned user for business impact!
    user_night_econ = (
        sl_night.groupby("customer_id")
        .agg(
            user_gmv=("gmv", "sum"),
            user_fee=("delivery_fee", "sum"),
            user_disc=("discount", "sum"),
            user_net_rev=("net_revenue", "sum"),
            user_cm_before_store=("cm_before_store", "sum"),
            user_refund=("refund_gmv", "sum"),
        )
        .reset_index()
    )
    exp_df = exp_df.merge(user_night_econ, on="customer_id", how="left").fillna(0.0)

    ctrl = exp_df[exp_df["experiment_group"] == "control"]
    treat = exp_df[exp_df["experiment_group"] == "free_delivery"]

    ctrl_n = int(len(ctrl))
    treat_n = int(len(treat))
    ctrl_orders = int(ctrl["night_orders"].sum())
    treat_orders = int(treat["night_orders"].sum())
    ctrl_rate = float(ctrl_orders / ctrl_n)
    treat_rate = float(treat_orders / treat_n)
    lift_pct = float((treat_rate - ctrl_rate) / ctrl_rate * 100)

    # Welch's two-sample z-test / t-test for statistical significance
    s1 = float(treat["night_orders"].var(ddof=1))
    s2 = float(ctrl["night_orders"].var(ddof=1))
    se = math.sqrt(s1 / treat_n + s2 / ctrl_n)
    z_stat = (treat_rate - ctrl_rate) / se if se > 0 else 0.0
    p_value = math.erfc(abs(z_stat) / math.sqrt(2))

    # Extra deep-dive breakdowns for report & dashboard
    # City-level Day economics
    city_day = (
        sl_day.groupby("city_clean", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost_per_order", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            avg_aov=("gmv", "mean"),
            ontime_pct=("is_on_time", lambda s: float(s.mean() * 100)),
        )
    )
    city_day["total_cm"] = city_day["net_revenue"] - city_day["rider_cost"] - city_day["packaging_cost"]
    city_day["cm_per_order"] = city_day["total_cm"] / city_day["day_orders"]
    city_day["refund_rate_pct"] = city_day["refund_gmv"] / city_day["gross_gmv"] * 100

    # Store-level night economics
    store_night = (
        sl_night.groupby(["store_id", "city_clean"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost_per_order", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            ontime_pct=("is_on_time", lambda s: float(s.mean() * 100)),
            refund_gmv=("refund_gmv", "sum"),
        )
    )
    store_night["store_cost"] = num_launch_nights * night_store_cost
    store_night["cm_before_store"] = store_night["net_revenue"] - store_night["rider_cost"] - store_night["packaging_cost"]
    store_night["total_cm"] = store_night["cm_before_store"] - store_night["store_cost"]
    store_night["cm_per_order"] = store_night["total_cm"] / store_night["night_orders"]
    store_night["orders_per_night"] = store_night["night_orders"] / num_launch_nights
    store_night = store_night.sort_values("cm_per_order", ascending=False).reset_index(drop=True)

    # Experiment economics by group
    exp_summary = {
        "control": {
            "assigned_users": ctrl_n,
            "night_orders": ctrl_orders,
            "orders_per_user": round(ctrl_rate, 6),
            "avg_gmv": round(float(sl_night[sl_night["experiment_group"] == "control"]["gmv"].mean()), 2),
            "avg_delivery_fee": round(float(sl_night[sl_night["experiment_group"] == "control"]["delivery_fee"].mean()), 2),
            "avg_discount": round(float(sl_night[sl_night["experiment_group"] == "control"]["discount"].mean()), 2),
            "avg_cm_before_store": round(float(sl_night[sl_night["experiment_group"] == "control"]["cm_before_store"].mean()), 2),
            "total_cm_before_store": round(float(ctrl["user_cm_before_store"].sum()), 2),
            "cm_before_store_per_user": round(float(ctrl["user_cm_before_store"].mean()), 2),
            "active_night_users": int((ctrl["night_orders"] > 0).sum()),
            "pct_users_ordered_night": round(float((ctrl["night_orders"] > 0).mean() * 100), 2),
        },
        "free_delivery": {
            "assigned_users": treat_n,
            "night_orders": treat_orders,
            "orders_per_user": round(treat_rate, 6),
            "avg_gmv": round(float(sl_night[sl_night["experiment_group"] == "free_delivery"]["gmv"].mean()), 2),
            "avg_delivery_fee": round(float(sl_night[sl_night["experiment_group"] == "free_delivery"]["delivery_fee"].mean()), 2),
            "avg_discount": round(float(sl_night[sl_night["experiment_group"] == "free_delivery"]["discount"].mean()), 2),
            "avg_cm_before_store": round(float(sl_night[sl_night["experiment_group"] == "free_delivery"]["cm_before_store"].mean()), 2),
            "total_cm_before_store": round(float(treat["user_cm_before_store"].sum()), 2),
            "cm_before_store_per_user": round(float(treat["user_cm_before_store"].mean()), 2),
            "active_night_users": int((treat["night_orders"] > 0).sum()),
            "pct_users_ordered_night": round(float((treat["night_orders"] > 0).mean() * 100), 2),
        },
        "lift_pct": round(lift_pct, 2),
        "z_stat": round(z_stat, 3),
        "p_value": float(p_value),
    }

    # Weekly trend
    weekly = (
        df.groupby(["week_num", "week_start", "is_night"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            cm_before_store=("cm_before_store", "sum"),
            ontime_pct=("is_on_time", lambda s: float(s.mean() * 100)),
        )
    )
    weekly["week_start"] = weekly["week_start"].astype(str)

    # Promo code breakdown (night since launch)
    promo_night = (
        sl_night.assign(promo=sl_night["promo_code"].fillna("No Promo"))
        .groupby("promo", as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_gmv=("gmv", "mean"),
            avg_discount=("discount", "mean"),
            avg_fee=("delivery_fee", "mean"),
            avg_cm_before_store=("cm_before_store", "mean"),
            total_discount=("discount", "sum"),
        )
    )

    # Hourly breakdown since launch
    hourly = (
        sl.groupby("hour_ist", as_index=False)
        .agg(
            orders=("order_id", "count"),
            avg_gmv=("gmv", "mean"),
            avg_cm_before_store=("cm_before_store", "mean"),
            ontime_pct=("is_on_time", lambda s: float(s.mean() * 100)),
            refund_rate_pct=("refund_gmv", lambda s: float(s.sum())),
            gross_gmv=("gmv", "sum"),
        )
    )
    hourly["refund_rate_pct"] = hourly["refund_rate_pct"] / hourly["gross_gmv"] * 100

    # Break-even orders per store-night at current night CM before store
    avg_cm_before_store_night = float(sl_night["cm_before_store"].mean())
    be_orders_per_store_night = night_store_cost / avg_cm_before_store_night if avg_cm_before_store_night > 0 else None

    results = {
        "meta": {
            "total_delivered_all_16w": q1_delivered_all,
            "pre_launch_delivered": int(len(pre_launch)),
            "since_launch_delivered": int(len(sl)),
            "since_launch_night_orders": int(len(sl_night)),
            "since_launch_day_orders": int(len(sl_day)),
            "total_store_nights": total_store_nights,
            "total_night_store_cost_inr": total_night_store_cost,
            "non_night_store_orders_at_night": non_night_store_orders,
            "avg_night_orders_per_store_night": round(len(sl_night) / total_store_nights, 2),
            "avg_cm_before_store_night": round(avg_cm_before_store_night, 2),
            "breakeven_orders_per_store_night": round(be_orders_per_store_night, 2) if be_orders_per_store_night else None,
        },
        "answers_12": {
            "Q1_delivered_orders_all_16_weeks": q1_delivered_all,
            "Q2_net_gmv_by_city_since_launch": city_gmv.to_dict(orient="records"),
            "Q3_night_order_share_pct": round(q3_night_share_pct, 4),
            "Q4_aov_since_launch": {
                "night_inr": round(q4_night_aov, 2),
                "day_inr": round(q4_day_aov, 2),
            },
            "Q5_ontime_pct_since_launch": {
                "night_pct": round(q5_night_ontime_pct, 2),
                "day_pct": round(q5_day_ontime_pct, 2),
            },
            "Q6_contribution_margin_per_order": {
                "night_inr": round(q6_night_cm_per_order, 2),
                "day_inr": round(q6_day_cm_per_order, 2),
                "night_total_cm_inr": round(night_cm_total, 2),
                "day_total_cm_inr": round(day_cm_total, 2),
                "night_cm_if_refunds_deducted_inr": round(night_cm_post_ref_per_order, 2),
                "day_cm_if_refunds_deducted_inr": round(day_cm_post_ref_per_order, 2),
                "night_components_per_order": {
                    "net_revenue": round(night_net_rev / len(sl_night), 2),
                    "rider_cost": round(night_rider_cost / len(sl_night), 2),
                    "packaging_cost": round(night_pkg_cost / len(sl_night), 2),
                    "night_store_cost": round(total_night_store_cost / len(sl_night), 2),
                },
                "day_components_per_order": {
                    "net_revenue": round(day_net_rev / len(sl_day), 2),
                    "rider_cost": round(day_rider_cost / len(sl_day), 2),
                    "packaging_cost": round(day_pkg_cost / len(sl_day), 2),
                    "night_store_cost": 0.0,
                },
            },
            "Q7_most_negative_city_night_cm": {
                "city": q7_worst_city,
                "cm_per_night_order_inr": round(q7_worst_cm, 2),
                "all_cities": city_night.to_dict(orient="records"),
            },
            "Q8_night_repeat_rate": {
                "unique_night_customers": q8_unique_night_cust,
                "repeat_night_customers_2plus": q8_repeat_night_cust,
                "repeat_rate_pct": round(q8_repeat_rate_pct, 2),
            },
            "Q9_refund_rate_pct_of_gmv": {
                "night_pct": round(q9_night_refund_pct, 2),
                "day_pct": round(q9_day_refund_pct, 2),
            },
            "Q10_duplicate_order_rows_removed": q10_duplicates_removed,
            "Q11_raw_rows_stamped_utc": q11_utc_rows,
            "Q12_experiment": exp_summary,
        },
        "breakdowns": {
            "city_day": city_day.to_dict(orient="records"),
            "store_night": store_night.to_dict(orient="records"),
            "weekly": weekly.to_dict(orient="records"),
            "promo_night": promo_night.to_dict(orient="records"),
            "hourly": hourly.to_dict(orient="records"),
        },
    }

    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "analysis_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)

    return results


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    res = run_analysis(base / "data", base / "data")
    print(json.dumps(res["answers_12"], indent=2))
    print("\n=== META ===")
    print(json.dumps(res["meta"], indent=2))

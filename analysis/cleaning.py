"""
Zippto Night Owl - Data Cleaning Pipeline
India AI Open Round 2 (Data Analyst - Gen AI Track)

Steps performed:
1. Load raw orders.csv and dimension tables.
2. Flag & count raw UTC-stamped rows (source_system == 'legacy_pos').
3. Standardize all timestamps to Asia/Kolkata (IST, naive datetime).
4. Deduplicate order rows by order_id (preferring 'app' IST source when both exist).
5. Remove test orders (is_test == True / customer_id == 'C_TEST_QA').
6. Standardize city spellings (Bengaluru, Mumbai, Gurugram, Hyderabad).
7. Separate DELIVERED orders, CANCELLED orders, and REFUNDED rows (linked by base order_id without '-R').
8. Join store metadata, rider hourly cost, and experiment group.
9. Engineer analysis flags: is_night (00:00-03:59 IST), since_launch (>= 2026-09-28 00:00 IST),
   week_num, is_on_time, net_revenue, variable costs, and allocated night store cost.
"""

from pathlib import Path
import json
import pandas as pd
import numpy as np

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

LAUNCH_DATE = pd.Timestamp("2026-09-28 00:00:00")
NIGHT_HOURS = {0, 1, 2, 3}


def clean_zippto_data(raw_dir: str | Path, out_dir: str | Path | None = None) -> dict:
    raw_dir = Path(raw_dir)
    orders_raw = pd.read_csv(raw_dir / "orders.csv", low_memory=False)
    stores = pd.read_csv(raw_dir / "stores.csv")
    customers = pd.read_csv(raw_dir / "customers.csv")
    riders = pd.read_csv(raw_dir / "riders.csv")
    exp = pd.read_csv(raw_dir / "experiment_assignment.csv")
    rider_cost = pd.read_csv(raw_dir / "cost_rider_by_hour.csv")
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    audit = {}
    audit["raw_total_rows"] = int(len(orders_raw))

    # Count raw UTC rows (legacy_pos / trailing 'Z')
    is_utc = orders_raw["source_system"].eq("legacy_pos")
    has_z = orders_raw["created_at"].astype(str).str.endswith("Z")
    audit["raw_utc_rows"] = int(is_utc.sum())
    audit["raw_utc_rows_endswith_z"] = int(has_z.sum())
    audit["raw_app_ist_rows"] = int((~is_utc).sum())

    # Convert timestamps to IST (naive datetime)
    df = orders_raw.copy()
    ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    ist.loc[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"])
    ist.loc[is_utc] = (
        pd.to_datetime(df.loc[is_utc, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    df["created_at_ist"] = ist
    audit["invalid_timestamps"] = int(df["created_at_ist"].isna().sum())

    # Deduplicate order rows by order_id (keep 'app' over 'legacy_pos' deterministically)
    df["_src_priority"] = np.where(df["source_system"] == "app", 0, 1)
    df = df.sort_values(["order_id", "_src_priority", "created_at_ist"])
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    audit["duplicates_removed_total"] = int(dup_mask.sum())
    audit["duplicates_by_status"] = (
        df.loc[dup_mask, "status"].value_counts().to_dict()
    )
    audit["duplicates_in_test_rows"] = int(df.loc[dup_mask, "is_test"].sum())
    df = df.loc[~dup_mask].drop(columns=["_src_priority"]).copy()

    # Remove test orders
    test_mask = df["is_test"].astype(bool) | df["customer_id"].eq("C_TEST_QA")
    audit["test_rows_removed_after_dedup"] = int(test_mask.sum())
    audit["raw_test_rows_total"] = int(orders_raw["is_test"].sum())
    audit["test_by_status_after_dedup"] = (
        df.loc[test_mask, "status"].value_counts().to_dict()
    )
    df = df.loc[~test_mask].copy()

    # Standardize city spellings
    audit["raw_city_variants"] = int(orders_raw["city"].nunique())
    df["city_clean"] = (
        df["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    )
    audit["unmapped_cities"] = int(df["city_clean"].isna().sum())

    # Split by status
    cancelled = df[df["status"] == "CANCELLED"].copy()
    refunds = df[df["status"] == "REFUNDED"].copy()
    delivered = df[df["status"] == "DELIVERED"].copy()

    audit["unique_delivered_orders"] = int(len(delivered))
    audit["unique_cancelled_orders"] = int(len(cancelled))
    audit["unique_refund_rows"] = int(len(refunds))

    # Link refunds to delivered orders by base order_id (strip trailing '-R')
    refunds["base_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refund_agg = (
        refunds.groupby("base_order_id", as_index=False)
        .agg(
            refund_gmv=("gmv", lambda s: float(s.abs().sum())),
            refund_count=("order_id", "count"),
            refund_at_ist=("created_at_ist", "min"),
        )
    )
    audit["matched_refunds"] = int(
        refund_agg["base_order_id"].isin(delivered["order_id"]).sum()
    )

    # Enrich delivered orders
    delivered = delivered.merge(refund_agg, left_on="order_id", right_on="base_order_id", how="left")
    delivered.drop(columns=["base_order_id"], inplace=True)
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype(int)
    delivered["has_refund"] = delivered["refund_count"] > 0

    delivered = delivered.merge(
        stores[["store_id", "night_enabled"]], on="store_id", how="left"
    )
    delivered = delivered.merge(
        exp[["customer_id", "experiment_group"]], on="customer_id", how="left"
    )

    delivered["date_ist"] = delivered["created_at_ist"].dt.floor("D")
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour.astype(int)
    delivered["is_night"] = delivered["hour_ist"].isin(NIGHT_HOURS)
    delivered["period"] = np.where(delivered["is_night"], "Night (00-04 IST)", "Day (04-24 IST)")
    delivered["since_launch"] = delivered["created_at_ist"] >= LAUNCH_DATE
    delivered["week_start"] = (
        delivered["date_ist"] - pd.to_timedelta(delivered["date_ist"].dt.dayofweek, unit="D")
    )
    min_week = delivered["week_start"].min()
    delivered["week_num"] = ((delivered["week_start"] - min_week).dt.days // 7 + 1).astype(int)
    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    # Join rider cost by hour
    delivered = delivered.merge(
        rider_cost.rename(columns={"hour": "hour_ist"}), on="hour_ist", how="left"
    )

    # Unit economics per order (before night store fixed cost)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv"]
    delivered["net_revenue"] = (
        gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    )
    delivered["net_revenue_after_refund"] = (
        gm_rate * (delivered["net_gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    )
    delivered["packaging_cost"] = pkg_cost
    delivered["cm_before_store"] = (
        delivered["net_revenue"] - delivered["rider_cost_per_order"] - delivered["packaging_cost"]
    )

    # Store-night cost allocation (for reporting at order-level on active store-nights;
    # exact total fixed cost ALSO includes zero-order store-nights!)
    night_stores = stores[stores["night_enabled"]]["store_id"].tolist()
    min_launch_date = LAUNCH_DATE.floor("D")
    max_order_date = delivered["date_ist"].max()
    all_launch_nights = pd.date_range(min_launch_date, max_order_date, freq="D")
    total_store_nights = len(night_stores) * len(all_launch_nights)
    total_night_store_cost = total_store_nights * night_store_cost

    audit["launch_start_date"] = str(min_launch_date.date())
    audit["data_end_date"] = str(max_order_date.date())
    audit["num_launch_nights"] = int(len(all_launch_nights))
    audit["num_night_enabled_stores"] = int(len(night_stores))
    audit["total_store_nights_since_launch"] = int(total_store_nights)
    audit["total_night_store_cost_inr"] = float(total_night_store_cost)

    # Check how many store-nights had >= 1 order vs 0 orders
    active_sn = (
        delivered[(delivered["since_launch"]) & (delivered["is_night"])]
        .groupby(["store_id", "date_ist"])
        .size()
        .reset_index(name="orders_in_sn")
    )
    audit["active_store_nights"] = int(len(active_sn))
    audit["zero_order_store_nights"] = int(total_store_nights - len(active_sn))

    # Allocate store-night cost across orders in that store-night (for charts/city breakdowns)
    delivered = delivered.merge(active_sn, on=["store_id", "date_ist"], how="left")
    delivered["alloc_night_store_cost"] = np.where(
        (delivered["since_launch"]) & (delivered["is_night"]) & (delivered["orders_in_sn"].notna()),
        night_store_cost / delivered["orders_in_sn"],
        0.0,
    )

    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        # Save slim parquet for fast Streamlit loading
        cols_keep = [
            "order_id", "customer_id", "store_id", "rider_id", "city_clean",
            "created_at_ist", "date_ist", "week_start", "week_num", "hour_ist",
            "is_night", "period", "since_launch", "night_enabled",
            "experiment_group", "gmv", "discount", "delivery_fee", "promo_code",
            "promised_minutes", "delivered_minutes", "is_on_time",
            "refund_gmv", "has_refund", "net_gmv", "net_revenue",
            "rider_cost_per_order", "packaging_cost", "cm_before_store",
            "alloc_night_store_cost",
        ]
        delivered[cols_keep].to_parquet(out_dir / "orders_clean.parquet", index=False)
        with open(out_dir / "cleaning_audit.json", "w", encoding="utf-8") as f:
            json.dump(audit, f, indent=2)

    return {
        "delivered": delivered,
        "cancelled": cancelled,
        "refunds": refunds,
        "stores": stores,
        "customers": customers,
        "riders": riders,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "audit": audit,
    }


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    raw_path = Path("/working_dir/c_aeb33f92e95695d8/artifacts/file_generation/ttl=63d/intermediate/zippto_data")
    res = clean_zippto_data(raw_path, base / "data")
    print(json.dumps(res["audit"], indent=2))

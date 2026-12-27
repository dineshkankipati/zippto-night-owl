"""
Zippto Night Owl — Interactive Analytics Dashboard
India AI Open Round 2 (AccioJob) | Data Analyst (Gen AI) – Build
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .main { background-color: #F8FAFC; }
    .hero-box {
        background: linear-gradient(120deg, #0F172A 0%, #1E293B 60%, #1E3A8A 100%);
        color: #FFFFFF;
        padding: 1.5rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.25rem;
        border-left: 6px solid #F59E0B;
    }
    .hero-box h1 { margin: 0; font-size: 1.9rem; font-weight: 800; color: #FFFFFF; }
    .hero-box p { margin: 0.4rem 0 0 0; color: #CBD5E1; font-size: 0.98rem; }
    .verdict-box {
        background: #FEF3C7;
        border-left: 5px solid #D97706;
        padding: 1rem 1.25rem;
        border-radius: 8px;
        color: #78350F;
        margin-bottom: 1.2rem;
        font-size: 0.95rem;
    }
    .metric-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .metric-label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: #64748B; font-weight: 700; }
    .metric-value { font-size: 1.48rem; font-weight: 800; color: #0F172A; margin-top: 0.15rem; }
    .metric-delta { font-size: 0.80rem; color: #475569; margin-top: 0.15rem; }
    .pos { color: #059669; font-weight: 700; }
    .neg { color: #DC2626; font-weight: 700; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent / "data"


@st.cache_data(show_spinner=False)
def load_all():
    df = pd.read_parquet(DATA_DIR / "orders_clean.parquet")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    with open(DATA_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(DATA_DIR / "analysis_results.json", "r", encoding="utf-8") as f:
        results = json.load(f)
    with open(DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    return df, stores, exp, audit, results, cost_sheet


def fmt_inr(val: float, decimals: int = 0) -> str:
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v/1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v/1e5:.2f} L"
    if decimals == 0:
        return f"{sign}₹{v:,.0f}"
    return f"{sign}₹{v:,.{decimals}f}"


def kpi_card(label: str, value: str, sub: str = "", sub_class: str = ""):
    cls = f"metric-delta {sub_class}".strip()
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="{cls}">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


df, stores, exp, audit, results, cost_sheet = load_all()
ans = results["answers_12"]
meta = results["meta"]

NIGHT_STORE_COST = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
NUM_LAUNCH_NIGHTS = int(audit["num_launch_nights"])

# ---------------------------------------------------------------------------
# Sidebar Filters
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🦉 Zippto Night Owl")
    st.caption("India AI Open · Round 2 | Data Analyst Track")
    st.divider()

    scope = st.radio(
        "Time Window",
        ["Since Launch (Wk 9–16)", "All 16 Weeks"],
        index=0,
        help="Night delivery launched on 28 Sep 2026, 00:00 IST (Week 9).",
    )
    selected_cities = st.multiselect(
        "Cities",
        sorted(df["city_clean"].unique()),
        default=sorted(df["city_clean"].unique()),
    )
    period_filter = st.multiselect(
        "Order Period",
        ["Night (00-04 IST)", "Day (04-24 IST)"],
        default=["Night (00-04 IST)", "Day (04-24 IST)"],
    )
    exp_filter = st.multiselect(
        "Experiment Group",
        ["free_delivery", "control"],
        default=["free_delivery", "control"],
    )

    st.divider()
    st.markdown("**Data Integrity Snapshot**")
    st.caption(
        f"- Raw rows: `{audit['raw_total_rows']:,}`\n"
        f"- UTC → IST converted: `{audit['raw_utc_rows']:,}`\n"
        f"- Duplicates removed: `{audit['duplicates_removed_total']:,}`\n"
        f"- Test rows removed: `{audit['test_rows_removed_after_dedup']:,}`\n"
        f"- Clean delivered: `{audit['unique_delivered_orders']:,}`"
    )

if not selected_cities:
    st.warning("Please select at least one city in the sidebar.")
    st.stop()

fdf = df[
    df["city_clean"].isin(selected_cities)
    & df["period"].isin(period_filter)
    & df["experiment_group"].isin(exp_filter)
].copy()

if scope == "Since Launch (Wk 9–16)":
    fdf = fdf[fdf["since_launch"]].copy()

night_fdf = fdf[fdf["is_night"]].copy()
day_fdf = fdf[~fdf["is_night"]].copy()

# Compute dynamic store fixed cost for filtered night scope
filtered_night_stores = stores[
    (stores["night_enabled"]) & (stores["city"].isin(selected_cities))
]
if scope == "Since Launch (Wk 9–16)":
    dyn_store_nights = len(filtered_night_stores) * NUM_LAUNCH_NIGHTS
else:
    dyn_store_nights = len(filtered_night_stores) * NUM_LAUNCH_NIGHTS
dyn_night_store_cost = (
    dyn_store_nights * NIGHT_STORE_COST
    if ("Night (00-04 IST)" in period_filter and len(night_fdf) > 0)
    else 0.0
)

# ---------------------------------------------------------------------------
# Hero Header
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-box">
        <h1>🦉 Zippto | Night Owl Analytics</h1>
        <p>Evaluating midnight-to-4 AM delivery across Bengaluru, Mumbai, Gurugram &amp; Hyderabad · 16 weeks (3 Aug – 22 Nov 2026) · 316,981 clean delivered orders</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="verdict-box">
        <strong>Executive Recommendation:</strong> <strong>Discontinue blanket Free Night Delivery</strong> and restore the <strong>₹25 fee</strong> while consolidating <strong>Hyderabad &amp; Gurugram from 4 → 2 night dark stores</strong>.
        Free delivery lifts night orders by <strong>+14.85%</strong>, but cuts variable contribution margin per assigned user by <strong>−31.0%</strong> (₹27.82 vs ₹40.30). Combining the ₹25 fee with store right-sizing flips Night Owl from a <strong>−₹6.32L loss</strong> to <strong>+₹3.1L+ profit per 8-week cycle</strong>.
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Executive Overview",
    "🧾 All 12 Official Answers",
    "🏙️ City & Store Economics",
    "🧪 A/B Experiment & Simulator",
    "📝 CFO Memo & Action Plan",
])

# ============================== TAB 1 ======================================
with tab1:
    total_orders = len(fdf)
    total_net_gmv = fdf["net_gmv"].sum()
    total_gross_gmv = fdf["gmv"].sum()
    refund_pct = (fdf["refund_gmv"].sum() / total_gross_gmv * 100) if total_gross_gmv > 0 else 0
    avg_aov = fdf["gmv"].mean() if total_orders > 0 else 0
    night_share = (len(night_fdf) / total_orders * 100) if total_orders > 0 else 0
    total_cm = (
        fdf["net_revenue"].sum()
        - fdf["rider_cost_per_order"].sum()
        - fdf["packaging_cost"].sum()
        - (dyn_night_store_cost if len(exp_filter) == 2 else dyn_night_store_cost * 0.5)
    )
    ontime_pct = (fdf["is_on_time"].mean() * 100) if total_orders > 0 else 0

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        kpi_card("Delivered Orders", f"{total_orders:,}", f"{len(night_fdf):,} night orders")
    with c2:
        kpi_card("Net GMV", fmt_inr(total_net_gmv), f"Refund rate: {refund_pct:.2f}%")
    with c3:
        cm_cls = "pos" if total_cm >= 0 else "neg"
        kpi_card("Total Contrib. Margin", fmt_inr(total_cm), f"{fmt_inr(total_cm/total_orders if total_orders else 0, 2)} / order", cm_cls)
    with c4:
        kpi_card("Night Order Share", f"{night_share:.2f}%", "00:00–04:00 IST")
    with c5:
        kpi_card("Average Order Value", f"₹{avg_aov:,.2f}", f"On-time: {ontime_pct:.1f}%")
    with c6:
        kpi_card("Night Repeat Rate", f"{ans['Q8_night_repeat_rate']['repeat_rate_pct']:.2f}%", "≥2 orders (since launch)", "pos")

    st.write("")
    col_left, col_right = st.columns([1.35, 1])

    with col_left:
        st.subheader("Weekly Order Volume: Day vs Night (All 16 Weeks)")
        wk = (
            df[df["city_clean"].isin(selected_cities)]
            .groupby(["week_num", "period"], as_index=False)
            .agg(orders=("order_id", "count"))
        )
        fig_wk = px.bar(
            wk,
            x="week_num",
            y="orders",
            color="period",
            barmode="stack",
            color_discrete_map={"Day (04-24 IST)": "#1E3A8A", "Night (00-04 IST)": "#F59E0B"},
            labels={"week_num": "Week Number (Wk 9 = Launch)", "orders": "Delivered Orders", "period": "Period"},
        )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color="#DC2626", annotation_text="Night Launch (28 Sep)")
        fig_wk.update_layout(height=360, margin=dict(l=10, r=10, t=25, b=10), legend=dict(orientation="h", y=1.08))
        st.plotly_chart(fig_wk, use_container_width=True)

    with col_right:
        st.subheader("Net GMV by City (Since Launch)")
        cg = pd.DataFrame(ans["Q2_net_gmv_by_city_since_launch"])
        cg_filtered = cg[cg["city_clean"].isin(selected_cities)]
        fig_city = px.bar(
            cg_filtered,
            x="city_clean",
            y="net_gmv",
            color="city_clean",
            text=cg_filtered["net_gmv"].apply(lambda x: fmt_inr(x)),
            color_discrete_sequence=["#0F172A", "#1E3A8A", "#2563EB", "#60A5FA"],
            labels={"city_clean": "City", "net_gmv": "Net GMV (₹)"},
        )
        fig_city.update_traces(textposition="outside")
        fig_city.update_layout(height=360, showlegend=False, margin=dict(l=10, r=10, t=25, b=10))
        st.plotly_chart(fig_city, use_container_width=True)

    col_h1, col_h2 = st.columns([1.2, 1])
    with col_h1:
        st.subheader("Hourly Order Demand & Rider Cost Curve (IST)")
        hr = (
            fdf.groupby("hour_ist", as_index=False)
            .agg(
                orders=("order_id", "count"),
                avg_cm_before_store=("cm_before_store", "mean"),
                rider_cost=("rider_cost_per_order", "mean"),
            )
        )
        fig_hr = go.Figure()
        fig_hr.add_trace(
            go.Bar(
                x=hr["hour_ist"],
                y=hr["orders"],
                name="Orders",
                marker_color=["#F59E0B" if h < 4 else "#1E3A8A" for h in hr["hour_ist"]],
            )
        )
        fig_hr.add_trace(
            go.Scatter(
                x=hr["hour_ist"],
                y=hr["avg_cm_before_store"],
                name="CM Before Store (₹/ord)",
                yaxis="y2",
                line=dict(color="#059669", width=3),
            )
        )
        fig_hr.update_layout(
            height=340,
            margin=dict(l=10, r=10, t=25, b=10),
            xaxis=dict(title="Hour of Day (IST)", dtick=1),
            yaxis=dict(title="Delivered Orders"),
            yaxis2=dict(title="CM Before Store (₹)", overlaying="y", side="right"),
            legend=dict(orientation="h", y=1.1),
        )
        st.plotly_chart(fig_hr, use_container_width=True)

    with col_h2:
        st.subheader("Why Night Loses Money vs Day (Per Order)")
        nc = ans["Q6_contribution_margin_per_order"]["night_components_per_order"]
        dc = ans["Q6_contribution_margin_per_order"]["day_components_per_order"]
        comp_df = pd.DataFrame(
            {
                "Metric": ["Net Revenue", "Rider Cost", "Packaging Cost", "Night Store Cost", "Final CM / Order"],
                "Night (00–04 IST)": [
                    nc["net_revenue"],
                    -nc["rider_cost"],
                    -nc["packaging_cost"],
                    -nc["night_store_cost"],
                    ans["Q6_contribution_margin_per_order"]["night_inr"],
                ],
                "Day (04–24 IST)": [
                    dc["net_revenue"],
                    -dc["rider_cost"],
                    -dc["packaging_cost"],
                    0.0,
                    ans["Q6_contribution_margin_per_order"]["day_inr"],
                ],
            }
        )
        fig_comp = go.Figure()
        fig_comp.add_trace(go.Bar(name="Night (00–04 IST)", x=comp_df["Metric"], y=comp_df["Night (00–04 IST)"], marker_color="#F59E0B", text=comp_df["Night (00–04 IST)"].map(lambda x: f"₹{x:+.1f}"), textposition="outside"))
        fig_comp.add_trace(go.Bar(name="Day (04–24 IST)", x=comp_df["Metric"], y=comp_df["Day (04–24 IST)"], marker_color="#1E3A8A", text=comp_df["Day (04–24 IST)"].map(lambda x: f"₹{x:+.1f}"), textposition="outside"))
        fig_comp.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=25, b=10), yaxis_title="₹ per Order", legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig_comp, use_container_width=True)

# ============================== TAB 2 ======================================
with tab2:
    st.subheader("Official 12 Business Questions — Verified Answers")
    st.caption("Computed on cleaned delivered orders (`316,981` total across 16 weeks; `173,726` since launch on 28 Sep 2026 00:00 IST).")

    city_gmv_str = " | ".join(
        [f"{r['rank']}. {r['city_clean']}: ₹{r['net_gmv']:,.2f}" for r in ans["Q2_net_gmv_by_city_since_launch"]]
    )
    qa_rows = [
        ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{ans['Q1_delivered_orders_all_16_weeks']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)", city_gmv_str),
        ("Q3", "Share of orders since launch that are night (%)", f"{ans['Q3_night_order_share_pct']:.2f}% ({meta['since_launch_night_orders']:,} / {meta['since_launch_delivered']:,})"),
        ("Q4", "Average Order Value (GMV) since launch", f"Night: ₹{ans['Q4_aov_since_launch']['night_inr']:,.2f} | Day: ₹{ans['Q4_aov_since_launch']['day_inr']:,.2f}"),
        ("Q5", "On-time % (delivered ≤ promised) since launch", f"Night: {ans['Q5_ontime_pct_since_launch']['night_pct']:.2f}% | Day: {ans['Q5_ontime_pct_since_launch']['day_pct']:.2f}%"),
        ("Q6", "Contribution margin per order since launch", f"Night: −₹{abs(ans['Q6_contribution_margin_per_order']['night_inr']):,.2f} | Day: +₹{ans['Q6_contribution_margin_per_order']['day_inr']:,.2f}"),
        ("Q7", "City with most negative CM per night order", f"{ans['Q7_most_negative_city_night_cm']['city']} (−₹{abs(ans['Q7_most_negative_city_night_cm']['cm_per_night_order_inr']):,.2f} / order)"),
        ("Q8", "Night repeat rate (≥2 night orders since launch)", f"{ans['Q8_night_repeat_rate']['repeat_rate_pct']:.2f}% ({ans['Q8_night_repeat_rate']['repeat_night_customers_2plus']:,} / {ans['Q8_night_repeat_rate']['unique_night_customers']:,})"),
        ("Q9", "Refund rate (refunded GMV as % of GMV) since launch", f"Night: {ans['Q9_refund_rate_pct_of_gmv']['night_pct']:.2f}% | Day: {ans['Q9_refund_rate_pct_of_gmv']['day_pct']:.2f}%"),
        ("Q10", "Duplicate order rows removed", f"{ans['Q10_duplicate_order_rows_removed']:,} (3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED)"),
        ("Q11", "Raw rows stamped in UTC", f"{ans['Q11_raw_rows_stamped_utc']:,} (source_system == 'legacy_pos')"),
        ("Q12", "Experiment: night orders/user & % lift", f"Free delivery: {ans['Q12_experiment']['free_delivery']['orders_per_user']:.4f} | Control: {ans['Q12_experiment']['control']['orders_per_user']:.4f} | Lift: +{ans['Q12_experiment']['lift_pct']:.2f}%"),
    ]
    st.dataframe(
        pd.DataFrame(qa_rows, columns=["#", "Business Question", "Verified Answer"]),
        use_container_width=True,
        hide_index=True,
    )

    with st.expander("🔍 Data Cleaning Audit Trail (Raw 340,249 → Clean 316,981 Delivered)"):
        st.json(audit)

    with st.expander("ℹ️ Key Methodological Notes & Definitions"):
        st.markdown(
            """
            - **UTC → IST Conversion:** All `102,224` rows from `legacy_pos` (ending in `Z`) were parsed as UTC and converted to `Asia/Kolkata` (+5:30).
            - **Deduplication:** `3,702` duplicate `order_id` rows removed; when both `app` and `legacy_pos` existed for the same order, the `app` record was retained. (`17` of the duplicates were test rows → `3,685` non-test duplicates.)
            - **Refund Attribution:** All `10,005` unique refund rows carry a `-R` suffix on `order_id`. Each refund was joined back to its parent delivered order so refund processing delay never shifts an order between day/night or pre/post-launch.
            - **Night Store Fixed Cost:** `16` night-enabled stores × `56` nights (`28 Sep – 22 Nov 2026`) = `896` store-nights × `₹2,300` = **₹20,60,800**. All `896` store-nights had ≥1 order.
            - **Sensitivity (if refund GMV deducted from net revenue):** Night CM = `−₹24.36/order` (vs `−₹21.52/order`); Day CM = `+₹94.88/order` (vs `+₹97.17/order`).
            """
        )

# ============================== TAB 3 ======================================
with tab3:
    st.subheader("City-Wise Night Profitability (Since Launch)")
    cn = pd.DataFrame(ans["Q7_most_negative_city_night_cm"]["all_cities"])
    col_c1, col_c2 = st.columns([1.2, 1])

    with col_c1:
        fig_cm_city = px.bar(
            cn.sort_values("cm_per_order"),
            x="city_clean",
            y="cm_per_order",
            color="cm_per_order",
            color_continuous_scale=["#DC2626", "#F59E0B", "#059669"],
            text=cn.sort_values("cm_per_order")["cm_per_order"].map(lambda x: f"₹{x:.2f}"),
            labels={"city_clean": "City", "cm_per_order": "CM per Night Order (₹)"},
        )
        fig_cm_city.update_traces(textposition="outside")
        fig_cm_city.add_hline(y=0, line_color="#0F172A", line_width=1.5)
        fig_cm_city.update_layout(height=360, coloraxis_showscale=False, margin=dict(l=10, r=10, t=25, b=10))
        st.plotly_chart(fig_cm_city, use_container_width=True)

    with col_c2:
        disp_cn = cn[["city_clean", "night_orders", "cm_before_store_per_order", "store_cost_per_order", "cm_per_order", "total_cm", "refund_rate_pct", "ontime_pct"]].copy()
        disp_cn.columns = ["City", "Night Orders", "Var CM/Ord (₹)", "Store Cost/Ord (₹)", "Net CM/Ord (₹)", "Total CM (₹)", "Refund %", "On-Time %"]
        st.dataframe(
            disp_cn.style.format({
                "Night Orders": "{:,.0f}",
                "Var CM/Ord (₹)": "₹{:.2f}",
                "Store Cost/Ord (₹)": "₹{:.2f}",
                "Net CM/Ord (₹)": "₹{:+.2f}",
                "Total CM (₹)": "₹{:,.0f}",
                "Refund %": "{:.2f}%",
                "On-Time %": "{:.2f}%",
            }),
            use_container_width=True,
            hide_index=True,
        )
        st.info(
            f"**Why Hyderabad & Gurugram bleed cash:** Every city runs **4 night stores** (₹5.15L fixed cost). "
            f"Bengaluru averages **45.0 orders/store-night** (almost at the **47.2 break-even** threshold), "
            f"while Hyderabad averages just **22.6** and Gurugram **23.4**."
        )

    st.subheader("Store-Level Night Performance (16 Night-Enabled Dark Stores)")
    sn = pd.DataFrame(results["breakdowns"]["store_night"])
    sn_f = sn[sn["city_clean"].isin(selected_cities)]
    fig_st = px.scatter(
        sn_f,
        x="orders_per_night",
        y="cm_per_order",
        size="night_orders",
        color="city_clean",
        hover_name="store_id",
        labels={
            "orders_per_night": "Avg Orders per Store-Night",
            "cm_per_order": "Net CM per Night Order (₹)",
            "city_clean": "City",
        },
        color_discrete_sequence=["#0F172A", "#2563EB", "#F59E0B", "#DC2626"],
    )
    fig_st.add_hline(y=0, line_dash="dash", line_color="#059669", annotation_text="Profitable (> ₹0)")
    fig_st.add_vline(x=meta["breakeven_orders_per_store_night"], line_dash="dot", line_color="#DC2626", annotation_text=f"Break-even: {meta['breakeven_orders_per_store_night']} ord/night")
    fig_st.update_layout(height=380, margin=dict(l=10, r=10, t=25, b=10))
    st.plotly_chart(fig_st, use_container_width=True)

# ============================== TAB 4 ======================================
with tab4:
    st.subheader("A/B Experiment: Free Night Delivery vs Standard ₹25 Fee")
    ex = ans["Q12_experiment"]
    ctrl, trt = ex["control"], ex["free_delivery"]

    ec1, ec2, ec3, ec4 = st.columns(4)
    with ec1:
        kpi_card("Control Orders / User", f"{ctrl['orders_per_user']:.4f}", f"{ctrl['night_orders']:,} orders / {ctrl['assigned_users']:,} users")
    with ec2:
        kpi_card("Free Delivery Orders / User", f"{trt['orders_per_user']:.4f}", f"{trt['night_orders']:,} orders / {trt['assigned_users']:,} users")
    with ec3:
        kpi_card("Order Volume Lift", f"+{ex['lift_pct']:.2f}%", f"z = {ex['z_stat']}, p < 0.0001", "pos")
    with ec4:
        cm_u_diff = (trt["cm_before_store_per_user"] - ctrl["cm_before_store_per_user"]) / ctrl["cm_before_store_per_user"] * 100
        kpi_card("CM / Assigned User Change", f"{cm_u_diff:+.1f}%", f"₹{trt['cm_before_store_per_user']:.2f} vs ₹{ctrl['cm_before_store_per_user']:.2f}", "neg")

    col_e1, col_e2 = st.columns(2)
    with col_e1:
        fig_e1 = go.Figure(
            data=[
                go.Bar(name="Control (₹25 fee)", x=["Orders / User", "Active Night %"], y=[ctrl["orders_per_user"], ctrl["pct_users_ordered_night"]/100], marker_color="#1E3A8A"),
                go.Bar(name="Free Delivery (₹0)", x=["Orders / User", "Active Night %"], y=[trt["orders_per_user"], trt["pct_users_ordered_night"]/100], marker_color="#F59E0B"),
            ]
        )
        fig_e1.update_layout(title="Volume & Conversion Impact", barmode="group", height=320, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_e1, use_container_width=True)

    with col_e2:
        fig_e2 = go.Figure(
            data=[
                go.Bar(name="Control (₹25 fee)", x=["CM Before Store / Order (₹)", "CM Before Store / User (₹)"], y=[ctrl["avg_cm_before_store"], ctrl["cm_before_store_per_user"]], marker_color="#059669", text=[f"₹{ctrl['avg_cm_before_store']:.2f}", f"₹{ctrl['cm_before_store_per_user']:.2f}"], textposition="outside"),
                go.Bar(name="Free Delivery (₹0)", x=["CM Before Store / Order (₹)", "CM Before Store / User (₹)"], y=[trt["avg_cm_before_store"], trt["cm_before_store_per_user"]], marker_color="#DC2626", text=[f"₹{trt['avg_cm_before_store']:.2f}", f"₹{trt['cm_before_store_per_user']:.2f}"], textposition="outside"),
            ]
        )
        fig_e2.update_layout(title="Profitability Trap (Giving Away ₹25 Fee)", barmode="group", height=320, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_e2, use_container_width=True)

    st.divider()
    st.subheader("🎛️ Interactive What-If Turnaround Simulator (8-Week Cycle)")
    st.caption("Model how restoring a night delivery fee and consolidating night-enabled stores impacts profitability.")

    sim_c1, sim_c2, sim_c3 = st.columns(3)
    with sim_c1:
        sim_fee = st.slider("Night Delivery Fee (₹/order)", 0, 40, 25, 5)
    with sim_c2:
        sim_hyd_stores = st.slider("Hyderabad & Gurugram Stores (each)", 1, 4, 2, 1)
    with sim_c3:
        sim_retention = st.slider("Volume Retained vs Current (%)", 75, 100, 93, 1, help="Control group ordered ~87.1% of Free Delivery volume; default 93% reflects blended retention vs today.")

    # Baseline simulation math from verified data
    base_night_orders = meta["since_launch_night_orders"]
    sim_orders = base_night_orders * (sim_retention / 100.0)
    # Current blended fee is ~₹11.55/order; replace fee with sim_fee
    avg_goods_rev = float((0.22 * (df[df["since_launch"] & df["is_night"]]["gmv"] - df[df["since_launch"] & df["is_night"]]["discount"])).mean())
    sim_cm_before_store_per_ord = avg_goods_rev + sim_fee - 58.0 - 7.0
    sim_total_stores = 4 + 4 + sim_hyd_stores + sim_hyd_stores  # BLR 4 + MUM 4 + HYD + GUR
    sim_store_cost = sim_total_stores * NUM_LAUNCH_NIGHTS * NIGHT_STORE_COST
    sim_total_cm = sim_orders * sim_cm_before_store_per_ord - sim_store_cost
    sim_cm_per_ord = sim_total_cm / sim_orders if sim_orders > 0 else 0
    delta_vs_now = sim_total_cm - ans["Q6_contribution_margin_per_order"]["night_total_cm_inr"]

    sc1, sc2, sc3, sc4 = st.columns(4)
    with sc1:
        kpi_card("Projected Night Orders", f"{sim_orders:,.0f}", f"{sim_total_stores} active night stores")
    with sc2:
        kpi_card("Projected Var CM / Order", f"₹{sim_cm_before_store_per_ord:.2f}", f"Fee = ₹{sim_fee}")
    with sc3:
        cls_p = "pos" if sim_total_cm >= 0 else "neg"
        kpi_card("Projected 8-Week Net CM", fmt_inr(sim_total_cm), f"₹{sim_cm_per_ord:+.2f} / order", cls_p)
    with sc4:
        cls_d = "pos" if delta_vs_now >= 0 else "neg"
        kpi_card("Improvement vs Current", fmt_inr(delta_vs_now), "Annualized: " + fmt_inr(delta_vs_now * 6.5), cls_d)

# ============================== TAB 5 ======================================
with tab5:
    st.subheader("One-Page CFO Memo — Summary & Action Plan")
    st.markdown(
        """
        **TO:** Chief Financial Officer, Zippto  
        **FROM:** Dinesh Kankipati (Data Analyst Track, India AI Open Round 2)  
        **DATE:** 27 December 2026  
        **SUBJECT:** Decision Recommendation — Zippto Night Owl (00:00–04:00 IST)

        #### Decision
        **Keep Night Owl operational, END blanket free delivery, restore the ₹25 night delivery fee, and consolidate Hyderabad & Gurugram from 4 to 2 night dark stores.**

        #### Why? (Verified 8-Week Evidence, 28 Sep – 22 Nov 2026)
        1. **Strong Product-Market Fit:** Night orders are **16.89%** of total volume (**29,343** orders), with an **85.72% repeat rate** and **80.31% on-time delivery** (outperforming daytime's 66.58%).
        2. **Blanket Free Delivery Is Value-Destructive:** Our A/B test proves free delivery increases orders/user by **+14.85%** (*p* < 0.0001), **but destroys −31.0% of contribution margin before store cost per assigned user** (₹27.82 vs ₹40.30, a **−₹2.55L** loss on the treatment cohort in 8 weeks).
        3. **Fixed Store Overhead Concentrates Losses:** All four cities carry **₹5.15L** in night store costs (4 stores × 56 nights × ₹2,300). **Bengaluru** (−₹1.77/order) and **Mumbai** (−₹9.41/order) are near break-even, whereas **Hyderabad** (−₹52.14/order) and **Gurugram** (−₹50.65/order) account for **84%** of total night losses (**−₹5.29L** of **−₹6.32L**).

        #### 3-Step Turnaround Roadmap (30–60 Days)
        | Step | Action | Expected 8-Week Impact |
        |---|---|---|
        | **1. Reprice** | End blanket free delivery; charge **₹25 fee** below ₹599 basket (free above ₹599 to lift AOV from ₹475). | Restores ~₹13+/order blended fee → **+₹3.5L+** |
        | **2. Consolidate** | Reduce night-enabled dark stores in **Hyderabad & Gurugram from 4 → 2** hubs (use 15-min SLA buffer). | Cuts 224 store-nights → **+₹5.15L** fixed cost saved |
        | **3. Control Quality** | Investigate night refund rate (**2.72%** vs **1.81%** day) to save spoiled/missing-item leakage. | Cutting gap to 1.81% saves **~₹1.3L** GMV/8 wks |

        *Combined turnaround potential: **~₹8L–₹9L swing per 8-week cycle** (from −₹6.32L loss to +₹2.5L–₹3.5L net contribution), equivalent to **₹16L–₹22L+ annualized** before basket-size uplift.*
        """
    )

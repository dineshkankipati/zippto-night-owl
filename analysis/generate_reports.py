"""
Generate publication-grade PDF reports for Zippto Night Owl:
1. reports/CFO_memo.pdf (strictly 1 page)
2. reports/analysis_report.pdf (multi-page report with charts & all 12 Q&A)
"""

from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    HRFlowable, PageBreak
)

NAVY = "#0F172A"
BLUE = "#1E3A8A"
AMBER = "#F59E0B"
AMBER_DARK = "#B45309"
GREEN = "#059669"
RED = "#DC2626"
SLATE = "#475569"
LIGHT_BG = "#F1F5F9"
AMBER_BG = "#FEF3C7"


def build_charts(base: Path, results: dict, df: pd.DataFrame) -> dict:
    chart_dir = base / "_charts"
    chart_dir.mkdir(parents=True, exist_ok=True)
    paths = {}

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })

    # 1. Weekly Day vs Night Orders
    wk = df.groupby(["week_num", "is_night"], as_index=False).size()
    day_wk = wk[~wk["is_night"]].set_index("week_num")["size"].reindex(range(1, 17), fill_value=0)
    night_wk = wk[wk["is_night"]].set_index("week_num")["size"].reindex(range(1, 17), fill_value=0)

    fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=180)
    x = np.arange(1, 17)
    ax.bar(x, day_wk.values, color=BLUE, label="Day (04–24 IST)", width=0.7)
    ax.bar(x, night_wk.values, bottom=day_wk.values, color=AMBER, label="Night (00–04 IST)", width=0.7)
    ax.axvline(8.5, color=RED, linestyle="--", linewidth=1.3)
    ax.text(8.62, max((day_wk + night_wk).values) * 0.96, "Launch\n28 Sep", color=RED, fontsize=7.5, va="top", fontweight="bold")
    ax.set_title("Weekly Delivered Orders: Day vs Night (Weeks 1–16)", fontsize=10, fontweight="bold", color=NAVY, pad=8)
    ax.set_xlabel("Week Number", fontsize=8.5, color=SLATE)
    ax.set_ylabel("Orders", fontsize=8.5, color=SLATE)
    ax.set_xticks(x)
    ax.tick_params(labelsize=7.5)
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
    ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
    plt.tight_layout()
    p = chart_dir / "weekly_trend.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["weekly"] = p

    # 2. City Night CM per Order
    cn = pd.DataFrame(results["answers_12"]["Q7_most_negative_city_night_cm"]["all_cities"])
    cn = cn.sort_values("cm_per_order")
    fig, ax = plt.subplots(figsize=(6.4, 2.7), dpi=180)
    bar_colors = [RED if v < -20 else AMBER_DARK for v in cn["cm_per_order"]]
    bars = ax.barh(cn["city_clean"], cn["cm_per_order"], color=bar_colors, height=0.55)
    ax.axvline(0, color=NAVY, linewidth=1.0)
    for b, v, n in zip(bars, cn["cm_per_order"], cn["night_orders"]):
        ax.text(v - 1.2, b.get_y() + b.get_height()/2, f"Rs.{v:.2f}  ({n:,} ord)",
                va="center", ha="right" if v < -18 else "left",
                color="white" if v < -18 else NAVY, fontsize=7.5, fontweight="bold")
    ax.set_xlim(-62, 12)
    ax.set_title("Contribution Margin per Night Order by City (Since Launch)", fontsize=10, fontweight="bold", color=NAVY, pad=8)
    ax.set_xlabel("CM per Night Order (INR)", fontsize=8.5, color=SLATE)
    ax.tick_params(labelsize=8)
    plt.tight_layout()
    p = chart_dir / "city_night_cm.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["city_cm"] = p

    # 3. Night vs Day Unit Economics
    nc = results["answers_12"]["Q6_contribution_margin_per_order"]["night_components_per_order"]
    dc = results["answers_12"]["Q6_contribution_margin_per_order"]["day_components_per_order"]
    labels = ["Net\nRevenue", "Rider\nCost", "Packaging\nCost", "Night Store\nCost", "Final CM\n/ Order"]
    n_vals = [nc["net_revenue"], -nc["rider_cost"], -nc["packaging_cost"], -nc["night_store_cost"],
              results["answers_12"]["Q6_contribution_margin_per_order"]["night_inr"]]
    d_vals = [dc["net_revenue"], -dc["rider_cost"], -dc["packaging_cost"], 0.0,
              results["answers_12"]["Q6_contribution_margin_per_order"]["day_inr"]]
    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(6.8, 2.8), dpi=180)
    b1 = ax.bar(x - w/2, n_vals, w, color=AMBER, label="Night (00–04 IST)")
    b2 = ax.bar(x + w/2, d_vals, w, color=BLUE, label="Day (04–24 IST)")
    ax.axhline(0, color=NAVY, linewidth=0.9)
    for b in list(b1) + list(b2):
        h = b.get_height()
        va = "bottom" if h >= 0 else "top"
        off = 3 if h >= 0 else -3
        if abs(h) > 0.1:
            ax.annotate(f"{h:+.0f}", xy=(b.get_x() + b.get_width()/2, h),
                        xytext=(0, off), textcoords="offset points",
                        ha="center", va=va, fontsize=6.5, fontweight="bold", color=NAVY)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylim(-95, 168)
    ax.set_ylabel("INR per Order", fontsize=8.5, color=SLATE)
    ax.set_title("Per-Order Unit Economics: Night vs Day (Since Launch)", fontsize=10, fontweight="bold", color=NAVY, pad=8)
    ax.legend(frameon=False, fontsize=8, loc="upper right", ncol=2)
    plt.tight_layout()
    p = chart_dir / "unit_econ.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["unit_econ"] = p

    # 4. A/B Experiment Profit Trap
    ex = results["answers_12"]["Q12_experiment"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.8, 2.6), dpi=180)
    groups = ["Control\n(Rs.25 Fee)", "Free Delivery\n(Rs.0 Fee)"]
    rates = [ex["control"]["orders_per_user"], ex["free_delivery"]["orders_per_user"]]
    cms = [ex["control"]["cm_before_store_per_user"], ex["free_delivery"]["cm_before_store_per_user"]]

    bars1 = ax1.bar(groups, rates, color=[BLUE, AMBER], width=0.52)
    for b, v in zip(bars1, rates):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.02, f"{v:.4f}", ha="center", fontsize=8, fontweight="bold", color=NAVY)
    ax1.set_ylim(0, 0.95)
    ax1.set_title("Night Orders / Assigned User\n(+14.85% Lift, p < 0.0001)", fontsize=9, fontweight="bold", color=NAVY)
    ax1.tick_params(labelsize=7.5)

    bars2 = ax2.bar(groups, cms, color=[GREEN, RED], width=0.52)
    for b, v in zip(bars2, cms):
        ax2.text(b.get_x() + b.get_width()/2, v + 1.1, f"Rs.{v:.2f}", ha="center", fontsize=8, fontweight="bold", color=NAVY)
    ax2.set_ylim(0, 50)
    ax2.set_title("Var. CM / Assigned User\n(-31.0% Profit Drop)", fontsize=9, fontweight="bold", color=RED)
    ax2.tick_params(labelsize=7.5)
    plt.tight_layout()
    p = chart_dir / "experiment_trap.png"
    fig.savefig(p, dpi=180)
    plt.close(fig)
    paths["experiment"] = p

    return paths


def make_styles():
    styles = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle("kicker", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.HexColor(AMBER_DARK), spaceAfter=2, leading=10),
        "title": ParagraphStyle("title", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor(NAVY), spaceAfter=4, leading=22),
        "subtitle": ParagraphStyle("subtitle", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, textColor=colors.HexColor(SLATE), spaceAfter=8, leading=13),
        "h2": ParagraphStyle("h2", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=11.5, textColor=colors.HexColor(BLUE), spaceBefore=10, spaceAfter=4, leading=14),
        "body": ParagraphStyle("body", parent=styles["Normal"], fontName="Helvetica", fontSize=8.7, textColor=colors.HexColor("#1E293B"), spaceAfter=4, leading=12.2),
        "body_sm": ParagraphStyle("body_sm", parent=styles["Normal"], fontName="Helvetica", fontSize=7.8, textColor=colors.HexColor("#1E293B"), leading=10.5),
        "bold_sm": ParagraphStyle("bold_sm", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.8, textColor=colors.HexColor(NAVY), leading=10.5),
        "callout": ParagraphStyle("callout", parent=styles["Normal"], fontName="Helvetica", fontSize=8.6, textColor=colors.HexColor("#78350F"), leading=12),
        "kpi_lbl": ParagraphStyle("kpi_lbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=6.8, textColor=colors.HexColor(SLATE), alignment=TA_CENTER, leading=8.5),
        "kpi_val": ParagraphStyle("kpi_val", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13, textColor=colors.HexColor(NAVY), alignment=TA_CENTER, leading=16),
        "kpi_sub": ParagraphStyle("kpi_sub", parent=styles["Normal"], fontName="Helvetica", fontSize=6.6, textColor=colors.HexColor(SLATE), alignment=TA_CENTER, leading=8.5),
        "foot": ParagraphStyle("foot", parent=styles["Normal"], fontName="Helvetica", fontSize=7, textColor=colors.HexColor("#64748B"), alignment=TA_CENTER),
    }


def build_cfo_memo(out_path: Path, results: dict, charts: dict):
    st = make_styles()
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=13 * mm,
        bottomMargin=12 * mm,
        title="Zippto Night Owl - One-Page CFO Memo",
    )
    story = []

    # Header band
    hdr = Table(
        [[
            Paragraph("<font color='#F59E0B' size='7.5'><b>EXECUTIVE DECISION MEMORANDUM</b></font><br/><font color='white' size='15'><b>Zippto Night Owl — Profitability &amp; Pricing Decision</b></font>", st["body"]),
            Paragraph("<font color='#CBD5E1' size='7.5'>27 Dec 2026<br/>India AI Open · R2<br/>Dinesh Kankipati</font>", ParagraphStyle("hr", parent=st["body"], alignment=TA_RIGHT, leading=10)),
        ]],
        colWidths=[132 * mm, 46 * mm],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, 0), 3, colors.HexColor(AMBER)),
    ]))
    story.append(hdr)
    story.append(Spacer(1, 6))

    # Meta row
    meta_tbl = Table(
        [[
            Paragraph("<b>TO:</b> Chief Financial Officer, Zippto", st["body_sm"]),
            Paragraph("<b>FROM:</b> Data Analytics Team", st["body_sm"]),
            Paragraph("<b>WINDOW:</b> 28 Sep – 22 Nov 2026 (56 Nights)", st["body_sm"]),
        ]],
        colWidths=[58 * mm, 48 * mm, 72 * mm],
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LIGHT_BG)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 7))

    # Decision box
    dec = Table(
        [[Paragraph(
            "<b>DECISION: KEEP NIGHT OWL, END BLANKET FREE DELIVERY, &amp; RIGHT-SIZE TWO CITIES.</b> "
            "Restore the <b>Rs. 25 night delivery fee</b> (waived only above Rs. 599 AOV) and consolidate "
            "<b>Hyderabad &amp; Gurugram from 4 to 2 night dark stores</b>. Projected 8-week swing: "
            "<b>from -Rs. 6.32 L loss to +Rs. 2.5 L to +Rs. 3.5 L profit</b> (+Rs. 16–22 L annualized).",
            st["callout"],
        )]],
        colWidths=[178 * mm],
    )
    dec.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(AMBER_BG)),
        ("LINEBEFORE", (0, 0), (0, -1), 4, colors.HexColor(AMBER_DARK)),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(dec)
    story.append(Spacer(1, 7))

    # KPI strip
    kpis = [
        ("NIGHT ORDER SHARE", "16.89%", "29,343 of 173,726 ord"),
        ("NIGHT CM / ORDER", "-Rs. 21.52", "vs +Rs. 97.17 Day"),
        ("NIGHT REPEAT RATE", "85.72%", "7,687 repeat users"),
        ("EXP. ORDER LIFT", "+14.85%", "p < 0.0001 (z = 6.39)"),
        ("EXP. CM / USER", "-31.0%", "Rs. 27.82 vs Rs. 40.30"),
    ]
    k_cells = [
        [Paragraph(lbl, st["kpi_lbl"]), Paragraph(val, st["kpi_val"]), Paragraph(sub, st["kpi_sub"])]
        for lbl, val, sub in kpis
    ]
    kt = Table([k_cells], colWidths=[35.6 * mm] * 5)
    kt.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(kt)
    story.append(Spacer(1, 8))

    # Evidence section
    story.append(Paragraph("1. Core Findings (Verified on 316,981 Clean Delivered Orders)", st["h2"]))
    bullets = [
        "<b>Real Customer Demand:</b> Night delivery (00:00–04:00 IST) reached <b>16.89%</b> of post-launch orders with an <b>85.72% repeat rate</b> and <b>80.31% on-time delivery</b> (15-min SLA), beating daytime's 66.58% (10-min SLA).",
        "<b>Free Delivery Is Value-Destructive:</b> While the free-delivery cohort placed <b>+14.85%</b> more night orders/user (0.7467 vs 0.6501), giving away the Rs. 25 fee cut variable CM before store cost from Rs. 61.99 to Rs. 37.26/order — a <b>-31.0% drop in CM per assigned user</b> (-Rs. 2.55 L lost over 8 weeks in the treatment arm alone).",
        "<b>Fixed Store Overhead Drives City Divergence:</b> Every city pays <b>Rs. 5.15 L</b> (4 night stores x 56 nights x Rs. 2,300). <b>Hyderabad (-Rs. 52.14/order)</b> and <b>Gurugram (-Rs. 50.65/order)</b> generate <b>84%</b> of total night losses (-Rs. 5.29 L of -Rs. 6.32 L) because they average ~23 orders/store-night vs Bengaluru's 45.0 and Mumbai's 40.1 (break-even at current fee mix = <b>47.2 orders/store-night</b>).",
        "<b>Quality Leakage:</b> Night refund rate is <b>2.72%</b> of GMV vs <b>1.81%</b> daytime (+50% higher relative refund rate).",
    ]
    for b in bullets:
        story.append(Paragraph(f"&bull; {b}", st["body"]))

    story.append(Spacer(1, 6))
    # Embed side-by-side charts
    img_row = Table(
        [[
            Image(str(charts["city_cm"]), width=87 * mm, height=36.5 * mm),
            Image(str(charts["experiment"]), width=87 * mm, height=33.5 * mm),
        ]],
        colWidths=[89 * mm, 89 * mm],
    )
    img_row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(img_row)
    story.append(Spacer(1, 6))

    # Action Plan Table
    story.append(Paragraph("2. Recommended 3-Step Turnaround Plan (30–60 Days)", st["h2"]))
    act_data = [
        [Paragraph("<b>Action</b>", st["bold_sm"]), Paragraph("<b>Operational Change</b>", st["bold_sm"]), Paragraph("<b>Target Metric</b>", st["bold_sm"]), Paragraph("<b>Est. 8-Wk Impact</b>", st["bold_sm"])],
        [Paragraph("<b>1. Reprice</b>", st["body_sm"]), Paragraph("Restore <b>Rs. 25 night delivery fee</b>; offer free delivery only above Rs. 599 basket to lift Rs. 475 AOV.", st["body_sm"]), Paragraph("Blended fee -> Rs. 20–25", st["body_sm"]), Paragraph("<b>+Rs. 3.0–3.5 L</b>", st["body_sm"])],
        [Paragraph("<b>2. Consolidate</b>", st["body_sm"]), Paragraph("Operate <b>2 hub dark stores each</b> in Hyderabad &amp; Gurugram (keep 4 each in Bengaluru &amp; Mumbai).", st["body_sm"]), Paragraph("Stores/night -> 12 (from 16)", st["body_sm"]), Paragraph("<b>+Rs. 5.15 L saved</b>", st["body_sm"])],
        [Paragraph("<b>3. Cut Refunds</b>", st["body_sm"]), Paragraph("Audit top night SKUs/pack accuracy to close the 2.72% vs 1.81% night-day refund gap.", st["body_sm"]), Paragraph("Refund % -> &lt; 2.0%", st["body_sm"]), Paragraph("<b>~Rs. 1.3 L GMV</b>", st["body_sm"])],
    ]
    at = Table(act_data, colWidths=[26 * mm, 82 * mm, 38 * mm, 32 * mm])
    at.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    # Override header text color cleanly
    for col in range(4):
        at._cellvalues[0][col] = Paragraph(f"<font color='white'><b>{['Action', 'Operational Change', 'Target Metric', 'Est. 8-Wk Impact'][col]}</b></font>", st["bold_sm"])
    story.append(at)
    story.append(Spacer(1, 6))

    # Risk & Guardrail note
    story.append(Paragraph("3. Key Execution Risks &amp; Guardrails", st["h2"]))
    story.append(Paragraph(
        "<b>Volume attrition risk:</b> Removing free delivery may trim night orders by ~7–13% (based on the control cohort ordering 87.1% of treatment volume). "
        "However, variable margin rises by <b>+66%</b> (Rs. 37.26 to Rs. 61.99/order), leaving total profit far higher. "
        "<b>SLA risk on consolidation:</b> Monitor night on-time delivery in Hyderabad &amp; Gurugram (currently ~80%); expand delivery radii gradually and cap SLA at 15–18 min if rider wait times rise.",
        st["body"],
    ))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 3))
    story.append(Paragraph("Source: Zippto Night Owl v1.1 dataset (340,249 raw rows -> 316,981 clean delivered orders). All calculations verified in Python (analysis/cleaning.py &amp; analysis/analysis.py).", st["foot"]))

    doc.build(story)


def build_analysis_report(out_path: Path, results: dict, audit: dict, charts: dict):
    st = make_styles()
    ans = results["answers_12"]
    meta = results["meta"]

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Zippto Night Owl - Executive Analysis Report",
    )
    story = []

    # ---- PAGE 1: COVER & EXECUTIVE SUMMARY ----
    banner = Table(
        [[Paragraph(
            "<font color='#F59E0B' size='9'><b>INDIA AI OPEN · ROUND 2 | ACCIOJOB | DATA ANALYST TRACK</b></font><br/><br/>"
            "<font color='white' size='22'><b>Zippto Night Owl</b></font><br/>"
            "<font color='#E2E8F0' size='12'>Midnight-to-4 AM Delivery Profitability, A/B Experiment &amp; City Strategy</font><br/><br/>"
            "<font color='#CBD5E1' size='8.5'>Author: Dinesh Kankipati &nbsp;|&nbsp; Dataset: 16 Weeks (3 Aug – 22 Nov 2026) &nbsp;|&nbsp; Date: 27 December 2026</font>",
            st["body"],
        )]],
        colWidths=[178 * mm],
    )
    banner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
        ("LINEBELOW", (0, 0), (-1, 0), 4, colors.HexColor(AMBER)),
    ]))
    story.append(banner)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Executive Summary", st["h2"]))
    story.append(Paragraph(
        "Zippto launched <b>Night Owl</b> (free/discounted delivery from 00:00–04:00 IST) on <b>28 September 2026</b> "
        "across 16 dark stores (4 each in Bengaluru, Mumbai, Gurugram, and Hyderabad). "
        "Over 8 post-launch weeks, night orders reached <b>29,343 (16.89% of all orders)</b> with an exceptional "
        "<b>85.72% repeat rate</b> and <b>80.31% on-time delivery</b> (15-min SLA). However, Night Owl lost "
        "<b>-Rs. 6.32 lakh (-Rs. 21.52/order)</b> while daytime delivery earned <b>+Rs. 1.40 crore (+Rs. 97.17/order)</b>.",
        st["body"],
    ))
    story.append(Paragraph(
        "<b>Key Verdict:</b> Do <b>not</b> shut down Night Owl, and do <b>not</b> keep blanket free delivery. "
        "Our A/B experiment proves free delivery lifts orders/user by <b>+14.85%</b> (<i>p</i> &lt; 0.0001) but "
        "destroys <b>-31.0% of contribution margin per assigned user</b> (Rs. 27.82 vs Rs. 40.30). "
        "Restoring the <b>Rs. 25 delivery fee</b> and consolidating <b>Hyderabad &amp; Gurugram from 4 to 2 stores</b> "
        "flips Night Owl into a profitable growth channel.",
        st["body"],
    ))
    story.append(Spacer(1, 6))
    story.append(Image(str(charts["weekly"]), width=174 * mm, height=70 * mm))
    story.append(Spacer(1, 8))

    # Data Cleaning Audit Table
    story.append(Paragraph("1. Data Cleaning &amp; Quality Audit", st["h2"]))
    audit_rows = [
        ["Cleaning Step", "Count", "Rule / Detail"],
        ["Raw orders.csv rows", f"{audit['raw_total_rows']:,}", "16 weeks (3 Aug – 22 Nov 2026), 15 columns"],
        ["UTC timestamps converted to IST", f"{audit['raw_utc_rows']:,}", "source_system == 'legacy_pos' (all ending in 'Z') -> Asia/Kolkata"],
        ["Duplicate order rows removed", f"{audit['duplicates_removed_total']:,}", "3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED (17 in test rows)"],
        ["Test rows removed (after dedup)", f"{audit['test_rows_removed_after_dedup']:,}", "is_test == True / customer_id == 'C_TEST_QA' (917 raw)"],
        ["City spellings standardized", "13 -> 4", "BLR/Bangalore/bengaluru, Bombay/mumbai, Gurgaon, Hyd"],
        ["Refund rows matched to orders", f"{audit['matched_refunds']:,}", "100% matched via base order_id (stripped '-R' suffix)"],
        ["Final clean DELIVERED orders", f"{audit['unique_delivered_orders']:,}", "143,255 pre-launch (Wk 1–8) + 173,726 since launch (Wk 9–16)"],
    ]
    atbl = Table(
        [[Paragraph(f"<font color='white'><b>{c}</b></font>" if r == 0 else c, st["body_sm"]) for c in row] for r, row in enumerate(audit_rows)],
        colWidths=[54 * mm, 28 * mm, 96 * mm],
    )
    atbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(atbl)

    story.append(PageBreak())

    # ---- PAGE 2: OFFICIAL 12 QUESTIONS TABLE ----
    story.append(Paragraph("2. Official 12 Business Questions — Verified Answer Table", st["h2"]))
    story.append(Paragraph(
        "Definitions: <b>Night</b> = 00:00–03:59 IST; <b>Day</b> = 04:00–23:59 IST; <b>Since Launch</b> = on/after 28 Sep 2026 00:00 IST. "
        "All figures are reproduced directly from <font face='Courier'>analysis/analysis.py</font>.",
        st["body_sm"],
    ))
    story.append(Spacer(1, 5))

    cg = ans["Q2_net_gmv_by_city_since_launch"]
    city_gmv_txt = "<br/>".join([f"{r['rank']}. {r['city_clean']}: Rs. {r['net_gmv']:,.2f}" for r in cg])
    qrows = [
        ["#", "Question", "Verified Answer", "Computation / Query"],
        ["1", "Delivered orders after cleaning (16 weeks)", f"{ans['Q1_delivered_orders_all_16_weeks']:,}", "len(df_clean) [DELIVERED, dedup, non-test]"],
        ["2", "Net GMV by city since launch (ranked)", city_gmv_txt, "sl.groupby('city_clean')['net_gmv'].sum()"],
        ["3", "Night order share since launch (%)", f"{ans['Q3_night_order_share_pct']:.2f}% (29,343 / 173,726)", "sl['is_night'].mean() * 100"],
        ["4", "Average Order Value (GMV) since launch", f"Night: Rs. {ans['Q4_aov_since_launch']['night_inr']:,.2f}<br/>Day: Rs. {ans['Q4_aov_since_launch']['day_inr']:,.2f}", "sl.groupby('is_night')['gmv'].mean()"],
        ["5", "On-time % (delivered <= promised)", f"Night: {ans['Q5_ontime_pct_since_launch']['night_pct']:.2f}% (15m)<br/>Day: {ans['Q5_ontime_pct_since_launch']['day_pct']:.2f}% (10m)", "sl.groupby('is_night')['is_on_time'].mean()"],
        ["6", "Contribution margin per order", f"Night: -Rs. {abs(ans['Q6_contribution_margin_per_order']['night_inr']):,.2f}<br/>Day: +Rs. {ans['Q6_contribution_margin_per_order']['day_inr']:,.2f}", "(net_rev - rider - pkg - 896*2300) / n"],
        ["7", "City with most negative night CM/order", f"<b>{ans['Q7_most_negative_city_night_cm']['city']}</b>: -Rs. {abs(ans['Q7_most_negative_city_night_cm']['cm_per_night_order_inr']):,.2f}", "city_night['total_cm'] / city_night['orders']"],
        ["8", "Night repeat rate (>=2 night orders)", f"{ans['Q8_night_repeat_rate']['repeat_rate_pct']:.2f}% (7,687 / 8,968)", "(sl_night.groupby('customer_id').size()>=2).mean()"],
        ["9", "Refund rate (refunded GMV / GMV)", f"Night: {ans['Q9_refund_rate_pct_of_gmv']['night_pct']:.2f}%<br/>Day: {ans['Q9_refund_rate_pct_of_gmv']['day_pct']:.2f}%", "sum(refund_gmv) / sum(gmv) * 100"],
        ["10", "Duplicate order rows removed", f"{ans['Q10_duplicate_order_rows_removed']:,} (3,685 non-test)", "raw.duplicated('order_id').sum()"],
        ["11", "Raw rows stamped in UTC", f"{ans['Q11_raw_rows_stamped_utc']:,}", "(raw['source_system']=='legacy_pos').sum()"],
        ["12", "Experiment: night orders/user &amp; lift", f"Free: {ans['Q12_experiment']['free_delivery']['orders_per_user']:.4f}<br/>Ctrl: {ans['Q12_experiment']['control']['orders_per_user']:.4f}<br/>Lift: <b>+{ans['Q12_experiment']['lift_pct']:.2f}%</b>", "exp.merge(user_night_cnt).groupby('group').mean()"],
    ]
    qtbl = Table(
        [[Paragraph(f"<font color='white'><b>{c}</b></font>" if r == 0 else c, st["body_sm"]) for c in row] for r, row in enumerate(qrows)],
        colWidths=[8 * mm, 52 * mm, 56 * mm, 62 * mm],
        repeatRows=1,
    )
    qtbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(qtbl)
    story.append(Spacer(1, 8))

    story.append(Paragraph("3. Unit Economics: Night vs Day", st["h2"]))
    story.append(Image(str(charts["unit_econ"]), width=168 * mm, height=69 * mm))
    story.append(Paragraph(
        "Each night order generates <b>Rs. 113.71</b> net revenue (22% gross margin on GMV - discount + blended delivery fee), "
        "minus <b>Rs. 58.00</b> rider cost and <b>Rs. 7.00</b> packaging = <b>+Rs. 48.71 variable CM</b>. "
        "Spreading fixed night store cost (<b>Rs. 70.23/order</b>) flips the order to <b>-Rs. 21.52 CM</b>. "
        "<i>Sensitivity note:</i> If refund GMV is also deducted from net revenue, Night CM = <b>-Rs. 24.36/order</b> and Day CM = <b>+Rs. 94.88/order</b>.",
        st["body"],
    ))

    story.append(PageBreak())

    # ---- PAGE 3: CITY, STORE & A/B EXPERIMENT ----
    story.append(Paragraph("4. City-Wise Night Profitability Breakdown", st["h2"]))
    story.append(Image(str(charts["city_cm"]), width=155 * mm, height=65 * mm))
    story.append(Spacer(1, 4))

    cn = ans["Q7_most_negative_city_night_cm"]["all_cities"]
    crows = [["City", "Night Orders", "Ord / Store-Night", "Var CM/Ord", "Store Cost/Ord", "Net CM/Ord", "Total Night CM"]]
    for r in cn:
        crows.append([
            r["city_clean"],
            f"{r['night_orders']:,}",
            f"{r['night_orders'] / (r['night_stores'] * 56):.1f}",
            f"Rs. {r['cm_before_store_per_order']:.2f}",
            f"Rs. {r['store_cost_per_order']:.2f}",
            f"Rs. {r['cm_per_order']:+.2f}",
            f"Rs. {r['total_cm']:,.0f}",
        ])
    ctbl = Table(
        [[Paragraph(f"<font color='white'><b>{c}</b></font>" if i == 0 else c, st["body_sm"]) for c in row] for i, row in enumerate(crows)],
        colWidths=[28 * mm, 24 * mm, 28 * mm, 24 * mm, 26 * mm, 24 * mm, 24 * mm],
    )
    ctbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor(LIGHT_BG)]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(ctbl)
    story.append(Spacer(1, 8))

    story.append(Paragraph("5. A/B Experiment: Free Delivery vs Control (Rs. 25 Fee)", st["h2"]))
    story.append(Image(str(charts["experiment"]), width=165 * mm, height=63 * mm))
    ex = ans["Q12_experiment"]
    story.append(Paragraph(
        f"Free delivery was randomized across <b>{ex['free_delivery']['assigned_users'] + ex['control']['assigned_users']:,}</b> customers "
        f"(<b>{ex['free_delivery']['assigned_users']:,}</b> treatment, <b>{ex['control']['assigned_users']:,}</b> control). "
        f"While night orders per assigned user increased <b>+{ex['lift_pct']:.2f}%</b> (<i>z</i> = {ex['z_stat']}, <i>p</i> = 1.64e-10), "
        f"<b>variable contribution margin before store cost dropped from Rs. 8.42 L (control) to Rs. 5.87 L (treatment)</b> "
        f"— a <b>-Rs. 2.55 L (-31.0% per user)</b> net profit destruction caused by forfeiting the Rs. 25 delivery fee.",
        st["body"],
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph("6. Strategic Recommendations &amp; Break-Even Summary", st["h2"]))
    recs = [
        "<b>1. End Blanket Free Night Delivery (Immediate):</b> Restore the <b>Rs. 25 delivery fee</b> on all orders below Rs. 599. At Rs. 61.99 variable CM/order, store break-even drops from <b>47.2 to 37.1 orders/store-night</b> — immediately turning both Bengaluru (45.0) and Mumbai (40.1) profitable.",
        "<b>2. Consolidate Low-Density Night Stores (Days 1–30):</b> Run <b>2 hub dark stores each</b> in Hyderabad and Gurugram instead of 4. This cuts <b>224 store-nights per 8 weeks</b>, saving <b>Rs. 5.15 L</b> in fixed overhead with manageable 15–18 min SLA buffers.",
        "<b>3. Close the Night Refund Gap (Days 15–60):</b> Night refund rate (<b>2.72%</b>) is 50% higher than day (<b>1.81%</b>). Adding double-check packing scans and reviewing top-refunded SKUs recovers ~Rs. 1.3 L GMV per 8-week cycle.",
        "<b>4. Targeted Retention Only:</b> Replace blanket free delivery with threshold-based offers (e.g., Free Delivery on Rs. 599+ baskets) to lift night AOV from Rs. 475 toward daytime's Rs. 575.",
    ]
    for r in recs:
        story.append(Paragraph(f"&bull; {r}", st["body"]))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Zippto Night Owl · India AI Open Round 2 · Live Dashboard &amp; Source Code Included in Repository", st["foot"]))

    doc.build(story)


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    data_dir = base / "data"
    rep_dir = base / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(data_dir / "orders_clean.parquet")
    with open(data_dir / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(data_dir / "analysis_results.json", "r", encoding="utf-8") as f:
        results = json.load(f)

    charts = build_charts(base, results, df)
    build_cfo_memo(rep_dir / "CFO_memo.pdf", results, charts)
    build_analysis_report(rep_dir / "analysis_report.pdf", results, audit, charts)

    # Clean up temporary chart folder inside project output
    import shutil
    shutil.rmtree(base / "_charts", ignore_errors=True)
    print("Generated:", rep_dir / "CFO_memo.pdf", "and", rep_dir / "analysis_report.pdf")

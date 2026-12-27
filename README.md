# Zippto Night Owl — Analytics Dashboard & Business Report

**India AI Open – Round 2 (AccioJob) | Track: Data Analyst (Gen AI) – Build**

An end-to-end data cleaning, unit-economics analysis, A/B experiment evaluation, and interactive Streamlit dashboard investigating Zippto's **00:00–04:00 IST Night Delivery** launch across four Indian cities (Bengaluru, Mumbai, Gurugram, Hyderabad) over 16 weeks (3 Aug – 22 Nov 2026).

## Key Headline Findings
- **Should Zippto keep free night delivery?** **No — restore the ₹25 night delivery fee and consolidate low-volume stores.**
- **Night delivery volume:** **29,343** orders since launch (**16.89%** of all post-launch orders), with **85.72%** customer repeat rate and **80.31%** on-time delivery (vs 66.58% daytime).
- **Profitability gap:** Night delivery generated **−₹21.52 CM/order** (**−₹6.32L total loss**) vs **+₹97.17 CM/order** (**+₹1.40 Cr**) for daytime orders.
- **City divergence:** Hyderabad (**−₹52.14/order**) and Gurugram (**−₹50.65/order**) drive **84%** of the total night loss due to spreading ₹2,300/store-night fixed costs across half the order volume of Bengaluru (**−₹1.77/order**) and Mumbai (**−₹9.41/order**).
- **A/B Experiment trap:** Free delivery lifted night orders per assigned user by **+14.85%** (*z* = 6.39, *p* < 0.0001), **but reduced contribution margin (before store cost) per assigned user by −31.0%** (₹27.82 vs ₹40.30).

## Project Structure
```text
zippto-night-owl/
├── app.py                        # Interactive Streamlit + Plotly dashboard
├── analysis/
│   ├── cleaning.py               # Reproducible raw-to-parquet cleaning pipeline
│   └── analysis.py               # All 12 official business questions + deep dives
├── data/
│   ├── orders_clean.parquet      # Cleaned delivered orders (316,981 rows, 12 MB)
│   ├── cleaning_audit.json       # Audit trail of UTC, dupes, test rows, refunds
│   ├── analysis_results.json     # Pre-computed verified outputs for all 12 questions
│   ├── cost_sheet.json           # Margin, packaging, and night store cost config
│   ├── cost_rider_by_hour.csv    # Hourly rider cost table
│   ├── stores.csv                # Store dimension (night_enabled flag)
│   ├── riders.csv                # Rider dimension
│   └── experiment_assignment.csv # A/B test group assignment (42,000 users)
├── reports/
│   ├── analysis_report.pdf       # Full executive analysis report
│   ├── CFO_memo.pdf              # One-page CFO decision memo
│   └── answers_table.md          # Complete 12-question answer table with queries
├── requirements.txt
├── README.md
└── .gitignore
```

## How to Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Reproducing the Pipeline from Raw Data
Place the original dataset files in a folder and run:
```bash
python analysis/cleaning.py
python analysis/analysis.py
```

## Data Cleaning Summary
- **Raw rows:** 340,249 (`orders.csv`)
- **UTC timestamps standardized to IST:** 102,224 rows (`source_system == 'legacy_pos'`)
- **Duplicate order rows removed:** 3,702 (by `order_id`, keeping `'app'` IST source over `'legacy_pos'`)
- **Test rows removed:** 900 after dedup (917 raw; `is_test == True` / `C_TEST_QA`)
- **City spellings standardized:** 13 raw variants → 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`)
- **Refunds linked:** 10,005 unique negative `-R` rows matched 100% to delivered orders
- **Final clean delivered orders (16 weeks):** **316,981**

# B2B Sales Pipeline Velocity, Stage-Leakage & Quota Attainment Engine

[![CI](https://github.com/PritamPalit-official/b2b-pipeline-velocity-revops-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/PritamPalit-official/b2b-pipeline-velocity-revops-engine/actions/workflows/ci.yml)
![Excel](https://img.shields.io/badge/Excel-OpenPyXL%20%2B%20Power%20Query-217346)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![Streamlit](https://img.shields.io/badge/App-Streamlit-FF4B4B)

**Live Streamlit App:** [https://pritampalit-official-b2b-pipeline-velocity-revops-en-app-s5glf7.streamlit.app/](https://pritampalit-official-b2b-pipeline-velocity-revops-en-app-s5glf7.streamlit.app/)

An analytical **Revenue Operations (RevOps)** and commercial BI engine modeled on the **Maven Analytics CRM Sales Opportunities** schema (`8,800` B2B opportunities). The system decomposes quarterly sales velocity, flags open `Engaging` deals stalled beyond the **75th-percentile cycle benchmark (`>45` days)**, computes rep-level **Forecast Coverage Ratios (`Open Pipeline / Remaining Quota`)**, and compiles an automated multi-tab executive Excel workbook (`excel/Weekly_RevOps_Pipeline_Pack.xlsx`) alongside an interactive **Streamlit** dashboard.

> **Dataset Provenance:** Auto-loads Maven CRM CSVs (`sales_pipeline.csv`, `sales_teams.csv`, `products.csv`) from `data/raw/` when present; otherwise `revopskit/data_loader.py` deterministically simulates `8,800` B2B deals (`seed=42`, `as_of_date = 2024-12-31`).

---

## 1. Pipeline Velocity Decomposition (`$819,425/day`)

Using `Pipeline Velocity = (# Qualified Opps × Avg Deal Value × Win Rate %) / Avg Sales Cycle Days`:

| Segment | Qualified Opps | Avg Deal Value | Win Rate | Avg Sales Cycle | Pipeline Velocity | Coverage Ratio |
| --- | --- | --- | --- | --- | --- | --- |
| **Overall Network** | `8,214` | `$5,739.10` | `62.43%` | `35.92 days` | **`$819,425.38 / day`** | **`2.66x`** (`$9.72M / $3.65M`) |
| **East Region** | `3,027` | `$6,270.58` | `65.82%` | `32.25 days` | **`$387,418.12 / day`** | `3.66x` (`HEALTHY`) |
| **Central Region** | `2,800` | `$5,819.67` | `61.80%` | `36.25 days` | `$277,796.25 / day` | `2.75x` (`WATCH`) |
| **West Region** | `2,387` | `$4,863.37` | `58.78%` | `40.29 days` | **`$169,355.08 / day`** | **`1.87x`** (`UNDER-COVERED`) |

![Pipeline Velocity by Region and Product Tier](images/01_pipeline_velocity_by_region_tier.png)

---

## 2. Stage-to-Stage Leakage & Aging Deal Alerts (`>45d` Benchmark)

* **Funnel Attrition (`8,800` Created → `4,030` Closed Won):** `93.34%` progress past `Prospecting` (`8,214` qualified), `78.59%` of qualified deals reach a closed decision (`6,455`), and `62.43%` of closed deals convert to revenue (`$23,128,565.58` Won vs. `2,425` Closed Lost).
* **Stalled Deal Exposure (`p75 = 45.0 days`):** Out of `1,759` open `Engaging` deals, **`627` deals (`35.65%`)** exceed `45` days—locking **`$3,438,240`** in stalled pipeline, concentrated heavily in **West (`49.54%` stalled, `268` deals)** vs. **East (`24.80%` stalled, `155` deals)**.
* **Forecast Coverage Alert:** **`13` reps** fall below critical coverage thresholds (`2.5x`), driving West's attainment lag (`48.27%` vs. East `72.05%`).

![Stage Leakage Funnel](images/02_stage_leakage_funnel.png)

![Forecast Coverage vs Quota](images/03_forecast_coverage_vs_quota.png)

![Stalled Deals Aging Heatmap](images/04_aging_stalled_deals_heatmap.png)

---

## 3. Automated Excel RevOps Pack & Repository Structure

`excel/Weekly_RevOps_Pipeline_Pack.xlsx` is generated programmatically via `openpyxl` with 4 formatted sheets (`Exec_Pipeline_Velocity`, `Regional_Coverage_Matrix`, `Rep_Coaching_Priorities`, `Stalled_Deals_Alert`), live Excel formulas (`SUMIFS`, `COUNTIFS`, dynamic velocity/coverage & `IF(Age>45, "STALLED", "On-Track")`), and conditional formatting rules paired with [`powerquery/crm_pipeline_etl.m`](powerquery/crm_pipeline_etl.m).

```text
b2b-pipeline-velocity-revops-engine/
├── .github/workflows/ci.yml              # GitHub Actions CI running pytest
├── assets/readout_snapshot.json          # Verified velocity, leakage & coverage snapshot
├── excel/Weekly_RevOps_Pipeline_Pack.xlsx# Automated 4-tab Excel pack with live formulas
├── images/                               # 4 RevOps PNG charts
├── powerquery/crm_pipeline_etl.m         # Power Query (M) CRM ingestion & date typing
├── revopskit/                            # Data loader, metrics engine, OpenPyXL & charts
├── tests/test_revops_engine.py           # 5 unit tests verifying formulas, velocity & coverage
├── app.py                                # Interactive Streamlit RevOps Dashboard
└── requirements.txt
```

---

## 4. Quickstart

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 1. Run RevOps engine, regenerate Excel workbook, PNG charts & JSON snapshot
python -m revopskit.pipeline

# 2. Verify all 5 pytest checks (velocity, leakage, coverage & Excel formulas)
pytest -v

# 3. Launch Interactive Streamlit RevOps Cockpit
streamlit run app.py
```

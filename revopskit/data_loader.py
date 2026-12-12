"""Data loader and deterministic Maven CRM B2B pipeline generator."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from revopskit.config import (
    AS_OF_DATE,
    DATA_RAW_DIR,
    DEFAULT_NUM_OPPS,
    DEFAULT_SEED,
    Q4_START_DATE,
    SERIES_TO_TIER,
)

# Deterministic sales hierarchy (3 regions x 2 managers x 5 agents = 30 agents)
SALES_HIERARCHY = [
    ("East", "Melvin Marxen", ["Anna Snelling", "Cecily Lampkin", "Versie Hillebrand", "Lajuana Vencill", "Moses Frase"]),
    ("East", "Cara Losch", ["Daniell Hammack", "Cassey Cress", "Donn Cantrell", "Reed Clapper", "Garret Kinder"]),
    ("Central", "Dustin Brinkmann", ["Darcel Schlecht", "Marty Freburg", "Niesha Huffines", "Jonathan Berthelot", "Gladys Colclough"]),
    ("Central", "Rocco Neubert", ["Kary Hendrixson", "Violet Mclelland", "Wilburn Farren", "Boris Faz", "Corliss Cosme"]),
    ("West", "Summer Sewald", ["James Ascencio", "Hayden Neloms", "Markita Hansen", "Maureen Marcano", "Vicki Laflamme"]),
    ("West", "Celia Rouche", ["Kami Bickford", "Elease Gluck", "Rosalina Dieter", "Zane Levy", "Shawnna Gries"]),
]

PRODUCTS_CATALOG = [
    ("GTK 500", "GTK", "Enterprise", 18500.0),
    ("GTK Pro", "GTK", "Enterprise", 12400.0),
    ("GTX Plus Pro", "GTX", "Mid-Market", 6200.0),
    ("GTX Pro", "GTX", "Mid-Market", 4820.0),
    ("GTX Basic", "GTX", "Mid-Market", 3200.0),
    ("MG Advanced", "MG", "Core", 2650.0),
    ("MG Special", "MG", "Core", 1450.0),
]

ACCOUNT_PREFIXES = [
    "Acme", "Apex", "Beacon", "Crestview", "DataCore", "Evergreen", "FinEdge", "GlobalTech",
    "Harbor", "Innovate", "Kestrel", "Lumen", "Meridian", "NorthStar", "Optima", "Pinnacle",
    "Quantum", "Redwood", "Stratos", "Summit", "Titan", "Unified", "Vertex", "Zenith",
]
ACCOUNT_SUFFIXES = ["Corp", "Systems", "Solutions", "Industries", "Group", "Labs", "Holdings", "Partners"]


def _build_teams_df() -> pd.DataFrame:
    rows = []
    for region, manager, agents in SALES_HIERARCHY:
        for agent in agents:
            rows.append({
                "sales_agent": agent,
                "manager": manager,
                "regional_office": region,
            })
    return pd.DataFrame(rows)


def _build_products_df() -> pd.DataFrame:
    return pd.DataFrame(
        PRODUCTS_CATALOG,
        columns=["product", "series", "product_tier", "sales_price"],
    )


def _calibrate_cycle_days_p75(raw_days: np.ndarray, target_p75: int = 45) -> np.ndarray:
    """Scale integer closed cycle days so the 75th percentile equals target_p75 exactly."""
    current_p75 = float(np.percentile(raw_days, 75))
    if current_p75 <= 0:
        return np.clip(raw_days, 3, 120).astype(int)
    scaled = np.rint(raw_days * (target_p75 / current_p75)).astype(int)
    scaled = np.clip(scaled, 3, 140)
    # Fine-tune exact 75th percentile if rounding shifted by +/-1 day
    p75_now = float(np.percentile(scaled, 75))
    if abs(p75_now - target_p75) >= 0.5:
        delta = int(round(target_p75 - p75_now))
        scaled = np.clip(scaled + delta, 3, 140)
    return scaled


def generate_synthetic_crm_data(
    num_opps: int = DEFAULT_NUM_OPPS,
    seed: int = DEFAULT_SEED,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    """Deterministically generate Maven CRM opportunities, teams, products, and Q4 quotas."""
    rng = np.random.default_rng(seed)
    teams_df = _build_teams_df()
    products_df = _build_products_df()

    accounts = [
        f"{p} {s}"
        for p in ACCOUNT_PREFIXES
        for s in ACCOUNT_SUFFIXES
    ]

    # Regional opportunity mix and performance profiles
    region_weights = {"East": 0.36, "Central": 0.34, "West": 0.30}
    agents_by_region = {
        r: teams_df.loc[teams_df["regional_office"] == r, "sales_agent"].tolist()
        for r in ["East", "Central", "West"]
    }

    region_choices = rng.choice(
        ["East", "Central", "West"],
        size=num_opps,
        p=[region_weights["East"], region_weights["Central"], region_weights["West"]],
    )
    sales_agents = np.array([rng.choice(agents_by_region[r]) for r in region_choices])

    # Product tier probabilities vary slightly by region
    tier_probs_by_region = {
        "East": [0.22, 0.48, 0.30],     # Stronger Enterprise mix
        "Central": [0.16, 0.50, 0.34],
        "West": [0.12, 0.46, 0.42],     # Higher Core / lower Enterprise mix
    }
    prod_indices_by_tier = {
        "Enterprise": [0, 1],
        "Mid-Market": [2, 3, 4],
        "Core": [5, 6],
    }
    tiers_list = ["Enterprise", "Mid-Market", "Core"]
    chosen_products = []
    for r in region_choices:
        t = rng.choice(tiers_list, p=tier_probs_by_region[r])
        p_idx = rng.choice(prod_indices_by_tier[t])
        chosen_products.append(PRODUCTS_CATALOG[p_idx])

    prod_names = np.array([p[0] for p in chosen_products])
    prod_series = np.array([p[1] for p in chosen_products])
    prod_tiers = np.array([p[2] for p in chosen_products])
    prod_prices = np.array([p[3] for p in chosen_products], dtype=float)

    # Stage probabilities vary by region so leakage and win rates differentiate clearly
    stage_probs_by_region = {
        # [Prospecting, Engaging, Won, Lost]
        "East": [0.055, 0.195, 0.495, 0.255],
        "Central": [0.065, 0.195, 0.460, 0.280],
        "West": [0.085, 0.205, 0.405, 0.305],
    }
    stages = np.array([
        rng.choice(["Prospecting", "Engaging", "Won", "Lost"], p=stage_probs_by_region[r])
        for r in region_choices
    ])

    as_of_ts = pd.Timestamp(AS_OF_DATE)
    year_start = pd.Timestamp("2024-01-01")
    total_days = (as_of_ts - year_start).days

    engage_dates = np.full(num_opps, np.datetime64("NaT"), dtype="datetime64[ns]")
    close_dates = np.full(num_opps, np.datetime64("NaT"), dtype="datetime64[ns]")
    close_values = np.full(num_opps, np.nan, dtype=float)

    # Assign engage dates for Qualified stages (Engaging, Won, Lost)
    qualified_mask = stages != "Prospecting"
    engaging_mask = stages == "Engaging"
    closed_mask = (stages == "Won") | (stages == "Lost")
    won_mask = stages == "Won"
    lost_mask = stages == "Lost"

    # Closed deals engaged across Jan..Nov 2024 so cycles complete cleanly in 2024
    closed_indices = np.where(closed_mask)[0]
    closed_engage_offsets = rng.integers(0, total_days - 45, size=len(closed_indices))
    for idx, off in zip(closed_indices, closed_engage_offsets):
        engage_dates[idx] = np.datetime64(year_start + pd.Timedelta(days=int(off)))

    # Cycle duration for closed deals: lognormal base adjusted by region & tier, calibrated to p75 == 45 days
    raw_cycle = rng.lognormal(mean=3.35, sigma=0.52, size=len(closed_indices))
    region_cycle_mult = np.where(
        region_choices[closed_indices] == "East",
        0.88,
        np.where(region_choices[closed_indices] == "Central", 1.00, 1.15),
    )
    tier_cycle_mult = np.where(
        prod_tiers[closed_indices] == "Enterprise",
        1.18,
        np.where(prod_tiers[closed_indices] == "Mid-Market", 1.00, 0.86),
    )
    calibrated_cycles = _calibrate_cycle_days_p75(
        raw_cycle * region_cycle_mult * tier_cycle_mult,
        target_p75=45,
    )

    for pos, idx in enumerate(closed_indices):
        c_days = int(calibrated_cycles[pos])
        c_date = pd.Timestamp(engage_dates[idx]) + pd.Timedelta(days=c_days)
        if c_date > as_of_ts:
            c_date = as_of_ts - pd.Timedelta(days=int(rng.integers(0, 3)))
            # keep engage date consistent
            engage_dates[idx] = np.datetime64(c_date - pd.Timedelta(days=c_days))
        close_dates[idx] = np.datetime64(c_date)

    # Re-verify closed_cycles p75 after clamping to year bounds
    # Won deal close values (with realistic discounting/upsell +/-15%)
    won_indices = np.where(won_mask)[0]
    value_mult = rng.uniform(0.88, 1.16, size=len(won_indices))
    close_values[won_indices] = np.round(prod_prices[won_indices] * value_mult, 2)
    close_values[lost_mask] = 0.0

    # Open Engaging deals: mixture of fresh Q4 deals (<=45 days) and stalled aged deals (>45 days)
    engaging_indices = np.where(engaging_mask)[0]
    stalled_prob_by_region = {"East": 0.24, "Central": 0.34, "West": 0.46}
    for idx in engaging_indices:
        r = region_choices[idx]
        if rng.random() < stalled_prob_by_region[r]:
            age = int(rng.integers(46, 118))
        else:
            age = int(rng.integers(3, 45))
        engage_dates[idx] = np.datetime64(as_of_ts - pd.Timedelta(days=age))

    opp_ids = [f"OPP-{i+1:05d}" for i in range(num_opps)]
    chosen_accounts = rng.choice(accounts, size=num_opps)

    pipeline_df = pd.DataFrame({
        "opportunity_id": opp_ids,
        "sales_agent": sales_agents,
        "product": prod_names,
        "account": chosen_accounts,
        "deal_stage": stages,
        "engage_date": pd.to_datetime(engage_dates),
        "close_date": pd.to_datetime(close_dates),
        "close_value": close_values,
        "series": prod_series,
        "product_tier": prod_tiers,
        "sales_price": prod_prices,
    })
    pipeline_df = pipeline_df.merge(teams_df, on="sales_agent", how="left")

    # Build Q4 quarterly quotas per agent based on Q4 won revenue + coverage profile by region
    q4_start_ts = pd.Timestamp(Q4_START_DATE)
    q4_won = (
        pipeline_df.loc[
            (pipeline_df["deal_stage"] == "Won") & (pipeline_df["close_date"] >= q4_start_ts)
        ]
        .groupby("sales_agent")["close_value"]
        .sum()
    )
    open_pipe = (
        pipeline_df.loc[pipeline_df["deal_stage"] == "Engaging"]
        .groupby("sales_agent")["sales_price"]
        .sum()
    )

    # Calibrate quarterly quotas so:
    # East ~3.4x+ coverage (healthy), Central ~2.7x (watch), West ~1.9x (under-covered)
    target_cov_by_region = {"East": 3.65, "Central": 2.75, "West": 1.90}
    quota_rows = []
    for _, row in teams_df.iterrows():
        agent = row["sales_agent"]
        region = row["regional_office"]
        agent_q4_won = float(q4_won.get(agent, 0.0))
        agent_open = float(open_pipe.get(agent, 0.0))
        # Add realistic rep-level variance around regional coverage profile
        rep_jitter = float(rng.uniform(0.84, 1.18))
        desired_rem_quota = max(35000.0, (agent_open / target_cov_by_region[region]) * rep_jitter)
        quarterly_quota = round((agent_q4_won + desired_rem_quota) / 1000.0) * 1000.0
        quota_rows.append({
            "sales_agent": agent,
            "manager": row["manager"],
            "regional_office": region,
            "quarter": "2024-Q4",
            "quarterly_quota": float(quarterly_quota),
        })
    quotas_df = pd.DataFrame(quota_rows)

    return pipeline_df, teams_df, products_df, quotas_df, "synthetic_maven_crm_seed42"


def load_crm_data(
    raw_dir: Path | None = None,
    num_opps: int = DEFAULT_NUM_OPPS,
    seed: int = DEFAULT_SEED,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    """Load Kaggle Maven CRM CSVs from data/raw/ if present, else generate deterministic data."""
    target_dir = Path(raw_dir) if raw_dir is not None else DATA_RAW_DIR
    pipe_csv = target_dir / "sales_pipeline.csv"
    teams_csv = target_dir / "sales_teams.csv"
    products_csv = target_dir / "products.csv"
    quotas_csv = target_dir / "quarterly_quotas.csv"

    if pipe_csv.exists() and teams_csv.exists() and products_csv.exists():
        pipeline_df = pd.read_csv(pipe_csv)
        teams_df = pd.read_csv(teams_csv)
        products_df = pd.read_csv(products_csv)

        # Standardize product tier mapping
        if "product_tier" not in products_df.columns:
            products_df["product_tier"] = (
                products_df["series"].map(SERIES_TO_TIER).fillna("Mid-Market")
            )
        pipeline_df["engage_date"] = pd.to_datetime(pipeline_df["engage_date"], errors="coerce")
        pipeline_df["close_date"] = pd.to_datetime(pipeline_df["close_date"], errors="coerce")
        pipeline_df["close_value"] = pd.to_numeric(pipeline_df["close_value"], errors="coerce")

        # Normalize product name mismatches if raw Kaggle data has GTXPro vs GTX Pro
        if "product" in pipeline_df.columns and "product" in products_df.columns:
            known_products = set(products_df["product"])
            pipeline_df["product"] = pipeline_df["product"].replace({"GTXPro": "GTX Pro"})
            pipeline_df = pipeline_df.merge(
                products_df[["product", "series", "product_tier", "sales_price"]],
                on="product",
                how="left",
            )
        pipeline_df = pipeline_df.merge(teams_df, on="sales_agent", how="left")
        pipeline_df["sales_price"] = pipeline_df["sales_price"].fillna(
            pipeline_df["close_value"].median()
        )
        pipeline_df["product_tier"] = pipeline_df["product_tier"].fillna("Mid-Market")
        pipeline_df["regional_office"] = pipeline_df["regional_office"].fillna("Central")
        pipeline_df["manager"] = pipeline_df["manager"].fillna("Unassigned")

        if quotas_csv.exists():
            quotas_df = pd.read_csv(quotas_csv)
        else:
            # Derive deterministic quarterly quotas aligned to latest quarter in CSV
            max_date = pipeline_df["close_date"].dropna().max()
            if pd.isna(max_date):
                max_date = pd.Timestamp(AS_OF_DATE)
            q_start = max_date.to_period("Q").start_time
            q_label = str(max_date.to_period("Q"))
            q_won = (
                pipeline_df.loc[
                    (pipeline_df["deal_stage"] == "Won") & (pipeline_df["close_date"] >= q_start)
                ]
                .groupby("sales_agent")["close_value"]
                .sum()
            )
            open_p = (
                pipeline_df.loc[pipeline_df["deal_stage"] == "Engaging"]
                .groupby("sales_agent")["sales_price"]
                .sum()
            )
            rng = np.random.default_rng(seed)
            quota_rows = []
            for _, row in teams_df.iterrows():
                ag = row["sales_agent"]
                won_v = float(q_won.get(ag, 0.0))
                open_v = float(open_p.get(ag, 0.0))
                rem_q = max(25000.0, (open_v / 3.0) * float(rng.uniform(0.85, 1.20)))
                quota_rows.append({
                    "sales_agent": ag,
                    "manager": row["manager"],
                    "regional_office": row["regional_office"],
                    "quarter": q_label,
                    "quarterly_quota": round((won_v + rem_q) / 1000.0) * 1000.0,
                })
            quotas_df = pd.DataFrame(quota_rows)

        return pipeline_df, teams_df, products_df, quotas_df, "kaggle_maven_crm_csv"

    return generate_synthetic_crm_data(num_opps=num_opps, seed=seed)

"""Core RevOps calculations: Pipeline Velocity, Stage-Leakage, Aging, and Quota Coverage."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from revopskit.config import (
    AS_OF_DATE,
    CLOSED_STAGES,
    COVERAGE_CRITICAL_THRESHOLD,
    COVERAGE_HEALTHY_THRESHOLD,
    Q4_START_DATE,
    QUALIFIED_STAGES,
    REGIONS,
    STALLED_AGE_THRESHOLD_DAYS,
)


def enrich_pipeline_df(
    pipeline_df: pd.DataFrame,
    as_of_date: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Add cycle duration, open deal age, and qualified/closed flags."""
    df = pipeline_df.copy()
    df["engage_date"] = pd.to_datetime(df["engage_date"], errors="coerce")
    df["close_date"] = pd.to_datetime(df["close_date"], errors="coerce")

    if as_of_date is None:
        max_close = df["close_date"].dropna().max()
        max_engage = df["engage_date"].dropna().max()
        candidates = [d for d in [max_close, max_engage] if pd.notna(d)]
        ref_date = max(candidates) if candidates else pd.Timestamp(AS_OF_DATE)
    else:
        ref_date = pd.Timestamp(as_of_date)

    df["as_of_date"] = ref_date
    df["is_qualified"] = df["deal_stage"].isin(QUALIFIED_STAGES)
    df["is_closed"] = df["deal_stage"].isin(CLOSED_STAGES)
    df["is_won"] = df["deal_stage"] == "Won"
    df["is_lost"] = df["deal_stage"] == "Lost"
    df["is_engaging"] = df["deal_stage"] == "Engaging"
    df["is_prospecting"] = df["deal_stage"] == "Prospecting"

    cycle_days = (df["close_date"] - df["engage_date"]).dt.days
    df["cycle_days"] = np.where(df["is_closed"], np.maximum(cycle_days.fillna(1), 1), np.nan)

    open_age = (ref_date - df["engage_date"]).dt.days
    df["open_age_days"] = np.where(df["is_engaging"], np.maximum(open_age.fillna(0), 0), np.nan)
    return df


def _aggregate_velocity_group(grp: pd.DataFrame) -> Dict[str, Any]:
    total_opps = int(len(grp))
    prospecting_opps = int(grp["is_prospecting"].sum())
    engaging_opps = int(grp["is_engaging"].sum())
    won_opps = int(grp["is_won"].sum())
    lost_opps = int(grp["is_lost"].sum())
    qualified_opps = int(grp["is_qualified"].sum())
    closed_opps = int(grp["is_closed"].sum())

    won_revenue = float(grp.loc[grp["is_won"], "close_value"].sum())
    closed_cycle_days_sum = float(grp.loc[grp["is_closed"], "cycle_days"].sum())

    avg_deal_value = won_revenue / won_opps if won_opps > 0 else 0.0
    win_rate = won_opps / closed_opps if closed_opps > 0 else 0.0
    avg_cycle_days = closed_cycle_days_sum / closed_opps if closed_opps > 0 else 0.0
    pipeline_velocity = (
        (qualified_opps * avg_deal_value * win_rate) / avg_cycle_days
        if avg_cycle_days > 0
        else 0.0
    )

    return {
        "total_opps": total_opps,
        "prospecting_opps": prospecting_opps,
        "engaging_opps": engaging_opps,
        "won_opps": won_opps,
        "lost_opps": lost_opps,
        "qualified_opps": qualified_opps,
        "closed_opps": closed_opps,
        "won_revenue": round(won_revenue, 2),
        "closed_cycle_days_sum": round(closed_cycle_days_sum, 2),
        "avg_deal_value": round(avg_deal_value, 2),
        "win_rate": round(win_rate, 6),
        "avg_sales_cycle_days": round(avg_cycle_days, 2),
        "pipeline_velocity": round(pipeline_velocity, 2),
    }


def compute_velocity_by_dimension(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Compute Pipeline Velocity (# Qualified Opps * Avg Deal Value * Win Rate) / Avg Cycle Days."""
    rows = []
    for key, grp in df.groupby(group_col, sort=False):
        metrics = _aggregate_velocity_group(grp)
        metrics[group_col] = key
        rows.append(metrics)
    out = pd.DataFrame(rows)
    if group_col == "regional_office":
        order = {r: i for i, r in enumerate(REGIONS)}
        out["_ord"] = out[group_col].map(order).fillna(99)
        out = out.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)
    else:
        out = out.sort_values("pipeline_velocity", ascending=False).reset_index(drop=True)
    return out


def compute_stage_leakage(
    df: pd.DataFrame,
    stalled_threshold_days: int = STALLED_AGE_THRESHOLD_DAYS,
) -> pd.DataFrame:
    """Compute stage-to-stage progression, conversion, and leakage across the B2B funnel."""
    total_count = int(len(df))
    prospecting_count = int(df["is_prospecting"].sum())
    engaging_count = int(df["is_engaging"].sum())
    won_count = int(df["is_won"].sum())
    lost_count = int(df["is_lost"].sum())
    qualified_count = engaging_count + won_count + lost_count
    closed_count = won_count + lost_count

    stalled_engaging = int(
        ((df["is_engaging"]) & (df["open_age_days"] > stalled_threshold_days)).sum()
    )

    total_val = float(
        np.where(df["is_won"], df["close_value"].fillna(df["sales_price"]), df["sales_price"]).sum()
    )
    qualified_mask = df["is_qualified"]
    qualified_val = float(
        np.where(
            df.loc[qualified_mask, "is_won"],
            df.loc[qualified_mask, "close_value"].fillna(df.loc[qualified_mask, "sales_price"]),
            df.loc[qualified_mask, "sales_price"],
        ).sum()
    )
    closed_mask = df["is_closed"]
    closed_val = float(
        np.where(
            df.loc[closed_mask, "is_won"],
            df.loc[closed_mask, "close_value"].fillna(df.loc[closed_mask, "sales_price"]),
            df.loc[closed_mask, "sales_price"],
        ).sum()
    )
    won_val = float(df.loc[df["is_won"], "close_value"].sum())

    stages = [
        {
            "funnel_step": "1. Total Opportunities Created",
            "deal_count": total_count,
            "pipeline_value": round(total_val, 2),
            "pct_of_total": 1.0 if total_count else 0.0,
            "step_conversion": 1.0 if total_count else 0.0,
            "leakage_count": 0,
            "leakage_pct": 0.0,
            "leakage_note": "Top-of-funnel CRM intake",
        },
        {
            "funnel_step": "2. Qualified (Engaging + Closed)",
            "deal_count": qualified_count,
            "pipeline_value": round(qualified_val, 2),
            "pct_of_total": qualified_count / total_count if total_count else 0.0,
            "step_conversion": qualified_count / total_count if total_count else 0.0,
            "leakage_count": prospecting_count,
            "leakage_pct": prospecting_count / total_count if total_count else 0.0,
            "leakage_note": f"{prospecting_count} unengaged Prospecting opps",
        },
        {
            "funnel_step": "3. Progressed to Closed Decision",
            "deal_count": closed_count,
            "pipeline_value": round(closed_val, 2),
            "pct_of_total": closed_count / total_count if total_count else 0.0,
            "step_conversion": closed_count / qualified_count if qualified_count else 0.0,
            "leakage_count": engaging_count,
            "leakage_pct": engaging_count / qualified_count if qualified_count else 0.0,
            "leakage_note": f"{engaging_count} active Engaging ({stalled_engaging} stalled >{stalled_threshold_days}d)",
        },
        {
            "funnel_step": "4. Closed Won Revenue",
            "deal_count": won_count,
            "pipeline_value": round(won_val, 2),
            "pct_of_total": won_count / total_count if total_count else 0.0,
            "step_conversion": won_count / closed_count if closed_count else 0.0,
            "leakage_count": lost_count,
            "leakage_pct": lost_count / closed_count if closed_count else 0.0,
            "leakage_note": f"{lost_count} Closed Lost deals",
        },
    ]
    return pd.DataFrame(stages)


def compute_open_deals_aging(
    df: pd.DataFrame,
    stalled_threshold_days: int = STALLED_AGE_THRESHOLD_DAYS,
) -> pd.DataFrame:
    """Return open Engaging deals with age buckets and STALLED (>45d) alerts."""
    open_df = df.loc[df["is_engaging"]].copy()
    open_df["deal_age_days"] = open_df["open_age_days"].astype(int)
    open_df["pipeline_value"] = open_df["sales_price"].astype(float).round(2)
    open_df["is_stalled"] = open_df["deal_age_days"] > stalled_threshold_days
    open_df["aging_status"] = np.where(open_df["is_stalled"], "STALLED", "On-Track")

    bins = [-1, 15, 30, 45, 60, 90, 10000]
    labels = ["0-15d", "16-30d", "31-45d", "46-60d", "61-90d", "90+d"]
    open_df["aging_bucket"] = pd.cut(open_df["deal_age_days"], bins=bins, labels=labels).astype(str)

    def _action(age: int) -> str:
        if age > 75:
            return "Executive Sponsor Escalation / Close-Out Audit"
        if age > stalled_threshold_days:
            return "Manager Deal Review & Mutual Action Plan"
        return "Standard Cadence"

    open_df["recommended_action"] = open_df["deal_age_days"].apply(_action)
    cols = [
        "opportunity_id",
        "sales_agent",
        "manager",
        "regional_office",
        "product",
        "product_tier",
        "account",
        "engage_date",
        "pipeline_value",
        "deal_age_days",
        "aging_bucket",
        "is_stalled",
        "aging_status",
        "recommended_action",
    ]
    return (
        open_df[cols]
        .sort_values(["deal_age_days", "pipeline_value"], ascending=[False, False])
        .reset_index(drop=True)
    )


def _assign_coaching_priority(coverage: float, stalled_count: int, win_rate: float) -> str:
    if coverage < COVERAGE_CRITICAL_THRESHOLD and stalled_count >= 5:
        return "CRITICAL: Coverage + Stalled"
    if coverage < COVERAGE_CRITICAL_THRESHOLD:
        return "HIGH: Pipeline Coverage"
    if stalled_count >= 8:
        return "HIGH: Deal Aging"
    if win_rate < 0.55:
        return "MEDIUM: Win Rate Coaching"
    return "ON-TRACK"


def compute_rep_coverage_table(
    df: pd.DataFrame,
    quotas_df: pd.DataFrame,
    open_deals_df: pd.DataFrame,
    q_start_date: str | pd.Timestamp = Q4_START_DATE,
) -> pd.DataFrame:
    """Compute rep-level Velocity, Quota Attainment, Forecast Coverage Ratio, and Coaching Priority."""
    q_start_ts = pd.Timestamp(q_start_date)
    # If dataset closes before q_start_ts (e.g. external Kaggle CSV), align to latest quarter in df
    max_close = df["close_date"].dropna().max()
    if pd.notna(max_close) and max_close < q_start_ts:
        q_start_ts = max_close.to_period("Q").start_time

    rep_vel = compute_velocity_by_dimension(df, "sales_agent")
    rep_meta = quotas_df[["sales_agent", "manager", "regional_office", "quarterly_quota"]].drop_duplicates(
        subset=["sales_agent"]
    )

    q4_won = (
        df.loc[(df["is_won"]) & (df["close_date"] >= q_start_ts)]
        .groupby("sales_agent")["close_value"]
        .sum()
        .rename("q4_won_revenue")
    )
    open_summary = (
        open_deals_df.groupby("sales_agent")
        .agg(
            open_pipeline=("pipeline_value", "sum"),
            stalled_opps=("is_stalled", "sum"),
            stalled_pipeline_value=("pipeline_value", lambda s: float(s[open_deals_df.loc[s.index, "is_stalled"]].sum())),
        )
    )

    merged = rep_meta.merge(rep_vel, on="sales_agent", how="left")
    merged = merged.merge(q4_won, on="sales_agent", how="left")
    merged = merged.merge(open_summary, on="sales_agent", how="left")

    fill_zero_cols = [
        "total_opps", "prospecting_opps", "engaging_opps", "won_opps", "lost_opps",
        "qualified_opps", "closed_opps", "won_revenue", "closed_cycle_days_sum",
        "avg_deal_value", "win_rate", "avg_sales_cycle_days", "pipeline_velocity",
        "q4_won_revenue", "open_pipeline", "stalled_opps", "stalled_pipeline_value",
    ]
    for c in fill_zero_cols:
        merged[c] = merged[c].fillna(0)

    merged["stalled_opps"] = merged["stalled_opps"].astype(int)
    merged["remaining_quota"] = np.maximum(0.0, merged["quarterly_quota"] - merged["q4_won_revenue"])
    merged["quota_attainment"] = np.where(
        merged["quarterly_quota"] > 0,
        merged["q4_won_revenue"] / merged["quarterly_quota"],
        0.0,
    )
    merged["forecast_coverage_ratio"] = np.where(
        merged["remaining_quota"] > 0,
        merged["open_pipeline"] / merged["remaining_quota"],
        9.99,
    )
    merged["coaching_priority"] = [
        _assign_coaching_priority(float(cov), int(st), float(wr))
        for cov, st, wr in zip(
            merged["forecast_coverage_ratio"],
            merged["stalled_opps"],
            merged["win_rate"],
        )
    ]

    return merged.sort_values(
        ["forecast_coverage_ratio", "stalled_opps"],
        ascending=[True, False],
    ).reset_index(drop=True)


def compute_group_coverage(
    rep_df: pd.DataFrame,
    group_col: str,
) -> pd.DataFrame:
    """Aggregate rep coverage and velocity metrics by region or manager."""
    rows = []
    for key, grp in rep_df.groupby(group_col, sort=False):
        q_opps = int(grp["qualified_opps"].sum())
        won_opps = int(grp["won_opps"].sum())
        closed_opps = int(grp["closed_opps"].sum())
        won_rev = float(grp["won_revenue"].sum())
        cycle_sum = float(grp["closed_cycle_days_sum"].sum())

        avg_deal = won_rev / won_opps if won_opps > 0 else 0.0
        win_rate = won_opps / closed_opps if closed_opps > 0 else 0.0
        avg_cycle = cycle_sum / closed_opps if closed_opps > 0 else 0.0
        velocity = (q_opps * avg_deal * win_rate) / avg_cycle if avg_cycle > 0 else 0.0

        quota = float(grp["quarterly_quota"].sum())
        q4_won = float(grp["q4_won_revenue"].sum())
        rem_quota = float(grp["remaining_quota"].sum())
        open_pipe = float(grp["open_pipeline"].sum())
        stalled_opps = int(grp["stalled_opps"].sum())
        stalled_val = float(grp["stalled_pipeline_value"].sum())
        engaging_opps = int(grp["engaging_opps"].sum())

        coverage = open_pipe / rem_quota if rem_quota > 0 else 9.99
        attainment = q4_won / quota if quota > 0 else 0.0
        if coverage < COVERAGE_CRITICAL_THRESHOLD:
            cov_status = "UNDER-COVERED"
        elif coverage < COVERAGE_HEALTHY_THRESHOLD:
            cov_status = "WATCH"
        else:
            cov_status = "HEALTHY"

        row: Dict[str, Any] = {
            group_col: key,
            "rep_count": int(len(grp)),
            "qualified_opps": q_opps,
            "engaging_opps": engaging_opps,
            "stalled_opps": stalled_opps,
            "stalled_pct": round(stalled_opps / engaging_opps, 4) if engaging_opps > 0 else 0.0,
            "stalled_pipeline_value": round(stalled_val, 2),
            "avg_deal_value": round(avg_deal, 2),
            "win_rate": round(win_rate, 6),
            "avg_sales_cycle_days": round(avg_cycle, 2),
            "pipeline_velocity": round(velocity, 2),
            "quarterly_quota": round(quota, 2),
            "q4_won_revenue": round(q4_won, 2),
            "remaining_quota": round(rem_quota, 2),
            "quota_attainment": round(attainment, 4),
            "open_pipeline": round(open_pipe, 2),
            "forecast_coverage_ratio": round(coverage, 4),
            "coverage_status": cov_status,
        }
        if group_col == "manager":
            row["regional_office"] = str(grp["regional_office"].iloc[0])
        rows.append(row)

    out = pd.DataFrame(rows)
    if group_col == "regional_office":
        order = {r: i for i, r in enumerate(REGIONS)}
        out["_ord"] = out[group_col].map(order).fillna(99)
        out = out.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)
    else:
        out = out.sort_values("forecast_coverage_ratio", ascending=True).reset_index(drop=True)
    return out


def run_revops_analytics(
    pipeline_df: pd.DataFrame,
    quotas_df: pd.DataFrame,
    data_source: str = "synthetic_maven_crm_seed42",
    stalled_threshold_days: int = STALLED_AGE_THRESHOLD_DAYS,
) -> Dict[str, Any]:
    """Run the full B2B Pipeline Velocity, Stage-Leakage, and Quota Coverage engine."""
    df = enrich_pipeline_df(pipeline_df)
    closed_cycles = df.loc[df["is_closed"], "cycle_days"].dropna()
    p75_cycle_days = float(np.percentile(closed_cycles, 75)) if len(closed_cycles) else float(stalled_threshold_days)

    overall_kpis = _aggregate_velocity_group(df)
    velocity_by_region = compute_velocity_by_dimension(df, "regional_office")
    velocity_by_manager = compute_velocity_by_dimension(df, "manager")
    velocity_by_tier = compute_velocity_by_dimension(df, "product_tier")
    stage_leakage = compute_stage_leakage(df, stalled_threshold_days=stalled_threshold_days)
    open_deals = compute_open_deals_aging(df, stalled_threshold_days=stalled_threshold_days)
    rep_coverage = compute_rep_coverage_table(df, quotas_df, open_deals)
    regional_coverage = compute_group_coverage(rep_coverage, "regional_office")
    manager_coverage = compute_group_coverage(rep_coverage, "manager")

    total_quota = float(rep_coverage["quarterly_quota"].sum())
    total_q4_won = float(rep_coverage["q4_won_revenue"].sum())
    total_remaining_quota = float(rep_coverage["remaining_quota"].sum())
    total_open_pipeline = float(rep_coverage["open_pipeline"].sum())
    total_stalled_opps = int(open_deals["is_stalled"].sum())
    total_stalled_value = float(open_deals.loc[open_deals["is_stalled"], "pipeline_value"].sum())
    overall_coverage = total_open_pipeline / total_remaining_quota if total_remaining_quota > 0 else 9.99
    overall_attainment = total_q4_won / total_quota if total_quota > 0 else 0.0

    overall_kpis.update({
        "data_source": data_source,
        "as_of_date": str(df["as_of_date"].iloc[0].date()),
        "p75_closed_cycle_days": round(p75_cycle_days, 2),
        "stalled_threshold_days": stalled_threshold_days,
        "stalled_opps_count": total_stalled_opps,
        "stalled_pct_of_open": round(
            total_stalled_opps / len(open_deals) if len(open_deals) > 0 else 0.0,
            4,
        ),
        "stalled_pipeline_value": round(total_stalled_value, 2),
        "quarterly_quota_total": round(total_quota, 2),
        "q4_won_revenue_total": round(total_q4_won, 2),
        "remaining_quota_total": round(total_remaining_quota, 2),
        "open_pipeline_total": round(total_open_pipeline, 2),
        "overall_quota_attainment": round(overall_attainment, 4),
        "overall_forecast_coverage": round(overall_coverage, 4),
        "under_covered_reps_count": int(
            (rep_coverage["forecast_coverage_ratio"] < COVERAGE_CRITICAL_THRESHOLD).sum()
        ),
        "critical_priority_reps_count": int(
            rep_coverage["coaching_priority"].str.startswith("CRITICAL").sum()
        ),
    })

    return {
        "enriched_df": df,
        "overall_kpis": overall_kpis,
        "velocity_by_region": velocity_by_region,
        "velocity_by_manager": velocity_by_manager,
        "velocity_by_tier": velocity_by_tier,
        "stage_leakage": stage_leakage,
        "open_deals": open_deals,
        "rep_coverage": rep_coverage,
        "regional_coverage": regional_coverage,
        "manager_coverage": manager_coverage,
    }

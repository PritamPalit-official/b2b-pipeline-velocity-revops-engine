"""Publication-grade Matplotlib/Seaborn executive visualizations for RevOps readouts."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from revopskit.config import COVERAGE_CRITICAL_THRESHOLD, COVERAGE_HEALTHY_THRESHOLD, IMAGES_DIR, STALLED_AGE_THRESHOLD_DAYS

NAVY = "#1B365D"
BLUE = "#2B6CB0"
TEAL = "#0D9488"
AMBER = "#D97706"
RED = "#C53030"
SLATE = "#475569"
LIGHT_BG = "#F8FAFC"


def _set_style() -> None:
    plt.rcParams.update({
        "text.parse_math": False,
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.facecolor": "#FFFFFF",
        "figure.facecolor": "#FFFFFF",
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.alpha": 0.7,
    })


def generate_all_charts(
    analytics: Dict[str, Any],
    output_dir: Path | None = None,
) -> List[Path]:
    """Render all 4 RevOps PNG charts into images/ and return their paths."""
    _set_style()
    target_dir = Path(output_dir) if output_dir is not None else IMAGES_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    paths = [
        _chart_velocity_region_tier(analytics, target_dir / "01_pipeline_velocity_by_region_tier.png"),
        _chart_stage_leakage_funnel(analytics, target_dir / "02_stage_leakage_funnel.png"),
        _chart_forecast_coverage(analytics, target_dir / "03_forecast_coverage_vs_quota.png"),
        _chart_aging_heatmap(analytics, target_dir / "04_aging_stalled_deals_heatmap.png"),
    ]
    return paths


def _chart_velocity_region_tier(analytics: Dict[str, Any], out_path: Path) -> Path:
    reg_df = analytics["velocity_by_region"].copy()
    tier_df = analytics["velocity_by_tier"].copy()
    kpis = analytics["overall_kpis"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4), constrained_layout=True)
    fig.suptitle(
        f"B2B Pipeline Velocity ($/Day) by Region & Product Tier — Portfolio Avg: ${kpis['pipeline_velocity']:,.0f}/day",
        fontsize=13.5,
        fontweight="bold",
        color=NAVY,
    )

    # Panel 1: Region Velocity
    colors_reg = [NAVY if v == reg_df["pipeline_velocity"].max() else BLUE for v in reg_df["pipeline_velocity"]]
    bars1 = ax1.bar(reg_df["regional_office"], reg_df["pipeline_velocity"], color=colors_reg, width=0.52, zorder=3)
    ax1.set_title("Regional Pipeline Velocity ($/day)", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax1.set_ylabel("Pipeline Velocity ($ / day)", fontsize=10, color=SLATE)
    ax1.set_ylim(0, reg_df["pipeline_velocity"].max() * 1.28)
    ax1.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x/1000:,.0f}K"))
    ax1.grid(axis="x", visible=False)

    for bar, (_, row) in zip(bars1, reg_df.iterrows()):
        h = bar.get_height()
        label = f"${h:,.0f}/d\n(WR {row['win_rate']*100:.1f}%, {row['avg_sales_cycle_days']:.1f}d)"
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            h + reg_df["pipeline_velocity"].max() * 0.03,
            label,
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color="#1E293B",
        )

    # Panel 2: Product Tier Velocity
    colors_tier = [TEAL, BLUE, "#64748B"][: len(tier_df)]
    bars2 = ax2.bar(tier_df["product_tier"], tier_df["pipeline_velocity"], color=colors_tier, width=0.52, zorder=3)
    ax2.set_title("Product Tier Pipeline Velocity ($/day)", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax2.set_ylabel("Pipeline Velocity ($ / day)", fontsize=10, color=SLATE)
    ax2.set_ylim(0, tier_df["pipeline_velocity"].max() * 1.28)
    ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"${x/1000:,.0f}K"))
    ax2.grid(axis="x", visible=False)

    for bar, (_, row) in zip(bars2, tier_df.iterrows()):
        h = bar.get_height()
        label = f"${h:,.0f}/d\n(ACV ${row['avg_deal_value']:,.0f}, {row['avg_sales_cycle_days']:.1f}d)"
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            h + tier_df["pipeline_velocity"].max() * 0.03,
            label,
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color="#1E293B",
        )

    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def _chart_stage_leakage_funnel(analytics: Dict[str, Any], out_path: Path) -> Path:
    df = analytics["enriched_df"]
    kpis = analytics["overall_kpis"]
    leak_df = analytics["stage_leakage"].copy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.5), constrained_layout=True)
    fig.suptitle(
        f"Stage-to-Stage Conversion & Pipeline Leakage Diagnostic ({kpis['total_opps']:,} CRM Opportunities)",
        fontsize=13.5,
        fontweight="bold",
        color=NAVY,
    )

    # Left: Funnel horizontal bars
    labels = [
        "1. Created\n(All Opps)",
        "2. Qualified\n(Engaging+Closed)",
        "3. Closed\n(Won+Lost)",
        "4. Closed Won\n(Revenue)",
    ]
    counts = leak_df["deal_count"].tolist()
    y_pos = np.arange(len(labels))[::-1]
    bar_colors = [NAVY, BLUE, TEAL, "#16A34A"]

    bars = ax1.barh(y_pos, counts, color=bar_colors, height=0.55, zorder=3)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(labels, fontsize=9.5, fontweight="bold", color="#1E293B")
    ax1.set_xlim(0, max(counts) * 1.32)
    ax1.set_xlabel("Opportunity Count (#)", fontsize=10, color=SLATE)
    ax1.set_title("B2B Funnel Volume & Step Retention", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax1.grid(axis="y", visible=False)

    for bar, (_, row) in zip(bars, leak_df.iterrows()):
        w = bar.get_width()
        pct_tot = row["pct_of_total"] * 100
        step_conv = row["step_conversion"] * 100
        txt = f"{int(w):,} ({pct_tot:.1f}% of created | {step_conv:.1f}% step)"
        ax1.text(
            w + max(counts) * 0.02,
            bar.get_y() + bar.get_height() / 2,
            txt,
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold",
            color="#1E293B",
        )

    # Right: Regional Stage Outcome Share (Stacked 100% Bar: Won, Lost, Engaging On-Track, Engaging Stalled, Prospecting)
    regions = ["East", "Central", "West"]
    cats = ["Won", "Engaging (On-Track)", "Engaging (Stalled >45d)", "Lost", "Prospecting"]
    cat_colors = ["#16A34A", "#3B82F6", AMBER, RED, "#94A3B8"]

    matrix = []
    for r in regions:
        sub = df[df["regional_office"] == r]
        tot = len(sub)
        won_p = (sub["is_won"].sum() / tot) * 100
        stalled_p = (((sub["is_engaging"]) & (sub["open_age_days"] > STALLED_AGE_THRESHOLD_DAYS)).sum() / tot) * 100
        ontrack_p = (((sub["is_engaging"]) & (sub["open_age_days"] <= STALLED_AGE_THRESHOLD_DAYS)).sum() / tot) * 100
        lost_p = (sub["is_lost"].sum() / tot) * 100
        prosp_p = (sub["is_prospecting"].sum() / tot) * 100
        matrix.append([won_p, ontrack_p, stalled_p, lost_p, prosp_p])

    mat = np.array(matrix)
    bottom = np.zeros(len(regions))
    for i, (cat, col) in enumerate(zip(cats, cat_colors)):
        vals = mat[:, i]
        bars_s = ax2.bar(regions, vals, bottom=bottom, label=cat, color=col, width=0.52, zorder=3)
        for b, v in zip(bars_s, vals):
            if v >= 6.5:
                ax2.text(
                    b.get_x() + b.get_width() / 2,
                    b.get_y() + v / 2,
                    f"{v:.1f}%",
                    ha="center",
                    va="center",
                    fontsize=8.8,
                    fontweight="bold",
                    color="#FFFFFF",
                )
        bottom += vals

    ax2.set_ylim(0, 108)
    ax2.set_ylabel("Share of Regional Opportunities (%)", fontsize=10, color=SLATE)
    ax2.set_title("Regional Stage Mix & Stalled Leakage Share", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax2.grid(axis="x", visible=False)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=3, frameon=False, fontsize=8.5)

    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def _chart_forecast_coverage(analytics: Dict[str, Any], out_path: Path) -> Path:
    reg_df = analytics["regional_coverage"].copy()
    rep_df = analytics["rep_coverage"].copy()
    kpis = analytics["overall_kpis"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.5), constrained_layout=True)
    fig.suptitle(
        f"Forecast Coverage Ratio (Open Pipeline / Remaining Quota) — Overall: {kpis['overall_forecast_coverage']:.2f}x",
        fontsize=13.5,
        fontweight="bold",
        color=NAVY,
    )

    # Panel 1: Regional Coverage Bar with Thresholds
    reg_colors = [
        RED if c < COVERAGE_CRITICAL_THRESHOLD else (AMBER if c < COVERAGE_HEALTHY_THRESHOLD else "#16A34A")
        for c in reg_df["forecast_coverage_ratio"]
    ]
    bars = ax1.bar(reg_df["regional_office"], reg_df["forecast_coverage_ratio"], color=reg_colors, width=0.5, zorder=3)
    ax1.axhline(COVERAGE_CRITICAL_THRESHOLD, color=RED, linestyle="--", linewidth=1.4, label=f"Critical ({COVERAGE_CRITICAL_THRESHOLD:.1f}x)")
    ax1.axhline(COVERAGE_HEALTHY_THRESHOLD, color="#16A34A", linestyle="--", linewidth=1.4, label=f"Healthy Target ({COVERAGE_HEALTHY_THRESHOLD:.1f}x)")
    ax1.set_ylim(0, max(reg_df["forecast_coverage_ratio"].max(), COVERAGE_HEALTHY_THRESHOLD) * 1.25)
    ax1.set_ylabel("Forecast Coverage Ratio (x)", fontsize=10, color=SLATE)
    ax1.set_title("Regional Coverage vs. Quota Benchmarks", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax1.grid(axis="x", visible=False)
    ax1.legend(loc="upper right", frameon=True, facecolor="#FFFFFF", fontsize=8.8)

    for bar, (_, row) in zip(bars, reg_df.iterrows()):
        h = bar.get_height()
        lbl = f"{h:.2f}x\n(${row['open_pipeline']/1e6:.2f}M / ${row['remaining_quota']/1e6:.2f}M)"
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            h + 0.12,
            lbl,
            ha="center",
            va="bottom",
            fontsize=8.8,
            fontweight="bold",
            color="#1E293B",
        )

    # Panel 2: Bottom 12 Reps by Coverage Ratio (Coaching Priorities)
    bottom_reps = rep_df.sort_values("forecast_coverage_ratio", ascending=True).head(12).copy()
    y_pos = np.arange(len(bottom_reps))
    rep_colors = [
        RED if c < COVERAGE_CRITICAL_THRESHOLD else (AMBER if c < COVERAGE_HEALTHY_THRESHOLD else BLUE)
        for c in bottom_reps["forecast_coverage_ratio"]
    ]
    bars2 = ax2.barh(y_pos, bottom_reps["forecast_coverage_ratio"], color=rep_colors, height=0.62, zorder=3)
    ax2.axvline(COVERAGE_CRITICAL_THRESHOLD, color=RED, linestyle="--", linewidth=1.2)
    ax2.axvline(COVERAGE_HEALTHY_THRESHOLD, color="#16A34A", linestyle="--", linewidth=1.2)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(
        [f"{r['sales_agent']} ({r['regional_office']})" for _, r in bottom_reps.iterrows()],
        fontsize=8.6,
        color="#1E293B",
    )
    ax2.invert_yaxis()
    ax2.set_xlim(0, max(bottom_reps["forecast_coverage_ratio"].max(), COVERAGE_HEALTHY_THRESHOLD) * 1.28)
    ax2.set_xlabel("Forecast Coverage Ratio (x)", fontsize=10, color=SLATE)
    ax2.set_title("Bottom 12 Reps by Coverage Ratio (Coaching Queue)", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax2.grid(axis="y", visible=False)

    for bar, (_, row) in zip(bars2, bottom_reps.iterrows()):
        w = bar.get_width()
        ax2.text(
            w + 0.08,
            bar.get_y() + bar.get_height() / 2,
            f"{w:.2f}x | {int(row['stalled_opps'])} stalled",
            va="center",
            ha="left",
            fontsize=8.2,
            fontweight="bold",
            color="#1E293B",
        )

    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path


def _chart_aging_heatmap(analytics: Dict[str, Any], out_path: Path) -> Path:
    open_deals = analytics["open_deals"].copy()
    kpis = analytics["overall_kpis"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.5), constrained_layout=True)
    fig.suptitle(
        f"Open Engaging Deal Aging & Stalled Exposure (>45d p75 Benchmark = {kpis['stalled_opps_count']:,} Stalled Deals)",
        fontsize=13.5,
        fontweight="bold",
        color=NAVY,
    )

    # Panel 1: Aging Bucket Bar Chart
    bucket_order = ["0-15d", "16-30d", "31-45d", "46-60d", "61-90d", "90+d"]
    b_summary = (
        open_deals.groupby("aging_bucket")
        .agg(deal_count=("opportunity_id", "count"), pipe_val=("pipeline_value", "sum"))
        .reindex(bucket_order, fill_value=0)
    )
    b_colors = [BLUE, BLUE, TEAL, AMBER, "#EA580C", RED]
    bars = ax1.bar(bucket_order, b_summary["deal_count"], color=b_colors, width=0.58, zorder=3)
    ax1.axvline(2.5, color=RED, linestyle="--", linewidth=1.6)
    ax1.text(
        2.58,
        b_summary["deal_count"].max() * 1.12,
        "STALLED >45d\n(p75 Cycle Benchmark)",
        color=RED,
        fontsize=8.8,
        fontweight="bold",
        va="top",
    )
    ax1.set_ylim(0, b_summary["deal_count"].max() * 1.25)
    ax1.set_ylabel("Open Engaging Deals (#)", fontsize=10, color=SLATE)
    ax1.set_xlabel("Deal Age Bucket (Days Since Engage Date)", fontsize=10, color=SLATE)
    ax1.set_title("Open Engaging Pipeline by Age Bucket", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax1.grid(axis="x", visible=False)

    for bar, (_, row) in zip(bars, b_summary.iterrows()):
        h = bar.get_height()
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            h + b_summary["deal_count"].max() * 0.025,
            f"{int(h)}\n(${row['pipe_val']/1000:,.0f}K)",
            ha="center",
            va="bottom",
            fontsize=8.3,
            fontweight="bold",
            color="#1E293B",
        )

    # Panel 2: Manager x Aging Bucket Heatmap ($K Open Pipeline)
    piv = (
        open_deals.pivot_table(
            index="manager",
            columns="aging_bucket",
            values="pipeline_value",
            aggfunc="sum",
            fill_value=0.0,
        )
        .reindex(columns=bucket_order, fill_value=0.0)
        / 1000.0
    )
    # Sort managers by stalled value descending
    piv["_stalled"] = piv[["46-60d", "61-90d", "90+d"]].sum(axis=1)
    piv = piv.sort_values("_stalled", ascending=False).drop(columns=["_stalled"])

    sns.heatmap(
        piv,
        annot=True,
        fmt=",.0f",
        cmap="YlOrRd",
        linewidths=0.6,
        linecolor="#FFFFFF",
        cbar_kws={"label": "Open Pipeline ($K)"},
        ax=ax2,
    )
    ax2.set_title("Manager × Deal Age Pipeline Exposure ($K)", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax2.set_xlabel("Deal Age Bucket", fontsize=10, color=SLATE)
    ax2.set_ylabel("")
    ax2.tick_params(axis="y", labelsize=9)
    ax2.tick_params(axis="x", labelsize=9)

    fig.savefig(out_path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    return out_path

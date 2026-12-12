"""End-to-end CLI entrypoint: loads Maven CRM data, runs RevOps analytics, builds Excel & PNGs, and writes snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from revopskit.charts import generate_all_charts
from revopskit.config import IMAGES_DIR, SNAPSHOT_PATH, WORKBOOK_PATH
from revopskit.data_loader import load_crm_data
from revopskit.excel_builder import build_weekly_revops_workbook
from revopskit.metrics import run_revops_analytics


def _df_to_records(df) -> list[dict[str, Any]]:
    clean = df.copy()
    for col in clean.columns:
        if str(clean[col].dtype).startswith("datetime"):
            clean[col] = clean[col].dt.strftime("%Y-%m-%d")
    return clean.to_dict(orient="records")


def run_full_pipeline(
    raw_dir: Path | None = None,
    workbook_path: Path | None = None,
    images_dir: Path | None = None,
    snapshot_path: Path | None = None,
) -> Dict[str, Any]:
    """Execute the full RevOps Pipeline Velocity, Leakage, and Quota Coverage pipeline."""
    pipeline_df, _, _, quotas_df, data_source = load_crm_data(raw_dir=raw_dir)
    analytics = run_revops_analytics(pipeline_df, quotas_df, data_source=data_source)

    wb_path = build_weekly_revops_workbook(
        analytics,
        output_path=workbook_path or WORKBOOK_PATH,
    )
    chart_paths = generate_all_charts(
        analytics,
        output_dir=images_dir or IMAGES_DIR,
    )

    snapshot = {
        "overall_kpis": analytics["overall_kpis"],
        "velocity_by_region": _df_to_records(analytics["velocity_by_region"]),
        "velocity_by_manager": _df_to_records(analytics["velocity_by_manager"]),
        "velocity_by_tier": _df_to_records(analytics["velocity_by_tier"]),
        "stage_leakage": _df_to_records(analytics["stage_leakage"]),
        "regional_coverage": _df_to_records(analytics["regional_coverage"]),
        "manager_coverage": _df_to_records(analytics["manager_coverage"]),
        "top_coaching_priorities": _df_to_records(analytics["rep_coverage"].head(10)),
        "top_stalled_deals": _df_to_records(analytics["open_deals"].head(15)),
        "artifacts": {
            "workbook": str(wb_path),
            "charts": [str(p) for p in chart_paths],
        },
    }

    snap_target = Path(snapshot_path) if snapshot_path is not None else SNAPSHOT_PATH
    snap_target.parent.mkdir(parents=True, exist_ok=True)
    snap_target.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

    return {
        "analytics": analytics,
        "snapshot": snapshot,
        "workbook_path": wb_path,
        "chart_paths": chart_paths,
        "snapshot_path": snap_target,
    }


if __name__ == "__main__":
    result = run_full_pipeline()
    kpis = result["snapshot"]["overall_kpis"]
    print(f"[RevOps Engine] Source: {kpis['data_source']} | Total Opps: {kpis['total_opps']:,}")
    print(
        f"[Velocity] Qualified: {kpis['qualified_opps']:,} | Avg Deal: ${kpis['avg_deal_value']:,.2f} | "
        f"Win Rate: {kpis['win_rate']*100:.2f}% | Avg Cycle: {kpis['avg_sales_cycle_days']:.2f}d | "
        f"Velocity: ${kpis['pipeline_velocity']:,.2f}/day"
    )
    print(
        f"[Aging & Coverage] p75 Cycle: {kpis['p75_closed_cycle_days']:.1f}d | "
        f"Stalled (>45d): {kpis['stalled_opps_count']:,} (${kpis['stalled_pipeline_value']:,.0f}) | "
        f"Coverage: {kpis['overall_forecast_coverage']:.2f}x | Attainment: {kpis['overall_quota_attainment']*100:.1f}%"
    )
    print(f"[Outputs] Workbook: {result['workbook_path']}")
    print(f"[Outputs] Snapshot: {result['snapshot_path']}")

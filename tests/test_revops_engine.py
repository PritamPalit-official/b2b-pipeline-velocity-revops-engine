"""Unit and integration tests for the B2B Pipeline Velocity, Stage-Leakage & Quota Attainment Engine."""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from revopskit.config import DEFAULT_NUM_OPPS, DEFAULT_SEED, STALLED_AGE_THRESHOLD_DAYS
from revopskit.data_loader import generate_synthetic_crm_data, load_crm_data
from revopskit.excel_builder import build_weekly_revops_workbook
from revopskit.metrics import run_revops_analytics
from revopskit.pipeline import run_full_pipeline


def test_deterministic_synthetic_generation():
    df1, teams1, prod1, q1, src1 = generate_synthetic_crm_data(num_opps=DEFAULT_NUM_OPPS, seed=DEFAULT_SEED)
    df2, teams2, prod2, q2, src2 = generate_synthetic_crm_data(num_opps=DEFAULT_NUM_OPPS, seed=DEFAULT_SEED)

    assert src1 == "synthetic_maven_crm_seed42"
    assert len(df1) == 8800
    assert len(teams1) == 30
    assert len(prod1) == 7
    assert len(q1) == 30
    assert set(df1["regional_office"].unique()) == {"East", "Central", "West"}
    assert set(df1["deal_stage"].unique()) == {"Prospecting", "Engaging", "Won", "Lost"}
    assert set(df1["product_tier"].unique()) == {"Enterprise", "Mid-Market", "Core"}
    pd.testing.assert_frame_equal(df1, df2)
    pd.testing.assert_frame_equal(q1, q2)


def test_kaggle_csv_auto_loader(tmp_path: Path):
    pd.DataFrame([
        {
            "opportunity_id": "K-001",
            "sales_agent": "Alice",
            "product": "GTXPro",
            "account": "Acme Corp",
            "deal_stage": "Won",
            "engage_date": "2024-10-01",
            "close_date": "2024-10-20",
            "close_value": 5000.0,
        },
        {
            "opportunity_id": "K-002",
            "sales_agent": "Alice",
            "product": "GTK 500",
            "account": "Beta LLC",
            "deal_stage": "Engaging",
            "engage_date": "2024-09-01",
            "close_date": "",
            "close_value": "",
        },
        {
            "opportunity_id": "K-003",
            "sales_agent": "Bob",
            "product": "MG Special",
            "account": "Gamma Inc",
            "deal_stage": "Lost",
            "engage_date": "2024-10-05",
            "close_date": "2024-11-10",
            "close_value": 0.0,
        },
    ]).to_csv(tmp_path / "sales_pipeline.csv", index=False)

    pd.DataFrame([
        {"sales_agent": "Alice", "manager": "Mgr One", "regional_office": "East"},
        {"sales_agent": "Bob", "manager": "Mgr Two", "regional_office": "West"},
    ]).to_csv(tmp_path / "sales_teams.csv", index=False)

    pd.DataFrame([
        {"product": "GTX Pro", "series": "GTX", "sales_price": 4821.0},
        {"product": "GTK 500", "series": "GTK", "sales_price": 26768.0},
        {"product": "MG Special", "series": "MG", "sales_price": 55.0},
    ]).to_csv(tmp_path / "products.csv", index=False)

    pipe_df, teams_df, prod_df, quotas_df, src = load_crm_data(raw_dir=tmp_path)
    assert src == "kaggle_maven_crm_csv"
    assert len(pipe_df) == 3
    assert "GTX Pro" in set(pipe_df["product"])
    assert set(prod_df["product_tier"]) == {"Mid-Market", "Enterprise", "Core"}
    assert len(quotas_df) == 2

    analytics = run_revops_analytics(pipe_df, quotas_df, data_source=src)
    assert analytics["overall_kpis"]["qualified_opps"] == 3
    assert analytics["overall_kpis"]["won_opps"] == 1
    assert analytics["overall_kpis"]["stalled_opps_count"] == 1


def test_velocity_leakage_and_coverage_math():
    pipe_df, _, _, quotas_df, src = load_crm_data(raw_dir=Path("__nonexistent__"))
    analytics = run_revops_analytics(pipe_df, quotas_df, data_source=src)
    kpis = analytics["overall_kpis"]

    # Verify Pipeline Velocity formula directly
    expected_velocity = (
        kpis["qualified_opps"] * kpis["avg_deal_value"] * kpis["win_rate"]
    ) / kpis["avg_sales_cycle_days"]
    assert kpis["pipeline_velocity"] == pytest.approx(expected_velocity, rel=1e-3)

    # Verify p75 closed cycle duration benchmark == 45 days
    assert kpis["p75_closed_cycle_days"] == pytest.approx(45.0, abs=1.0)
    assert kpis["stalled_threshold_days"] == STALLED_AGE_THRESHOLD_DAYS

    # Verify all stalled deals strictly exceed 45 days
    open_deals = analytics["open_deals"]
    stalled = open_deals[open_deals["is_stalled"]]
    assert len(stalled) == kpis["stalled_opps_count"]
    assert (stalled["deal_age_days"] > STALLED_AGE_THRESHOLD_DAYS).all()

    # Verify regional coverage aggregation matches portfolio totals
    reg_cov = analytics["regional_coverage"]
    assert len(reg_cov) == 3
    assert reg_cov["open_pipeline"].sum() == pytest.approx(kpis["open_pipeline_total"], rel=1e-4)
    assert reg_cov["remaining_quota"].sum() == pytest.approx(kpis["remaining_quota_total"], rel=1e-4)
    assert reg_cov["stalled_opps"].sum() == kpis["stalled_opps_count"]

    # Verify stage leakage funnel consistency
    leak = analytics["stage_leakage"]
    assert len(leak) == 4
    assert leak.iloc[0]["deal_count"] == 8800
    assert leak.iloc[1]["deal_count"] == kpis["qualified_opps"]
    assert leak.iloc[3]["deal_count"] == kpis["won_opps"]


def test_excel_workbook_tabs_and_live_formulas(tmp_path: Path):
    pipe_df, _, _, quotas_df, src = load_crm_data(raw_dir=Path("__nonexistent__"))
    analytics = run_revops_analytics(pipe_df, quotas_df, data_source=src)
    wb_path = build_weekly_revops_workbook(analytics, output_path=tmp_path / "test_pack.xlsx")
    assert wb_path.exists()

    wb = openpyxl.load_workbook(wb_path, data_only=False)
    assert wb.sheetnames == [
        "Exec_Pipeline_Velocity",
        "Regional_Coverage_Matrix",
        "Rep_Coaching_Priorities",
        "Stalled_Deals_Alert",
    ]

    ws_exec = wb["Exec_Pipeline_Velocity"]
    ws_reg = wb["Regional_Coverage_Matrix"]
    ws_rep = wb["Rep_Coaching_Priorities"]
    ws_stall = wb["Stalled_Deals_Alert"]

    # Frozen panes on all 4 tabs
    for ws in [ws_exec, ws_reg, ws_rep, ws_stall]:
        assert ws.freeze_panes == "A5"
        assert len(ws.conditional_formatting) > 0

    # Key live formulas
    assert ws_exec["F5"].value == "=(B5*C5*D5)/E5"
    assert str(ws_exec["B5"].value).startswith("=SUMIFS(")
    assert str(ws_reg["E5"].value).startswith("=COUNTIFS(")
    assert str(ws_reg["K5"].value).startswith("=SUMIFS(")
    assert str(ws_reg["L5"].value) == "=IF(J5<=0,9.99,K5/J5)"
    assert str(ws_rep["O5"].value) == "=IF(N5=0,0,(E5*L5*M5)/N5)"
    assert str(ws_rep["U5"].value) == "=IF(R5<=0,9.99,T5/R5)"
    assert str(ws_stall["L5"].value) == '=IF(J5>45,"STALLED","On-Track")'


def test_full_pipeline_smoke(tmp_path: Path):
    res = run_full_pipeline(
        raw_dir=tmp_path / "empty_raw",
        workbook_path=tmp_path / "excel" / "pack.xlsx",
        images_dir=tmp_path / "images",
        snapshot_path=tmp_path / "assets" / "snapshot.json",
    )
    assert res["workbook_path"].exists()
    assert res["snapshot_path"].exists()
    assert len(res["chart_paths"]) == 4
    for p in res["chart_paths"]:
        assert p.exists() and p.stat().st_size > 10_000

    snap = json.loads(res["snapshot_path"].read_text(encoding="utf-8"))
    assert snap["overall_kpis"]["total_opps"] == 8800

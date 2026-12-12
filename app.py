"""Interactive Streamlit RevOps Cockpit for B2B Pipeline Velocity, Stage-Leakage & Quota Coverage."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from revopskit.config import (
    COVERAGE_CRITICAL_THRESHOLD,
    COVERAGE_HEALTHY_THRESHOLD,
    STALLED_AGE_THRESHOLD_DAYS,
    WORKBOOK_PATH,
)
from revopskit.data_loader import load_crm_data
from revopskit.metrics import run_revops_analytics

st.set_page_config(
    page_title="B2B Pipeline Velocity & RevOps Cockpit",
    page_icon="📊",
    layout="wide",
)


@st.cache_data
def _load_data():
    pipeline_df, teams_df, products_df, quotas_df, data_source = load_crm_data()
    return pipeline_df, teams_df, products_df, quotas_df, data_source


def main() -> None:
    st.title("B2B Sales Pipeline Velocity, Stage-Leakage & Quota Attainment Engine")
    st.caption(
        "Maven CRM RevOps Cockpit | Velocity = (# Qualified Opps × Avg Deal Value × Win Rate) / Avg Cycle Days"
    )

    pipeline_df, _, _, quotas_df, data_source = _load_data()

    # Sidebar Filters
    st.sidebar.header("RevOps Slice Filters")
    all_regions = sorted(pipeline_df["regional_office"].dropna().unique().tolist())
    selected_regions = st.sidebar.multiselect("Region", all_regions, default=all_regions)

    avail_mgrs = sorted(
        pipeline_df.loc[pipeline_df["regional_office"].isin(selected_regions), "manager"]
        .dropna()
        .unique()
        .tolist()
    )
    selected_mgrs = st.sidebar.multiselect("Sales Manager", avail_mgrs, default=avail_mgrs)

    all_tiers = ["Enterprise", "Mid-Market", "Core"]
    present_tiers = [t for t in all_tiers if t in pipeline_df["product_tier"].unique()]
    selected_tiers = st.sidebar.multiselect("Product Tier", present_tiers, default=present_tiers)

    stalled_days = st.sidebar.slider(
        "Stalled Deal Threshold (Days, p75 = 45d)",
        min_value=20,
        max_value=75,
        value=STALLED_AGE_THRESHOLD_DAYS,
        step=5,
    )

    filtered_df = pipeline_df[
        pipeline_df["regional_office"].isin(selected_regions)
        & pipeline_df["manager"].isin(selected_mgrs)
        & pipeline_df["product_tier"].isin(selected_tiers)
    ].copy()
    filtered_quotas = quotas_df[
        quotas_df["regional_office"].isin(selected_regions)
        & quotas_df["manager"].isin(selected_mgrs)
    ].copy()

    if filtered_df.empty:
        st.warning("No CRM opportunities match the selected filters.")
        return

    analytics = run_revops_analytics(
        filtered_df,
        filtered_quotas,
        data_source=data_source,
        stalled_threshold_days=stalled_days,
    )
    kpis = analytics["overall_kpis"]

    # Top KPI Strip
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Pipeline Velocity", f"${kpis['pipeline_velocity']:,.0f}/day")
    c2.metric("Qualified Opps", f"{kpis['qualified_opps']:,}", f"of {kpis['total_opps']:,} total")
    c3.metric("Win Rate (Closed)", f"{kpis['win_rate']*100:.1f}%", f"ACV ${kpis['avg_deal_value']:,.0f}")
    c4.metric("Avg Sales Cycle", f"{kpis['avg_sales_cycle_days']:.1f} days", f"p75: {kpis['p75_closed_cycle_days']:.0f}d")
    c5.metric(
        "Forecast Coverage",
        f"{kpis['overall_forecast_coverage']:.2f}x",
        f"Attainment {kpis['overall_quota_attainment']*100:.1f}%",
    )
    c6.metric(
        f"Stalled Deals (>{stalled_days}d)",
        f"{kpis['stalled_opps_count']:,}",
        f"${kpis['stalled_pipeline_value']/1e6:.2f}M at risk",
        delta_color="inverse",
    )

    if WORKBOOK_PATH.exists():
        with open(WORKBOOK_PATH, "rb") as f:
            st.sidebar.download_button(
                label="Download Weekly RevOps Pack (.xlsx)",
                data=f.read(),
                file_name=WORKBOOK_PATH.name,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

    tab1, tab2, tab3, tab4 = st.tabs([
        "Pipeline Velocity",
        "Stage Leakage & Funnel",
        "Quota & Forecast Coverage",
        "Stalled Deals & Rep Coaching",
    ])

    with tab1:
        col_a, col_b = st.columns(2)
        reg_vel = analytics["velocity_by_region"]
        tier_vel = analytics["velocity_by_tier"]

        fig_reg = px.bar(
            reg_vel,
            x="regional_office",
            y="pipeline_velocity",
            color="pipeline_velocity",
            color_continuous_scale="Blues",
            text_auto="$,.0f",
            title="Pipeline Velocity ($/day) by Region",
            labels={"regional_office": "Region", "pipeline_velocity": "Velocity ($/day)"},
        )
        fig_reg.update_layout(showlegend=False, coloraxis_showscale=False)
        col_a.plotly_chart(fig_reg, use_container_width=True)

        fig_tier = px.bar(
            tier_vel,
            x="product_tier",
            y="pipeline_velocity",
            color="product_tier",
            text_auto="$,.0f",
            title="Pipeline Velocity ($/day) by Product Tier",
            labels={"product_tier": "Product Tier", "pipeline_velocity": "Velocity ($/day)"},
        )
        fig_tier.update_layout(showlegend=False)
        col_b.plotly_chart(fig_tier, use_container_width=True)

        st.subheader("Manager Velocity Breakdown")
        mgr_vel = analytics["velocity_by_manager"][
            ["manager", "qualified_opps", "avg_deal_value", "win_rate", "avg_sales_cycle_days", "pipeline_velocity"]
        ].copy()
        mgr_vel["win_rate"] = (mgr_vel["win_rate"] * 100).round(1)
        st.dataframe(mgr_vel, use_container_width=True, hide_index=True)

    with tab2:
        leak_df = analytics["stage_leakage"]
        col_l, col_r = st.columns([1.2, 1.0])
        fig_funnel = go.Figure(
            go.Funnel(
                y=leak_df["funnel_step"],
                x=leak_df["deal_count"],
                textinfo="value+percent initial+percent previous",
            )
        )
        fig_funnel.update_layout(title="Stage-to-Stage Opportunity Conversion Funnel")
        col_l.plotly_chart(fig_funnel, use_container_width=True)

        col_r.subheader("Stage Leakage Diagnostics")
        display_leak = leak_df.copy()
        display_leak["pct_of_total"] = (display_leak["pct_of_total"] * 100).round(1)
        display_leak["step_conversion"] = (display_leak["step_conversion"] * 100).round(1)
        display_leak["leakage_pct"] = (display_leak["leakage_pct"] * 100).round(1)
        col_r.dataframe(display_leak, use_container_width=True, hide_index=True)

    with tab3:
        reg_cov = analytics["regional_coverage"]
        fig_cov = px.bar(
            reg_cov,
            x="regional_office",
            y="forecast_coverage_ratio",
            color="coverage_status",
            color_discrete_map={"HEALTHY": "#16A34A", "WATCH": "#D97706", "UNDER-COVERED": "#DC2626"},
            text_auto=".2f",
            title="Regional Forecast Coverage Ratio (Open Pipeline / Remaining Quota)",
        )
        fig_cov.add_hline(y=COVERAGE_CRITICAL_THRESHOLD, line_dash="dash", line_color="#DC2626", annotation_text="Critical 2.5x")
        fig_cov.add_hline(y=COVERAGE_HEALTHY_THRESHOLD, line_dash="dash", line_color="#16A34A", annotation_text="Target 3.5x")
        st.plotly_chart(fig_cov, use_container_width=True)

        st.subheader("Regional & Manager Coverage Summary")
        st.dataframe(reg_cov, use_container_width=True, hide_index=True)
        st.dataframe(analytics["manager_coverage"], use_container_width=True, hide_index=True)

    with tab4:
        col_s1, col_s2 = st.columns(2)
        open_deals = analytics["open_deals"]
        stalled_only = open_deals[open_deals["is_stalled"]]

        bucket_order = ["0-15d", "16-30d", "31-45d", "46-60d", "61-90d", "90+d"]
        b_df = (
            open_deals.groupby("aging_bucket")["opportunity_id"]
            .count()
            .reindex(bucket_order, fill_value=0)
            .reset_index(name="deal_count")
        )
        fig_age = px.bar(
            b_df,
            x="aging_bucket",
            y="deal_count",
            title=f"Open Engaging Deal Age Distribution (Stalled >{stalled_days}d)",
            text_auto=True,
        )
        col_s1.plotly_chart(fig_age, use_container_width=True)

        rep_cov = analytics["rep_coverage"]
        fig_scatter = px.scatter(
            rep_cov,
            x="forecast_coverage_ratio",
            y="stalled_opps",
            size="open_pipeline",
            color="regional_office",
            hover_name="sales_agent",
            title="Rep Risk Matrix: Coverage Ratio vs. Stalled Deals",
        )
        fig_scatter.add_vline(x=COVERAGE_CRITICAL_THRESHOLD, line_dash="dash", line_color="#DC2626")
        col_s2.plotly_chart(fig_scatter, use_container_width=True)

        st.subheader("Rep Coaching Priorities Queue")
        st.dataframe(rep_cov, use_container_width=True, hide_index=True)

        st.subheader(f"Top Stalled Deals Alert (>{stalled_days} Days)")
        st.dataframe(stalled_only.head(50), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()

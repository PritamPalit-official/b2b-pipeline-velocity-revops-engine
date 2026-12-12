"""OpenPyXL builder for the 4-tab Weekly RevOps Pipeline Pack with live Excel formulas."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import openpyxl
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from revopskit.config import WORKBOOK_PATH

# Executive Navy & Slate Palette
NAVY_DARK = "1B365D"
NAVY_MID = "2C5282"
SLATE_SUBHEADER = "EDF2F7"
ZEBRA_FILL = "F8FAFC"
TOTAL_FILL = "E2E8F0"
BORDER_COLOR = "CBD5E1"

RED_FILL = PatternFill("solid", fgColor="FADBD8")
RED_FONT = Font(name="Calibri", size=10, bold=True, color="922B21")
AMBER_FILL = PatternFill("solid", fgColor="FCF3CF")
AMBER_FONT = Font(name="Calibri", size=10, bold=True, color="9A7D0A")
GREEN_FILL = PatternFill("solid", fgColor="D4EFDF")
GREEN_FONT = Font(name="Calibri", size=10, bold=True, color="1E8449")

TITLE_FILL = PatternFill("solid", fgColor=NAVY_DARK)
SECTION_FILL = PatternFill("solid", fgColor=NAVY_MID)
HEADER_FILL = PatternFill("solid", fgColor=NAVY_MID)
SUBHEADER_FILL = PatternFill("solid", fgColor=SLATE_SUBHEADER)
ZEBRA_ROW_FILL = PatternFill("solid", fgColor=ZEBRA_FILL)
TOTAL_ROW_FILL = PatternFill("solid", fgColor=TOTAL_FILL)

TITLE_FONT = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="334155")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
DATA_FONT = Font(name="Calibri", size=10, color="1E293B")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")

THIN_SIDE = Side(style="thin", color=BORDER_COLOR)
MED_NAVY_SIDE = Side(style="medium", color=NAVY_DARK)
DATA_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
TOTAL_BORDER = Border(top=THIN_SIDE, bottom=MED_NAVY_SIDE, left=THIN_SIDE, right=THIN_SIDE)

FMT_INT = "#,##0"
FMT_CURR = "$#,##0"
FMT_PCT = "0.0%"
FMT_DEC1 = "0.0"
FMT_MULT = '0.00"x"'
FMT_DATE = "yyyy-mm-dd"


def _style_banner(ws, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(row=1, column=1, value=title)
    c1.fill = TITLE_FILL
    c1.font = TITLE_FONT
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(row=2, column=1, value=subtitle)
    c2.fill = SUBHEADER_FILL
    c2.font = SUBTITLE_FONT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20


def _style_section_bar(ws, row: int, max_col: int, title: str) -> None:
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=max_col)
    c = ws.cell(row=row, column=1, value=title)
    c.fill = SECTION_FILL
    c.font = SECTION_FONT
    c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[row].height = 22


def _style_header_row(ws, row: int, headers: list[str]) -> None:
    ws.row_dimensions[row].height = 28
    for idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row, column=idx, value=text)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = DATA_BORDER


def _apply_row_style(
    ws,
    row: int,
    max_col: int,
    formats: Dict[int, str],
    is_total: bool = False,
    zebra: bool = False,
) -> None:
    ws.row_dimensions[row].height = 20 if not is_total else 22
    for col in range(1, max_col + 1):
        cell = ws.cell(row=row, column=col)
        cell.border = TOTAL_BORDER if is_total else DATA_BORDER
        cell.font = BOLD_FONT if is_total else DATA_FONT
        if is_total:
            cell.fill = TOTAL_ROW_FILL
        elif zebra:
            cell.fill = ZEBRA_ROW_FILL
        if col in formats:
            cell.number_format = formats[col]
            cell.alignment = Alignment(horizontal="right", vertical="center")
        else:
            cell.alignment = Alignment(horizontal="left", vertical="center")


def _auto_fit_columns(ws, min_width: int = 11, max_width: int = 44) -> None:
    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        best = min_width
        for row_idx in range(3, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is None:
                continue
            text = str(val)
            if text.startswith("="):
                # Estimate formatted display length rather than formula string length
                best = max(best, 14)
            else:
                lines = text.split("\n")
                longest = max(len(line) for line in lines)
                best = max(best, longest + 3)
        ws.column_dimensions[col_letter].width = min(best, max_width)


def _add_coverage_cf(ws, cell_range: str, status_range: str | None = None) -> None:
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="lessThan", formula=["2.5"], fill=RED_FILL, font=RED_FONT),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="between", formula=["2.5", "3.499"], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws.conditional_formatting.add(
        cell_range,
        CellIsRule(operator="greaterThanOrEqual", formula=["3.5"], fill=GREEN_FILL, font=GREEN_FONT),
    )
    if status_range:
        ws.conditional_formatting.add(
            status_range,
            CellIsRule(operator="equal", formula=['"UNDER-COVERED"'], fill=RED_FILL, font=RED_FONT),
        )
        ws.conditional_formatting.add(
            status_range,
            CellIsRule(operator="equal", formula=['"WATCH"'], fill=AMBER_FILL, font=AMBER_FONT),
        )
        ws.conditional_formatting.add(
            status_range,
            CellIsRule(operator="equal", formula=['"HEALTHY"'], fill=GREEN_FILL, font=GREEN_FONT),
        )


def build_weekly_revops_workbook(
    analytics: Dict[str, Any],
    output_path: Path | None = None,
) -> Path:
    """Create the 4-tab Weekly RevOps Pipeline Pack Excel workbook with live formulas."""
    target = Path(output_path) if output_path is not None else WORKBOOK_PATH
    target.parent.mkdir(parents=True, exist_ok=True)

    kpis = analytics["overall_kpis"]
    open_deals = analytics["open_deals"]
    rep_df = analytics["rep_coverage"]
    reg_df = analytics["regional_coverage"]
    mgr_df = analytics["manager_coverage"]
    tier_df = analytics["velocity_by_tier"]
    leak_df = analytics["stage_leakage"]

    wb = openpyxl.Workbook()
    # Create the 4 tabs in exact order
    ws_exec = wb.active
    ws_exec.title = "Exec_Pipeline_Velocity"
    ws_reg = wb.create_sheet("Regional_Coverage_Matrix")
    ws_rep = wb.create_sheet("Rep_Coaching_Priorities")
    ws_stall = wb.create_sheet("Stalled_Deals_Alert")

    for ws in [ws_exec, ws_reg, ws_rep, ws_stall]:
        ws.views.sheetView[0].showGridLines = True

    # ------------------------------------------------------------------
    # TAB 4: Stalled_Deals_Alert (populated first so row bounds are known)
    # ------------------------------------------------------------------
    stall_start_row = 5
    stall_end_row = stall_start_row + len(open_deals) - 1
    stall_max_col = 13

    _style_banner(
        ws_stall,
        stall_max_col,
        "STALLED DEALS & OPEN PIPELINE AGING ALERT (>45 DAYS = 75TH-PERCENTILE CYCLE BENCHMARK)",
        f"Snapshot As Of {kpis['as_of_date']} | Source: {kpis['data_source']} | Sorted by Deal Age Descending",
    )

    # KPI strip in Row 3 using live formulas
    ws_stall.row_dimensions[3].height = 22
    kpi_strip = [
        (1, "Total Open Engaging:", BOLD_FONT, None),
        (2, f"=COUNTA(A{stall_start_row}:A{stall_end_row})", BOLD_FONT, FMT_INT),
        (4, "Stalled Deals (>45d):", BOLD_FONT, None),
        (5, f'=COUNTIF(L{stall_start_row}:L{stall_end_row},"STALLED")', RED_FONT, FMT_INT),
        (7, "Stalled Pipeline ($):", BOLD_FONT, None),
        (8, f'=SUMIFS(I{stall_start_row}:I{stall_end_row},L{stall_start_row}:L{stall_end_row},"STALLED")', RED_FONT, FMT_CURR),
        (10, "Total Open Pipeline ($):", BOLD_FONT, None),
        (11, f"=SUM(I{stall_start_row}:I{stall_end_row})", BOLD_FONT, FMT_CURR),
    ]
    for col, val, fnt, fmt in kpi_strip:
        c = ws_stall.cell(row=3, column=col, value=val)
        c.font = fnt
        if fmt:
            c.number_format = fmt

    stall_headers = [
        "Opportunity ID",
        "Sales Agent",
        "Manager",
        "Region",
        "Product",
        "Product Tier",
        "Account",
        "Engage Date",
        "Pipeline Value ($)",
        "Deal Age (Days)",
        "Aging Bucket",
        "Aging Status",
        "Recommended Action",
    ]
    _style_header_row(ws_stall, 4, stall_headers)
    ws_stall.freeze_panes = "A5"

    stall_formats = {8: FMT_DATE, 9: FMT_CURR, 10: FMT_INT}
    for idx, row in open_deals.iterrows():
        r = stall_start_row + idx
        ws_stall.cell(row=r, column=1, value=str(row["opportunity_id"]))
        ws_stall.cell(row=r, column=2, value=str(row["sales_agent"]))
        ws_stall.cell(row=r, column=3, value=str(row["manager"]))
        ws_stall.cell(row=r, column=4, value=str(row["regional_office"]))
        ws_stall.cell(row=r, column=5, value=str(row["product"]))
        ws_stall.cell(row=r, column=6, value=str(row["product_tier"]))
        ws_stall.cell(row=r, column=7, value=str(row["account"]))
        ws_stall.cell(row=r, column=8, value=row["engage_date"].date() if hasattr(row["engage_date"], "date") else row["engage_date"])
        ws_stall.cell(row=r, column=9, value=float(row["pipeline_value"]))
        ws_stall.cell(row=r, column=10, value=int(row["deal_age_days"]))
        ws_stall.cell(
            row=r,
            column=11,
            value=f'=IF(J{r}<=15,"0-15d",IF(J{r}<=30,"16-30d",IF(J{r}<=45,"31-45d",IF(J{r}<=60,"46-60d",IF(J{r}<=90,"61-90d","90+d")))))',
        )
        ws_stall.cell(row=r, column=12, value=f'=IF(J{r}>45,"STALLED","On-Track")')
        ws_stall.cell(
            row=r,
            column=13,
            value=f'=IF(J{r}>75,"Executive Sponsor Escalation / Close-Out Audit",IF(J{r}>45,"Manager Deal Review & Mutual Action Plan","Standard Cadence"))',
        )
        _apply_row_style(ws_stall, r, stall_max_col, stall_formats, zebra=(idx % 2 == 1))

    ws_stall.conditional_formatting.add(
        f"L{stall_start_row}:L{stall_end_row}",
        CellIsRule(operator="equal", formula=['"STALLED"'], fill=RED_FILL, font=RED_FONT),
    )
    ws_stall.conditional_formatting.add(
        f"L{stall_start_row}:L{stall_end_row}",
        CellIsRule(operator="equal", formula=['"On-Track"'], fill=GREEN_FILL, font=GREEN_FONT),
    )
    ws_stall.conditional_formatting.add(
        f"J{stall_start_row}:J{stall_end_row}",
        CellIsRule(operator="greaterThan", formula=["45"], fill=AMBER_FILL, font=AMBER_FONT),
    )

    # ------------------------------------------------------------------
    # TAB 3: Rep_Coaching_Priorities
    # ------------------------------------------------------------------
    rep_start_row = 5
    rep_end_row = rep_start_row + len(rep_df) - 1
    rep_total_row = rep_end_row + 1
    rep_max_col = 22

    _style_banner(
        ws_rep,
        rep_max_col,
        "REP COACHING PRIORITIES — VELOCITY, QUOTA ATTAINMENT & FORECAST COVERAGE",
        f"30 Sales Agents Ranked by Coverage Risk & Stalled Exposure | Live Formulas Linked to Stalled_Deals_Alert (Rows {stall_start_row}:{stall_end_row})",
    )
    ws_rep.row_dimensions[3].height = 10

    rep_headers = [
        "Sales Agent",
        "Manager",
        "Region",
        "Total Opps",
        "Qualified Opps",
        "Won Deals",
        "Closed Deals",
        "Open Engaging",
        "Stalled (>45d)",
        "Won Revenue ($)",
        "Closed Cycle Days",
        "Avg Deal Value ($)",
        "Win Rate (%)",
        "Avg Cycle Days",
        "Pipeline Velocity ($/day)",
        "Q4 Won Revenue ($)",
        "Quarterly Quota ($)",
        "Remaining Quota ($)",
        "Attainment (%)",
        "Open Pipeline ($)",
        "Coverage Ratio (x)",
        "Coaching Priority",
    ]
    _style_header_row(ws_rep, 4, rep_headers)
    ws_rep.freeze_panes = "A5"

    rep_formats = {
        4: FMT_INT, 5: FMT_INT, 6: FMT_INT, 7: FMT_INT, 8: FMT_INT, 9: FMT_INT,
        10: FMT_CURR, 11: FMT_INT, 12: FMT_CURR, 13: FMT_PCT, 14: FMT_DEC1, 15: FMT_CURR,
        16: FMT_CURR, 17: FMT_CURR, 18: FMT_CURR, 19: FMT_PCT, 20: FMT_CURR, 21: FMT_MULT,
    }

    s_agent = f"Stalled_Deals_Alert!$B${stall_start_row}:$B${stall_end_row}"
    s_val = f"Stalled_Deals_Alert!$I${stall_start_row}:$I${stall_end_row}"
    s_stat = f"Stalled_Deals_Alert!$L${stall_start_row}:$L${stall_end_row}"

    for idx, row in rep_df.iterrows():
        r = rep_start_row + idx
        ws_rep.cell(row=r, column=1, value=str(row["sales_agent"]))
        ws_rep.cell(row=r, column=2, value=str(row["manager"]))
        ws_rep.cell(row=r, column=3, value=str(row["regional_office"]))
        ws_rep.cell(row=r, column=4, value=int(row["total_opps"]))
        ws_rep.cell(row=r, column=5, value=int(row["qualified_opps"]))
        ws_rep.cell(row=r, column=6, value=int(row["won_opps"]))
        ws_rep.cell(row=r, column=7, value=int(row["closed_opps"]))
        ws_rep.cell(row=r, column=8, value=f"=COUNTIFS({s_agent},A{r})")
        ws_rep.cell(row=r, column=9, value=f'=COUNTIFS({s_agent},A{r},{s_stat},"STALLED")')
        ws_rep.cell(row=r, column=10, value=float(row["won_revenue"]))
        ws_rep.cell(row=r, column=11, value=float(row["closed_cycle_days_sum"]))
        ws_rep.cell(row=r, column=12, value=f"=IF(F{r}=0,0,J{r}/F{r})")
        ws_rep.cell(row=r, column=13, value=f"=IF(G{r}=0,0,F{r}/G{r})")
        ws_rep.cell(row=r, column=14, value=f"=IF(G{r}=0,0,K{r}/G{r})")
        ws_rep.cell(row=r, column=15, value=f"=IF(N{r}=0,0,(E{r}*L{r}*M{r})/N{r})")
        ws_rep.cell(row=r, column=16, value=float(row["q4_won_revenue"]))
        ws_rep.cell(row=r, column=17, value=float(row["quarterly_quota"]))
        ws_rep.cell(row=r, column=18, value=f"=MAX(0,Q{r}-P{r})")
        ws_rep.cell(row=r, column=19, value=f"=IF(Q{r}=0,0,P{r}/Q{r})")
        ws_rep.cell(row=r, column=20, value=f"=SUMIFS({s_val},{s_agent},A{r})")
        ws_rep.cell(row=r, column=21, value=f"=IF(R{r}<=0,9.99,T{r}/R{r})")
        ws_rep.cell(
            row=r,
            column=22,
            value=f'=IF(AND(U{r}<2.5,I{r}>=5),"CRITICAL: Coverage + Stalled",IF(U{r}<2.5,"HIGH: Pipeline Coverage",IF(I{r}>=8,"HIGH: Deal Aging",IF(M{r}<0.55,"MEDIUM: Win Rate Coaching","ON-TRACK"))))',
        )
        _apply_row_style(ws_rep, r, rep_max_col, rep_formats, zebra=(idx % 2 == 1))

    # Total row on Rep_Coaching_Priorities
    ws_rep.cell(row=rep_total_row, column=1, value="Portfolio Total / Weighted Avg")
    ws_rep.cell(row=rep_total_row, column=2, value="All Managers")
    ws_rep.cell(row=rep_total_row, column=3, value="All Regions")
    for col in [4, 5, 6, 7, 8, 9, 10, 11, 16, 17, 18, 20]:
        col_l = get_column_letter(col)
        ws_rep.cell(row=rep_total_row, column=col, value=f"=SUM({col_l}{rep_start_row}:{col_l}{rep_end_row})")
    ws_rep.cell(row=rep_total_row, column=12, value=f"=IF(F{rep_total_row}=0,0,J{rep_total_row}/F{rep_total_row})")
    ws_rep.cell(row=rep_total_row, column=13, value=f"=IF(G{rep_total_row}=0,0,F{rep_total_row}/G{rep_total_row})")
    ws_rep.cell(row=rep_total_row, column=14, value=f"=IF(G{rep_total_row}=0,0,K{rep_total_row}/G{rep_total_row})")
    ws_rep.cell(row=rep_total_row, column=15, value=f"=(E{rep_total_row}*L{rep_total_row}*M{rep_total_row})/N{rep_total_row}")
    ws_rep.cell(row=rep_total_row, column=19, value=f"=P{rep_total_row}/Q{rep_total_row}")
    ws_rep.cell(row=rep_total_row, column=21, value=f"=T{rep_total_row}/R{rep_total_row}")
    ws_rep.cell(row=rep_total_row, column=22, value="Portfolio Benchmark")
    _apply_row_style(ws_rep, rep_total_row, rep_max_col, rep_formats, is_total=True)

    _add_coverage_cf(ws_rep, f"U{rep_start_row}:U{rep_end_row}")
    ws_rep.conditional_formatting.add(
        f"I{rep_start_row}:I{rep_end_row}",
        CellIsRule(operator="greaterThanOrEqual", formula=["8"], fill=RED_FILL, font=RED_FONT),
    )
    ws_rep.conditional_formatting.add(
        f"V{rep_start_row}:V{rep_end_row}",
        CellIsRule(operator="beginsWith", formula=['"CRITICAL"'], fill=RED_FILL, font=RED_FONT),
    )
    ws_rep.conditional_formatting.add(
        f"V{rep_start_row}:V{rep_end_row}",
        CellIsRule(operator="beginsWith", formula=['"HIGH"'], fill=AMBER_FILL, font=AMBER_FONT),
    )
    ws_rep.conditional_formatting.add(
        f"V{rep_start_row}:V{rep_end_row}",
        CellIsRule(operator="equal", formula=['"ON-TRACK"'], fill=GREEN_FILL, font=GREEN_FONT),
    )

    # ------------------------------------------------------------------
    # TAB 2: Regional_Coverage_Matrix
    # ------------------------------------------------------------------
    reg_max_col = 13
    _style_banner(
        ws_reg,
        reg_max_col,
        "REGIONAL & MANAGER FORECAST COVERAGE MATRIX (OPEN PIPELINE / REMAINING QUOTA)",
        "Live SUMIFS & COUNTIFS Aggregation from Rep_Coaching_Priorities & Stalled_Deals_Alert | Target Coverage >= 3.5x",
    )
    _style_section_bar(ws_reg, 3, reg_max_col, "1. REGIONAL COVERAGE & STALLED PIPELINE EXPOSURE")

    reg_headers = [
        "Region",
        "Active Reps",
        "Qualified Opps",
        "Open Engaging",
        "Stalled (>45d)",
        "Stalled Share (%)",
        "Stalled Pipeline ($)",
        "Q4 Won Revenue ($)",
        "Quarterly Quota ($)",
        "Remaining Quota ($)",
        "Open Pipeline ($)",
        "Coverage Ratio (x)",
        "Coverage Health",
    ]
    _style_header_row(ws_reg, 4, reg_headers)
    ws_reg.freeze_panes = "A5"

    r_agent_mgr = f"Rep_Coaching_Priorities!$B${rep_start_row}:$B${rep_end_row}"
    r_region = f"Rep_Coaching_Priorities!$C${rep_start_row}:$C${rep_end_row}"
    r_qopps = f"Rep_Coaching_Priorities!$E${rep_start_row}:$E${rep_end_row}"
    r_open_cnt = f"Rep_Coaching_Priorities!$H${rep_start_row}:$H${rep_end_row}"
    r_q4_won = f"Rep_Coaching_Priorities!$P${rep_start_row}:$P${rep_end_row}"
    r_quota = f"Rep_Coaching_Priorities!$Q${rep_start_row}:$Q${rep_end_row}"
    r_rem_q = f"Rep_Coaching_Priorities!$R${rep_start_row}:$R${rep_end_row}"
    r_open_val = f"Rep_Coaching_Priorities!$T${rep_start_row}:$T${rep_end_row}"

    s_mgr = f"Stalled_Deals_Alert!$C${stall_start_row}:$C${stall_end_row}"
    s_reg = f"Stalled_Deals_Alert!$D${stall_start_row}:$D${stall_end_row}"

    reg_formats = {
        2: FMT_INT, 3: FMT_INT, 4: FMT_INT, 5: FMT_INT, 6: FMT_PCT,
        7: FMT_CURR, 8: FMT_CURR, 9: FMT_CURR, 10: FMT_CURR, 11: FMT_CURR, 12: FMT_MULT,
    }

    reg_start = 5
    reg_end = reg_start + len(reg_df) - 1
    reg_total = reg_end + 1
    for idx, row in reg_df.iterrows():
        r = reg_start + idx
        ws_reg.cell(row=r, column=1, value=str(row["regional_office"]))
        ws_reg.cell(row=r, column=2, value=f"=COUNTIFS({r_region},A{r})")
        ws_reg.cell(row=r, column=3, value=f"=SUMIFS({r_qopps},{r_region},A{r})")
        ws_reg.cell(row=r, column=4, value=f"=SUMIFS({r_open_cnt},{r_region},A{r})")
        ws_reg.cell(row=r, column=5, value=f'=COUNTIFS({s_reg},A{r},{s_stat},"STALLED")')
        ws_reg.cell(row=r, column=6, value=f"=IF(D{r}=0,0,E{r}/D{r})")
        ws_reg.cell(row=r, column=7, value=f'=SUMIFS({s_val},{s_reg},A{r},{s_stat},"STALLED")')
        ws_reg.cell(row=r, column=8, value=f"=SUMIFS({r_q4_won},{r_region},A{r})")
        ws_reg.cell(row=r, column=9, value=f"=SUMIFS({r_quota},{r_region},A{r})")
        ws_reg.cell(row=r, column=10, value=f"=SUMIFS({r_rem_q},{r_region},A{r})")
        ws_reg.cell(row=r, column=11, value=f"=SUMIFS({r_open_val},{r_region},A{r})")
        ws_reg.cell(row=r, column=12, value=f"=IF(J{r}<=0,9.99,K{r}/J{r})")
        ws_reg.cell(row=r, column=13, value=f'=IF(L{r}<2.5,"UNDER-COVERED",IF(L{r}<3.5,"WATCH","HEALTHY"))')
        _apply_row_style(ws_reg, r, reg_max_col, reg_formats, zebra=(idx % 2 == 1))

    ws_reg.cell(row=reg_total, column=1, value="Total / All Regions")
    for col in [2, 3, 4, 5, 7, 8, 9, 10, 11]:
        col_l = get_column_letter(col)
        ws_reg.cell(row=reg_total, column=col, value=f"=SUM({col_l}{reg_start}:{col_l}{reg_end})")
    ws_reg.cell(row=reg_total, column=6, value=f"=IF(D{reg_total}=0,0,E{reg_total}/D{reg_total})")
    ws_reg.cell(row=reg_total, column=12, value=f"=IF(J{reg_total}<=0,9.99,K{reg_total}/J{reg_total})")
    ws_reg.cell(row=reg_total, column=13, value=f'=IF(L{reg_total}<2.5,"UNDER-COVERED",IF(L{reg_total}<3.5,"WATCH","HEALTHY"))')
    _apply_row_style(ws_reg, reg_total, reg_max_col, reg_formats, is_total=True)
    _add_coverage_cf(ws_reg, f"L{reg_start}:L{reg_end}", f"M{reg_start}:M{reg_end}")

    # Table 2 on Regional_Coverage_Matrix: Manager Coverage
    mgr_sec_row = reg_total + 2
    _style_section_bar(ws_reg, mgr_sec_row, reg_max_col, "2. SALES MANAGER COVERAGE & STALLED PIPELINE BREAKDOWN")
    mgr_hdr_row = mgr_sec_row + 1
    mgr_headers = ["Manager"] + reg_headers[1:]
    _style_header_row(ws_reg, mgr_hdr_row, mgr_headers)

    mgr_start = mgr_hdr_row + 1
    mgr_end = mgr_start + len(mgr_df) - 1
    mgr_total = mgr_end + 1
    for idx, row in mgr_df.iterrows():
        r = mgr_start + idx
        ws_reg.cell(row=r, column=1, value=str(row["manager"]))
        ws_reg.cell(row=r, column=2, value=f"=COUNTIFS({r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=3, value=f"=SUMIFS({r_qopps},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=4, value=f"=SUMIFS({r_open_cnt},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=5, value=f'=COUNTIFS({s_mgr},A{r},{s_stat},"STALLED")')
        ws_reg.cell(row=r, column=6, value=f"=IF(D{r}=0,0,E{r}/D{r})")
        ws_reg.cell(row=r, column=7, value=f'=SUMIFS({s_val},{s_mgr},A{r},{s_stat},"STALLED")')
        ws_reg.cell(row=r, column=8, value=f"=SUMIFS({r_q4_won},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=9, value=f"=SUMIFS({r_quota},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=10, value=f"=SUMIFS({r_rem_q},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=11, value=f"=SUMIFS({r_open_val},{r_agent_mgr},A{r})")
        ws_reg.cell(row=r, column=12, value=f"=IF(J{r}<=0,9.99,K{r}/J{r})")
        ws_reg.cell(row=r, column=13, value=f'=IF(L{r}<2.5,"UNDER-COVERED",IF(L{r}<3.5,"WATCH","HEALTHY"))')
        _apply_row_style(ws_reg, r, reg_max_col, reg_formats, zebra=(idx % 2 == 1))

    ws_reg.cell(row=mgr_total, column=1, value="Total / All Managers")
    for col in [2, 3, 4, 5, 7, 8, 9, 10, 11]:
        col_l = get_column_letter(col)
        ws_reg.cell(row=mgr_total, column=col, value=f"=SUM({col_l}{mgr_start}:{col_l}{mgr_end})")
    ws_reg.cell(row=mgr_total, column=6, value=f"=IF(D{mgr_total}=0,0,E{mgr_total}/D{mgr_total})")
    ws_reg.cell(row=mgr_total, column=12, value=f"=IF(J{mgr_total}<=0,9.99,K{mgr_total}/J{mgr_total})")
    ws_reg.cell(row=mgr_total, column=13, value=f'=IF(L{mgr_total}<2.5,"UNDER-COVERED",IF(L{mgr_total}<3.5,"WATCH","HEALTHY"))')
    _apply_row_style(ws_reg, mgr_total, reg_max_col, reg_formats, is_total=True)
    _add_coverage_cf(ws_reg, f"L{mgr_start}:L{mgr_end}", f"M{mgr_start}:M{mgr_end}")

    # ------------------------------------------------------------------
    # TAB 1: Exec_Pipeline_Velocity (Table 1 data starts on Row 5 -> =(B5*C5*D5)/E5)
    # ------------------------------------------------------------------
    exec_max_col = 10
    _style_banner(
        ws_exec,
        exec_max_col,
        "EXECUTIVE PIPELINE VELOCITY, STAGE-LEAKAGE & QUOTA COVERAGE PACK",
        f"Velocity Formula = (# Qualified Opps * Avg Deal Value * Win Rate %) / Avg Sales Cycle Days | Snapshot: {kpis['as_of_date']}",
    )
    _style_section_bar(ws_exec, 3, exec_max_col, "1. PIPELINE VELOCITY & COVERAGE BY REGION (LIVE FORMULAS)")

    exec_headers = [
        "Region",
        "Qualified Opps (#)",
        "Avg Deal Value ($)",
        "Win Rate (%)",
        "Avg Cycle Days",
        "Pipeline Velocity ($/day)",
        "Open Pipeline ($)",
        "Remaining Quota ($)",
        "Coverage Ratio (x)",
        "Stalled Deals (>45d)",
    ]
    _style_header_row(ws_exec, 4, exec_headers)
    ws_exec.freeze_panes = "A5"

    r_won_cnt = f"Rep_Coaching_Priorities!$F${rep_start_row}:$F${rep_end_row}"
    r_cls_cnt = f"Rep_Coaching_Priorities!$G${rep_start_row}:$G${rep_end_row}"
    r_won_rev = f"Rep_Coaching_Priorities!$J${rep_start_row}:$J${rep_end_row}"
    r_cyc_sum = f"Rep_Coaching_Priorities!$K${rep_start_row}:$K${rep_end_row}"

    exec_formats = {
        2: FMT_INT, 3: FMT_CURR, 4: FMT_PCT, 5: FMT_DEC1, 6: FMT_CURR,
        7: FMT_CURR, 8: FMT_CURR, 9: FMT_MULT, 10: FMT_INT,
    }

    ex_reg_start = 5
    ex_reg_end = ex_reg_start + len(reg_df) - 1
    ex_reg_total = ex_reg_end + 1

    for idx, row in reg_df.iterrows():
        r = ex_reg_start + idx
        reg_row_on_tab2 = reg_start + idx
        ws_exec.cell(row=r, column=1, value=str(row["regional_office"]))
        ws_exec.cell(row=r, column=2, value=f"=SUMIFS({r_qopps},{r_region},A{r})")
        ws_exec.cell(row=r, column=3, value=f"=SUMIFS({r_won_rev},{r_region},A{r})/SUMIFS({r_won_cnt},{r_region},A{r})")
        ws_exec.cell(row=r, column=4, value=f"=SUMIFS({r_won_cnt},{r_region},A{r})/SUMIFS({r_cls_cnt},{r_region},A{r})")
        ws_exec.cell(row=r, column=5, value=f"=SUMIFS({r_cyc_sum},{r_region},A{r})/SUMIFS({r_cls_cnt},{r_region},A{r})")
        ws_exec.cell(row=r, column=6, value=f"=(B{r}*C{r}*D{r})/E{r}")
        ws_exec.cell(row=r, column=7, value=f"=Regional_Coverage_Matrix!K{reg_row_on_tab2}")
        ws_exec.cell(row=r, column=8, value=f"=Regional_Coverage_Matrix!J{reg_row_on_tab2}")
        ws_exec.cell(row=r, column=9, value=f"=IF(H{r}<=0,9.99,G{r}/H{r})")
        ws_exec.cell(row=r, column=10, value=f"=Regional_Coverage_Matrix!E{reg_row_on_tab2}")
        _apply_row_style(ws_exec, r, exec_max_col, exec_formats, zebra=(idx % 2 == 1))

    ws_exec.cell(row=ex_reg_total, column=1, value="Portfolio Total / Weighted Avg")
    ws_exec.cell(row=ex_reg_total, column=2, value=f"=SUM(B{ex_reg_start}:B{ex_reg_end})")
    ws_exec.cell(row=ex_reg_total, column=3, value=f"=SUM({r_won_rev})/SUM({r_won_cnt})")
    ws_exec.cell(row=ex_reg_total, column=4, value=f"=SUM({r_won_cnt})/SUM({r_cls_cnt})")
    ws_exec.cell(row=ex_reg_total, column=5, value=f"=SUM({r_cyc_sum})/SUM({r_cls_cnt})")
    ws_exec.cell(row=ex_reg_total, column=6, value=f"=(B{ex_reg_total}*C{ex_reg_total}*D{ex_reg_total})/E{ex_reg_total}")
    ws_exec.cell(row=ex_reg_total, column=7, value=f"=SUM(G{ex_reg_start}:G{ex_reg_end})")
    ws_exec.cell(row=ex_reg_total, column=8, value=f"=SUM(H{ex_reg_start}:H{ex_reg_end})")
    ws_exec.cell(row=ex_reg_total, column=9, value=f"=IF(H{ex_reg_total}<=0,9.99,G{ex_reg_total}/H{ex_reg_total})")
    ws_exec.cell(row=ex_reg_total, column=10, value=f"=SUM(J{ex_reg_start}:J{ex_reg_end})")
    _apply_row_style(ws_exec, ex_reg_total, exec_max_col, exec_formats, is_total=True)
    _add_coverage_cf(ws_exec, f"I{ex_reg_start}:I{ex_reg_end}")

    # Table 2 on Exec_Pipeline_Velocity: Pipeline Velocity by Manager
    ex_mgr_sec = ex_reg_total + 2
    _style_section_bar(ws_exec, ex_mgr_sec, exec_max_col, "2. PIPELINE VELOCITY & COVERAGE BY SALES MANAGER")
    ex_mgr_hdr = ex_mgr_sec + 1
    _style_header_row(ws_exec, ex_mgr_hdr, ["Manager"] + exec_headers[1:])

    ex_mgr_start = ex_mgr_hdr + 1
    ex_mgr_end = ex_mgr_start + len(mgr_df) - 1
    for idx, row in mgr_df.iterrows():
        r = ex_mgr_start + idx
        mgr_row_on_tab2 = mgr_start + idx
        ws_exec.cell(row=r, column=1, value=str(row["manager"]))
        ws_exec.cell(row=r, column=2, value=f"=SUMIFS({r_qopps},{r_agent_mgr},A{r})")
        ws_exec.cell(row=r, column=3, value=f"=SUMIFS({r_won_rev},{r_agent_mgr},A{r})/SUMIFS({r_won_cnt},{r_agent_mgr},A{r})")
        ws_exec.cell(row=r, column=4, value=f"=SUMIFS({r_won_cnt},{r_agent_mgr},A{r})/SUMIFS({r_cls_cnt},{r_agent_mgr},A{r})")
        ws_exec.cell(row=r, column=5, value=f"=SUMIFS({r_cyc_sum},{r_agent_mgr},A{r})/SUMIFS({r_cls_cnt},{r_agent_mgr},A{r})")
        ws_exec.cell(row=r, column=6, value=f"=(B{r}*C{r}*D{r})/E{r}")
        ws_exec.cell(row=r, column=7, value=f"=Regional_Coverage_Matrix!K{mgr_row_on_tab2}")
        ws_exec.cell(row=r, column=8, value=f"=Regional_Coverage_Matrix!J{mgr_row_on_tab2}")
        ws_exec.cell(row=r, column=9, value=f"=IF(H{r}<=0,9.99,G{r}/H{r})")
        ws_exec.cell(row=r, column=10, value=f"=Regional_Coverage_Matrix!E{mgr_row_on_tab2}")
        _apply_row_style(ws_exec, r, exec_max_col, exec_formats, zebra=(idx % 2 == 1))
    _add_coverage_cf(ws_exec, f"I{ex_mgr_start}:I{ex_mgr_end}")

    # Table 3 on Exec_Pipeline_Velocity: Pipeline Velocity by Product Tier
    ex_tier_sec = ex_mgr_end + 2
    _style_section_bar(ws_exec, ex_tier_sec, exec_max_col, "3. PIPELINE VELOCITY BY PRODUCT TIER")
    ex_tier_hdr = ex_tier_sec + 1
    tier_headers = [
        "Product Tier",
        "Qualified Opps (#)",
        "Avg Deal Value ($)",
        "Win Rate (%)",
        "Avg Cycle Days",
        "Pipeline Velocity ($/day)",
        "Total Opps (#)",
        "Won Deals (#)",
        "Lost Deals (#)",
        "Won Revenue ($)",
    ]
    _style_header_row(ws_exec, ex_tier_hdr, tier_headers)
    tier_formats = {
        2: FMT_INT, 3: FMT_CURR, 4: FMT_PCT, 5: FMT_DEC1, 6: FMT_CURR,
        7: FMT_INT, 8: FMT_INT, 9: FMT_INT, 10: FMT_CURR,
    }
    ex_tier_start = ex_tier_hdr + 1
    ex_tier_end = ex_tier_start + len(tier_df) - 1
    for idx, row in tier_df.iterrows():
        r = ex_tier_start + idx
        ws_exec.cell(row=r, column=1, value=str(row["product_tier"]))
        ws_exec.cell(row=r, column=2, value=int(row["qualified_opps"]))
        ws_exec.cell(row=r, column=3, value=float(row["avg_deal_value"]))
        ws_exec.cell(row=r, column=4, value=float(row["win_rate"]))
        ws_exec.cell(row=r, column=5, value=float(row["avg_sales_cycle_days"]))
        ws_exec.cell(row=r, column=6, value=f"=(B{r}*C{r}*D{r})/E{r}")
        ws_exec.cell(row=r, column=7, value=int(row["total_opps"]))
        ws_exec.cell(row=r, column=8, value=int(row["won_opps"]))
        ws_exec.cell(row=r, column=9, value=int(row["lost_opps"]))
        ws_exec.cell(row=r, column=10, value=float(row["won_revenue"]))
        _apply_row_style(ws_exec, r, exec_max_col, tier_formats, zebra=(idx % 2 == 1))

    # Table 4 on Exec_Pipeline_Velocity: Stage-to-Stage Leakage Funnel
    ex_leak_sec = ex_tier_end + 2
    _style_section_bar(ws_exec, ex_leak_sec, exec_max_col, "4. STAGE-TO-STAGE CONVERSION & PIPELINE LEAKAGE FUNNEL")
    ex_leak_hdr = ex_leak_sec + 1
    leak_headers = [
        "Funnel Stage",
        "Deal Count (#)",
        "Pipeline / Won Value ($)",
        "Share of Created (%)",
        "Step Conversion (%)",
        "Leakage / Hold (#)",
        "Leakage Rate (%)",
        "Diagnostic Note",
        "",
        "",
    ]
    _style_header_row(ws_exec, ex_leak_hdr, leak_headers)
    leak_formats = {2: FMT_INT, 3: FMT_CURR, 4: FMT_PCT, 5: FMT_PCT, 6: FMT_INT, 7: FMT_PCT}
    ex_leak_start = ex_leak_hdr + 1
    for idx, row in leak_df.iterrows():
        r = ex_leak_start + idx
        ws_exec.cell(row=r, column=1, value=str(row["funnel_step"]))
        ws_exec.cell(row=r, column=2, value=int(row["deal_count"]))
        ws_exec.cell(row=r, column=3, value=float(row["pipeline_value"]))
        ws_exec.cell(row=r, column=4, value=f"=B{r}/$B${ex_leak_start}")
        if idx == 0:
            ws_exec.cell(row=r, column=5, value=1.0)
            ws_exec.cell(row=r, column=6, value=0)
            ws_exec.cell(row=r, column=7, value=0.0)
        else:
            prev_r = r - 1
            ws_exec.cell(row=r, column=5, value=f"=B{r}/B{prev_r}")
            ws_exec.cell(row=r, column=6, value=f"=B{prev_r}-B{r}")
            ws_exec.cell(row=r, column=7, value=f"=F{r}/B{prev_r}")
        ws_exec.merge_cells(start_row=r, start_column=8, end_row=r, end_column=10)
        ws_exec.cell(row=r, column=8, value=str(row["leakage_note"]))
        _apply_row_style(ws_exec, r, exec_max_col, leak_formats, zebra=(idx % 2 == 1))

    # Merge header cols 8..10 for Diagnostic Note
    ws_exec.merge_cells(start_row=ex_leak_hdr, start_column=8, end_row=ex_leak_hdr, end_column=10)

    for ws in [ws_exec, ws_reg, ws_rep, ws_stall]:
        _auto_fit_columns(ws)

    wb.save(target)
    return target

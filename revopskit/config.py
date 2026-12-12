"""Configuration constants and directory paths for the RevOps Pipeline Engine."""

from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
EXCEL_DIR = ROOT_DIR / "excel"
IMAGES_DIR = ROOT_DIR / "images"
ASSETS_DIR = ROOT_DIR / "assets"

WORKBOOK_PATH = EXCEL_DIR / "Weekly_RevOps_Pipeline_Pack.xlsx"
SNAPSHOT_PATH = ASSETS_DIR / "readout_snapshot.json"

DEFAULT_SEED = 42
DEFAULT_NUM_OPPS = 8800
STALLED_AGE_THRESHOLD_DAYS = 45  # 75th-percentile closed cycle duration benchmark
COVERAGE_CRITICAL_THRESHOLD = 2.5
COVERAGE_HEALTHY_THRESHOLD = 3.5

REGIONS = ["East", "Central", "West"]

SERIES_TO_TIER = {
    "GTK": "Enterprise",
    "GTX": "Mid-Market",
    "MG": "Core",
}

DEAL_STAGES = ["Prospecting", "Engaging", "Won", "Lost"]
QUALIFIED_STAGES = {"Engaging", "Won", "Lost"}
CLOSED_STAGES = {"Won", "Lost"}

AS_OF_DATE = "2024-12-31"
Q4_START_DATE = "2024-10-01"

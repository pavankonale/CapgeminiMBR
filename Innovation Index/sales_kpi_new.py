"""
Sales KPI Generation - Step 1
Extracts sales performance metrics from MBR Excel data
"""

import json
import datetime
import warnings
from pathlib import Path
import openpyxl
import numpy as np
from dateutil.relativedelta import relativedelta

warnings.filterwarnings("ignore")

# ───────────────────────────────────────────────────────────────
# CONSTANTS
# ───────────────────────────────────────────────────────────────
MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

# KPIs that must be treated as percentages
PERCENT_KPIS = {
    "Sales Forecasting Accuracy (SFA)",
    "Bias"
}

# ───────────────────────────────────────────────────────────────
# HELPERS
# ───────────────────────────────────────────────────────────────
def generate_rolling_13_months(selected_month):
    """
    Generate 13-month rolling period ending at selected_month
    Example: "May'26" → ["May'25", "Jun'25", ..., "May'26"]
    """
    # Parse selected_month (e.g., "May'26")
    month_abbr, year_short = selected_month.split("'")

    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
    }
    month_names = {v: k for k, v in month_map.items()}

    selected_month_num = month_map.get(month_abbr)
    selected_year = int(f"20{year_short}")

    # Start 12 months before selected month
    end_date = datetime.datetime(selected_year, selected_month_num, 1)
    start_date = end_date - relativedelta(months=12)

    # Generate 13-month list
    rolling_months = []
    current_date = start_date

    for _ in range(13):
        month_name = month_names[current_date.month]
        year_str = str(current_date.year)[2:]
        rolling_months.append(f"{month_name}'{year_str}")
        current_date += relativedelta(months=1)

    return rolling_months


def generate_full_year_months(year):
    """
    Generate 12 months for a full year (Jan - Dec)
    Example: 2025 → ["Jan'25", "Feb'25", ..., "Dec'25"]
    """
    year_short = str(year)[2:]
    return [f"{month}'{year_short}" for month in MONTHS]


def fmt_month(v):
    """
    Normalize month format to "May'26" regardless of input format
    Handles: datetime, "May 26", "May-26", "May 2026", "May'26", "Jan 26", "25-Jan", "26 Jan"
    PMI Key Indicators: Excel interprets "25-Jan" as date 2026-01-25 (day 25 = year '25)
    """
    import re

    if isinstance(v, datetime.datetime):
        # Excel datetime: 2026-01-25 means "25-Jan" (day becomes year)
        # Check if day is 25 or 26 to determine intended year
        if v.day == 25:
            return v.strftime("%b'25")  # Jan 2025
        elif v.day == 26:
            return v.strftime("%b'26")  # Jan 2026
        else:
            # Standard datetime formatting
            return v.strftime("%b'%y")

    if isinstance(v, str):
        v = v.strip()

        # Already in correct format "May'26"
        if "'" in v:
            return v

        # Handle "May 26", "May-26", "May 2026", "Jan 26" (Month first)
        match = re.match(r"([A-Za-z]{3})\s*[-\s]*(\d{2,4})", v)
        if match:
            month_abbr = match.group(1)
            year = match.group(2)
            if len(year) == 4:
                year = year[2:]  # Convert 2026 → 26
            return f"{month_abbr}'{year}"

        # Handle "25-Jan", "26 Jan", "2025-Jan" (Year first)
        match = re.match(r"(\d{2,4})\s*[-\s]*([A-Za-z]{3})", v)
        if match:
            year = match.group(1)
            month_abbr = match.group(2)
            if len(year) == 4:
                year = year[2:]  # Convert 2025 → 25
            return f"{month_abbr}'{year}"

    return str(v).strip()


def sheet_rows(ws):
    return [
        list(r) for r in ws.iter_rows(values_only=True)
        if any(c is not None for c in r)
    ]

def find_row_pmi(rows, kpi_name, sub_kpi=None):
    """
    Find row in PMI Key Indicators structure
    Column A: KPI name, Column B: Sub-KPI type

    Args:
        rows: All rows from sheet
        kpi_name: KPI name to search in Column A (e.g., "Sales Forecasting Accuracy")
        sub_kpi: Sub-KPI value in Column B (e.g., "M-1", "%", "TOTAL"). None = any match

    Returns:
        Matching row or None
    """
    kpi_lower = kpi_name.lower()

    for r in rows:
        if len(r) < 2:  # Need at least 2 columns
            continue

        col_a = r[0]  # KPI name
        col_b = r[1]  # Sub-KPI

        # Check if Column A matches KPI name
        if isinstance(col_a, str) and kpi_lower in col_a.lower():
            # If sub_kpi specified, check Column B
            if sub_kpi is not None:
                if isinstance(col_b, str) and sub_kpi.upper() in col_b.upper():
                    return r
            else:
                # No sub_kpi filter, return first match
                return r

    return None

# ───────────────────────────────────────────────────────────────
# STANDARD SERIES EXTRACTION (NON–PERCENT KPIs) - PMI Structure
# ───────────────────────────────────────────────────────────────
def extract_series(ws, label, selected_month, sub_kpi=None, start_col=2):
    """
    Extract series with 13-month rolling trend from PMI Key Indicators
    PMI Structure: Row 1 = Header, Column A = KPI, Column B = Sub-KPI, Data starts Column C (index 2)
    """
    rows = sheet_rows(ws)

    # PMI structure: Header is always Row 1 (index 0)
    header = rows[0]

    # Find data row using PMI structure (Column A + Column B matching)
    row = find_row_pmi(rows, label, sub_kpi)

    if row is None:
        print(f"[WARNING] Could not find row for KPI: {label}, Sub-KPI: {sub_kpi}")
        return {}, {}, {}

    # PMI structure: Data starts at start_col (default=2, which is Column C)
    months = [fmt_month(h) for h in header[start_col:]]
    values = row[start_col:]

    # Generate rolling 13 months
    rolling_months = generate_rolling_13_months(selected_month)

    # Build series with null safety
    series = {}
    for m, v in zip(months, values):
        if m in rolling_months:
            try:
                if v is not None and v != '':
                    series[m] = float(v)
            except (ValueError, TypeError):
                pass  # Skip non-numeric values

    # Order by rolling months
    ordered = {m: series[m] for m in rolling_months if m in series}

    # NEW: Extract PY and CY full year trends
    month_abbr, year_short = selected_month.split("'")
    selected_year = int(f"20{year_short}")

    # Get selected month index (1-12)
    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
    }
    selected_month_index = month_map.get(month_abbr)

    # PY Full Year (Previous Year Jan-Dec)
    py_year = selected_year - 1
    py_months = generate_full_year_months(py_year)
    py_full_year_trend = {}
    for m in py_months:
        try:
            if m in months:
                idx = months.index(m)
                val = values[idx]
                if val is not None and val != '':
                    py_full_year_trend[m] = float(val)
                else:
                    py_full_year_trend[m] = 0.0
            else:
                py_full_year_trend[m] = 0.0
        except (ValueError, TypeError, IndexError):
            py_full_year_trend[m] = 0.0

    # CY Full Year (Current Year Jan-Dec, actual for YTD only)
    cy_year = selected_year
    cy_months = generate_full_year_months(cy_year)
    cy_full_year_trend = {}
    for i, m in enumerate(cy_months):
        month_num = i + 1
        try:
            if month_num <= selected_month_index:
                # YTD months - use actual data
                if m in months:
                    idx = months.index(m)
                    val = values[idx]
                    if val is not None and val != '':
                        cy_full_year_trend[m] = float(val)
                    else:
                        cy_full_year_trend[m] = 0.0
                else:
                    cy_full_year_trend[m] = 0.0
            else:
                # Future months - show 0
                cy_full_year_trend[m] = 0.0
        except (ValueError, TypeError, IndexError):
            cy_full_year_trend[m] = 0.0

    return ordered, py_full_year_trend, cy_full_year_trend

# ───────────────────────────────────────────────────────────────
# % KPI SERIES + TARGET EXTRACTION (SFA & BIAS ONLY) - PMI Structure
# ───────────────────────────────────────────────────────────────
def extract_series_with_target(ws, label, selected_month, sub_kpi=None, start_col=2):
    """
    Extract percentage series with target and 13-month rolling trend from PMI Key Indicators
    PMI Structure: Row 1 = Header, Column A = KPI, Column B = Sub-KPI, Data starts Column C (index 2)

    Note: PMI Key Indicators may not have explicit Target column - targets will be None
    """
    rows = sheet_rows(ws)

    # PMI structure: Header is always Row 1 (index 0)
    header = rows[0]

    # Find data row using PMI structure
    row = find_row_pmi(rows, label, sub_kpi)

    if row is None:
        print(f"[WARNING] Could not find row for KPI: {label}, Sub-KPI: {sub_kpi}")
        return {}, None, {}, {}

    # PMI structure: Data starts at start_col (default=2, which is Column C)
    months = [fmt_month(h) for h in header[start_col:]]
    values = row[start_col:]

    # Try to find Target or FY Target column (may not exist in PMI file)
    target_col = None
    target_col_name = None
    for i, h in enumerate(header):
        if isinstance(h, str):
            h_lower = h.strip().lower()
            if h_lower == "target" or h_lower == "fy target":
                target_col = i
                target_col_name = h.strip()
                print(f"[INFO] Found target column: '{target_col_name}' at index {i}")
                break

    # Generate rolling 13 months
    rolling_months = generate_rolling_13_months(selected_month)

    # Convert decimals → percentages
    series = {
        m: round(float(v) * 100, 2)
        for m, v in zip(months, values)
        if m in rolling_months and v is not None
    }

    target = None
    if target_col is not None and target_col < len(row) and row[target_col] is not None:
        target = round(float(row[target_col]) * 100, 2)
        print(f"[INFO] {label} - {target_col_name}: {target}%")

    # Order by rolling months
    ordered = {m: series[m] for m in rolling_months if m in series}

    # NEW: Extract PY and CY full year trends
    month_abbr, year_short = selected_month.split("'")
    selected_year = int(f"20{year_short}")

    # Get selected month index (1-12)
    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
    }
    selected_month_index = month_map.get(month_abbr)

    # PY Full Year (Previous Year Jan-Dec)
    py_year = selected_year - 1
    py_months = generate_full_year_months(py_year)
    py_full_year_trend = {}
    for m in py_months:
        if m in months:
            idx = months.index(m)
            val = values[idx]
            if val is not None:
                py_full_year_trend[m] = round(float(val) * 100, 2)

    # CY Full Year (Current Year Jan-Dec, actual for YTD only)
    cy_year = selected_year
    cy_months = generate_full_year_months(cy_year)
    cy_full_year_trend = {}
    for i, m in enumerate(cy_months):
        month_num = i + 1
        if month_num <= selected_month_index and m in months:
            # YTD months - use actual data
            idx = months.index(m)
            val = values[idx]
            if val is not None:
                cy_full_year_trend[m] = round(float(val) * 100, 2)
        else:
            # Future months - show 0
            cy_full_year_trend[m] = 0.0

    return ordered, target, py_full_year_trend, cy_full_year_trend

# ───────────────────────────────────────────────────────────────
# STANDARD METRIC CALCULATIONS (NON–PERCENT KPIs)
# ───────────────────────────────────────────────────────────────
def compute_metrics(series, selected_month):
    months = list(series.keys())
    values = np.array(list(series.values()))

    idx = months.index(selected_month)
    cm = values[idx]

    l3m_avg = values[idx-3:idx].mean()
    delta = cm - l3m_avg

    trend = (
        "Improving" if delta > 0 else
        "Declining" if delta < 0 else
        "Flat"
    )

    ytd_avg = values[:idx+1].mean()

    return {
        "Actual": round(cm, 2),
        "CM_vs_L3M": {"Trend": trend, "Delta": round(delta, 2)},
        "L3M_Avg": round(l3m_avg, 2),
        "Pct_Change_vs_L3M": round(delta / l3m_avg * 100, 2),
        "YTD_Avg": round(ytd_avg, 2),
        "Pct_YTD_from_CM": round((cm - ytd_avg) / ytd_avg * 100, 2)
    }

# ───────────────────────────────────────────────────────────────
# % KPI METRICS (SFA & BIAS ONLY)
# ───────────────────────────────────────────────────────────────
def compute_metrics_pct(series, target, selected_month):
    months = list(series.keys())
    values = np.array(list(series.values()))
    idx = months.index(selected_month)

    cm = values[idx]
    l3m_vals = values[idx-3:idx]
    l3m_avg = l3m_vals.mean()

    advanced_indicator = (
        "Continuous 3M Red (Out of the fixed set target)"
        if target is not None and all(v < target for v in l3m_vals)
        else "Within Target"
    )

    return {
        "Actual": round(cm, 2),
        "Target": target,
        "Achievement": round(cm - target, 2) if target is not None else None,
        "Advanced_Indicator": advanced_indicator,
        "CM_vs_L3M": {
            "Trend": "Improving" if cm > l3m_avg else
                     "Declining" if cm < l3m_avg else "Flat",
            "Delta": round(cm - l3m_avg, 2)
        },
        "L3M_Avg": round(l3m_avg, 2)
    }

# ───────────────────────────────────────────────────────────────
# WORKFLOW FUNCTION (Lambda-compatible)
# ───────────────────────────────────────────────────────────────
def generate_sales_kpis_workflow(excel_path, sheet_name, selected_month, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        excel_path: Path to input Excel file
        sheet_name: Sheet name to read (e.g., "Key Indicator's")
        selected_month: Selected reporting month (e.g., "May'26")
        output_path: Output JSON file path

    Returns:
        dict: Generated Sales KPI data
    """
    print("=" * 80)
    print("Generating Sales KPIs")
    print("=" * 80)
    print(f"[INFO] Excel File: {excel_path}")
    print(f"[INFO] Sheet: {sheet_name}")
    print(f"[INFO] Selected Month: {selected_month}")
    print(f"[INFO] Output: {output_path}")

    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws_ki = wb[sheet_name]

    # PMI Key Indicators KPI mapping: (KPI_name, Sub-KPI, is_percentage)
    KPI_MAP = {
        "Sales Forecasting Accuracy (SFA)": ("Sales Forecasting Accuracy", "M-1", True),
        "Bias": ("Bias", "M-1", True),
        "MI ECC": ("MI Activities", "No of ECC", False),
        "MI Cities": ("MI Activities", "No of cities", False),
        "IPM DSD": ("IPM DSD", "All Channel", False),
        "IPM Availability": ("IPM Availability", "All Channel", False),
        "Visibility": ("Visibility Expansion Ach", "TOTAL", False),
    }

    output = {}

    for kpi, (kpi_name, sub_kpi, is_percent) in KPI_MAP.items():
        print(f"\n[INFO] Processing: {kpi} -> KPI: '{kpi_name}', Sub-KPI: '{sub_kpi}'")

        if is_percent:
            series, target, py_trend, cy_trend = extract_series_with_target(ws_ki, kpi_name, selected_month, sub_kpi=sub_kpi)

            # Check if we have data
            if not series or selected_month not in series:
                print(f"[WARNING] {kpi}: No data found for {selected_month}, using zero metrics")
                metrics = {
                    "Actual": 0.0,
                    "Target": target,
                    "Achievement": 0.0 if target else None,
                    "Advanced_Indicator": "No Data",
                    "CM_vs_L3M": {"Trend": "No Data", "Delta": 0.0},
                    "L3M_Avg": 0.0
                }
            else:
                metrics = compute_metrics_pct(series, target, selected_month)
        else:
            series, py_trend, cy_trend = extract_series(ws_ki, kpi_name, selected_month, sub_kpi=sub_kpi)

            # Check if selected_month exists in series
            if not series or selected_month not in series:
                print(f"[WARNING] {kpi}: No data found for {selected_month}, using zero metrics")
                metrics = {
                    "Actual": 0.0,
                    "CM_vs_L3M": {"Trend": "No Data", "Delta": 0.0},
                    "L3M_Avg": 0.0,
                    "Pct_Change_vs_L3M": 0.0,
                    "YTD_Avg": 0.0,
                    "Pct_YTD_from_CM": 0.0
                }
            else:
                metrics = compute_metrics(series, selected_month)


        output[kpi] = {
            "Monthly": {
                "Month": selected_month,
                **metrics
            },
            "Trend_Line": series,
            "PY_Full_Year_Trend": py_trend,
            "CY_Full_Year_Trend": cy_trend
        }

    wb.close()

    # Write output JSON
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"\n[OK] Sales KPIs generated: {output_path}")
    print(f"[OK] Reporting Month: {selected_month}")
    print("=" * 80)

    return output


# ───────────────────────────────────────────────────────────────
# MAIN (Local CLI)
# ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    excel_path = r"C:\Users\h19\OneDrive - Capgemini\Desktop\vscode\PMI Key Indicators.xlsx"
    sheet_name = "PMI Key Indicators"
    selected_month = "May'26"
    output_path = "sales_input_kpi.json"

    result = generate_sales_kpis_workflow(excel_path, sheet_name, selected_month, output_path)

    print(f"\n[OK] Sales KPI JSON written to: {output_path}")

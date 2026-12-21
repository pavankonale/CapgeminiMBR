import json
import datetime
from pathlib import Path
import warnings
import openpyxl
import numpy as np

warnings.filterwarnings("ignore")

# ═══════════════════════════════════════════════════════════════
# CONSTANTS (no hardcoded dates - passed as parameters)
# ═══════════════════════════════════════════════════════════════
MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

# ═══════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════
def generate_rolling_13_months(selected_month):
    """
    Generate 13-month rolling period ending at selected_month
    Example: "May'26" → ["May'25", "Jun'25", ..., "May'26"]
    """
    from datetime import datetime
    from dateutil.relativedelta import relativedelta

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
    end_date = datetime(selected_year, selected_month_num, 1)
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


def fmt_month(v):
    """
    Normalize month format to "May'26" regardless of input format
    Handles: datetime, "May 26", "May-26", "May 2026", "May'26", "Jan 26", "25-Jan", "26 Jan"
    PMI Key Indicators: Excel interprets "25-Jan" as date 2026-01-25 (day 25 = year '25)
    """
    import re

    if isinstance(v, (datetime.date, datetime.datetime)):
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

        # Handle "25-Jan", "26 Jun", "2025-Jan" (Year first)
        match = re.match(r"(\d{2,4})\s*[-\s]*([A-Za-z]{3})", v)
        if match:
            year = match.group(1)
            month_abbr = match.group(2)
            if len(year) == 4:
                year = year[2:]  # Convert 2025 → 25
            return f"{month_abbr}'{year}"

    return str(v).strip()

def generate_full_year_months(year):
    """
    Generate 12 months for a full year (Jan - Dec)
    Example: 2025 → ["Jan'25", "Feb'25", ..., "Dec'25"]
    """
    year_short = str(year)[2:]
    return [f"{month}'{year_short}" for month in MONTHS]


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
        kpi_name: KPI name to search in Column A (e.g., "Customer Fill Rate")
        sub_kpi: Sub-KPI value in Column B (e.g., "%", "Mio $"). None = any match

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

# ═══════════════════════════════════════════════════════════════
# FLEXIBLE TARGET EXTRACTION (handles both "Target" and "FY Target")
# ═══════════════════════════════════════════════════════════════
def extract_target(header, row):
    """
    Flexible target extraction - tries multiple column name patterns
    Tries: "FY Target", "Target", "FY_Target", "target"
    """
    target_patterns = ["fy target", "target", "fy_target", "fytarget"]

    for i, h in enumerate(header):
        if isinstance(h, str):
            h_lower = h.strip().lower()
            if any(pattern in h_lower for pattern in target_patterns):
                if row[i] is not None:
                    print(f"[INFO] Found target column: '{h}' at index {i}")
                    return float(row[i])

    print(f"[WARN] No target column found (tried: {target_patterns})")
    return None

# ═══════════════════════════════════════════════════════════════
# EXTRACT % KPI (CFR / Innovation Index) - PMI Structure
# ═══════════════════════════════════════════════════════════════
def extract_pct_kpi(ws, label, selected_month, sub_kpi=None, start_col=2):
    """
    Extract percentage KPI with 13-month rolling trend from PMI Key Indicators
    PMI Structure: Row 1 = Header, Column A = KPI, Column B = Sub-KPI, Data starts Column C (index 2)
    """
    from datetime import datetime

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

    # Generate rolling 13 months
    rolling_months = generate_rolling_13_months(selected_month)

    series = {
        m: round(float(v) * 100, 1)
        for m, v in zip(months, values)
        if m in rolling_months and isinstance(v, (int, float))
    }

    # Flexible target extraction
    target = extract_target(header, row)
    if target is not None:
        target = round(target * 100, 1)  # Convert to percentage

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
            if isinstance(val, (int, float)):
                py_full_year_trend[m] = round(float(val) * 100, 1)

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
            if isinstance(val, (int, float)):
                cy_full_year_trend[m] = round(float(val) * 100, 1)
        else:
            # Future months - show 0
            cy_full_year_trend[m] = 0.0

    return ordered, target, py_full_year_trend, cy_full_year_trend

# ═══════════════════════════════════════════════════════════════
# EXTRACT ABS KPI (LOGD) - PMI Structure
# ═══════════════════════════════════════════════════════════════
def extract_abs_kpi(ws, label, selected_month, sub_kpi=None, start_col=2):
    """
    Extract absolute value KPI with 13-month rolling trend from PMI Key Indicators
    PMI Structure: Row 1 = Header, Column A = KPI, Column B = Sub-KPI, Data starts Column C (index 2)
    """
    from datetime import datetime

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

    # Generate rolling 13 months
    rolling_months = generate_rolling_13_months(selected_month)

    series = {
        m: float(v)
        for m, v in zip(months, values)
        if m in rolling_months and isinstance(v, (int, float))
    }

    # Flexible target extraction
    target = extract_target(header, row)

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
            if isinstance(val, (int, float)):
                py_full_year_trend[m] = float(val)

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
            if isinstance(val, (int, float)):
                cy_full_year_trend[m] = float(val)
        else:
            # Future months - show 0
            cy_full_year_trend[m] = 0.0

    return ordered, target, py_full_year_trend, cy_full_year_trend

# ═══════════════════════════════════════════════════════════════
# KPI 1: CUSTOMER FILL RATE
# ═══════════════════════════════════════════════════════════════
def compute_customer_fill_rate(series, target, selected_month, py_trend=None, cy_trend=None):
    months = list(series.keys())
    values = list(series.values())

    # Handle missing month
    if selected_month not in months:
        return {
            "Month": selected_month,
            "Actual_%": 0.0,
            "Target_%": target,
            "Achievement_%": 0.0 if target else None,
            "Advanced_Indicator": "No Data",
            "Trend_Line_%": series,
            "PY_Full_Year_Trend_%": py_trend or {},
            "CY_Full_Year_Trend_%": cy_trend or {}
        }

    idx = months.index(selected_month)
    cm = values[idx]
    l2m = values[max(0, idx-2):idx]

    advanced_indicator = (
        "RED – Continuous last 2 months below target"
        if target is not None and len(l2m) == 2 and all(v < target for v in l2m)
        else "Within Target"
    )

    result = {
        "Month": selected_month,
        "Actual_%": cm,
        "Target_%": target,
        "Achievement_%": round(cm - target, 1) if target is not None else None,
        "Advanced_Indicator": advanced_indicator,
        "Trend_Line_%": series
    }

    # Add PY and CY trends if provided
    if py_trend is not None:
        result["PY_Full_Year_Trend_%"] = py_trend
    if cy_trend is not None:
        result["CY_Full_Year_Trend_%"] = cy_trend

    return result

# ═══════════════════════════════════════════════════════════════
# KPI 2: LOGD
# ═══════════════════════════════════════════════════════════════
def compute_logd(series, year_target, selected_month, py_trend=None, cy_trend=None):
    months = list(series.keys())
    values = np.array(list(series.values()))

    # Handle missing month
    if selected_month not in months:
        return {
            "YTD_Value": 0.0,
            "Year_Target": year_target,
            "Achievement": 0.0 if year_target else None,
            "Advanced_Indicator": "No Data",
            "Trend_Line": series,
            "PY_Full_Year_Trend": py_trend or {},
            "CY_Full_Year_Trend": cy_trend or {}
        }

    idx = months.index(selected_month)
    ytd_value = values[:idx+1].sum()

    advanced_indicator = (
        "EXCEEDS YEAR TARGET"
        if year_target and ytd_value > year_target
        else "Within Target"
    )

    result = {
        "YTD_Value": round(ytd_value, 2),
        "Year_Target": year_target,
        "Achievement": round(ytd_value - year_target, 2)
        if year_target else None,
        "Advanced_Indicator": advanced_indicator,
        "Trend_Line": series
    }

    # Add PY and CY trends if provided
    if py_trend is not None:
        result["PY_Full_Year_Trend"] = py_trend
    if cy_trend is not None:
        result["CY_Full_Year_Trend"] = cy_trend

    return result

# ═══════════════════════════════════════════════════════════════
# ✨ KPI 3: INNOVATION INDEX
# ═══════════════════════════════════════════════════════════════
def compute_innovation_index(series, selected_month, py_trend=None, cy_trend=None):
    months = list(series.keys())
    values = list(series.values())

    # Handle missing month
    if selected_month not in months:
        return {
            "Month": selected_month,
            "Actual_%": 0.0,
            "Achievement_vs_Previous_Month_%": None,
            "Trend_Line_%": series,
            "PY_Full_Year_Trend_%": py_trend or {},
            "CY_Full_Year_Trend_%": cy_trend or {}
        }

    idx = months.index(selected_month)
    current_value = values[idx]

    prev_value = values[idx - 1] if idx > 0 else None
    achievement = (
        round(current_value - prev_value, 1)
        if prev_value is not None else None
    )

    result = {
        "Month": selected_month,
        "Actual_%": current_value,
        "Achievement_vs_Previous_Month_%": achievement,
        "Trend_Line_%": series
    }

    # Add PY and CY trends if provided
    if py_trend is not None:
        result["PY_Full_Year_Trend_%"] = py_trend
    if cy_trend is not None:
        result["CY_Full_Year_Trend_%"] = cy_trend

    return result

# ═══════════════════════════════════════════════════════════════
# WORKFLOW FUNCTION (Lambda-compatible)
# ═══════════════════════════════════════════════════════════════
def generate_fill_rate_kpis_workflow(excel_path, sheet_name, selected_month, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        excel_path: Path to Excel file
        sheet_name: Excel sheet name (e.g., "Key Indicator's")
        selected_month: Month in format "May'26"
        output_path: Output JSON file path

    Returns:
        dict: Generated KPI JSON data
    """
    print("="*80)
    print("Fill Rate / LOGD / Innovation KPI Generation (Flexible Version)")
    print("="*80)
    print(f"Excel: {excel_path}")
    print(f"Sheet: {sheet_name}")
    print(f"Month: {selected_month}")
    print(f"Output: {output_path}")

    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb[sheet_name]

    print("\n[INFO] Extracting Customer Fill Rate...")
    cfr_series, cfr_target, cfr_py_trend, cfr_cy_trend = extract_pct_kpi(ws, "Customer Fill Rate", selected_month, sub_kpi="%")
    cfr_kpi = compute_customer_fill_rate(cfr_series, cfr_target, selected_month, cfr_py_trend, cfr_cy_trend)

    print("\n[INFO] Extracting LOGD...")
    logd_series, logd_target, logd_py_trend, logd_cy_trend = extract_abs_kpi(ws, "LOGD", selected_month, sub_kpi="Mio $")
    logd_kpi = compute_logd(logd_series, logd_target, selected_month, logd_py_trend, logd_cy_trend)

    print("\n[INFO] Extracting Innovation Index...")
    innovation_series, _, innovation_py_trend, innovation_cy_trend = extract_pct_kpi(ws, "Innovation Index", selected_month, sub_kpi="%")
    innovation_kpi = compute_innovation_index(innovation_series, selected_month, innovation_py_trend, innovation_cy_trend)

    output = {
        "Customer_Fill_Rate": cfr_kpi,
        "LOGD": logd_kpi,
        "Innovation_Index": innovation_kpi
    }

    wb.close()

    # Save to file
    Path(output_path).write_text(json.dumps(output, indent=2))

    print(f"\n[OK] Operations KPIs generated for {selected_month}")
    print(f"[OK] Output saved to: {output_path}")
    print("="*80)

    return output


# ═══════════════════════════════════════════════════════════════
# MAIN (Local CLI)
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Generate Operations KPIs (Flexible Target Column)')
    parser.add_argument('--excel', type=str, required=True, help='Path to Excel file')
    parser.add_argument('--sheet', type=str, default='PMI Key Indicators', help='Sheet name')
    parser.add_argument('--month', type=str, required=True, help="Month in format May'26")
    parser.add_argument('--output', type=str, default='operations_innovation_insights.json', help='Output JSON file')

    args = parser.parse_args()

    result = generate_fill_rate_kpis_workflow(
        excel_path=args.excel,
        sheet_name=args.sheet,
        selected_month=args.month,
        output_path=args.output
    )

    print(f"\n[SUCCESS] JSON output generated!")
    print(json.dumps(result, indent=2))

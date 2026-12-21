"""
OI (Operating Income) KPI Script with Auto-Detection
Works with both June26 (header=0) and Dec25 (header=2) formats
Auto-detects: header row, current year, RF pattern
"""

import pandas as pd
import numpy as np
import re
import unicodedata
import json
from pathlib import Path
from typing import Dict

# ---------------------------------------------------------
# CONFIG (defaults for local execution)
# ---------------------------------------------------------
FILE_PATH = r"C:\Users\vaggarwa4\Downloads\MBRData_Dec25\MBRData_Dec25\PMI P&L Database.xlsx"
SHEET_NAME = "P&L"
OUTPUT_JSON_PATH = Path(r"C:\Users\vaggarwa4\Downloads\oi_kpi_output.json")

FY_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

NOR_MANUAL_MAPPINGS = {"nrexsa", "salesallowances"}
CI_MANUAL_MAPPINGS = {"dme", "tradeandsellingexp", "mbbf"}
GA_MANUAL_MAPPINGS = {"ga"}

# ---------------------------------------------------------
# NORMALIZATION
# ---------------------------------------------------------
def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return re.sub(r"[^\w]", "", text.lower())

# ---------------------------------------------------------
# AUTO-DETECT HEADER ROW
# ---------------------------------------------------------
def detect_header_row(path: str, sheet: str) -> int:
    """
    Automatically detect which row contains the proper headers.
    Checks rows 0, 1, 2, 3 for the presence of expected column names.
    """
    print("[INFO] Auto-detecting header row...")

    required_patterns = ["variance", "manual", "account", "period"]

    for header_row in [0, 1, 2, 3]:
        try:
            df = pd.read_excel(path, sheet_name=sheet, header=header_row, nrows=5)
            columns_lower = [str(col).lower() for col in df.columns]
            matches = sum(1 for pattern in required_patterns if any(pattern in col for col in columns_lower))

            if matches >= 3:
                print(f"[INFO] Detected header row: {header_row}")
                return header_row
        except Exception:
            continue

    print("[WARNING] Could not auto-detect header row, defaulting to header=2")
    return 2

# ---------------------------------------------------------
# LOAD DATA (ENHANCED WITH AUTO-DETECTION)
# ---------------------------------------------------------
def load_data(path: str, sheet: str, header_row: int = None) -> pd.DataFrame:
    """
    Load Excel file with automatic header row detection.
    """
    if header_row is None:
        header_row = detect_header_row(path, sheet)

    print(f"[INFO] Loading data with header={header_row}...")
    df = pd.read_excel(path, sheet_name=sheet, header=header_row)
    df = df.loc[:, df.notna().any(axis=0)]
    print(f"[INFO] Data loaded: {len(df)} rows, {len(df.columns)} columns")
    return df

# ---------------------------------------------------------
# DETECT CURRENT YEAR FROM DATA
# ---------------------------------------------------------
def detect_current_year(df: pd.DataFrame, variance_col: str) -> int:
    """
    Automatically detect the current year from variance description patterns.
    """
    years = []
    for val in df[variance_col].dropna().unique():
        matches = re.findall(r'20\d{2}', str(val))
        years.extend([int(y) for y in matches])

    if not years:
        raise ValueError("Could not detect year from variance descriptions")

    current_year = max(years)
    print(f"[INFO] Detected current year: {current_year}")
    return current_year

# ---------------------------------------------------------
# BUILD DYNAMIC VARIANCE MAP (WITH RF AUTO-DETECTION)
# ---------------------------------------------------------
def build_variance_map(df: pd.DataFrame, variance_col: str, current_year: int) -> Dict[str, str]:
    """
    Dynamically build VARIANCE_MAP based on detected current year.
    Also auto-detects RF pattern (R1011, R1003, or other variants).
    """
    prev_year = current_year - 1
    prev_prev_year = current_year - 2

    # Auto-detect RF pattern
    rf_pattern = f"{current_year}R1011"  # Default
    rf_patterns_found = df[df[variance_col].astype(str).str.contains(f'{current_year}R\\d+', na=False, regex=True)][variance_col].unique()

    if len(rf_patterns_found) > 0:
        for pattern in rf_patterns_found:
            match = re.search(f'{current_year}(R\\d+)', str(pattern))
            if match:
                rf_pattern = match.group(0)
                print(f"[INFO] Auto-detected RF pattern: {rf_pattern}")
                break
    else:
        print(f"[WARNING] No RF pattern found, using default: {rf_pattern}")

    variance_map = {
        "ACTUAL": f"ISMK / {current_year}AC001 - {prev_year}AC001 / 001",
        "RF":     f"ISMK / {rf_pattern} - {prev_year}AC001 / 001",
        "OB":     f"ISMK / {current_year}OB001 - {prev_year}AC001 / 001",
        "PY":     f"ISMK / {prev_year}AC001 - {prev_prev_year}AC001 / 001"
    }

    print(f"[INFO] Dynamic VARIANCE_MAP built:")
    for key, val in variance_map.items():
        print(f"  {key}: {val}")

    return variance_map

# ---------------------------------------------------------
# COLUMN DETECTION
# ---------------------------------------------------------
def detect_columns(df: pd.DataFrame) -> Dict[str, str]:
    norm_map = {normalize(col): col for col in df.columns}

    def find(tokens):
        for n, o in norm_map.items():
            if all(t in n for t in tokens):
                return o
        return None

    cols = {
        "variance": find(["variance", "description"]),
        "manual": find(["manual", "mapping"]),
        "period": find(["period"]),
        "amount": find(["current", "amount"]),
        "price": find(["price"]),
        "mix": find(["mix"]),
        "volume": "Volume",
        "fx": find(["fx"]),
        "reference_amount": find(["reference", "amount"])
    }

    if any(v is None for v in cols.values()):
        raise ValueError("Missing required columns")

    return cols

# ---------------------------------------------------------
# BASE FILTER
# ---------------------------------------------------------
def base_filter(df, cols, variance, months):
    out = df[
        (df[cols["variance"]] == variance) &
        (df[cols["period"]].isin(months))
    ].copy()

    out[cols["amount"]] = pd.to_numeric(out[cols["amount"]], errors="coerce")
    out[cols["volume"]] = pd.to_numeric(out[cols["volume"]], errors="coerce")
    out[cols["price"]] = pd.to_numeric(out[cols["price"]], errors="coerce")
    out[cols["mix"]] = pd.to_numeric(out[cols["mix"]], errors="coerce")
    out[cols["fx"]] = pd.to_numeric(out[cols["fx"]], errors="coerce")
    out[cols["reference_amount"]] = pd.to_numeric(out[cols["reference_amount"]], errors="coerce")
    out["_manual_norm"] = out[cols["manual"]].apply(normalize)
    return out

# ---------------------------------------------------------
# CORE CALCULATIONS
# ---------------------------------------------------------
def calculate_oi(df, cols, variance, months):
    return base_filter(df, cols, variance, months)[cols["amount"]].sum()

def calculate_nor(df, cols, variance, months):
    df_f = base_filter(df, cols, variance, months)
    return df_f[df_f["_manual_norm"].isin(NOR_MANUAL_MAPPINGS)][cols["amount"]].sum()

def pct(oi, nor):
    return (oi / nor) * 100 if nor else np.nan

# ---------------------------------------------------------
# COMPONENT PERCENT CALCULATIONS
# ---------------------------------------------------------
def calculate_component_percentages(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    total_reference = filtered[cols["reference_amount"]].sum()

    ratios = {
        "FX_%": filtered[cols["fx"]].sum(),
        "Volume_%": filtered[cols["volume"]].sum(),
        "Mix_%": filtered[cols["mix"]].sum(),
        "Price_%": filtered[cols["price"]].sum()
    }

    if not total_reference:
        return {key: None for key in ratios}

    return {key: (value / total_reference) * 100 for key, value in ratios.items()}

# ---------------------------------------------------------
# ADVANCE INDICATOR (Updated for new monthly_trend format)
# ---------------------------------------------------------
def advance_indicator_percent(monthly_trend, month, detected_year):
    """
    Calculate advance indicator - last 3 months average vs current month

    Args:
        monthly_trend: dict with simple month name keys (e.g., "January", "December")
        month: current month name (e.g., "May")
        detected_year: not used but kept for compatibility
    """
    idx = FY_MONTHS.index(month)
    prev_months = []

    # Get last 3 months (simple month names)
    for i in range(1, 4):  # 1, 2, 3 months back
        month_idx = idx - i
        if month_idx >= 0:
            prev_months.append(FY_MONTHS[month_idx])
        else:
            prev_year_idx = 12 + month_idx
            prev_months.append(FY_MONTHS[prev_year_idx])

    vals = [monthly_trend[m] for m in prev_months if m in monthly_trend]
    if not vals:
        return np.nan
    avg = np.mean(vals)
    return ((monthly_trend[month] - avg) / avg) * 100 if avg != 0 and month in monthly_trend else np.nan

# ---------------------------------------------------------
# CLEAN OUTPUT
# ---------------------------------------------------------
def to_native(o):
    if isinstance(o, dict):
        return {k: to_native(v) for k, v in o.items()}
    if isinstance(o, np.generic):
        return o.item()
    return o

# ---------------------------------------------------------
# KPI ORCHESTRATOR
# ---------------------------------------------------------
def generate_oi_kpis(df, selected_month, variance_map):

    cols = detect_columns(df)
    sel_idx = FY_MONTHS.index(selected_month)
    detected_year = detect_current_year(df, cols["variance"])

    ytd_months = FY_MONTHS[:sel_idx + 1]
    ytg_months = FY_MONTHS[sel_idx + 1:]
    last_3_months = FY_MONTHS[max(0, sel_idx - 3):sel_idx]

    # MONTHLY TREND: Last 12 months including prior year
    # For May 2026: shows Jun 2025 - May 2026
    # Format: Array of {"month": "2025-06-01", "value": 891.89}
    monthly_trend_array = []
    monthly_trend_dict = {}  # Keep dict for calculations

    for i in range(12):
        offset = 11 - i  # 11 months ago to 0 (current)
        month_idx = sel_idx - offset

        if month_idx >= 0:
            # Current year month
            month_name = FY_MONTHS[month_idx]
            month_num = month_idx + 1
            year = detected_year
            variance = "ACTUAL"
        else:
            # Prior year month
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_num = prev_month_idx + 1
            year = detected_year - 1
            variance = "PY"

        value = calculate_oi(df, cols, variance_map[variance], [month_name])
        monthly_trend_dict[month_name] = value
        monthly_trend_array.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": value
        })

    # PY Full Year Trend (Previous Year Jan-Dec) - MONTHLY values
    py_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_oi(df, cols, variance_map["PY"], [month_name])
        py_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": month_value
        })

    # CY Full Year Trend (Current Year Jan-Dec) - MONTHLY values
    cy_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            # Past or current month - use ACTUAL variance
            month_value = calculate_oi(df, cols, variance_map["ACTUAL"], [month_name])
            cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": month_value
            })
        else:
            # Future month - show 0
            cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0
            })

    # PY Full Year Trend YTD (Previous Year Jan-Dec) - CUMULATIVE YTD
    py_full_year_trend_ytd = []
    cumulative_py = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_oi(df, cols, variance_map["PY"], [month_name])
        cumulative_py += month_value
        py_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_py
        })

    # CY Full Year Trend YTD (Current Year Jan-Dec) - CUMULATIVE YTD with growth_%_vs_PY
    cy_full_year_trend_ytd = []
    cumulative_cy = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            # Past or current month - use ACTUAL variance and accumulate
            month_value = calculate_oi(df, cols, variance_map["ACTUAL"], [month_name])
            cumulative_cy += month_value

            # Calculate growth % vs PY
            py_cumulative = py_full_year_trend_ytd[month_idx]["value"]
            growth_pct = ((cumulative_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None

            cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": cumulative_cy,
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            # Future month - show 0
            cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "growth_%_vs_PY": None
            })

    oi_sel = monthly_trend_dict.get(selected_month, 0)
    nor_sel = calculate_nor(df, cols, variance_map["ACTUAL"], [selected_month])

    # RF Full Year Trend (Current Year Jan-Dec) - MONTHLY values
    rf_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        month_value = calculate_oi(df, cols, variance_map["RF"], [month_name])
        rf_full_year_trend.append({
            "month": f"{detected_year}-{month_num:02d}-01",
            "value": month_value
        })

    # RF Full Year Trend YTD (Current Year Jan-Dec) - CUMULATIVE YTD
    rf_full_year_trend_ytd = []
    cumulative_rf = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        month_value = calculate_oi(df, cols, variance_map["RF"], [month_name])
        cumulative_rf += month_value
        rf_full_year_trend_ytd.append({
            "month": f"{detected_year}-{month_num:02d}-01",
            "value": cumulative_rf
        })

    # OB Full Year Trend (Current Year Jan-Dec) - MONTHLY values
    ob_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        month_value = calculate_oi(df, cols, variance_map["OB"], [month_name])
        ob_full_year_trend.append({
            "month": f"{detected_year}-{month_num:02d}-01",
            "value": month_value
        })

    # OB Full Year Trend YTD (Current Year Jan-Dec) - CUMULATIVE YTD
    ob_full_year_trend_ytd = []
    cumulative_ob = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        month_value = calculate_oi(df, cols, variance_map["OB"], [month_name])
        cumulative_ob += month_value
        ob_full_year_trend_ytd.append({
            "month": f"{detected_year}-{month_num:02d}-01",
            "value": cumulative_ob
        })

    # Monthly RF and OB scalars for selected month
    oi_month_rf = calculate_oi(df, cols, variance_map["RF"], [selected_month])
    oi_month_ob = calculate_oi(df, cols, variance_map["OB"], [selected_month])

    month_df = base_filter(df, cols, variance_map["ACTUAL"], [selected_month])
    oi_by_price_m = month_df[cols["price"]].sum()
    oi_by_volume_m = month_df[cols["volume"]].sum()
    oi_by_mix_m = month_df[cols["mix"]].sum()

    monthly_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], [selected_month])

    oi_py = calculate_oi(df, cols, variance_map["PY"], [selected_month])
    nor_py = calculate_nor(df, cols, variance_map["PY"], [selected_month])

    oi_nor_actual = pct(oi_sel, nor_sel)
    oi_nor_py = pct(oi_py, nor_py)

    month_df_py = base_filter(df, cols, variance_map["PY"], [selected_month])
    monthly_percents_py = calculate_component_percentages(df, cols, variance_map["PY"], [selected_month])

    price_nor_actual = monthly_percents["Price_%"]
    volume_nor_actual = monthly_percents["Volume_%"]
    mix_nor_actual = monthly_percents["Mix_%"]
    fx_nor_actual = monthly_percents["FX_%"]

    price_nor_py = monthly_percents_py["Price_%"]
    volume_nor_py = monthly_percents_py["Volume_%"]
    mix_nor_py = monthly_percents_py["Mix_%"]
    fx_nor_py = monthly_percents_py["FX_%"]

    monthly_growth_pct = ((oi_sel - oi_py) / oi_py * 100) if oi_py and oi_py != 0 else np.nan

    # Get last 3 months values from monthly_trend_dict
    last_3_oi_values = [monthly_trend_dict[m] for m in last_3_months if m in monthly_trend_dict]
    last_3_avg_oi = np.mean(last_3_oi_values) if last_3_oi_values else None
    pct_change_vs_last_3m = ((oi_sel - last_3_avg_oi) / last_3_avg_oi * 100) if last_3_avg_oi and last_3_avg_oi != 0 else np.nan

    ratios = []
    for m in last_3_months:
        nor = calculate_nor(df, cols, variance_map["ACTUAL"], [m])
        if nor and m in monthly_trend_dict:
            ratios.append((monthly_trend_dict[m] / nor) * 100)

    delta_vs_3m = (oi_sel / nor_sel * 100) - np.mean(ratios) if ratios else np.nan

    # ROLLING 3M VS PRIOR 3M (ENHANCED WITH CROSS-YEAR SUPPORT)
    # Current Period: Last 3 months including selected month
    if sel_idx >= 2:
        cp_months = []
        for i in range(3):
            month_idx = sel_idx - 2 + i
            if month_idx >= 0:
                cp_months.append(FY_MONTHS[month_idx])
            else:
                prev_year_idx = 12 + month_idx
                cp_months.append(FY_MONTHS[prev_year_idx])

        cp_values = [monthly_trend_dict.get(m, 0) for m in cp_months if monthly_trend_dict.get(m) is not None]
        cp_avg = np.mean(cp_values) if len(cp_values) == 3 else None
    else:
        cp_avg = None

    # Prior Period: 3 months before Current Period (MAY INCLUDE PRIOR YEAR MONTHS)
    pp_avg = None
    if sel_idx >= 2:  # Changed from >= 5 to >= 2
        pp_start_idx = sel_idx - 5
        pp_end_idx = sel_idx - 2

        pp_values = []
        pp_months = []

        # Collect Prior 3M values (may wrap into previous year)
        for offset in range(3):
            month_idx = pp_start_idx + offset

            if month_idx >= 0:
                # Month is in current year
                month_name = FY_MONTHS[month_idx]
                pp_months.append(month_name)
                pp_values.append(monthly_trend_dict.get(month_name, 0))
            else:
                # Month is in previous year
                prev_year_month_idx = 12 + month_idx
                prev_year_month = FY_MONTHS[prev_year_month_idx]
                pp_months.append(prev_year_month)
                pp_values.append(monthly_trend_dict.get(prev_year_month, 0))

        # Calculate average if we have all 3 values
        if len(pp_values) == 3 and all(v is not None for v in pp_values):
            pp_avg = np.mean(pp_values)

    rolling3MvsPrior3M_pct = (
        ((cp_avg - pp_avg) / pp_avg * 100)
        if cp_avg is not None and pp_avg is not None and pp_avg != 0
        else None
    )

    oi_ytd = calculate_oi(df, cols, variance_map["ACTUAL"], ytd_months)
    oi_ytd_py = calculate_oi(df, cols, variance_map["PY"], ytd_months)
    oi_ytd_rf = calculate_oi(df, cols, variance_map["RF"], ytd_months)
    oi_ytd_ob = calculate_oi(df, cols, variance_map["OB"], ytd_months)

    nor_ytd = calculate_nor(df, cols, variance_map["ACTUAL"], ytd_months)
    nor_ytd_rf = calculate_nor(df, cols, variance_map["RF"], ytd_months)
    nor_ytd_ob = calculate_nor(df, cols, variance_map["OB"], ytd_months)

    ytd_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytd_months)
    ytd_df = base_filter(df, cols, variance_map["ACTUAL"], ytd_months)

    oi_ytg = calculate_oi(df, cols, variance_map["ACTUAL"], ytg_months)
    nor_ytg = calculate_nor(df, cols, variance_map["ACTUAL"], ytg_months)

    oi_ytg_rf = calculate_oi(df, cols, variance_map["RF"], ytg_months)
    oi_ytg_ob = calculate_oi(df, cols, variance_map["OB"], ytg_months)

    nor_ytg_rf = calculate_nor(df, cols, variance_map["RF"], ytg_months)
    nor_ytg_ob = calculate_nor(df, cols, variance_map["OB"], ytg_months)

    ytg_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytg_months)

    output = {
        "OI (Operating Income)": {
            "Monthly": {
                "Month": selected_month,
                "OI_Actual": oi_sel,
                "OI_Previous_Year": oi_py,
                "OI_RF": oi_month_rf,
                "OI_OB": oi_month_ob,
                "Monthly_Growth_%": monthly_growth_pct,
                "Growth_%_vs_RF": ((oi_sel - oi_month_rf) / oi_month_rf * 100) if oi_month_rf else np.nan,
                "Growth_%_vs_OB": ((oi_sel - oi_month_ob) / oi_month_ob * 100) if oi_month_ob else np.nan,
                "OI_as_%_of_NOR_vs_Last_3_Months_Avg": delta_vs_3m,
                "OI/NOR_Actual_%": oi_nor_actual,
                "OI/NOR_PY_%": oi_nor_py,
                "OI%-PY%": oi_nor_actual - oi_nor_py,
                "%_Change_vs_Last_3_Months_Avg": pct_change_vs_last_3m,
                "Last_3_Months_Avg_OI": last_3_avg_oi,
                "OI_by_Price": oi_by_price_m,
                "OI_by_Volume": oi_by_volume_m,
                "OI_by_Mix": oi_by_mix_m,
                "OI_by_FX": month_df[cols["fx"]].sum(),
                "Price/NOR_Actual_%": price_nor_actual,
                "Price/NOR_PY_%": price_nor_py,
                "Volume/NOR_Actual_%": volume_nor_actual,
                "Volume/NOR_PY_%": volume_nor_py,
                "Mix/NOR_Actual_%": mix_nor_actual,
                "Mix/NOR_PY_%": mix_nor_py,
                "FX/NOR_Actual_%": fx_nor_actual,
                "FX/NOR_PY_%": fx_nor_py,
                "FX_%": monthly_percents["FX_%"],
                "Volume_%": monthly_percents["Volume_%"],
                "Mix_%": monthly_percents["Mix_%"],
                "Price_%": monthly_percents["Price_%"]
            },
            "YTD": {
                "OI_Actual": oi_ytd,
                "OI_Previous_Year": oi_ytd_py,
                "OI_RF": oi_ytd_rf,
                "OI_OB": oi_ytd_ob,
                "Growth_%": ((oi_ytd - oi_ytd_py) / oi_ytd_py) * 100 if oi_ytd_py else np.nan,
                "Growth_%_vs_RF": ((oi_ytd - oi_ytd_rf) / oi_ytd_rf * 100) if oi_ytd_rf else np.nan,
                "Growth_%_vs_OB": ((oi_ytd - oi_ytd_ob) / oi_ytd_ob * 100) if oi_ytd_ob else np.nan,
                "Achievement_vs_OB_%": (oi_ytd / oi_ytd_ob) * 100 if oi_ytd_ob else np.nan,
                "Variance_vs_RF_%": (oi_ytd / oi_ytd_rf) * 100 if oi_ytd_rf else np.nan,
                "OI(YTD)%-OIob(YTD)%": pct(oi_ytd, nor_ytd) - pct(oi_ytd_ob, nor_ytd_ob),
                "OI(YTD)%-OIRF(YTD)%": pct(oi_ytd, nor_ytd) - pct(oi_ytd_rf, nor_ytd_rf),
                "FX_%": ytd_percents["FX_%"],
                "Volume_%": ytd_percents["Volume_%"],
                "Mix_%": ytd_percents["Mix_%"],
                "Price_%": ytd_percents["Price_%"],
                "YTD_OI_Drivers": {
                    "Price": ytd_df[cols["price"]].sum(),
                    "Volume": ytd_df[cols["volume"]].sum(),
                    "Mix": ytd_df[cols["mix"]].sum(),
                    "FX": ytd_df[cols["fx"]].sum()
                }
            },
            "YTG": {
                "OI(YTG)%-OIob(YTG)%": pct(oi_ytg, nor_ytg) - pct(oi_ytg_ob, nor_ytg_ob),
                "OI(YTG)%-OIrf(YTG)%": pct(oi_ytg, nor_ytg) - pct(oi_ytg_rf, nor_ytg_rf),
                "FX_%": ytg_percents["FX_%"],
                "Volume_%": ytg_percents["Volume_%"],
                "Mix_%": ytg_percents["Mix_%"],
                "Price_%": ytg_percents["Price_%"]
            },
            "Advance_Indicator": {
                "Last_3_Month_Avg_%": advance_indicator_percent(monthly_trend_dict, selected_month, detected_year)
            },
            "Rolling_3M_vs_Prior_3M": {
                "rolling3MAvg": round(float(cp_avg), 2) if cp_avg is not None else None,
                "prior3MAvg": round(float(pp_avg), 2) if pp_avg is not None else None,
                "rolling3MvsPrior3M_pct": round(float(rolling3MvsPrior3M_pct), 2) if rolling3MvsPrior3M_pct is not None else None
            },
            "Trend_Line": monthly_trend_array,
            "PY_Full_Year_Trend": py_full_year_trend,
            "CY_Full_Year_Trend": cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": cy_full_year_trend_ytd,
            "RF_Full_Year_Trend": rf_full_year_trend,
            "RF_Full_Year_Trend_YTD": rf_full_year_trend_ytd,
            "OB_Full_Year_Trend": ob_full_year_trend,
            "OB_Full_Year_Trend_YTD": ob_full_year_trend_ytd
        }
    }

    return to_native(output)

# ---------------------------------------------------------
# WORKFLOW FUNCTION (ENHANCED)
# ---------------------------------------------------------
def generate_oi_kpis_workflow(excel_path, sheet_name, selected_month, output_path, header_row=None):
    """
    Core workflow function with auto-detection support.

    Args:
        excel_path: Path to Excel file
        sheet_name: Excel sheet name
        selected_month: Month name (e.g., "December")
        output_path: Output JSON file path
        header_row: Optional - specify header row explicitly (0, 1, 2, or 3).
                   If None, auto-detects the correct row.

    Returns:
        dict: Generated KPI JSON data
    """
    print("=" * 80)
    print("Operating Income KPI Generation (Auto-Detect)")
    print("=" * 80)
    print(f"Excel: {excel_path}")
    print(f"Sheet: {sheet_name}")
    print(f"Month: {selected_month}")
    print(f"Output: {output_path}")

    # Load data with auto-detection
    df = load_data(excel_path, sheet_name, header_row)

    print(f"[INFO] Detecting columns...")
    cols = detect_columns(df)

    print(f"[INFO] Auto-detecting current year...")
    current_year = detect_current_year(df, cols["variance"])

    print(f"[INFO] Building dynamic variance map (with RF auto-detection)...")
    variance_map = build_variance_map(df, cols["variance"], current_year)

    print(f"[INFO] Generating OI KPIs for month: {selected_month}")
    kpis = generate_oi_kpis(df, selected_month, variance_map)

    print(f"[INFO] Saving output to {output_path}")
    Path(output_path).write_text(
        json.dumps(kpis, indent=2),
        encoding="utf-8"
    )

    print(f"[OK] OI KPI output saved successfully!")
    print("=" * 80)

    return kpis

# ---------------------------------------------------------
# CLI INTERFACE
# ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='OI KPI Calculator with Auto-Detection')
    parser.add_argument('--excel', type=str, required=True, help='Path to Excel file')
    parser.add_argument('--sheet', type=str, default='P&L', help='Sheet name (default: P&L)')
    parser.add_argument('--month', type=str, required=True, help='Month name (e.g., May, December)')
    parser.add_argument('--output', type=str, default='oi_kpis_output.json', help='Output JSON file')
    parser.add_argument('--header', type=int, default=None, help='Header row (0-3). If not specified, auto-detects.')

    args = parser.parse_args()

    generate_oi_kpis_workflow(
        excel_path=args.excel,
        sheet_name=args.sheet,
        selected_month=args.month,
        output_path=args.output,
        header_row=args.header
    )

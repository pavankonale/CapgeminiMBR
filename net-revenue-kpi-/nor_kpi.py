"""
NOR KPI Script with Auto-Detection for Header Row
Works with both June26 (header=0) and Dec25 (header=2) formats
"""

import pandas as pd
import numpy as np
import re
import unicodedata
import json
from typing import Dict


FY_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

TARGET_MANUAL_MAPPINGS = {"nrexsa", "salesallowances"}


# ---------------------------------------------------------
# NORMALIZATION
# ---------------------------------------------------------
def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text))
    return re.sub(r"[^\w]", "", text.lower())


# ---------------------------------------------------------
# AUTO-DETECT HEADER ROW (NEW!)
# ---------------------------------------------------------
def detect_header_row(path: str, sheet: str) -> int:
    """
    Automatically detect which row contains the proper headers.
    Checks rows 0, 1, 2, 3 for the presence of expected column names.

    Returns:
        int: The row number that contains proper headers (0, 1, 2, or 3)

    Raises:
        ValueError: If no valid header row is found
    """
    print("[INFO] Auto-detecting header row...")

    # Expected column patterns to look for
    required_patterns = [
        "variance",
        "manual",
        "account",
        "period"
    ]

    # Try different header rows
    for header_row in [0, 1, 2, 3]:
        try:
            df = pd.read_excel(path, sheet_name=sheet, header=header_row, nrows=5)  # Read only 5 rows for speed

            # Normalize column names and check if they contain expected patterns
            columns_lower = [str(col).lower() for col in df.columns]
            matches = sum(1 for pattern in required_patterns if any(pattern in col for col in columns_lower))

            # If at least 3 out of 4 patterns are found, this is likely the correct header row
            if matches >= 3:
                print(f"[INFO] Detected header row: {header_row}")
                print(f"[INFO] Found columns: {list(df.columns[:5])}")
                return header_row

        except Exception:
            continue

    # If no valid header found, default to 2 (original behavior)
    print("[WARNING] Could not auto-detect header row, defaulting to header=2")
    return 2


# ---------------------------------------------------------
# LOAD DATA (ENHANCED WITH AUTO-DETECTION)
# ---------------------------------------------------------
def load_data(path: str, sheet: str, header_row: int = None) -> pd.DataFrame:
    """
    Load Excel file with automatic header row detection.

    Args:
        path: Path to Excel file
        sheet: Sheet name
        header_row: Optional - specify header row explicitly. If None, auto-detects.

    Returns:
        DataFrame with proper columns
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
    Looks for patterns like '2025AC001', '2025R1011', '2025OB001' etc.
    Returns the most recent year found.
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
# BUILD DYNAMIC VARIANCE MAP (ENHANCED TO DETECT RF PATTERN)
# ---------------------------------------------------------
def build_variance_map(df: pd.DataFrame, variance_col: str, current_year: int) -> Dict[str, str]:
    """
    Dynamically build VARIANCE_MAP based on detected current year.
    Also auto-detects RF pattern (R1011, R1003, or other variants).

    Args:
        df: DataFrame with data
        variance_col: Name of variance description column
        current_year: Detected current year

    Returns:
        Dictionary mapping ACTUAL, RF, OB, PY to their variance patterns
    """
    prev_year = current_year - 1
    prev_prev_year = current_year - 2

    # Auto-detect RF pattern
    rf_pattern = f"{current_year}R1011"  # Default
    rf_patterns_found = df[df[variance_col].astype(str).str.contains(f'{current_year}R\\d+', na=False, regex=True)][variance_col].unique()

    if len(rf_patterns_found) > 0:
        # Extract the actual RF pattern from data
        for pattern in rf_patterns_found:
            match = re.search(f'{current_year}(R\\d+)', str(pattern))
            if match:
                rf_pattern = match.group(0)  # e.g., "2026R1003"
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
# COLUMN DETECTION (ENHANCED)
# ---------------------------------------------------------
def detect_columns(df: pd.DataFrame) -> Dict[str, str]:
    norm_map = {normalize(col): col for col in df.columns}

    def find(tokens):
        for n, o in norm_map.items():
            if all(t in n for t in tokens):
                return o
        raise KeyError(f"Column with tokens {tokens} not found")

    return {
        "variance": find(["variance", "description"]),
        "manual": find(["manual", "mapping"]),
        "account_group": find(["account", "group"]),
        "period": find(["period"]),
        "amount": find(["current", "amount"]),
        "price": find(["price"]),
        "mix": find(["mix"]),
        "volume": "Volume",
        "current_volume": find(["current", "volume"]),
        "fx": find(["fx"]),
        "reference_amount": find(["reference", "amount"])
    }


# ---------------------------------------------------------
# BASE FILTER
# ---------------------------------------------------------
def base_filter(df, cols, variance, months):
    df = df.copy()
    df["_manual_norm"] = df[cols["manual"]].apply(normalize)

    out = df[
        (df[cols["variance"]] == variance) &
        (df[cols["period"]].isin(months)) &
        (df["_manual_norm"].isin(TARGET_MANUAL_MAPPINGS))
    ].copy()

    out[cols["amount"]] = pd.to_numeric(out[cols["amount"]], errors="coerce")
    out[cols["volume"]] = pd.to_numeric(out[cols["volume"]], errors="coerce")
    out[cols["current_volume"]] = pd.to_numeric(out[cols["current_volume"]], errors="coerce")
    out[cols["fx"]] = pd.to_numeric(out[cols["fx"]], errors="coerce")
    out[cols["mix"]] = pd.to_numeric(out[cols["mix"]], errors="coerce")
    out[cols["price"]] = pd.to_numeric(out[cols["price"]], errors="coerce")
    out[cols["reference_amount"]] = pd.to_numeric(out[cols["reference_amount"]], errors="coerce")

    return out


# ---------------------------------------------------------
# GROSS SALES TRADE VOLUME CALCULATION
# ---------------------------------------------------------
def calculate_gross_sales_trade_volume(df, cols, variance, months):
    """
    Calculate volume from 'current volume' column where Account group = 'gross sales trade'
    """
    filtered = base_filter(df, cols, variance, months)
    filtered["_account_group_norm"] = filtered[cols["account_group"]].apply(normalize)
    gross_sales_trade = filtered[filtered["_account_group_norm"] == "grosssalestrade"]
    total_volume = gross_sales_trade[cols["current_volume"]].sum()
    return total_volume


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
# NOR CALCULATION
# ---------------------------------------------------------
def calculate_nor(df, cols, variance, months):
    return base_filter(df, cols, variance, months)[cols["amount"]].sum()


# ---------------------------------------------------------
# ADVANCE INDICATOR (Updated for new monthly_trend format)
# ---------------------------------------------------------
def advance_indicator_percent(monthly_trend, month, detected_year):
    """
    Calculate advance indicator - last 3 months average vs current month

    Args:
        monthly_trend: dict with simple month name keys (e.g., "January", "December")
        month: current month name (e.g., "May")
        detected_year: detected year (not used but kept for compatibility)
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

    values = [monthly_trend[m] for m in prev_months if m in monthly_trend]
    if not values:
        return np.nan
    avg = np.mean(values)
    return ((monthly_trend[month] - avg) / avg) * 100 if avg and month in monthly_trend else np.nan


# ---------------------------------------------------------
# PVM + SA BRIDGE
# ---------------------------------------------------------
def pvm_sa_bridge(df, cols):
    return {
        "Price": df[cols["price"]].sum(),
        "Mix": df[cols["mix"]].sum(),
        "Volume": df[cols["volume"]].sum(),
        "FX": df[cols["fx"]].sum()
    }


# ---------------------------------------------------------
# CLEAN OUTPUT
# ---------------------------------------------------------
def to_native(obj):
    if isinstance(obj, dict):
        return {k: to_native(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_native(i) for i in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    return obj


# ---------------------------------------------------------
# KPI ORCHESTRATOR
# ---------------------------------------------------------
def generate_nor_kpis(df, selected_month, variance_map):

    cols = detect_columns(df)
    current_idx = FY_MONTHS.index(selected_month)

    # Detect current year from data
    detected_year = detect_current_year(df, cols["variance"])

    ytd_months = FY_MONTHS[:current_idx+1]
    ytg_months = FY_MONTHS[current_idx+1:]

    # MONTHLY TREND: Last 12 months including prior year
    # For May 2026: shows Jun 2025 - May 2026
    # Format: Array of {"month": "2025-06-01", "value": 891.89}
    monthly_trend_array = []
    monthly_trend_dict = {}  # Keep dict for advance_indicator and rolling 3M calculations

    for i in range(12):
        offset = 11 - i  # 11 months ago to 0 (current)
        month_idx = current_idx - offset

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

        value = calculate_nor(df, cols, variance_map[variance], [month_name])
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
        month_value = calculate_nor(df, cols, variance_map["PY"], [month_name])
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

        if month_idx <= current_idx:
            # Past or current month - use ACTUAL variance
            month_value = calculate_nor(df, cols, variance_map["ACTUAL"], [month_name])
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
        month_value = calculate_nor(df, cols, variance_map["PY"], [month_name])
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

        if month_idx <= current_idx:
            # Past or current month - use ACTUAL variance and accumulate
            month_value = calculate_nor(df, cols, variance_map["ACTUAL"], [month_name])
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

    # RF Full Year Trend (Current Year Jan-Dec) - MONTHLY values
    rf_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        month_value = calculate_nor(df, cols, variance_map["RF"], [month_name])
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
        month_value = calculate_nor(df, cols, variance_map["RF"], [month_name])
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
        month_value = calculate_nor(df, cols, variance_map["OB"], [month_name])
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
        month_value = calculate_nor(df, cols, variance_map["OB"], [month_name])
        cumulative_ob += month_value
        ob_full_year_trend_ytd.append({
            "month": f"{detected_year}-{month_num:02d}-01",
            "value": cumulative_ob
        })

    nor_month_py = calculate_nor(df, cols, variance_map["PY"], [selected_month])
    nor_month_rf = calculate_nor(df, cols, variance_map["RF"], [selected_month])
    nor_month_ob = calculate_nor(df, cols, variance_map["OB"], [selected_month])
    nor_ytd_actual = calculate_nor(df, cols, variance_map["ACTUAL"], ytd_months)
    nor_ytd_rf = calculate_nor(df, cols, variance_map["RF"], ytd_months)
    nor_ytd_ob = calculate_nor(df, cols, variance_map["OB"], ytd_months)
    nor_ytd_py = calculate_nor(df, cols, variance_map["PY"], ytd_months)
    nor_ytg_actual = calculate_nor(df, cols, variance_map["ACTUAL"], ytg_months)
    nor_ytg_rf = calculate_nor(df, cols, variance_map["RF"], ytg_months)
    nor_ytg_ob = calculate_nor(df, cols, variance_map["OB"], ytg_months)

    month_df = base_filter(df, cols, variance_map["ACTUAL"], [selected_month])
    ytd_df = base_filter(df, cols, variance_map["ACTUAL"], ytd_months)

    month_volume_gross_sales = calculate_gross_sales_trade_volume(
        df, cols, variance_map["ACTUAL"], [selected_month]
    )
    ytd_volume_gross_sales = calculate_gross_sales_trade_volume(
        df, cols, variance_map["ACTUAL"], ytd_months
    )

    # ROLLING 3M VS PRIOR 3M CALCULATION (ENHANCED WITH CROSS-YEAR SUPPORT)
    # Current Period: Last 3 months including selected month
    if current_idx >= 2:
        cp_months = []
        for i in range(3):
            month_idx = current_idx - 2 + i
            if month_idx >= 0:
                cp_months.append(FY_MONTHS[month_idx])
            else:
                prev_year_idx = 12 + month_idx
                cp_months.append(FY_MONTHS[prev_year_idx])

        cp_values = [monthly_trend_dict.get(m, 0) for m in cp_months]
        cp_avg = sum(cp_values) / 3 if all(v is not None for v in cp_values) else None
    else:
        cp_avg = None

    # Prior Period: 3 months before Current Period (MAY INCLUDE PRIOR YEAR MONTHS)
    pp_avg = None
    if current_idx >= 2:  # Changed from >= 5 to >= 2
        pp_start_idx = current_idx - 5
        pp_end_idx = current_idx - 2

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
                # Month is in previous year - already in monthly_trend with simple month name
                # For example: May 2026 needs Dec 2025
                prev_year_month_idx = 12 + month_idx  # Convert negative index to Dec/Nov/etc
                prev_year_month = FY_MONTHS[prev_year_month_idx]
                pp_months.append(prev_year_month)
                pp_values.append(monthly_trend_dict.get(prev_year_month, 0))

        # Calculate average if we have all 3 values
        if len(pp_values) == 3 and all(v is not None for v in pp_values):
            pp_avg = sum(pp_values) / 3

    rolling3MvsPrior3M_pct = (
        ((cp_avg - pp_avg) / pp_avg * 100)
        if cp_avg is not None and pp_avg is not None and pp_avg != 0
        else None
    )

    nor_month_before_sa = month_df[month_df["_manual_norm"] == "nrexsa"][cols["amount"]].sum()
    nor_month_after_sa = month_df[cols["amount"]].sum()
    nor_ytd_before_sa = ytd_df[ytd_df["_manual_norm"] == "nrexsa"][cols["amount"]].sum()
    nor_ytd_after_sa = ytd_df[cols["amount"]].sum()

    monthly_pct = calculate_component_percentages(df, cols, variance_map["ACTUAL"], [selected_month])
    ytd_pct = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytd_months)
    ytg_pct = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytg_months)

    output = {
        "NOR Abs and Growth": {
            "Monthly": {
                "Month": selected_month,
                "NOR_Actual": monthly_trend_dict.get(selected_month, 0),
                "NOR_Previous_Year": nor_month_py,
                "Growth_%":
                    ((monthly_trend_dict.get(selected_month, 0) - nor_month_py) / nor_month_py) * 100 if nor_month_py else None,
                "NOR_RF": nor_month_rf,
                "NOR_OB": nor_month_ob,
                "Growth_%_vs_RF":
                    ((monthly_trend_dict.get(selected_month, 0) - nor_month_rf) / nor_month_rf) * 100 if nor_month_rf else None,
                "Growth_%_vs_OB":
                    ((monthly_trend_dict.get(selected_month, 0) - nor_month_ob) / nor_month_ob) * 100 if nor_month_ob else None,
                "NOR_per_000s_Before_SA":
                    (nor_month_before_sa / month_volume_gross_sales) if month_volume_gross_sales else None,
                "NOR_per_000s_After_SA":
                    (nor_month_after_sa / month_volume_gross_sales) if month_volume_gross_sales else None,
                "FX": month_df[cols["fx"]].sum(),
                "FX_%": monthly_pct["FX_%"],
                "Volume_%": monthly_pct["Volume_%"],
                "Mix_%": monthly_pct["Mix_%"],
                "Price_%": monthly_pct["Price_%"],
            },
            "YTD": {
                "NOR_Actual": nor_ytd_actual,
                "NOR_Previous_Year": nor_ytd_py,
                "NOR_RF": nor_ytd_rf,
                "NOR_OB": nor_ytd_ob,
                "Growth_%":
                    ((nor_ytd_actual - nor_ytd_py) / nor_ytd_py) * 100 if nor_ytd_py else None,
                "Growth_%_vs_RF":
                    ((nor_ytd_actual - nor_ytd_rf) / nor_ytd_rf) * 100 if nor_ytd_rf else None,
                "Growth_%_vs_OB":
                    ((nor_ytd_actual - nor_ytd_ob) / nor_ytd_ob) * 100 if nor_ytd_ob else None,
                "Achievement_vs_OB_%":
                    (nor_ytd_actual / nor_ytd_ob) * 100 if nor_ytd_ob else None,
                "Variance_vs_RF_%":
                    (nor_ytd_actual / nor_ytd_rf) * 100 if nor_ytd_rf else None,
                "NOR_per_000s_Before_SA":
                    (nor_ytd_before_sa / ytd_volume_gross_sales) if ytd_volume_gross_sales else None,
                "NOR_per_000s_After_SA":
                    (nor_ytd_after_sa / ytd_volume_gross_sales) if ytd_volume_gross_sales else None,
                "FX_%": ytd_pct["FX_%"],
                "Volume_%": ytd_pct["Volume_%"],
                "Mix_%": ytd_pct["Mix_%"],
                "Price_%": ytd_pct["Price_%"],
                "YTD_NOR_Drivers": pvm_sa_bridge(ytd_df, cols)
            },
            "YTG": {
                "FX_%": ytg_pct["FX_%"],
                "Volume_%": ytg_pct["Volume_%"],
                "Mix_%": ytg_pct["Mix_%"],
                "Price_%": ytg_pct["Price_%"],
            },
            "NOR_as_%_vs_Time": {
                "YTD": {
                    "NOR_vs_OB_%":
                        (nor_ytd_actual / nor_ytd_ob) * 100 if nor_ytd_ob else None,
                    "NOR_vs_RF_%":
                        (nor_ytd_actual / nor_ytd_rf) * 100 if nor_ytd_rf else None
                },
                "YTG": {
                    "NOR_vs_OB_%":
                        (nor_ytg_actual / nor_ytg_ob) * 100 if nor_ytg_ob else None,
                    "NOR_vs_RF_%":
                        (nor_ytg_actual / nor_ytg_rf) * 100 if nor_ytg_rf else None
                }
            },
            "Advance_Indicator": {
                "Last_3_Month_Avg_%":
                    advance_indicator_percent(monthly_trend_dict, selected_month, detected_year)
            },
            "Rolling_3M_vs_Prior_3M": {
                "rolling3MAvg": round(cp_avg, 2) if cp_avg is not None else None,
                "prior3MAvg": round(pp_avg, 2) if pp_avg is not None else None,
                "rolling3MvsPrior3M_pct": round(rolling3MvsPrior3M_pct, 2) if rolling3MvsPrior3M_pct is not None else None
            },
            "Trend_Line": monthly_trend_array,
            "PY_Full_Year_Trend": py_full_year_trend,
            "CY_Full_Year_Trend": cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": cy_full_year_trend_ytd,
            "RF_Full_Year_Trend": rf_full_year_trend,
            "RF_Full_Year_Trend_YTD": rf_full_year_trend_ytd,
            "OB_Full_Year_Trend": ob_full_year_trend,
            "OB_Full_Year_Trend_YTD": ob_full_year_trend_ytd,
            "PVM_SA_Bridge": pvm_sa_bridge(month_df, cols)
        }
    }

    return to_native(output)


# ---------------------------------------------------------
# WORKFLOW ENTRY POINT (ENHANCED)
# ---------------------------------------------------------
def generate_nor_kpis_workflow(excel_path: str, sheet_name: str, selected_month: str, output_path: str, header_row: int = None) -> dict:
    """
    Workflow entry point with auto-detection support.

    Args:
        excel_path: Path to Excel file (local or S3 downloaded)
        sheet_name: Sheet name to read
        selected_month: Month name (e.g., "December")
        output_path: Path to save output JSON
        header_row: Optional - specify header row explicitly (0, 1, 2, or 3).
                   If None, auto-detects the correct row.

    Returns:
        dict: Generated KPI data
    """
    print(f"[NOR KPI] Starting analysis for {selected_month}...")
    print(f"[NOR KPI] Excel file: {excel_path}")
    print(f"[NOR KPI] Sheet: {sheet_name}")

    # Load data with auto-detection
    df = load_data(excel_path, sheet_name, header_row)

    print(f"[NOR KPI] Detecting columns...")
    cols = detect_columns(df)

    print(f"[NOR KPI] Auto-detecting current year...")
    current_year = detect_current_year(df, cols["variance"])

    print(f"[NOR KPI] Building dynamic variance map (with RF auto-detection)...")
    variance_map = build_variance_map(df, cols["variance"], current_year)

    print(f"[NOR KPI] Generating KPIs for month: {selected_month}")
    kpis = generate_nor_kpis(df, selected_month, variance_map)

    print(f"[NOR KPI] Saving output to {output_path}")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)

    print(f"[NOR KPI] SUCCESS - KPI JSON generated!")
    return kpis


# ---------------------------------------------------------
# CLI INTERFACE
# ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='NOR KPI Calculator with Auto-Detection')
    parser.add_argument('--excel', type=str, required=True, help='Path to Excel file')
    parser.add_argument('--sheet', type=str, default='P&L', help='Sheet name (default: P&L)')
    parser.add_argument('--month', type=str, required=True, help='Month name (e.g., May, December)')
    parser.add_argument('--output', type=str, default='nor_kpis_output.json', help='Output JSON file')
    parser.add_argument('--header', type=int, default=None, help='Header row (0-3). If not specified, auto-detects.')

    args = parser.parse_args()

    generate_nor_kpis_workflow(
        excel_path=args.excel,
        sheet_name=args.sheet,
        selected_month=args.month,
        output_path=args.output,
        header_row=args.header
    )

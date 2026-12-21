"""
Cost Margin KPI Generation with Auto-Detection
Calculates Operating Income, G&A, and CI metrics
Works with both June26 (header=0) and Dec25 (header=2) formats
Auto-detects: header row, current year, RF pattern
"""

import pandas as pd
import numpy as np
import re
import unicodedata
import json
from typing import Dict

# ---------------------------------------------------------
# CONFIG
# ---------------------------------------------------------
FY_MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

COST_MANUAL_MAPPINGS = {
    "cogs", "distribution", "dmetradeandsellingexp", "ga", "mbbf", "shipping"
}
NOR_MANUAL_MAPPINGS = {"nrexsa", "salesallowances"}
GA_MANUAL_MAPPINGS = {"ga"}
CI_MANUAL_MAPPINGS = {"dmetradeandsellingexp", "mbbf"}
OTHERS_MANUAL_MAPPINGS = {"others"}
REVENUE_MANUAL_MAPPING = "nrexsa"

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
# DETECT CURRENT YEAR FROM DATA
# ---------------------------------------------------------
def detect_current_year(df: pd.DataFrame, variance_col: str) -> int:
    """
    Automatically detect the current year from variance description patterns.
    """
    years = []
    for val in df[variance_col].dropna().unique():
        matches = re.findall(r"20\d{2}", str(val))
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
        raise KeyError(f"Column with tokens {tokens} not found")

    return {
        "variance": find(["variance", "description"]),
        "manual": find(["manual", "mapping"]),
        "period": find(["period"]),
        "amount": find(["current", "amount"]),
        "price": find(["price"]),
        "mix": find(["mix"]),
        "volume": find(["volume"]),
        "fx": find(["fx"]),
        "reference_amount": find(["reference", "amount"]),
        "market": find(["market"])
    }

# ---------------------------------------------------------
# BASE FILTER
# ---------------------------------------------------------
def base_filter(df, cols, variance, months, market=None):
    df = df.copy()
    df[cols["market"]] = df[cols["market"]].astype(str)
    df[cols["manual"]] = df[cols["manual"]].astype(str)

    df["_manual_norm"] = df[cols["manual"]].apply(normalize)
    df["_market_norm"] = df[cols["market"]].apply(normalize)

    out = df[
        (df[cols["variance"]] == variance) &
        (df[cols["period"]].isin(months))
    ].copy()

    if market is not None:
        out = out[out["_market_norm"] == normalize(market)]

    out[cols["amount"]] = pd.to_numeric(out[cols["amount"]], errors="coerce")
    out[cols["volume"]] = pd.to_numeric(out[cols["volume"]], errors="coerce")
    out[cols["price"]] = pd.to_numeric(out[cols["price"]], errors="coerce")
    out[cols["mix"]] = pd.to_numeric(out[cols["mix"]], errors="coerce")
    out[cols["fx"]] = pd.to_numeric(out[cols["fx"]], errors="coerce")
    out[cols["reference_amount"]] = pd.to_numeric(out[cols["reference_amount"]], errors="coerce")

    return out

# ---------------------------------------------------------
# FILTER HELPERS
# ---------------------------------------------------------
def money_by_manual(df, cols, manual_keys):
    return df[df["_manual_norm"].isin(manual_keys)][cols["amount"]].sum()

# ---------------------------------------------------------
# CALCULATIONS
# ---------------------------------------------------------
def calculate_cost(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, COST_MANUAL_MAPPINGS)

def calculate_revenue(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, {REVENUE_MANUAL_MAPPING})

def calculate_nor(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, NOR_MANUAL_MAPPINGS)

def calculate_oi(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return filtered[cols["amount"]].sum()

def calculate_ga(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, GA_MANUAL_MAPPINGS)

def calculate_ci(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, CI_MANUAL_MAPPINGS)

def calculate_others(df, cols, variance, months):
    filtered = base_filter(df, cols, variance, months)
    return money_by_manual(filtered, cols, OTHERS_MANUAL_MAPPINGS)

def sum_reference_amount(df, cols, variance, months, manual_keys=None):
    filtered = base_filter(df, cols, variance, months)
    if manual_keys is not None:
        filtered = filtered[filtered["_manual_norm"].isin(manual_keys)]
    return filtered[cols["reference_amount"]].sum()

def pct(numerator, denominator):
    return (numerator / denominator) * 100 if denominator else np.nan

# ---------------------------------------------------------
# COMPONENT PERCENT CALCULATIONS
# ---------------------------------------------------------
def calculate_component_percentages(df, cols, variance, months, manual_keys=COST_MANUAL_MAPPINGS):
    filtered = base_filter(df, cols, variance, months)
    if manual_keys is not None:
        filtered = filtered[filtered["_manual_norm"].isin(manual_keys)]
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
        monthly_trend: dict with keys like "2026-January", "2025-December"
        month: current month name (e.g., "May")
        detected_year: detected year (e.g., 2026)
    """
    idx = FY_MONTHS.index(month)
    prev_keys = []

    # Get last 3 months keys (may span across years)
    for i in range(1, 4):  # 1, 2, 3 months back
        month_idx = idx - i
        if month_idx >= 0:
            # Current year
            prev_keys.append(f"{detected_year}-{FY_MONTHS[month_idx]}")
        else:
            # Prior year
            prev_year_idx = 12 + month_idx
            prev_keys.append(f"{detected_year-1}-{FY_MONTHS[prev_year_idx]}")

    vals = [monthly_trend[k] for k in prev_keys if k in monthly_trend]
    if not vals:
        return np.nan
    avg = np.mean(vals)
    current_key = f"{detected_year}-{month}"
    return ((monthly_trend[current_key] - avg) / avg) * 100 if avg != 0 and current_key in monthly_trend else np.nan

# ---------------------------------------------------------
# CLEAN OUTPUT
# ---------------------------------------------------------
def to_native(o):
    if isinstance(o, dict):
        return {k: to_native(v) for k, v in o.items()}
    if isinstance(o, list):
        return [to_native(i) for i in o]
    if isinstance(o, np.generic):
        return o.item()
    return o

# ---------------------------------------------------------
# KPI ORCHESTRATOR
# ---------------------------------------------------------
def generate_cost_margin_kpis(df, selected_month, variance_map):
    cols = detect_columns(df)
    sel_idx = FY_MONTHS.index(selected_month)
    detected_year = detect_current_year(df, cols["variance"])

    ytd_months = FY_MONTHS[:sel_idx + 1]
    ytg_months = FY_MONTHS[sel_idx + 1:]

    monthly_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], [selected_month])

    nor_sel = calculate_nor(df, cols, variance_map["ACTUAL"], [selected_month])
    nor_py = calculate_nor(df, cols, variance_map["PY"], [selected_month])

    # Operating Income calculations - Last 12 months (date-based array)
    oi_monthly_trend_array = []
    oi_monthly_trend_dict = {}
    for i in range(12):
        offset = 11 - i
        month_idx = sel_idx - offset
        if month_idx >= 0:
            month_name = FY_MONTHS[month_idx]
            month_num = month_idx + 1
            year = detected_year
            variance = "ACTUAL"
        else:
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_num = prev_month_idx + 1
            year = detected_year - 1
            variance = "PY"

        value = calculate_oi(df, cols, variance_map[variance], [month_name])
        oi_monthly_trend_dict[month_name] = value
        oi_monthly_trend_array.append({"month": f"{year}-{month_num:02d}-01", "value": value})

    # PY Full Year Trend for Operating Income (Previous Year Jan-Dec) - MONTHLY
    oi_py_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_oi(df, cols, variance_map["PY"], [month_name])
        oi_py_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": month_value
        })

    # CY Full Year Trend for Operating Income (Current Year Jan-Dec) - MONTHLY
    oi_cy_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_oi(df, cols, variance_map["ACTUAL"], [month_name])
            oi_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": month_value
            })
        else:
            oi_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0
            })

    # PY Full Year Trend YTD for Operating Income (Previous Year Jan-Dec) - CUMULATIVE YTD
    oi_py_full_year_trend_ytd = []
    cumulative_oi_py = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_oi(df, cols, variance_map["PY"], [month_name])
        cumulative_oi_py += month_value
        oi_py_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_oi_py
        })

    # CY Full Year Trend YTD for Operating Income (Current Year Jan-Dec) - CUMULATIVE YTD
    oi_cy_full_year_trend_ytd = []
    cumulative_oi_cy = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_oi(df, cols, variance_map["ACTUAL"], [month_name])
            cumulative_oi_cy += month_value
            py_cumulative = oi_py_full_year_trend_ytd[month_idx]["value"]
            growth_pct = ((cumulative_oi_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None
            oi_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": cumulative_oi_cy,
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            oi_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "growth_%_vs_PY": None
            })

    oi_sel = oi_monthly_trend_dict.get(selected_month, 0)
    oi_py = calculate_oi(df, cols, variance_map["PY"], [selected_month])
    oi_rf = calculate_oi(df, cols, variance_map["RF"], [selected_month])
    oi_ob = calculate_oi(df, cols, variance_map["OB"], [selected_month])

    oi_ytd = calculate_oi(df, cols, variance_map["ACTUAL"], ytd_months)
    oi_ytd_py = calculate_oi(df, cols, variance_map["PY"], ytd_months)
    oi_ytd_rf = calculate_oi(df, cols, variance_map["RF"], ytd_months)
    oi_ytd_ob = calculate_oi(df, cols, variance_map["OB"], ytd_months)
    nor_ytd = calculate_nor(df, cols, variance_map["ACTUAL"], ytd_months)
    nor_ytd_rf = calculate_nor(df, cols, variance_map["RF"], ytd_months)
    nor_ytd_ob = calculate_nor(df, cols, variance_map["OB"], ytd_months)

    oi_ytg = calculate_oi(df, cols, variance_map["ACTUAL"], ytg_months)
    oi_ytg_rf = calculate_oi(df, cols, variance_map["RF"], ytg_months)
    oi_ytg_ob = calculate_oi(df, cols, variance_map["OB"], ytg_months)
    nor_ytg = calculate_nor(df, cols, variance_map["ACTUAL"], ytg_months)
    nor_ytg_rf = calculate_nor(df, cols, variance_map["RF"], ytg_months)
    nor_ytg_ob = calculate_nor(df, cols, variance_map["OB"], ytg_months)

    month_df = base_filter(df, cols, variance_map["ACTUAL"], [selected_month])
    oi_by_price_m = month_df[cols["price"]].sum()
    oi_by_volume_m = month_df[cols["volume"]].sum()
    oi_by_mix_m = month_df[cols["mix"]].sum()
    oi_by_fx_m = month_df[cols["fx"]].sum()

    oi_ref = sum_reference_amount(df, cols, variance_map["ACTUAL"], [selected_month])
    oi_ref_py = sum_reference_amount(df, cols, variance_map["PY"], [selected_month])

    ytd_df = base_filter(df, cols, variance_map["ACTUAL"], ytd_months)
    ytd_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytd_months)
    ytg_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytg_months)

    # G&A calculations - Last 12 months (date-based array)
    ga_monthly_trend_array = []
    ga_monthly_trend_dict = {}
    for i in range(12):
        offset = 11 - i
        month_idx = sel_idx - offset
        if month_idx >= 0:
            month_name = FY_MONTHS[month_idx]
            month_num = month_idx + 1
            year = detected_year
            variance = "ACTUAL"
        else:
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_num = prev_month_idx + 1
            year = detected_year - 1
            variance = "PY"

        value = calculate_ga(df, cols, variance_map[variance], [month_name])
        ga_monthly_trend_dict[month_name] = value
        ga_monthly_trend_array.append({"month": f"{year}-{month_num:02d}-01", "value": value})

    # PY Full Year Trend for G&A (Previous Year Jan-Dec) - MONTHLY
    ga_py_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_ga(df, cols, variance_map["PY"], [month_name])
        ga_py_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": month_value
        })

    # CY Full Year Trend for G&A (Current Year Jan-Dec) - MONTHLY
    ga_cy_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_ga(df, cols, variance_map["ACTUAL"], [month_name])
            ga_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": month_value
            })
        else:
            ga_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0
            })

    # PY Full Year Trend YTD for G&A (Previous Year Jan-Dec) - CUMULATIVE YTD
    ga_py_full_year_trend_ytd = []
    cumulative_ga_py = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_ga(df, cols, variance_map["PY"], [month_name])
        cumulative_ga_py += month_value
        ga_py_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_ga_py
        })

    # CY Full Year Trend YTD for G&A (Current Year Jan-Dec) - CUMULATIVE YTD
    ga_cy_full_year_trend_ytd = []
    cumulative_ga_cy = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_ga(df, cols, variance_map["ACTUAL"], [month_name])
            cumulative_ga_cy += month_value
            py_cumulative = ga_py_full_year_trend_ytd[month_idx]["value"]
            growth_pct = ((cumulative_ga_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None
            ga_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": cumulative_ga_cy,
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            ga_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "growth_%_vs_PY": None
            })

    ga_sel = ga_monthly_trend_dict.get(selected_month, 0)
    ga_py = calculate_ga(df, cols, variance_map["PY"], [selected_month])

    ga_ytd = calculate_ga(df, cols, variance_map["ACTUAL"], ytd_months)
    ga_ytd_py = calculate_ga(df, cols, variance_map["PY"], ytd_months)
    ga_ytd_rf = calculate_ga(df, cols, variance_map["RF"], ytd_months)
    ga_ytd_ob = calculate_ga(df, cols, variance_map["OB"], ytd_months)
    ga_ytg = calculate_ga(df, cols, variance_map["ACTUAL"], ytg_months)
    ga_ytg_rf = calculate_ga(df, cols, variance_map["RF"], ytg_months)
    ga_ytg_ob = calculate_ga(df, cols, variance_map["OB"], ytg_months)

    ga_ref = sum_reference_amount(df, cols, variance_map["ACTUAL"], [selected_month], GA_MANUAL_MAPPINGS)
    ga_ref_py = sum_reference_amount(df, cols, variance_map["PY"], [selected_month], GA_MANUAL_MAPPINGS)

    ga_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], [selected_month], GA_MANUAL_MAPPINGS)
    ga_ytd_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytd_months, GA_MANUAL_MAPPINGS)
    ga_ytg_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytg_months, GA_MANUAL_MAPPINGS)

    # CI calculations - Last 12 months (date-based array)
    ci_monthly_trend_array = []
    ci_monthly_trend_dict = {}
    for i in range(12):
        offset = 11 - i
        month_idx = sel_idx - offset
        if month_idx >= 0:
            month_name = FY_MONTHS[month_idx]
            month_num = month_idx + 1
            year = detected_year
            variance = "ACTUAL"
        else:
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_num = prev_month_idx + 1
            year = detected_year - 1
            variance = "PY"

        value = calculate_ci(df, cols, variance_map[variance], [month_name])
        ci_monthly_trend_dict[month_name] = value
        ci_monthly_trend_array.append({"month": f"{year}-{month_num:02d}-01", "value": value})

    # PY Full Year Trend for CI (Previous Year Jan-Dec) - MONTHLY
    ci_py_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_ci(df, cols, variance_map["PY"], [month_name])
        ci_py_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": month_value
        })

    # CY Full Year Trend for CI (Current Year Jan-Dec) - MONTHLY
    ci_cy_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_ci(df, cols, variance_map["ACTUAL"], [month_name])
            ci_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": month_value
            })
        else:
            ci_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0
            })

    # PY Full Year Trend YTD for CI (Previous Year Jan-Dec) - CUMULATIVE YTD
    ci_py_full_year_trend_ytd = []
    cumulative_ci_py = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1
        month_value = calculate_ci(df, cols, variance_map["PY"], [month_name])
        cumulative_ci_py += month_value
        ci_py_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_ci_py
        })

    # CY Full Year Trend YTD for CI (Current Year Jan-Dec) - CUMULATIVE YTD
    ci_cy_full_year_trend_ytd = []
    cumulative_ci_cy = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            month_value = calculate_ci(df, cols, variance_map["ACTUAL"], [month_name])
            cumulative_ci_cy += month_value
            py_cumulative = ci_py_full_year_trend_ytd[month_idx]["value"]
            growth_pct = ((cumulative_ci_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None
            ci_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": cumulative_ci_cy,
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            ci_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "growth_%_vs_PY": None
            })

    ci_sel = ci_monthly_trend_dict.get(selected_month, 0)
    ci_py = calculate_ci(df, cols, variance_map["PY"], [selected_month])

    ci_ytd = calculate_ci(df, cols, variance_map["ACTUAL"], ytd_months)
    ci_ytd_py = calculate_ci(df, cols, variance_map["PY"], ytd_months)
    ci_ytd_rf = calculate_ci(df, cols, variance_map["RF"], ytd_months)
    ci_ytd_ob = calculate_ci(df, cols, variance_map["OB"], ytd_months)
    ci_ytg = calculate_ci(df, cols, variance_map["ACTUAL"], ytg_months)
    ci_ytg_rf = calculate_ci(df, cols, variance_map["RF"], ytg_months)
    ci_ytg_ob = calculate_ci(df, cols, variance_map["OB"], ytg_months)

    ci_ref = sum_reference_amount(df, cols, variance_map["ACTUAL"], [selected_month], CI_MANUAL_MAPPINGS)
    ci_ref_py = sum_reference_amount(df, cols, variance_map["PY"], [selected_month], CI_MANUAL_MAPPINGS)

    ci_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], [selected_month], CI_MANUAL_MAPPINGS)
    ci_ytd_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytd_months, CI_MANUAL_MAPPINGS)
    ci_ytg_percents = calculate_component_percentages(df, cols, variance_map["ACTUAL"], ytg_months, CI_MANUAL_MAPPINGS)

    # Others calculations - Last 12 months (date-based array)
    others_monthly_trend_array = []
    others_monthly_trend_dict = {}
    for i in range(12):
        offset = 11 - i
        month_idx = sel_idx - offset
        if month_idx >= 0:
            month_name = FY_MONTHS[month_idx]
            month_num = month_idx + 1
            year = detected_year
            variance = "ACTUAL"
        else:
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_num = prev_month_idx + 1
            year = detected_year - 1
            variance = "PY"

        value = calculate_others(df, cols, variance_map[variance], [month_name])
        others_monthly_trend_dict[month_name] = value
        others_monthly_trend_array.append({"month": f"{year}-{month_num:02d}-01", "value": value})

    others_sel = others_monthly_trend_dict.get(selected_month, 0)
    others_py = calculate_others(df, cols, variance_map["PY"], [selected_month])

    others_ytd = calculate_others(df, cols, variance_map["ACTUAL"], ytd_months)
    others_ytd_py = calculate_others(df, cols, variance_map["PY"], ytd_months)
    others_ytd_rf = calculate_others(df, cols, variance_map["RF"], ytd_months)
    others_ytd_ob = calculate_others(df, cols, variance_map["OB"], ytd_months)

    # Operating Expenses (OpEx) = CI + G&A + Others
    opex_sel = ci_sel + ga_sel + others_sel
    opex_py = ci_py + ga_py + others_py

    opex_ytd = ci_ytd + ga_ytd + others_ytd
    opex_ytd_py = ci_ytd_py + ga_ytd_py + others_ytd_py
    opex_ytd_rf = ci_ytd_rf + ga_ytd_rf + others_ytd_rf
    opex_ytd_ob = ci_ytd_ob + ga_ytd_ob + others_ytd_ob

    opex_ytg = ci_ytg + ga_ytg
    opex_ytg_rf = ci_ytg_rf + ga_ytg_rf + calculate_others(df, cols, variance_map["RF"], ytg_months)
    opex_ytg_ob = ci_ytg_ob + ga_ytg_ob + calculate_others(df, cols, variance_map["OB"], ytg_months)

    # OpEx as % of NOR
    opex_pct_nor_sel = pct(opex_sel, nor_sel)
    opex_pct_nor_py = pct(opex_py, nor_py)
    pp_change_vs_py = opex_pct_nor_sel - opex_pct_nor_py

    # Monthly RF and OB scalars for selected month (includes Others)
    ci_month_rf = calculate_ci(df, cols, variance_map["RF"], [selected_month])
    ga_month_rf = calculate_ga(df, cols, variance_map["RF"], [selected_month])
    others_month_rf = calculate_others(df, cols, variance_map["RF"], [selected_month])
    opex_month_rf = ci_month_rf + ga_month_rf + others_month_rf
    nor_month_rf = calculate_nor(df, cols, variance_map["RF"], [selected_month])
    opex_pct_nor_month_rf = pct(opex_month_rf, nor_month_rf)

    ci_month_ob = calculate_ci(df, cols, variance_map["OB"], [selected_month])
    ga_month_ob = calculate_ga(df, cols, variance_map["OB"], [selected_month])
    others_month_ob = calculate_others(df, cols, variance_map["OB"], [selected_month])
    opex_month_ob = ci_month_ob + ga_month_ob + others_month_ob
    nor_month_ob = calculate_nor(df, cols, variance_map["OB"], [selected_month])
    opex_pct_nor_month_ob = pct(opex_month_ob, nor_month_ob)

    # pp change vs RF and OB for selected month (subtraction since values are already percentages)
    pp_vs_rf_monthly = opex_pct_nor_sel - opex_pct_nor_month_rf
    pp_vs_ob_monthly = opex_pct_nor_sel - opex_pct_nor_month_ob

    # Monthly trend of OpEx as % of NOR - Last 12 months
    opex_pct_nor_monthly_trend = []
    for i in range(12):
        offset = 11 - i
        month_idx = sel_idx - offset

        if month_idx >= 0:
            month_name = FY_MONTHS[month_idx]
            month_key = f"{detected_year}-{month_name}"
            year_for_nor = detected_year
            variance_for_nor = "ACTUAL"
        else:
            prev_month_idx = 12 + month_idx
            month_name = FY_MONTHS[prev_month_idx]
            month_key = f"{detected_year-1}-{month_name}"
            year_for_nor = detected_year - 1
            variance_for_nor = "PY"

        opex_month = ci_monthly_trend_dict[month_name] + ga_monthly_trend_dict[month_name] + others_monthly_trend_dict[month_name]
        nor_month = calculate_nor(df, cols, variance_map[variance_for_nor], [month_name])
        opex_pct_nor_monthly_trend.append({
            'month': i + 1,
            'month_name': f"{month_key}",
            'OpEx_%_of_NOR': pct(opex_month, nor_month)
        })

    # PY Full Year Trend for Operating_Expenses (Previous Year Jan-Dec) - MONTHLY
    opex_py_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1

        ci_val = calculate_ci(df, cols, variance_map["PY"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["PY"], [month_name])
        others_val = calculate_others(df, cols, variance_map["PY"], [month_name])
        opex_val = ci_val + ga_val + others_val
        nor_val = calculate_nor(df, cols, variance_map["PY"], [month_name])

        opex_py_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": opex_val,
            "OpEx_%_of_NOR": pct(opex_val, nor_val)
        })

    # CY Full Year Trend for Operating_Expenses (Current Year Jan-Dec) - MONTHLY
    opex_cy_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            ci_val = calculate_ci(df, cols, variance_map["ACTUAL"], [month_name])
            ga_val = calculate_ga(df, cols, variance_map["ACTUAL"], [month_name])
            others_val = calculate_others(df, cols, variance_map["ACTUAL"], [month_name])
            opex_val = ci_val + ga_val + others_val
            nor_val = calculate_nor(df, cols, variance_map["ACTUAL"], [month_name])

            opex_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": opex_val,
                "OpEx_%_of_NOR": pct(opex_val, nor_val)
            })
        else:
            opex_cy_full_year_trend.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "OpEx_%_of_NOR": 0
            })

    # PY Full Year Trend YTD for Operating_Expenses (Previous Year Jan-Dec) - CUMULATIVE YTD
    opex_py_full_year_trend_ytd = []
    cumulative_opex_py = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year - 1

        ci_val = calculate_ci(df, cols, variance_map["PY"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["PY"], [month_name])
        others_val = calculate_others(df, cols, variance_map["PY"], [month_name])
        opex_val = ci_val + ga_val + others_val
        cumulative_opex_py += opex_val
        nor_ytd_py = calculate_nor(df, cols, variance_map["PY"], FY_MONTHS[:month_idx+1])

        opex_py_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_opex_py,
            "OpEx_%_of_NOR": pct(cumulative_opex_py, nor_ytd_py)
        })

    # CY Full Year Trend YTD for Operating_Expenses (Current Year Jan-Dec) - CUMULATIVE YTD
    opex_cy_full_year_trend_ytd = []
    cumulative_opex_cy = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        if month_idx <= sel_idx:
            ci_val = calculate_ci(df, cols, variance_map["ACTUAL"], [month_name])
            ga_val = calculate_ga(df, cols, variance_map["ACTUAL"], [month_name])
            others_val = calculate_others(df, cols, variance_map["ACTUAL"], [month_name])
            opex_val = ci_val + ga_val + others_val
            cumulative_opex_cy += opex_val
            nor_ytd_cy = calculate_nor(df, cols, variance_map["ACTUAL"], FY_MONTHS[:month_idx+1])
            opex_pct = pct(cumulative_opex_cy, nor_ytd_cy)
            py_cumulative = opex_py_full_year_trend_ytd[month_idx]["value"]
            growth_pct = ((cumulative_opex_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None

            opex_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": cumulative_opex_cy,
                "OpEx_%_of_NOR": opex_pct,
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            opex_cy_full_year_trend_ytd.append({
                "month": f"{year}-{month_num:02d}-01",
                "value": 0,
                "OpEx_%_of_NOR": 0,
                "growth_%_vs_PY": None
            })

    # RF Full Year Trend for Operating_Expenses (Current Year Jan-Dec) - MONTHLY
    opex_rf_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        ci_val = calculate_ci(df, cols, variance_map["RF"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["RF"], [month_name])
        others_val = calculate_others(df, cols, variance_map["RF"], [month_name])
        opex_val = ci_val + ga_val + others_val
        nor_val = calculate_nor(df, cols, variance_map["RF"], [month_name])

        opex_rf_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": opex_val,
            "OpEx_%_of_NOR_RF": pct(opex_val, nor_val)
        })

    # RF Full Year Trend YTD for Operating_Expenses (Current Year Jan-Dec) - CUMULATIVE YTD
    opex_rf_full_year_trend_ytd = []
    cumulative_opex_rf = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        ci_val = calculate_ci(df, cols, variance_map["RF"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["RF"], [month_name])
        others_val = calculate_others(df, cols, variance_map["RF"], [month_name])
        opex_val = ci_val + ga_val + others_val
        cumulative_opex_rf += opex_val
        nor_ytd_rf_val = calculate_nor(df, cols, variance_map["RF"], FY_MONTHS[:month_idx + 1])

        opex_rf_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_opex_rf,
            "OpEx_%_of_NOR_RF": pct(cumulative_opex_rf, nor_ytd_rf_val)
        })

    # OB Full Year Trend for Operating_Expenses (Current Year Jan-Dec) - MONTHLY
    opex_ob_full_year_trend = []
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        ci_val = calculate_ci(df, cols, variance_map["OB"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["OB"], [month_name])
        others_val = calculate_others(df, cols, variance_map["OB"], [month_name])
        opex_val = ci_val + ga_val + others_val
        nor_val = calculate_nor(df, cols, variance_map["OB"], [month_name])

        opex_ob_full_year_trend.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": opex_val,
            "OpEx_%_of_NOR_OB": pct(opex_val, nor_val)
        })

    # OB Full Year Trend YTD for Operating_Expenses (Current Year Jan-Dec) - CUMULATIVE YTD
    opex_ob_full_year_trend_ytd = []
    cumulative_opex_ob = 0
    for month_idx in range(12):
        month_name = FY_MONTHS[month_idx]
        month_num = month_idx + 1
        year = detected_year

        ci_val = calculate_ci(df, cols, variance_map["OB"], [month_name])
        ga_val = calculate_ga(df, cols, variance_map["OB"], [month_name])
        others_val = calculate_others(df, cols, variance_map["OB"], [month_name])
        opex_val = ci_val + ga_val + others_val
        cumulative_opex_ob += opex_val
        nor_ytd_ob_val = calculate_nor(df, cols, variance_map["OB"], FY_MONTHS[:month_idx + 1])

        opex_ob_full_year_trend_ytd.append({
            "month": f"{year}-{month_num:02d}-01",
            "value": cumulative_opex_ob,
            "OpEx_%_of_NOR_OB": pct(cumulative_opex_ob, nor_ytd_ob_val)
        })

    # pp Change vs Last 3 Months
    sel_idx_calc = FY_MONTHS.index(selected_month)
    if sel_idx_calc >= 3:
        last_3_months = []
        for i in range(3):
            month_idx = sel_idx_calc - 3 + i
            if month_idx >= 0:
                last_3_months.append((FY_MONTHS[month_idx], "ACTUAL"))
            else:
                prev_year_idx = 12 + month_idx
                last_3_months.append((FY_MONTHS[prev_year_idx], "PY"))

        last_3_opex_pct = []
        for month_name, variance_key in last_3_months:
            opex_val = ci_monthly_trend_dict[month_name] + ga_monthly_trend_dict[month_name] + others_monthly_trend_dict[month_name]
            nor_val = calculate_nor(df, cols, variance_map[variance_key], [month_name])
            last_3_opex_pct.append(pct(opex_val, nor_val))

        avg_last_3_opex_pct = np.mean([x for x in last_3_opex_pct if not np.isnan(x)])
        pp_change_vs_last_3m = opex_pct_nor_sel - avg_last_3_opex_pct if not np.isnan(avg_last_3_opex_pct) else np.nan
    else:
        pp_change_vs_last_3m = np.nan

    # YTD OpEx as % of NOR
    opex_pct_nor_ytd = pct(opex_ytd, nor_ytd)
    opex_pct_nor_ytd_rf = pct(opex_ytd_rf, nor_ytd_rf)
    opex_pct_nor_ytd_ob = pct(opex_ytd_ob, nor_ytd_ob)

    # YTG OpEx as % of NOR
    opex_pct_nor_ytg = pct(opex_ytg, nor_ytg)
    opex_pct_nor_ytg_rf = pct(opex_ytg_rf, nor_ytg_rf)
    opex_pct_nor_ytg_ob = pct(opex_ytg_ob, nor_ytg_ob)

    # ROLLING 3M VS PRIOR 3M (OpEx % of NOR in pp) - ENHANCED WITH CROSS-YEAR SUPPORT
    rolling3MAvg_opex_pct = None
    prior3MAvg_opex_pct = None
    rolling3MvsPrior3M_opex_pp = None

    if sel_idx >= 2:
        # Current Period: Last 3 months including selected month
        cp_keys = []
        for i in range(3):
            month_idx = sel_idx - 2 + i
            if month_idx >= 0:
                cp_keys.append(f"{detected_year}-{FY_MONTHS[month_idx]}")
            else:
                prev_year_idx = 12 + month_idx
                cp_keys.append(f"{detected_year-1}-{FY_MONTHS[prev_year_idx]}")

        cp_opex_pct_values = []
        for k in cp_keys:
            month_name = k.split('-')[1]
            variance_key = "PY" if k.startswith(f"{detected_year-1}") else "ACTUAL"
            opex_val = ci_monthly_trend_dict[month_name] + ga_monthly_trend_dict[month_name] + others_monthly_trend_dict[month_name]
            nor_val = calculate_nor(df, cols, variance_map[variance_key], [month_name])
            cp_opex_pct_values.append(pct(opex_val, nor_val))

        cp_opex_pct_values = [v for v in cp_opex_pct_values if not np.isnan(v)]
        if len(cp_opex_pct_values) == 3:
            rolling3MAvg_opex_pct = np.mean(cp_opex_pct_values)

            # Prior Period: 3 months before Current Period (MAY INCLUDE PRIOR YEAR MONTHS)
            if sel_idx >= 2:  # Changed from >= 5 to >= 2
                pp_start_idx = sel_idx - 5

                pp_opex_pct_values = []
                pp_keys = []

                # Collect Prior 3M values (may wrap into previous year)
                for offset in range(3):
                    month_idx = pp_start_idx + offset

                    if month_idx >= 0:
                        # Month is in current year
                        month_name = FY_MONTHS[month_idx]
                        opex_value = ci_monthly_trend_dict[month_name] + ga_monthly_trend_dict[month_name] + others_monthly_trend_dict[month_name]
                        nor_value = calculate_nor(df, cols, variance_map["ACTUAL"], [month_name])
                        pp_opex_pct_values.append(pct(opex_value, nor_value))
                    else:
                        # Month is in previous year
                        prev_year_month_idx = 12 + month_idx
                        prev_year_month = FY_MONTHS[prev_year_month_idx]
                        opex_value = ci_monthly_trend_dict[prev_year_month] + ga_monthly_trend_dict[prev_year_month] + others_monthly_trend_dict[prev_year_month]
                        nor_value = calculate_nor(df, cols, variance_map["PY"], [prev_year_month])
                        pp_opex_pct_values.append(pct(opex_value, nor_value))

                # Calculate average if we have all 3 values
                pp_opex_pct_values = [v for v in pp_opex_pct_values if not np.isnan(v)]
                if len(pp_opex_pct_values) == 3:
                    prior3MAvg_opex_pct = np.mean(pp_opex_pct_values)
                    rolling3MvsPrior3M_opex_pp = rolling3MAvg_opex_pct - prior3MAvg_opex_pct

    output = {
        "Operating Income": {
            "Monthly": {
                "Month": selected_month,
                "OI_Actual": oi_sel,
                "OI_Previous_Year": oi_py,
                "Growth_vs_PY_%": ((oi_sel - oi_py) / oi_py) * 100 if not np.isnan(oi_py) and oi_py else np.nan,
                "OI_%_of_NOR": pct(oi_sel, nor_sel),
                "OI_%_of_NOR_vs_PY_%": pct(oi_sel, nor_sel) - pct(oi_py, nor_py),
                "OI_by_Price": oi_by_price_m,
                "OI_by_Volume": oi_by_volume_m,
                "OI_by_Mix": oi_by_mix_m,
                "OI_by_FX": oi_by_fx_m,
                "Reference_Amount": oi_ref,
                "Reference_Amount_PY": oi_ref_py,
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
                "Growth_vs_PY_%": ((oi_ytd - oi_ytd_py) / oi_ytd_py) * 100 if not np.isnan(oi_ytd_py) and oi_ytd_py else np.nan,
                "Achievement_vs_OB_%": (oi_ytd / oi_ytd_ob) * 100 if not np.isnan(oi_ytd_ob) and oi_ytd_ob else np.nan,
                "Variance_vs_RF_%": (oi_ytd / oi_ytd_rf) * 100 if not np.isnan(oi_ytd_rf) and oi_ytd_rf else np.nan,
                "OI(YTD)%-of-NOR_vs_OB_%": pct(oi_ytd, nor_ytd) - pct(oi_ytd_ob, nor_ytd_ob),
                "OI(YTD)%-of-NOR_vs_RF_%": pct(oi_ytd, nor_ytd) - pct(oi_ytd_rf, nor_ytd_rf),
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
                "OI(YTG)%-of-NOR_vs_OB_%": pct(oi_ytg, nor_ytg) - pct(oi_ytg_ob, nor_ytg_ob),
                "OI(YTG)%-of-NOR_vs_RF_%": pct(oi_ytg, nor_ytg) - pct(oi_ytg_rf, nor_ytg_rf),
                "FX_%": ytg_percents["FX_%"],
                "Volume_%": ytg_percents["Volume_%"],
                "Mix_%": ytg_percents["Mix_%"],
                "Price_%": ytg_percents["Price_%"]
            },
            "Advance_Indicator": {
                "Last_3_Month_Avg_%": advance_indicator_percent(oi_monthly_trend_dict, selected_month, detected_year)
            },
            "Trend_Line": oi_monthly_trend_array,
            "PY_Full_Year_Trend": oi_py_full_year_trend,
            "CY_Full_Year_Trend": oi_cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": oi_py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": oi_cy_full_year_trend_ytd
        },
        "G&A": {
            "Monthly": {
                "Month": selected_month,
                "GA_Actual": ga_sel,
                "GA_Previous_Year": ga_py,
                "Growth_vs_PY_%": ((ga_sel - ga_py) / ga_py) * 100 if not np.isnan(ga_py) and ga_py else np.nan,
                "GA_%_of_NOR": pct(ga_sel, nor_sel),
                "GA_%_of_NOR_vs_PY_%": pct(ga_sel, nor_sel) - pct(ga_py, nor_py),
                "FX_%": ga_percents["FX_%"],
                "Volume_%": ga_percents["Volume_%"],
                "Mix_%": ga_percents["Mix_%"],
                "Price_%": ga_percents["Price_%"],
                "Reference_Amount": ga_ref,
                "Reference_Amount_PY": ga_ref_py
            },
            "YTD": {
                "GA_Actual": ga_ytd,
                "GA_Previous_Year": ga_ytd_py,
                "GA_RF": ga_ytd_rf,
                "GA_OB": ga_ytd_ob,
                "Growth_vs_PY_%": ((ga_ytd - ga_ytd_py) / ga_ytd_py) * 100 if not np.isnan(ga_ytd_py) and ga_ytd_py else np.nan,
                "Achievement_vs_OB_%": (ga_ytd / ga_ytd_ob) * 100 if not np.isnan(ga_ytd_ob) and ga_ytd_ob else np.nan,
                "Variance_vs_RF_%": (ga_ytd / ga_ytd_rf) * 100 if not np.isnan(ga_ytd_rf) and ga_ytd_rf else np.nan,
                "GA(YTD)%-of-NOR_vs_OB_%": pct(ga_ytd, nor_ytd) - pct(ga_ytd_ob, nor_ytd_ob),
                "GA(YTD)%-of-NOR_vs_RF_%": pct(ga_ytd, nor_ytd) - pct(ga_ytd_rf, nor_ytd_rf),
                "FX_%": ga_ytd_percents["FX_%"],
                "Volume_%": ga_ytd_percents["Volume_%"],
                "Mix_%": ga_ytd_percents["Mix_%"],
                "Price_%": ga_ytd_percents["Price_%"]
            },
            "YTG": {
                "GA(YTG)%-of-NOR_vs_OB_%": pct(ga_ytg, nor_ytg) - pct(ga_ytg_ob, nor_ytg_ob),
                "GA(YTG)%-of-NOR_vs_RF_%": pct(ga_ytg, nor_ytg) - pct(ga_ytg_rf, nor_ytg_rf),
                "FX_%": ga_ytg_percents["FX_%"],
                "Volume_%": ga_ytg_percents["Volume_%"],
                "Mix_%": ga_ytg_percents["Mix_%"],
                "Price_%": ga_ytg_percents["Price_%"]
            },
            "Advance_Indicator": {
                "Last_3_Month_Avg_%": advance_indicator_percent(ga_monthly_trend_dict, selected_month, detected_year)
            },
            "Trend_Line": ga_monthly_trend_array,
            "PY_Full_Year_Trend": ga_py_full_year_trend,
            "CY_Full_Year_Trend": ga_cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": ga_py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": ga_cy_full_year_trend_ytd
        },
        "CI": {
            "Monthly": {
                "Month": selected_month,
                "CI_Actual": ci_sel,
                "CI_Previous_Year": ci_py,
                "Growth_vs_PY_%": ((ci_sel - ci_py) / ci_py) * 100 if not np.isnan(ci_py) and ci_py else np.nan,
                "CI_%_of_NOR": pct(ci_sel, nor_sel),
                "CI_%_of_NOR_vs_PY_%": pct(ci_sel, nor_sel) - pct(ci_py, nor_py),
                "FX_%": ci_percents["FX_%"],
                "Volume_%": ci_percents["Volume_%"],
                "Mix_%": ci_percents["Mix_%"],
                "Price_%": ci_percents["Price_%"],
                "Reference_Amount": ci_ref,
                "Reference_Amount_PY": ci_ref_py
            },
            "YTD": {
                "CI_Actual": ci_ytd,
                "CI_Previous_Year": ci_ytd_py,
                "CI_RF": ci_ytd_rf,
                "CI_OB": ci_ytd_ob,
                "Growth_vs_PY_%": ((ci_ytd - ci_ytd_py) / ci_ytd_py) * 100 if not np.isnan(ci_ytd_py) and ci_ytd_py else np.nan,
                "Achievement_vs_OB_%": (ci_ytd / ci_ytd_ob) * 100 if not np.isnan(ci_ytd_ob) and ci_ytd_ob else np.nan,
                "Variance_vs_RF_%": (ci_ytd / ci_ytd_rf) * 100 if not np.isnan(ci_ytd_rf) and ci_ytd_rf else np.nan,
                "CI(YTD)%-of-NOR_vs_OB_%": pct(ci_ytd, nor_ytd) - pct(ci_ytd_ob, nor_ytd_ob),
                "CI(YTD)%-of-NOR_vs_RF_%": pct(ci_ytd, nor_ytd) - pct(ci_ytd_rf, nor_ytd_rf),
                "FX_%": ci_ytd_percents["FX_%"],
                "Volume_%": ci_ytd_percents["Volume_%"],
                "Mix_%": ci_ytd_percents["Mix_%"],
                "Price_%": ci_ytd_percents["Price_%"]
            },
            "YTG": {
                "CI(YTG)%-of-NOR_vs_OB_%": pct(ci_ytg, nor_ytg) - pct(ci_ytg_ob, nor_ytg_ob),
                "CI(YTG)%-of-NOR_vs_RF_%": pct(ci_ytg, nor_ytg) - pct(ci_ytg_rf, nor_ytg_rf),
                "FX_%": ci_ytg_percents["FX_%"],
                "Volume_%": ci_ytg_percents["Volume_%"],
                "Mix_%": ci_ytg_percents["Mix_%"],
                "Price_%": ci_ytg_percents["Price_%"]
            },
            "Advance_Indicator": {
                "Last_3_Month_Avg_%": advance_indicator_percent(ci_monthly_trend_dict, selected_month, detected_year)
            },
            "Trend_Line": ci_monthly_trend_array,
            "PY_Full_Year_Trend": ci_py_full_year_trend,
            "CY_Full_Year_Trend": ci_cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": ci_py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": ci_cy_full_year_trend_ytd
        },
        "Operating_Expenses": {
            "Monthly": {
                "Month": selected_month,
                "OpEx_Actual": opex_sel,
                "OpEx_Previous_Year": opex_py,
                "OpEx_RF": opex_month_rf,
                "OpEx_OB": opex_month_ob,
                "OpEx_%_of_NOR": opex_pct_nor_sel,
                "OpEx_%_of_NOR_PY": opex_pct_nor_py,
                "OpEx_%_of_NOR_RF": opex_pct_nor_month_rf,
                "OpEx_%_of_NOR_OB": opex_pct_nor_month_ob,
                "pp_Change_vs_PY": pp_change_vs_py,
                "pp_Change_vs_RF": pp_vs_rf_monthly,
                "pp_Change_vs_OB": pp_vs_ob_monthly,
                "pp_Change_vs_Last_3_Months": pp_change_vs_last_3m,
                "Components_Absolute": {
                    "CI": {
                        "Actual": ci_sel,
                        "Previous_Year": ci_py,
                        "Growth_%": ((ci_sel - ci_py) / ci_py) * 100 if not np.isnan(ci_py) and ci_py else np.nan
                    },
                    "GA": {
                        "Actual": ga_sel,
                        "Previous_Year": ga_py,
                        "Growth_%": ((ga_sel - ga_py) / ga_py) * 100 if not np.isnan(ga_py) and ga_py else np.nan
                    },
                    "Others": {
                        "Actual": others_sel,
                        "Previous_Year": others_py,
                        "Growth_%": ((others_sel - others_py) / others_py) * 100 if not np.isnan(others_py) and others_py else np.nan
                    }
                },
                "Components_%_of_NOR": {
                    "CI": {
                        "Actual_%": pct(ci_sel, nor_sel),
                        "PY_%": pct(ci_py, nor_py),
                        "pp_Change": pct(ci_sel, nor_sel) - pct(ci_py, nor_py)
                    },
                    "GA": {
                        "Actual_%": pct(ga_sel, nor_sel),
                        "PY_%": pct(ga_py, nor_py),
                        "pp_Change": pct(ga_sel, nor_sel) - pct(ga_py, nor_py)
                    },
                    "Others": {
                        "Actual_%": pct(others_sel, nor_sel),
                        "PY_%": pct(others_py, nor_py),
                        "pp_Change": pct(others_sel, nor_sel) - pct(others_py, nor_py)
                    }
                }
            },
            "YTD": {
                "OpEx_Actual": opex_ytd,
                "OpEx_Previous_Year": opex_ytd_py,
                "OpEx_RF": opex_ytd_rf,
                "OpEx_OB": opex_ytd_ob,
                "OpEx_%_of_NOR": opex_pct_nor_ytd,
                "OpEx_%_of_NOR_RF": opex_pct_nor_ytd_rf,
                "OpEx_%_of_NOR_OB": opex_pct_nor_ytd_ob,
                "Achievement_vs_RF_%": (opex_ytd / opex_ytd_rf) * 100 if not np.isnan(opex_ytd_rf) and opex_ytd_rf else np.nan,
                "Achievement_vs_OB_%": (opex_ytd / opex_ytd_ob) * 100 if not np.isnan(opex_ytd_ob) and opex_ytd_ob else np.nan,
                "pp_vs_RF": opex_pct_nor_ytd - opex_pct_nor_ytd_rf,
                "pp_vs_OB": opex_pct_nor_ytd - opex_pct_nor_ytd_ob,
                "Components_Absolute": {
                    "CI": {
                        "Actual": ci_ytd,
                        "Previous_Year": ci_ytd_py,
                        "Growth_%": ((ci_ytd - ci_ytd_py) / ci_ytd_py) * 100 if not np.isnan(ci_ytd_py) and ci_ytd_py else np.nan
                    },
                    "GA": {
                        "Actual": ga_ytd,
                        "Previous_Year": ga_ytd_py,
                        "Growth_%": ((ga_ytd - ga_ytd_py) / ga_ytd_py) * 100 if not np.isnan(ga_ytd_py) and ga_ytd_py else np.nan
                    },
                    "Others": {
                        "Actual": others_ytd,
                        "Previous_Year": others_ytd_py,
                        "Growth_%": ((others_ytd - others_ytd_py) / others_ytd_py) * 100 if not np.isnan(others_ytd_py) and others_ytd_py else np.nan
                    }
                },
                "Components_%_of_NOR": {
                    "CI": {
                        "Actual_%": pct(ci_ytd, nor_ytd),
                        "PY_%": pct(ci_ytd_py, nor_ytd),
                        "pp_Change": pct(ci_ytd, nor_ytd) - pct(ci_ytd_py, nor_ytd)
                    },
                    "GA": {
                        "Actual_%": pct(ga_ytd, nor_ytd),
                        "PY_%": pct(ga_ytd_py, nor_ytd),
                        "pp_Change": pct(ga_ytd, nor_ytd) - pct(ga_ytd_py, nor_ytd)
                    },
                    "Others": {
                        "Actual_%": pct(others_ytd, nor_ytd),
                        "PY_%": pct(others_ytd_py, nor_ytd),
                        "pp_Change": pct(others_ytd, nor_ytd) - pct(others_ytd_py, nor_ytd)
                    }
                }
            },
            "YTG": {
                "OpEx_%_of_NOR": opex_pct_nor_ytg,
                "OpEx_%_of_NOR_RF": opex_pct_nor_ytg_rf,
                "OpEx_%_of_NOR_OB": opex_pct_nor_ytg_ob,
                "pp_vs_RF": opex_pct_nor_ytg - opex_pct_nor_ytg_rf,
                "pp_vs_OB": opex_pct_nor_ytg - opex_pct_nor_ytg_ob
            },
            "Rolling_3M_vs_Prior_3M": {
                "rolling3MAvg_opex_pct": rolling3MAvg_opex_pct,
                "prior3MAvg_opex_pct": prior3MAvg_opex_pct,
                "rolling3MvsPrior3M_opex_pp": rolling3MvsPrior3M_opex_pp
            },
            "Monthly_Trend": opex_pct_nor_monthly_trend,
            "PY_Full_Year_Trend": opex_py_full_year_trend,
            "CY_Full_Year_Trend": opex_cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": opex_py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": opex_cy_full_year_trend_ytd,
            "RF_Full_Year_Trend": opex_rf_full_year_trend,
            "RF_Full_Year_Trend_YTD": opex_rf_full_year_trend_ytd,
            "OB_Full_Year_Trend": opex_ob_full_year_trend,
            "OB_Full_Year_Trend_YTD": opex_ob_full_year_trend_ytd
        }
    }

    return to_native(output)

# ---------------------------------------------------------
# WORKFLOW FUNCTION (ENHANCED)
# ---------------------------------------------------------
def generate_cost_margin_kpis_workflow(excel_file, sheet_name, selected_month, output_file, header_row=None):
    """
    Core workflow function with auto-detection support.

    Args:
        excel_file: Path to Excel file
        sheet_name: Sheet name in Excel
        selected_month: Month name (e.g., "December")
        output_file: Output JSON file path
        header_row: Optional - specify header row explicitly (0, 1, 2, or 3).
                   If None, auto-detects the correct row.

    Returns:
        dict: Generated cost margin KPI data
    """
    print("=" * 80)
    print("Cost Margin KPIs Generation (Auto-Detect)")
    print("=" * 80)
    print(f"[INFO] Excel File: {excel_file}")
    print(f"[INFO] Sheet Name: {sheet_name}")
    print(f"[INFO] Selected Month: {selected_month}")
    print(f"[INFO] Output: {output_file}")

    # Auto-detect header row if not specified
    if header_row is None:
        header_row = detect_header_row(excel_file, sheet_name)

    # Load data
    print(f"[INFO] Loading data with header={header_row}...")
    df = pd.read_excel(excel_file, sheet_name=sheet_name, header=header_row)
    df = df.loc[:, df.notna().any(axis=0)]
    print(f"[INFO] Data loaded: {len(df)} rows, {len(df.columns)} columns")

    # Detect columns and year
    print(f"[INFO] Detecting columns...")
    cols = detect_columns(df)

    print(f"[INFO] Auto-detecting current year...")
    current_year = detect_current_year(df, cols["variance"])

    print(f"[INFO] Building dynamic variance map (with RF auto-detection)...")
    variance_map = build_variance_map(df, cols["variance"], current_year)

    # Generate KPIs
    print(f"[INFO] Generating cost margin KPIs for month: {selected_month}")
    result = generate_cost_margin_kpis(df, selected_month, variance_map)

    # Save to file
    print(f"[INFO] Saving output to {output_file}")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"[OK] Cost Margin KPIs generated successfully!")
    print("=" * 80)

    return result

# ---------------------------------------------------------
# CLI INTERFACE
# ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Cost Margin KPI Calculator with Auto-Detection')
    parser.add_argument('--excel', type=str, required=True, help='Path to Excel file')
    parser.add_argument('--sheet', type=str, default='P&L', help='Sheet name (default: P&L)')
    parser.add_argument('--month', type=str, required=True, help='Month name (e.g., May, December)')
    parser.add_argument('--output', type=str, default='cost_margin_kpis_output.json', help='Output JSON file')
    parser.add_argument('--header', type=int, default=None, help='Header row (0-3). If not specified, auto-detects.')

    args = parser.parse_args()

    generate_cost_margin_kpis_workflow(
        excel_file=args.excel,
        sheet_name=args.sheet,
        selected_month=args.month,
        output_file=args.output,
        header_row=args.header
    )

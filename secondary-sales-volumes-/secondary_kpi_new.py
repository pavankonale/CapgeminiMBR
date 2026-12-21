"""
Secondary Sales KPI Generation - Step 1
Extracts secondary sales performance metrics from Excel data
"""

import pandas as pd
import json
from pathlib import Path


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------
def clean_cols(df):
    df.columns = (
        df.columns.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
    )
    return df


# ---------------------------------------------------------
# RF EXTRACTION HELPERS
# ---------------------------------------------------------
def extract_rf_ytd(rf_file_path, selected_month_no):
    """
    Extract YTD RF forecast from PMI OB and RF Volume.xlsx

    Example:
    May -> Jan to May RF
    Jun -> Jan to Jun RF

    Returns:
        float (Mio Pc)
    """

    df = pd.read_excel(
        rf_file_path,
        sheet_name="OB and RF Volume"
    )

    # Dynamically find the latest 2026 RF version
    rf_versions = df[df["Data Version"].str.contains("2026 RF", na=False)]["Data Version"].unique()

    if len(rf_versions) == 0:
        print("[WARNING] No 2026 RF version found in the data")
        return 0.0

    # Extract RF numbers and find the latest (e.g., RF3, RF6 -> use RF6)
    import re
    rf_numbers = []
    for version in rf_versions:
        match = re.search(r'RF(\d+)', version)
        if match:
            rf_numbers.append((int(match.group(1)), version))

    if not rf_numbers:
        print("[WARNING] No valid RF version found")
        return 0.0

    # Get the latest RF version
    latest_rf_version = max(rf_numbers, key=lambda x: x[0])[1]
    print(f"[INFO] Using RF version: {latest_rf_version}")

    rf_data = df[df["Data Version"] == latest_rf_version]

    month_cols = [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]

    selected_months = month_cols[:selected_month_no]

    rf_ytd = 0.0

    for month_col in selected_months:
        if month_col in rf_data.columns:
            rf_ytd += float(rf_data[month_col].sum())

    return rf_ytd


def extract_rf_monthly(rf_file_path, selected_year):
    """
    Extract monthly RF forecast for full year (Jan-Dec)
    
    Args:
        rf_file_path: Path to PMI OB and RF Volume.xlsx
        selected_year: Year to extract (e.g., 2026)
    
    Returns:
        list: Monthly RF values from Jan to Dec in Mio
    """
    try:
        df = pd.read_excel(
            rf_file_path,
            sheet_name="OB and RF Volume"
        )
    except FileNotFoundError:
        print(f"[ERROR] RF file not found: {rf_file_path}")
        return [0.0] * 12
    except Exception as e:
        print(f"[ERROR] Failed to read RF file: {e}")
        return [0.0] * 12

    # Dynamically find the latest RF version for the selected year
    rf_versions = df[df["Data Version"].str.contains(f"{selected_year} RF", na=False)]["Data Version"].unique()

    if len(rf_versions) == 0:
        print(f"[WARNING] No {selected_year} RF version found in the data")
        return [0.0] * 12

    # Extract RF numbers and find the latest (e.g., RF3, RF6 -> use RF6)
    import re
    rf_numbers = []
    for version in rf_versions:
        match = re.search(r'RF(\d+)', version)
        if match:
            rf_numbers.append((int(match.group(1)), version))

    if not rf_numbers:
        print("[WARNING] No valid RF version found")
        return [0.0] * 12

    # Get the latest RF version
    latest_rf_version = max(rf_numbers, key=lambda x: x[0])[1]
    print(f"[INFO] Using RF version for monthly data: {latest_rf_version}")

    rf_data = df[df["Data Version"] == latest_rf_version]

    month_cols = [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]

    rf_monthly = []
    for month_col in month_cols:
        if month_col in rf_data.columns:
            rf_monthly.append(float(rf_data[month_col].sum()))
        else:
            rf_monthly.append(0.0)

    return rf_monthly


def extract_ob_monthly(rf_file_path, selected_year):
    """
    Extract monthly OB (Operating Budget) for full year (Jan-Dec)
    
    Args:
        rf_file_path: Path to PMI OB and RF Volume.xlsx
        selected_year: Year to extract (e.g., 2026)
    
    Returns:
        list: Monthly OB values from Jan to Dec in Mio
    """
    try:
        df = pd.read_excel(
            rf_file_path,
            sheet_name="OB and RF Volume"
        )
    except FileNotFoundError:
        print(f"[ERROR] OB file not found: {rf_file_path}")
        return [0.0] * 12
    except Exception as e:
        print(f"[ERROR] Failed to read OB file: {e}")
        return [0.0] * 12

    # Find OB version for the selected year
    # Look for "Original Budget" pattern (e.g., "2026 Original Budget")
    ob_versions = df[df["Data Version"].str.contains(f"{selected_year} Original Budget", na=False)]["Data Version"].unique()

    if len(ob_versions) == 0:
        print(f"[WARNING] No {selected_year} Original Budget version found in the data")
        return [0.0] * 12

    # Use the first OB version found (typically there's only one OB per year)
    ob_version = ob_versions[0]
    print(f"[INFO] Using OB version for monthly data: {ob_version}")

    ob_data = df[df["Data Version"] == ob_version]

    month_cols = [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]

    ob_monthly = []
    for month_col in month_cols:
        if month_col in ob_data.columns:
            ob_monthly.append(float(ob_data[month_col].sum()))
        else:
            ob_monthly.append(0.0)

    return ob_monthly


# ---------------------------------------------------------
# BUSINESS DRIVER ANALYTICS
# ---------------------------------------------------------
def build_business_drivers(sec_cy, sec_py, total_volume):
    """
    Creates business-driver signals for commentary generation.
    """

    if total_volume <= 0:
        return {}

    # =====================================================
    # SEGMENT ANALYSIS
    # =====================================================
    segment_cur = (
        sec_cy.groupby("mapping")["grand_total"]
        .sum()
        .reset_index()
        .sort_values("grand_total", ascending=False)
    )

    segment_cur["sharePct"] = (
        segment_cur["grand_total"] / total_volume * 100
    ).round(1)

    top_segment = segment_cur.iloc[0]

    # =====================================================
    # CITY ANALYSIS
    # =====================================================
    city_cur = (
        sec_cy.groupby("reportcity")["grand_total"]
        .sum()
        .reset_index()
        .sort_values("grand_total", ascending=False)
    )

    city_cur["sharePct"] = (
        city_cur["grand_total"] / total_volume * 100
    ).round(1)

    top_5_cities = city_cur.head(5)

    top5_share = round(
        top_5_cities["grand_total"].sum()
        / total_volume
        * 100,
        1
    )

    # =====================================================
    # STATE ANALYSIS
    # =====================================================
    state_cur = (
        sec_cy.groupby("geostate")["grand_total"]
        .sum()
        .reset_index()
        .sort_values("grand_total", ascending=False)
    )

    top_states = state_cur.head(5)

    # =====================================================
    # REGION ANALYSIS
    # =====================================================
    region_cur = (
        sec_cy.groupby("region")["grand_total"]
        .sum()
        .reset_index()
        .sort_values("grand_total", ascending=False)
    )

    top_region = (
        region_cur.iloc[0]["region"]
        if len(region_cur)
        else None
    )

    # =====================================================
    # TOP GROWING CITIES VS PY
    # =====================================================

    city_cy = (
        sec_cy.groupby("reportcity")["grand_total"]
        .sum()
        .reset_index()
    )

    city_py = (
        sec_py.groupby("reportcity")["grand_total"]
        .sum()
        .reset_index()
    )

    city_growth = city_cy.merge(
        city_py,
        on="reportcity",
        how="left",
        suffixes=("_cy", "_py")
    )

    city_growth["grand_total_py"] = (
        city_growth["grand_total_py"]
        .fillna(0)
    )

    city_growth["volume_growth"] = (
        city_growth["grand_total_cy"]
        - city_growth["grand_total_py"]
    )

    top_growth_cities = (
        city_growth.sort_values(
            "volume_growth",
            ascending=False
        )
        .head(5)
    )

    top_decline_cities = (
        city_growth.sort_values(
            "volume_growth",
            ascending=True
        )
        .head(5)
    )

    # =====================================================
    # SKU ANALYSIS
    # =====================================================

    sku_cur = (
        sec_cy.groupby("sku")["grand_total"]
        .sum()
        .reset_index()
    )

    sku_py = (
        sec_py.groupby("sku")["grand_total"]
        .sum()
        .reset_index()
    )

    sku_growth = sku_cur.merge(
        sku_py,
        on="sku",
        how="left",
        suffixes=("_cy", "_py")
    )

    sku_growth["grand_total_py"] = (
        sku_growth["grand_total_py"]
        .fillna(0)
    )

    sku_growth["volume_growth"] = (
        sku_growth["grand_total_cy"]
        - sku_growth["grand_total_py"]
    )

    top_growing_skus = (
        sku_growth.sort_values(
            "volume_growth",
            ascending=False
        )
        .head(10)
    )

    top_declining_skus = (
        sku_growth.sort_values(
            "volume_growth",
            ascending=True
        )
        .head(10)
    )

    # =====================================================
    # CONCENTRATION RISK
    # =====================================================

    concentration_risk = (
        "High"
        if top5_share >= 40
        else "Medium"
        if top5_share >= 25
        else "Low"
    )

    return {

        "topSegment": {
            "name": top_segment["mapping"],
            "volume_Mio": round(
                top_segment["grand_total"], 2
            ),
            "sharePct": round(
                top_segment["sharePct"], 1
            )
        },

        "topCities": top_5_cities[
            ["reportcity", "grand_total", "sharePct"]
        ].rename(
            columns={
                "grand_total": "volume_Mio"
            }
        ).to_dict("records"),

        "topStates": top_states.rename(
            columns={
                "grand_total": "volume_Mio"
            }
        ).to_dict("records"),

        "topRegion": top_region,

        "topGrowingCities": top_growth_cities[
            ["reportcity", "volume_growth"]
        ].to_dict("records"),

        "topDecliningCities": top_decline_cities[
            ["reportcity", "volume_growth"]
        ].to_dict("records"),

        "topGrowingSKUs": top_growing_skus[
            ["sku", "volume_growth"]
        ].to_dict("records"),

        "topDecliningSKUs": top_declining_skus[
            ["sku", "volume_growth"]
        ].to_dict("records"),

        "top5CitySharePct": top5_share,

        "marketConcentrationRisk": concentration_risk
    }

# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_secondary_kpis_workflow(secondary_path, rf_path, sheet_name, selected_month, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        secondary_path: Path to Secondary Vol Excel file
        rf_path: Path to PMI OB and RF Volume.xlsx file (for RF extraction)
        sheet_name: Sheet name in Secondary Vol Excel
        selected_month: Month name to process (e.g., "May")
        output_path: Output JSON file path

    Returns:
        dict: Generated secondary sales KPI data
    """
    print("=" * 80)
    print("Generating Secondary Sales KPIs")
    print("=" * 80)
    print(f"[INFO] Secondary File: {secondary_path}")
    print(f"[INFO] RF File: {rf_path}")
    print(f"[INFO] Sheet Name: {sheet_name}")
    print(f"[INFO] Selected Month: {selected_month}")
    print(f"[INFO] Output: {output_path}")

    sec = pd.read_excel(secondary_path, sheet_name=sheet_name)
    sec = clean_cols(sec)

    # NORMALIZE SECONDARY → THOUSAND → MILLION
    sec["grand_total"] = sec["grand_total"] / 1000

    month_map = {
        "jan":1,"feb":2,"mar":3,"apr":4,"may":5,"jun":6,
        "jul":7,"aug":8,"sep":9,"oct":10,"nov":11,"dec":12
    }

    sec["month_no"] = sec["month_name"].str[:3].str.lower().map(month_map)
    sec["month"] = pd.to_datetime(
        sec["year"].astype(str) + "-" + sec["month_no"].astype(str) + "-01"
    )

    # Find the selected month in the data
    selected_month_abbr = selected_month[:3].lower()
    month_number = month_map.get(selected_month_abbr)

    if month_number is None:
        raise ValueError(f"Invalid month name: {selected_month}")

    # Get the latest year for the selected month
    available_dates = sec[sec["month_no"] == month_number]["month"]
    if len(available_dates) == 0:
        raise ValueError(f"No data found for month: {selected_month}")

    current_month = available_dates.max()
    py_month = current_month - pd.DateOffset(years=1)

    print(f"[INFO] Processing Month: {current_month.strftime('%Y-%m-%d')} ({selected_month})")

    sec_cy = sec[sec["month"] == current_month]
    sec_py = sec[sec["month"] == py_month]

    # CC VOLUME ABS (Mio)
    cc_volume_abs = float(sec_cy["grand_total"].sum())

    # GROWTH VS PY
    py_total = float(sec_py["grand_total"].sum()) if len(sec_py) > 0 else None
    growth_vs_py = ((cc_volume_abs - py_total) / py_total * 100) if py_total and py_total > 0 else None

    # % CHANGE VS LAST 3M
    last3_start = current_month - pd.DateOffset(months=3)
    sec_last3 = sec[(sec["month"] >= last3_start) & (sec["month"] < current_month)]

    last3_sum = sec_last3["grand_total"].sum()
    last3_avg = last3_sum / 3 if last3_sum > 0 else None

    pct_change_vs_3m = ((cc_volume_abs - last3_avg) / last3_avg * 100) if last3_avg and last3_avg > 0 else None

    # Store last 3 months average for output
    last3_months_avg_Mio = round(last3_avg, 2) if last3_avg else None

    # ROLLING 3M VS PRIOR 3M CALCULATION
    # Current Period: Last 3 months including selected month
    cp_start = current_month - pd.DateOffset(months=2)  # 2 months before selected
    sec_cp = sec[(sec["month"] >= cp_start) & (sec["month"] <= current_month)]

    # Check unique months in current period
    cp_unique_months = sec_cp["month"].nunique()
    cp_sum = sec_cp["grand_total"].sum()
    cp_avg = cp_sum / 3 if cp_unique_months == 3 else None  # Only calculate if we have all 3 months

    # Prior Period: 3 months before Current Period
    pp_start = current_month - pd.DateOffset(months=5)  # 5 months before selected
    pp_end = current_month - pd.DateOffset(months=3)    # 3 months before selected
    sec_pp = sec[(sec["month"] >= pp_start) & (sec["month"] < cp_start)]

    # Check unique months in prior period
    pp_unique_months = sec_pp["month"].nunique()
    pp_sum = sec_pp["grand_total"].sum()
    pp_avg = pp_sum / 3 if pp_unique_months == 3 else None  # Only calculate if we have all 3 months

    # Calculate percentage change
    rolling3MvsPrior3M_pct = (
        ((cp_avg - pp_avg) / pp_avg * 100)
        if cp_avg is not None and pp_avg is not None and pp_avg > 0
        else None
    )

    # Store values for output
    rolling3MAvg_Mio = round(cp_avg, 2) if cp_avg else None
    prior3MAvg_Mio = round(pp_avg, 2) if pp_avg else None
    rolling3MvsPrior3M_pct_rounded = round(rolling3MvsPrior3M_pct, 2) if rolling3MvsPrior3M_pct else None

    # SEGMENT BREAKDOWN (Mio)
    seg_sec = (
        sec_cy.groupby("mapping")["grand_total"]
        .sum()
        .reset_index()
    )

    # GEOGRAPHY BREAKDOWN (Mio)
    geo_sec = (
        sec_cy.groupby(["region", "geostate", "reportcity"])["grand_total"]
        .sum()
        .reset_index()
    )

    # MONTHLY TREND (Mio) - Last 12 months including prior year
    # For May 2026: shows Jun 2025 - May 2026 (automatically includes 2025 data)
    start_month = current_month - pd.DateOffset(months=11)

    sec_monthly = (
        sec[(sec["month"] >= start_month) & (sec["month"] <= current_month)]
        .groupby("month")["grand_total"]
        .sum()
        .reset_index()
        .sort_values("month")
    )

    sec_monthly["month"] = sec_monthly["month"].dt.strftime("%Y-%m-%d")

    # PY Full Year Trend (Previous Year Jan-Dec) - MONTHLY
    py_year = current_month.year - 1
    py_full_year_trend = []
    for month_num in range(1, 13):
        py_month_date = pd.Timestamp(year=py_year, month=month_num, day=1)
        py_month_data = sec[sec["month"] == py_month_date]
        volume = py_month_data["grand_total"].sum() if len(py_month_data) > 0 else 0
        py_full_year_trend.append({
            "month": py_month_date.strftime("%Y-%m-%d"),
            "grand_total": round(volume, 2)
        })

    # CY Full Year Trend (Current Year Jan-Dec) - MONTHLY
    cy_year = current_month.year
    cy_full_year_trend = []
    cy_full_year_monthly_volumes = []  # Store for later RF/OB comparison
    for month_num in range(1, 13):
        cy_month_date = pd.Timestamp(year=cy_year, month=month_num, day=1)
        if cy_month_date <= current_month:
            cy_month_data = sec[sec["month"] == cy_month_date]
            volume = cy_month_data["grand_total"].sum() if len(cy_month_data) > 0 else 0
            cy_full_year_trend.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": round(volume, 2)
            })
            cy_full_year_monthly_volumes.append(volume)
        else:
            cy_full_year_trend.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": 0
            })
            cy_full_year_monthly_volumes.append(0)

    # PY Full Year Trend YTD (Previous Year Jan-Dec) - CUMULATIVE YTD
    py_full_year_trend_ytd = []
    cumulative_py = 0
    for month_num in range(1, 13):
        py_month_date = pd.Timestamp(year=py_year, month=month_num, day=1)
        py_month_data = sec[sec["month"] == py_month_date]
        volume = py_month_data["grand_total"].sum() if len(py_month_data) > 0 else 0
        cumulative_py += volume
        py_full_year_trend_ytd.append({
            "month": py_month_date.strftime("%Y-%m-%d"),
            "grand_total": round(cumulative_py, 2)
        })

    # CY Full Year Trend YTD (Current Year Jan-Dec) - CUMULATIVE YTD with growth_%_vs_PY
    cy_full_year_trend_ytd = []
    cumulative_cy = 0
    for month_num in range(1, 13):
        cy_month_date = pd.Timestamp(year=cy_year, month=month_num, day=1)
        if cy_month_date <= current_month:
            cy_month_data = sec[sec["month"] == cy_month_date]
            volume = cy_month_data["grand_total"].sum() if len(cy_month_data) > 0 else 0
            cumulative_cy += volume
            py_cumulative = py_full_year_trend_ytd[month_num - 1]["grand_total"]
            growth_pct = ((cumulative_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None
            cy_full_year_trend_ytd.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": round(cumulative_cy, 2),
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            cy_full_year_trend_ytd.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": 0,
                "growth_%_vs_PY": None
            })

    # PY Full Year Trend YTD (Previous Year Jan-Dec) - CUMULATIVE YTD
    py_full_year_trend_ytd = []
    cumulative_py = 0
    for month_num in range(1, 13):
        py_month_date = pd.Timestamp(year=py_year, month=month_num, day=1)
        py_month_data = sec[sec["month"] == py_month_date]
        volume = py_month_data["grand_total"].sum() if len(py_month_data) > 0 else 0
        cumulative_py += volume
        py_full_year_trend_ytd.append({
            "month": py_month_date.strftime("%Y-%m-%d"),
            "grand_total": round(cumulative_py, 2)
        })

    # CY Full Year Trend YTD (Current Year Jan-Dec) - CUMULATIVE YTD with growth_%_vs_PY
    cy_full_year_trend_ytd = []
    cumulative_cy = 0
    for month_num in range(1, 13):
        cy_month_date = pd.Timestamp(year=cy_year, month=month_num, day=1)
        if cy_month_date <= current_month:
            cy_month_data = sec[sec["month"] == cy_month_date]
            volume = cy_month_data["grand_total"].sum() if len(cy_month_data) > 0 else 0
            cumulative_cy += volume
            py_cumulative = py_full_year_trend_ytd[month_num - 1]["grand_total"]
            growth_pct = ((cumulative_cy - py_cumulative) / py_cumulative * 100) if py_cumulative != 0 else None
            cy_full_year_trend_ytd.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": round(cumulative_cy, 2),
                "growth_%_vs_PY": round(growth_pct, 2) if growth_pct is not None else None
            })
        else:
            cy_full_year_trend_ytd.append({
                "month": cy_month_date.strftime("%Y-%m-%d"),
                "grand_total": 0,
                "growth_%_vs_PY": None
            })

    # ---------------------------------------------------------
    # ACHIEVEMENT VS RF (YTD ACTUAL VS YTD RF)
    # ---------------------------------------------------------

    selected_year = current_month.year

    sec_ytd_incl_selected = sec[
        (sec["year"] == selected_year)
        & (sec["month"] <= current_month)
    ]

    ytd_actual = float(
        sec_ytd_incl_selected["grand_total"].sum()
    )

    rf_ytd_forecast = extract_rf_ytd(
        rf_path,
        current_month.month
    )

    print(
        f"[INFO] RF Forecast (YTD): "
        f"{round(rf_ytd_forecast, 2)} Mio"
    )

    print(
        f"[INFO] Secondary YTD Actual: "
        f"{round(ytd_actual, 2)} Mio"
    )

    achievement_vs_rf = (
        (ytd_actual / rf_ytd_forecast) * 100
        if rf_ytd_forecast > 0
        else None
    )

    print(
        f"[INFO] Achievement vs RF: "
        f"{round(achievement_vs_rf, 2) if achievement_vs_rf is not None else 'NA'}%"
    )

    achievement_Mio = round(ytd_actual, 2)

    rf_forecast_Mio = (
        round(rf_ytd_forecast, 2)
        if rf_ytd_forecast is not None
        else None
    )

    # ---------------------------------------------------------
    # RF AND OB MONTHLY EXTRACTION (JAN-DEC)
    # ---------------------------------------------------------
    
    print("[INFO] Extracting RF and OB monthly data (Jan-Dec)...")
    
    # Extract RF monthly values for current year
    rf_monthly_values = extract_rf_monthly(rf_path, cy_year)
    
    # Extract OB monthly values for current year
    ob_monthly_values = extract_ob_monthly(rf_path, cy_year)
    
    # Build RF Monthly Trend (Jan-Dec)
    month_cols = [
        "Jan", "Feb", "Mar", "Apr",
        "May", "Jun", "Jul", "Aug",
        "Sep", "Oct", "Nov", "Dec"
    ]
    
    rf_monthly_trend = []
    ob_monthly_trend = []
    rf_ytd_trend = []
    ob_ytd_trend = []
    
    cumulative_rf = 0.0
    cumulative_ob = 0.0
    cumulative_cy_for_ytd = 0.0
    
    for month_num in range(1, 13):
        month_date = pd.Timestamp(year=cy_year, month=month_num, day=1)
        
        # Monthly values
        rf_value = rf_monthly_values[month_num - 1]
        ob_value = ob_monthly_values[month_num - 1]
        cy_value = cy_full_year_monthly_volumes[month_num - 1]
        
        # Cumulative YTD
        cumulative_rf += rf_value
        cumulative_ob += ob_value
        cumulative_cy_for_ytd += cy_value
        
        # Calculate monthly growth % vs RF and OB
        # Formula: (CY - RF) / RF * 100
        growth_vs_rf_monthly = ((cy_value - rf_value) / rf_value * 100) if rf_value != 0 else None
        growth_vs_ob_monthly = ((cy_value - ob_value) / ob_value * 100) if ob_value != 0 else None
        
        # Calculate YTD growth % vs RF and OB
        # Formula: (CY_YTD - RF_YTD) / RF_YTD * 100
        growth_vs_rf_ytd = ((cumulative_cy_for_ytd - cumulative_rf) / cumulative_rf * 100) if cumulative_rf != 0 else None
        growth_vs_ob_ytd = ((cumulative_cy_for_ytd - cumulative_ob) / cumulative_ob * 100) if cumulative_ob != 0 else None
        
        # Monthly trend with growth %
        rf_monthly_trend.append({
            "month": month_date.strftime("%Y-%m-%d"),
            "month_name": month_cols[month_num - 1],
            "rf_value": round(rf_value, 2),
            "cy_value": round(cy_value, 2),
            "growth_%_vs_RF": round(growth_vs_rf_monthly, 2) if growth_vs_rf_monthly is not None else None
        })
        ob_monthly_trend.append({
            "month": month_date.strftime("%Y-%m-%d"),
            "month_name": month_cols[month_num - 1],
            "ob_value": round(ob_value, 2),
            "cy_value": round(cy_value, 2),
            "growth_%_vs_OB": round(growth_vs_ob_monthly, 2) if growth_vs_ob_monthly is not None else None
        })
        
        # YTD trend (cumulative) with growth %
        rf_ytd_trend.append({
            "month": month_date.strftime("%Y-%m-%d"),
            "month_name": month_cols[month_num - 1],
            "rf_ytd": round(cumulative_rf, 2),
            "cy_ytd": round(cumulative_cy_for_ytd, 2),
            "growth_%_vs_RF": round(growth_vs_rf_ytd, 2) if growth_vs_rf_ytd is not None else None
        })
        ob_ytd_trend.append({
            "month": month_date.strftime("%Y-%m-%d"),
            "month_name": month_cols[month_num - 1],
            "ob_ytd": round(cumulative_ob, 2),
            "cy_ytd": round(cumulative_cy_for_ytd, 2),
            "growth_%_vs_OB": round(growth_vs_ob_ytd, 2) if growth_vs_ob_ytd is not None else None
        })
    
    print(f"[INFO] RF Monthly Trend extracted: {len(rf_monthly_trend)} months")
    print(f"[INFO] OB Monthly Trend extracted: {len(ob_monthly_trend)} months")
    print(f"[INFO] RF YTD Trend extracted: {len(rf_ytd_trend)} months")
    print(f"[INFO] OB YTD Trend extracted: {len(ob_ytd_trend)} months")

    # FINAL OUTPUT (ALL VALUES IN MIO)

    business_drivers = build_business_drivers(
        sec_cy=sec_cy,
        sec_py=sec_py,
        total_volume=cc_volume_abs
    )

    output = {
        "unit": "million_sticks",
        "currentMonth": current_month.strftime("%Y-%m-%d"),

        "secondaryKPIs": {
            "ccVolumeAbs_Mio": cc_volume_abs,
            "growthVsPY_pct": round(growth_vs_py, 2) if growth_vs_py else None,
            "previousYearValue_Mio": round(py_total, 2) if py_total else None,
            "pctChangeVsLast3Months_pct": round(pct_change_vs_3m, 2) if pct_change_vs_3m else None,
            "last3MonthsAvg_Mio": last3_months_avg_Mio,
            "achievementVsRF_pct": round(achievement_vs_rf, 2) if achievement_vs_rf else None,
            "achievement_Mio": achievement_Mio,
            "rf_forecast_Mio": rf_forecast_Mio,
            "businessDrivers": business_drivers,

            # NEW: Rolling 3M vs Prior 3M comparison
            "rolling3MAvg_Mio": rolling3MAvg_Mio,
            "prior3MAvg_Mio": prior3MAvg_Mio,
            "rolling3MvsPrior3M_pct": rolling3MvsPrior3M_pct_rounded,

            "segmentBreakdown_Mio": seg_sec.to_dict(orient="records"),
            "geographyBreakdown_Mio": geo_sec.to_dict(orient="records"),
            "monthlyTrend_Mio": sec_monthly.to_dict(orient="records"),
            "PY_Full_Year_Trend": py_full_year_trend,
            "CY_Full_Year_Trend": cy_full_year_trend,
            "PY_Full_Year_Trend_YTD": py_full_year_trend_ytd,
            "CY_Full_Year_Trend_YTD": cy_full_year_trend_ytd,
            
            # NEW: RF and OB Monthly Trends (Jan-Dec)
            "RF_Monthly_Trend": rf_monthly_trend,
            "OB_Monthly_Trend": ob_monthly_trend,
            
            # NEW: RF and OB YTD Trends (Cumulative Jan-Dec)
            "RF_YTD_Trend": rf_ytd_trend,
            "OB_YTD_Trend": ob_ytd_trend
        }
    }

    # Write output JSON
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"[OK] Secondary KPIs generated: {output_path}")
    print(f"[OK] Current Month: {current_month.strftime('%Y-%m-%d')}")
    print("=" * 80)

    return output


# ---------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Generate Secondary Sales KPIs')
    parser.add_argument('--secondary', type=str, required=True, help='Path to PMI Secondary Volume.xlsx')
    parser.add_argument('--rf', type=str, required=True, help='Path to PMI OB and RF Volume.xlsx')
    parser.add_argument('--sheet', type=str, default='Secondary Volume', help='Sheet name (default: Secondary Volume)')
    parser.add_argument('--month', type=str, required=True, help='Selected month (e.g., May)')
    parser.add_argument('--output', type=str, default='secondary_kpi_output.json', help='Output JSON file path')

    args = parser.parse_args()

    result = generate_secondary_kpis_workflow(args.secondary, args.rf, args.sheet, args.month, args.output)

    print(f"\n[OK] Secondary KPI JSON written to: {args.output}")

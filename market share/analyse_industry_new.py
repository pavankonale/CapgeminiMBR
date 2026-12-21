"""
PMI India Industry Segmentation Analysis
Calculates TMO-wise and Segment-wise metrics including volumes, growth, and market share
Output: JSON format only
Usage: python analyse_industry.py --month 2026-05
"""

import pandas as pd
import numpy as np
from datetime import datetime
import json
import argparse
import sys

# File path (default for local execution)
EXCEL_FILE = r'C:\Users\hravikum\OneDrive - Philip Morris International\Desktop\vscode\latest_ip_files\PMI India Industry Segmentation.xlsx'

# TMO names for output
TARGET_TMOS = ['ITC', 'GPI', 'PMI', 'VST']

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='PMI India Industry Segmentation Analysis')
    parser.add_argument('--month', type=str, required=True,
                        help='Target month in format YYYY-MM (e.g., 2026-05)')
    parser.add_argument('--output', type=str, default='industry_analysis.json',
                        help='Output JSON file path (default: industry_analysis.json)')
    return parser.parse_args()

def parse_month(month_str):
    """Parse month string and return year, month index (1-12) and formatted date"""
    try:
        dt = datetime.strptime(month_str, '%Y-%m')
        return dt.year, dt.month, dt.strftime('%Y-%m-01')
    except ValueError:
        print(f"Error: Invalid month format '{month_str}'. Use YYYY-MM (e.g., 2026-05)")
        sys.exit(1)

def load_data(excel_file=None, sheet_name='Industry Data', header_row=None):
    """Load the Excel file and return the dataframe

    Args:
        excel_file: Path to Excel file
        sheet_name: Name of the sheet to load
        header_row: Header row index (None = auto-detect, will try 0 first, then 4)

    Returns:
        DataFrame with EBROM filtered
    """
    if excel_file is None:
        excel_file = EXCEL_FILE

    print("Loading data...")
    print(f"Excel file: {excel_file}")
    print(f"Sheet name: {sheet_name}")

    xls = pd.ExcelFile(excel_file)

    # Auto-detect header row if not specified
    if header_row is None:
        # Try header=0 first (newer format)
        df_test = pd.read_excel(xls, sheet_name=sheet_name, header=0, nrows=5)
        if 'EBROM' in df_test.columns:
            header_row = 0
            print(f"Detected header row: 0 (newer format)")
        else:
            # Fall back to header=4 (older format)
            header_row = 4
            print(f"Using header row: 4 (older format)")
    else:
        print(f"Using specified header row: {header_row}")

    df = pd.read_excel(xls, sheet_name=sheet_name, header=header_row)
    print(f"Data loaded: {len(df)} rows, {len(df.columns)} columns")

    # Filter rows where EBROM is not null
    df = df[df['EBROM'].notna()].copy()
    print(f"Filtered to {len(df)} rows where EBROM is not null")

    return df

def get_date_columns(df, year, is_previous_year=False):
    """Extract date columns for a specific year

    Args:
        df: DataFrame
        year: Year to extract (e.g., 2026)
        is_previous_year: If True, excludes columns with .1 suffix (for previous year columns)

    Returns:
        list: Sorted list of date columns for the specified year
    """
    if is_previous_year:
        # For previous year, exclude columns with .1 suffix
        date_cols = [col for col in df.columns
                     if str(year) in str(col) and '-01 00:00:00' in str(col) and '.1' not in str(col)]
    else:
        # For current year, include all columns with date format
        date_cols = [col for col in df.columns
                     if str(year) in str(col) and '-01' in str(col) and '-01 00:00:00' in str(col)]

    # Sort by date
    date_cols = sorted(date_cols, key=lambda x: pd.to_datetime(str(x).replace('.1', '')))
    return date_cols

def calculate_pct_change_vs_last_3_months(monthly_volumes, selected_month_index):
    """
    Calculate percentage change vs average of last 3 months

    Args:
        monthly_volumes: dict with month names as keys
        selected_month_index: 1-12 (1=Jan, 12=Dec)

    Returns:
        float: percentage change, or None if not enough data
    """
    if selected_month_index < 1:
        return None

    month_names = list(monthly_volumes.keys())

    # Get current month volume
    if selected_month_index > len(month_names):
        return None

    current_vol = list(monthly_volumes.values())[selected_month_index - 1]

    # Get last 3 months (may wrap to previous year)
    last_3_indices = []
    for i in range(1, 4):
        idx = selected_month_index - i - 1  # -1 for 0-indexing, -i for going back
        if idx >= 0:
            last_3_indices.append(idx)

    if len(last_3_indices) == 0:
        return None

    last_3_vols = [list(monthly_volumes.values())[i] for i in last_3_indices]
    avg_last_3 = sum(last_3_vols) / len(last_3_vols)

    if avg_last_3 == 0:
        return None

    return ((current_vol - avg_last_3) / avg_last_3 * 100)

def calculate_player_segment_breakdown(df, tmo, date_cols_current, date_cols_previous, selected_month_index, segment_totals_current, segment_totals_ytd_current):
    """
    Calculate segment breakdown for a specific player/TMO

    Args:
        df: DataFrame with all data
        tmo: TMO name (e.g., 'PMI', 'ITC')
        date_cols_current: List of current year date columns
        date_cols_previous: List of previous year date columns
        selected_month_index: 1-12 (month index)
        segment_totals_current: Dict with total industry volume per segment (current month)
        segment_totals_ytd_current: Dict with total industry YTD volume per segment

    Returns:
        list: Segment breakdown for the player
    """
    # Filter data for this TMO
    tmo_data = df[df['TMO'] == tmo].copy()

    # Create segment definition
    tmo_data['Segment'] = tmo_data.apply(lambda row: create_segment_name(row), axis=1)

    # Current month column
    current_month_col = date_cols_current[selected_month_index - 1]

    # YTD columns
    ytd_current_cols = date_cols_current[:selected_month_index]
    ytd_previous_cols = date_cols_previous[:selected_month_index]

    # Group by segment for current month
    segment_current = tmo_data.groupby('Segment')[current_month_col].sum()

    # Calculate YTD for each segment
    segment_ytd_current = tmo_data.groupby('Segment')[ytd_current_cols].sum().sum(axis=1)
    segment_ytd_previous = tmo_data.groupby('Segment')[ytd_previous_cols].sum().sum(axis=1)

    # Combine results
    result = []
    for segment in segment_current.index:
        if segment == 'Unknown':
            continue

        current_vol = segment_current[segment]

        # Only include segments with volume > 0
        if current_vol <= 0:
            continue

        ytd_current = segment_ytd_current[segment]
        ytd_previous = segment_ytd_previous[segment]

        # Calculate YTD growth
        ytd_growth = ((ytd_current - ytd_previous) / ytd_previous * 100) if ytd_previous != 0 else None

        # Calculate segment share (player's share of the total segment)
        segment_share_current = (current_vol / segment_totals_current.get(segment, 0) * 100) if segment_totals_current.get(segment, 0) > 0 else 0
        segment_share_ytd = (ytd_current / segment_totals_ytd_current.get(segment, 0) * 100) if segment_totals_ytd_current.get(segment, 0) > 0 else 0

        result.append({
            'segment': segment,
            'volume': round(current_vol, 2),
            'segment_share_percent': round(segment_share_current, 2),
            'ytd_volume': round(ytd_current, 2),
            'ytd_segment_share_percent': round(segment_share_ytd, 2),
            'ytd_growth_vs_py_percent': round(ytd_growth, 2) if ytd_growth is not None else None
        })

    # Sort by current month volume descending
    result.sort(key=lambda x: x['volume'], reverse=True)

    return result

def calculate_metrics(df, current_year, selected_month_index):
    """
    Calculate all metrics

    Args:
        df: DataFrame with filtered data
        current_year: Current year (e.g., 2026)
        selected_month_index: 1-12 (1=Jan, 12=Dec)

    Returns:
        dict: all calculated metrics
    """
    print(f"\nCalculating metrics for {current_year}-{selected_month_index:02d}...")

    # Calculate previous year
    previous_year = current_year - 1

    # Get date columns
    date_cols_current = get_date_columns(df, current_year, is_previous_year=False)
    date_cols_previous = get_date_columns(df, previous_year, is_previous_year=True)

    print(f"Found {len(date_cols_current)} months in {current_year}")
    print(f"Found {len(date_cols_previous)} months in {previous_year}")

    # Convert to numeric
    for col in date_cols_current + date_cols_previous:
        df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

    # Month names for JSON keys
    month_names = [pd.to_datetime(col).strftime('%b-%y') for col in date_cols_current]
    month_dates = [pd.to_datetime(col).strftime('%Y-%m-01') for col in date_cols_current]

    # BUILD LAST 12 MONTHS DATA (for monthly trend output)
    # For May (month 5): show Jun 2025 - May 2026
    last_12_date_cols = []
    last_12_month_dates = []
    last_12_month_names = []

    for i in range(12):
        offset = 11 - i  # 11 months ago to 0 (current)
        month_idx = selected_month_index - 1 - offset  # Convert to 0-based index

        if month_idx >= 0:
            # Current year month
            last_12_date_cols.append(date_cols_current[month_idx])
            last_12_month_dates.append(month_dates[month_idx])
            last_12_month_names.append(month_names[month_idx])
        else:
            # Prior year month
            prev_year_idx = 12 + month_idx
            last_12_date_cols.append(date_cols_previous[prev_year_idx])
            last_12_month_dates.append(pd.to_datetime(date_cols_previous[prev_year_idx]).strftime('%Y-%m-01'))
            last_12_month_names.append(pd.to_datetime(date_cols_previous[prev_year_idx]).strftime('%b-%y'))

    # Calculate industry totals (all current year months - for internal calculations)
    industry_monthly_current = []
    industry_monthly_previous_dict = {}
    for i, (col_current, col_previous) in enumerate(zip(date_cols_current, date_cols_previous)):
        vol_current = df[col_current].sum()
        vol_previous = df[col_previous].sum()
        industry_monthly_current.append({
            'month': month_dates[i],
            'volume': round(vol_current, 2)
        })
        industry_monthly_previous_dict[month_names[i]] = vol_previous

    # Calculate industry totals for LAST 12 MONTHS (for output)
    industry_monthly_last12 = []
    for i, col in enumerate(last_12_date_cols):
        vol = df[col].sum()
        industry_monthly_last12.append({
            'month': last_12_month_dates[i],
            'volume': round(vol, 2)
        })

    # NEW: PY Full Year Trend (Previous Year Jan-Dec)
    industry_py_full_year_trend = []
    for i in range(12):
        col = date_cols_previous[i]
        vol = df[col].sum()
        month_date = pd.to_datetime(col).strftime('%Y-%m-01')
        industry_py_full_year_trend.append({
            'month': month_date,
            'volume': round(vol, 2)
        })

    # NEW: CY Full Year Trend (Current Year Jan-Dec)
    industry_cy_full_year_trend = []
    for i in range(12):
        if i < len(date_cols_current):
            # Month exists in data
            col = date_cols_current[i]
            vol = df[col].sum()
            month_date = pd.to_datetime(col).strftime('%Y-%m-01')
        else:
            # Future month - show 0
            vol = 0
            # Construct date for future month
            month_date = f"{current_year}-{(i+1):02d}-01"

        industry_cy_full_year_trend.append({
            'month': month_date,
            'volume': round(vol, 2)
        })

    # Industry YTD
    industry_ytd_current = df[date_cols_current[:selected_month_index]].sum().sum()
    industry_ytd_previous = df[date_cols_previous[:selected_month_index]].sum().sum()

    # Industry current month and same month last year
    current_month_vol = industry_monthly_current[selected_month_index - 1]['volume']
    same_month_ly_vol = list(industry_monthly_previous_dict.values())[selected_month_index - 1]

    # Industry growth
    industry_growth_vs_py = ((current_month_vol - same_month_ly_vol) / same_month_ly_vol * 100) if same_month_ly_vol != 0 else None

    # Industry pct change vs last 3 months
    industry_monthly_vols_dict = {m['month']: m['volume'] for m in industry_monthly_current}
    industry_pct_change_3m = calculate_pct_change_vs_last_3_months(industry_monthly_vols_dict, selected_month_index)

    # Calculate segment totals for industry (needed for player segment share calculation)
    df_copy = df.copy()
    df_copy['Segment'] = df_copy.apply(lambda row: create_segment_name(row), axis=1)

    current_month_col = date_cols_current[selected_month_index - 1]
    ytd_current_cols = date_cols_current[:selected_month_index]

    segment_totals_current = df_copy.groupby('Segment')[current_month_col].sum().to_dict()
    segment_totals_ytd_current = df_copy.groupby('Segment')[ytd_current_cols].sum().sum(axis=1).to_dict()

    # Segment breakdown (industry level)
    segment_breakdown = calculate_segment_breakdown(df, date_cols_current, date_cols_previous, selected_month_index)

    # TMO metrics
    player_kpis = {}
    for tmo in TARGET_TMOS:
        tmo_data = df[df['TMO'] == tmo]

        # Monthly volumes and market shares (all current year months - for internal calculations)
        tmo_monthly_current = []
        tmo_monthly_market_share = []
        tmo_monthly_market_share_previous = []
        tmo_monthly_previous_dict = {}
        for i, (col_current, col_previous) in enumerate(zip(date_cols_current, date_cols_previous)):
            vol_current = tmo_data[col_current].sum()
            vol_previous = tmo_data[col_previous].sum()
            industry_vol_current = df[col_current].sum()
            industry_vol_previous = df[col_previous].sum()

            # Calculate market share for this month (current year)
            market_share_current = (vol_current / industry_vol_current * 100) if industry_vol_current != 0 else 0

            # Calculate market share for this month (previous year)
            market_share_previous = (vol_previous / industry_vol_previous * 100) if industry_vol_previous != 0 else 0

            tmo_monthly_current.append({
                'month': month_dates[i],
                'volume': round(vol_current, 2)
            })
            tmo_monthly_market_share.append({
                'month': month_dates[i],
                'marketShare': round(market_share_current, 2)
            })
            tmo_monthly_market_share_previous.append({
                'month': month_dates[i],
                'marketShare': round(market_share_previous, 2)
            })
            tmo_monthly_previous_dict[month_names[i]] = vol_previous

        # TMO Monthly volumes for LAST 12 MONTHS (for output)
        tmo_monthly_last12 = []
        tmo_monthly_market_share_last12 = []
        for i, col in enumerate(last_12_date_cols):
            vol = tmo_data[col].sum()
            industry_vol = df[col].sum()
            market_share = (vol / industry_vol * 100) if industry_vol != 0 else 0

            tmo_monthly_last12.append({
                'month': last_12_month_dates[i],
                'volume': round(vol, 2)
            })
            tmo_monthly_market_share_last12.append({
                'month': last_12_month_dates[i],
                'marketShare': round(market_share, 2)
            })

        # NEW: PY Full Year Trend for TMO - Market Share (Previous Year Jan-Dec)
        tmo_py_full_year_trend = []
        for i in range(12):
            col_py = date_cols_previous[i]
            player_vol_py = tmo_data[col_py].sum()
            industry_vol_py = df[col_py].sum()
            market_share_py = (player_vol_py / industry_vol_py * 100) if industry_vol_py != 0 else 0
            month_date = pd.to_datetime(col_py).strftime('%Y-%m-01')
            tmo_py_full_year_trend.append({
                'month': month_date,
                'marketShare': round(market_share_py, 2)
            })

        # NEW: CY Full Year Trend for TMO - Market Share (Current Year Jan-Dec)
        tmo_cy_full_year_trend = []
        for i in range(12):
            if i < len(date_cols_current):
                col_cy = date_cols_current[i]
                player_vol_cy = tmo_data[col_cy].sum()
                industry_vol_cy = df[col_cy].sum()
                market_share_cy = (player_vol_cy / industry_vol_cy * 100) if industry_vol_cy != 0 else 0
                month_date = pd.to_datetime(col_cy).strftime('%Y-%m-01')
            else:
                market_share_cy = 0
                month_date = f"{current_year}-{(i+1):02d}-01"

            tmo_cy_full_year_trend.append({
                'month': month_date,
                'marketShare': round(market_share_cy, 2)
            })

        # YTD
        tmo_ytd_current = tmo_data[date_cols_current[:selected_month_index]].sum().sum()
        tmo_ytd_previous = tmo_data[date_cols_previous[:selected_month_index]].sum().sum()

        # Current month
        tmo_current_month = tmo_monthly_current[selected_month_index - 1]['volume']
        tmo_same_month_ly = list(tmo_monthly_previous_dict.values())[selected_month_index - 1]

        # Growth
        tmo_growth_vs_py = ((tmo_current_month - tmo_same_month_ly) / tmo_same_month_ly * 100) if tmo_same_month_ly != 0 else None
        tmo_ytd_growth = ((tmo_ytd_current - tmo_ytd_previous) / tmo_ytd_previous * 100) if tmo_ytd_previous != 0 else None

        # Pct change vs last 3 months
        tmo_monthly_dict = {m['month']: m['volume'] for m in tmo_monthly_current}
        tmo_pct_change_3m = calculate_pct_change_vs_last_3_months(tmo_monthly_dict, selected_month_index)

        # SOM (Share of Market) - CY YTD
        tmo_ytd_som = (tmo_ytd_current / industry_ytd_current * 100) if industry_ytd_current != 0 else 0

        # SOM (Share of Market) - PY YTD
        tmo_ytd_som_py = (tmo_ytd_previous / industry_ytd_previous * 100) if industry_ytd_previous != 0 else 0

        # Current month market share
        current_month_market_share = (tmo_current_month / current_month_vol * 100) if current_month_vol != 0 else 0

        # Previous month market share (if available)
        previous_month_market_share = None
        if selected_month_index > 1:
            prev_month_player_vol = tmo_monthly_current[selected_month_index - 2]['volume']
            prev_month_industry_vol = industry_monthly_current[selected_month_index - 2]['volume']
            previous_month_market_share = (prev_month_player_vol / prev_month_industry_vol * 100) if prev_month_industry_vol != 0 else 0

        # Same month previous year market share
        same_month_py_market_share = tmo_monthly_market_share_previous[selected_month_index - 1]['marketShare']

        # Market share difference vs same month PY (in percentage points)
        market_share_diff_vs_py_pp = current_month_market_share - same_month_py_market_share

        # pp Change vs Last 3 Months (Market Share)
        market_share_pp_change_3m = None
        if selected_month_index >= 4:
            current_ms = current_month_market_share
            last_3_ms = [tmo_monthly_market_share[selected_month_index - 2 - i]['marketShare'] for i in range(3)]
            avg_last_3_ms = sum(last_3_ms) / 3
            market_share_pp_change_3m = current_ms - avg_last_3_ms

        # ROLLING 3M VS PRIOR 3M (Market Share in pp)
        # Current Period: Last 3 months including selected month
        # Example for May (index 5): Mar, Apr, May (indices 3, 4, 5) in current year
        # Prior Period: Dec, Jan, Feb (indices 12 from prev year, 1, 2 from current year)
        rolling3MAvg_ms_pp = None
        prior3MAvg_ms_pp = None
        rolling3MvsPrior3M_ms_pp = None

        if selected_month_index >= 3:  # Need at least 3 months
            # Current Period: Last 3 months including selected month (from current year)
            cp_ms_values = [tmo_monthly_market_share[selected_month_index - 3 + i]['marketShare'] for i in range(3)]
            rolling3MAvg_ms_pp = sum(cp_ms_values) / 3

            # Prior Period: 3 months before current period
            # This may span across years (e.g., for May: Dec, Jan, Feb)
            if selected_month_index >= 6:
                # All 6 months are in current year
                pp_ms_values = [tmo_monthly_market_share[selected_month_index - 6 + i]['marketShare'] for i in range(3)]
                prior3MAvg_ms_pp = sum(pp_ms_values) / 3
            else:
                # Prior period spans into previous year - need to use previous year's data
                # Calculate how many months we need from previous year
                months_from_prev_year = 6 - selected_month_index
                if months_from_prev_year <= 3:  # We can get prior 3 months
                    pp_ms_values = []
                    # Get months from previous year (Dec, Nov, etc working backwards)
                    for i in range(months_from_prev_year):
                        prev_year_month_idx = 12 - months_from_prev_year + i
                        pp_ms_values.append(tmo_monthly_market_share_previous[prev_year_month_idx]['marketShare'])
                    # Get remaining months from current year
                    for i in range(3 - months_from_prev_year):
                        pp_ms_values.append(tmo_monthly_market_share[i]['marketShare'])
                    prior3MAvg_ms_pp = sum(pp_ms_values) / 3

            # Calculate difference if we have both values
            if prior3MAvg_ms_pp is not None:
                rolling3MvsPrior3M_ms_pp = rolling3MAvg_ms_pp - prior3MAvg_ms_pp  # pp difference, not % change

        # YTD Market Share Trendline (Cumulative: PMI Vol YTD / Industry Vol YTD * 100)
        # CY: Jan to selected_month (e.g., Jan-May for May)
        # PY: Full year Jan-Dec (all 12 months)
        ytd_market_share_trend_cy = []
        ytd_market_share_trend_py = []

        # CY: Only up to selected month
        for i in range(1, selected_month_index + 1):
            player_ytd_vol_cy = tmo_data[date_cols_current[:i]].sum().sum()
            industry_ytd_vol_cy = df[date_cols_current[:i]].sum().sum()
            ytd_ms_cy = (player_ytd_vol_cy / industry_ytd_vol_cy * 100) if industry_ytd_vol_cy != 0 else 0
            month_date_cy = pd.to_datetime(date_cols_current[i-1]).strftime('%Y-%m-01')

            ytd_market_share_trend_cy.append({
                'month': month_date_cy,
                'ytd_market_share_percent': round(ytd_ms_cy, 2)
            })

        # PY: Full 12 months (Jan-Dec of previous year)
        for i in range(1, 13):
            player_ytd_vol_py = tmo_data[date_cols_previous[:i]].sum().sum()
            industry_ytd_vol_py = df[date_cols_previous[:i]].sum().sum()
            ytd_ms_py = (player_ytd_vol_py / industry_ytd_vol_py * 100) if industry_ytd_vol_py != 0 else 0
            month_date_py = pd.to_datetime(date_cols_previous[i-1]).strftime('%Y-%m-01')

            ytd_market_share_trend_py.append({
                'month': month_date_py,
                'ytd_market_share_percent': round(ytd_ms_py, 2)
            })

        # Player segment breakdown
        tmo_segment_breakdown = calculate_player_segment_breakdown(
            df, tmo, date_cols_current, date_cols_previous, selected_month_index,
            segment_totals_current, segment_totals_ytd_current
        )

        player_kpis[tmo] = {
            'currentMonthVolume': round(tmo_current_month, 2),
            'sameMonthLastYear': round(tmo_same_month_ly, 2),
            'growthVsPY_pct': round(tmo_growth_vs_py, 2) if tmo_growth_vs_py is not None else None,
            'pctChangeVsLast3Months_pct': round(tmo_pct_change_3m, 2) if tmo_pct_change_3m is not None else None,
            'ytd_volume': round(tmo_ytd_current, 2),
            'ytd_growth_vs_py_percent': round(tmo_ytd_growth, 2) if tmo_ytd_growth is not None else None,
            'ytd_share_of_market_percent': round(tmo_ytd_som, 2),
            'py_ytd_share_of_market_percent': round(tmo_ytd_som_py, 2),
            'ytd_marketShareDiffVsPY_pp': round(tmo_ytd_som - tmo_ytd_som_py, 2),
            'currentMonthMarketShare_pct': round(current_month_market_share, 2),
            'previousMonthMarketShare_pct': round(previous_month_market_share, 2) if previous_month_market_share is not None else None,
            'sameMonthPYMarketShare_pct': round(same_month_py_market_share, 2),
            'marketShareDiffVsPY_pp': round(market_share_diff_vs_py_pp, 2),
            'monthlyMarketShareTrend': tmo_monthly_market_share_last12,
            'ppChangeVsLast3Months_MarketShare': round(market_share_pp_change_3m, 2) if market_share_pp_change_3m is not None else None,
            'rolling3MAvg_ms_pp': round(rolling3MAvg_ms_pp, 2) if rolling3MAvg_ms_pp is not None else None,
            'prior3MAvg_ms_pp': round(prior3MAvg_ms_pp, 2) if prior3MAvg_ms_pp is not None else None,
            'rolling3MvsPrior3M_ms_pp': round(rolling3MvsPrior3M_ms_pp, 2) if rolling3MvsPrior3M_ms_pp is not None else None,
            'monthlyTrend': tmo_monthly_last12,
            'PY_Full_Year_Trend': tmo_py_full_year_trend,
            'CY_Full_Year_Trend': tmo_cy_full_year_trend,
            'CY_YTD_Market_Share_Trend': ytd_market_share_trend_cy,
            'PY_YTD_Market_Share_Trend': ytd_market_share_trend_py,
            'segmentBreakdown': tmo_segment_breakdown
        }

    return {
        'industry': {
            'currentMonthVolume': round(current_month_vol, 2),
            'sameMonthLastYear': round(same_month_ly_vol, 2),
            'growthVsPY_pct': round(industry_growth_vs_py, 2) if industry_growth_vs_py is not None else None,
            'pctChangeVsLast3Months_pct': round(industry_pct_change_3m, 2) if industry_pct_change_3m is not None else None,
            'segmentBreakdown': segment_breakdown,
            'monthlyTrend': industry_monthly_last12,
            'PY_Full_Year_Trend': industry_py_full_year_trend,
            'CY_Full_Year_Trend': industry_cy_full_year_trend
        },
        'players': player_kpis
    }

def calculate_segment_breakdown(df, date_cols_current, date_cols_previous, selected_month_index):
    """
    Calculate segment breakdown with YTD volumes and growth

    Args:
        df: DataFrame with filtered data
        date_cols_current: List of current year date columns
        date_cols_previous: List of previous year date columns
        selected_month_index: 1-12 (month index)

    Returns:
        list: Segment breakdown with volume and YTD growth
    """
    # Create segment definition
    df_copy = df.copy()
    df_copy['Segment'] = df_copy.apply(lambda row: create_segment_name(row), axis=1)

    # Current month column
    current_month_col = date_cols_current[selected_month_index - 1]

    # Group by segment for current month
    segment_current = df_copy.groupby('Segment')[current_month_col].sum()

    # YTD columns
    ytd_current_cols = date_cols_current[:selected_month_index]
    ytd_previous_cols = date_cols_previous[:selected_month_index]

    # Calculate YTD for each segment
    segment_ytd_current = df_copy.groupby('Segment')[ytd_current_cols].sum().sum(axis=1)
    segment_ytd_previous = df_copy.groupby('Segment')[ytd_previous_cols].sum().sum(axis=1)

    # Calculate total industry YTD volume (for segment share % calculation)
    total_industry_ytd_volume = segment_ytd_current.sum()

    # Combine results
    result = []
    for segment in segment_current.index:
        if segment == 'Unknown':
            continue

        current_vol = segment_current[segment]
        if current_vol <= 0:
            continue

        ytd_current = segment_ytd_current[segment]
        ytd_previous = segment_ytd_previous[segment]

        # Calculate YTD growth
        ytd_growth = ((ytd_current - ytd_previous) / ytd_previous * 100) if ytd_previous != 0 else None

        # Calculate YTD segment share percent (segment's share of total industry YTD volume)
        ytd_segment_share_percent = (ytd_current / total_industry_ytd_volume * 100) if total_industry_ytd_volume > 0 else 0

        result.append({
            'segment': segment,
            'volume': round(current_vol, 2),
            'ytd_volume': round(ytd_current, 2),
            'ytd_segment_share_percent': round(ytd_segment_share_percent, 2),
            'ytd_growth_vs_py_percent': round(ytd_growth, 2) if ytd_growth is not None else None
        })

    # Sort by current month volume descending
    result.sort(key=lambda x: x['volume'], reverse=True)

    return result

def create_segment_name(row):
    """Create segment name from Length Segment, PMI - Price, and Stick Price"""
    length_seg = row.get('Length Segment', '')
    pmi_price = row.get('PMI - Price\nCategory GSPR', '')
    stick_price = row.get('Stick Price', '')

    if pd.isna(length_seg):
        length_seg = ''
    if pd.isna(pmi_price):
        pmi_price = ''
    if pd.isna(stick_price):
        stick_price = ''
    else:
        stick_price = f'INR {int(stick_price)}' if stick_price != '' else ''

    if length_seg and pmi_price and stick_price:
        return f"{length_seg} {pmi_price} - {stick_price}"
    elif length_seg and stick_price:
        return f"{length_seg} - {stick_price}"
    elif length_seg:
        return length_seg
    else:
        return 'Unknown'

def export_to_json(metrics, current_month_formatted, output_file):
    """Export results to JSON format"""
    print(f"\nExporting to JSON: {output_file}...")

    output_data = {
        'unit': 'sticks',
        'currentMonth': current_month_formatted,
        'industryKPIs': metrics['industry'],
        'playerKPIs': metrics['players']
    }

    # Write to JSON file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print(f"[OK] JSON exported successfully")
    return output_data

def print_summary(metrics, current_month_formatted):
    """Print summary to console"""
    print("\n" + "="*80)
    print(f"SUMMARY - Current Month: {current_month_formatted}")
    print("="*80)

    ind = metrics['industry']
    print(f"\nIndustry Current Month: {ind['currentMonthVolume']:,.2f}")
    print(f"Same Month Last Year: {ind['sameMonthLastYear']:,.2f}")
    print(f"Growth vs PY: {ind['growthVsPY_pct']:.2f}%" if ind['growthVsPY_pct'] is not None else "N/A")
    print(f"Pct Change vs Last 3M: {ind['pctChangeVsLast3Months_pct']:.2f}%" if ind['pctChangeVsLast3Months_pct'] is not None else "N/A")

    print(f"\n{'TMO':<10} {'Current':>12} {'LY':>12} {'Growth %':>10} {'YTD SOM %':>12} {'Segments':>10}")
    print("-" * 80)

    for tmo, data in metrics['players'].items():
        growth_str = f"{data['growthVsPY_pct']:.1f}%" if data['growthVsPY_pct'] is not None else "N/A"
        num_segments = len(data['segmentBreakdown'])
        print(f"{tmo:<10} {data['currentMonthVolume']:>12,.0f} {data['sameMonthLastYear']:>12,.0f} "
              f"{growth_str:>9} {data['ytd_share_of_market_percent']:>11,.1f}% {num_segments:>10}")

    print("\nTop 5 Industry Segments (Current Month):")
    for seg in ind['segmentBreakdown'][:5]:
        print(f"  {seg['segment']:<40} {seg['volume']:>12,.2f}")

def analyze_industry_workflow(excel_file, month_str, output_file, sheet_name='Industry Data', header_row=None):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        excel_file: Path to Excel file
        month_str: Month in format 'YYYY-MM'
        output_file: Output JSON file path
        sheet_name: Excel sheet name (default: 'Industry Data')
        header_row: Header row index (None = auto-detect)

    Returns:
        dict: Generated JSON data
    """
    print("="*80)
    print("PMI India Industry Segmentation Analysis - JSON Output")
    print("="*80)

    current_year, month_index, month_formatted = parse_month(month_str)

    print(f"Selected month: {month_formatted} (Month {month_index})")
    print(f"YTD calculation: Jan-{month_formatted[:7]}")
    print(f"Current year: {current_year}, Previous year: {current_year - 1}")

    # Load data
    df = load_data(excel_file, sheet_name, header_row)

    # Calculate metrics
    metrics = calculate_metrics(df, current_year, month_index)

    # Print summary
    print_summary(metrics, month_formatted)

    # Export to JSON
    json_data = export_to_json(metrics, month_formatted, output_file)

    print("\n" + "="*80)
    print(f"Analysis complete! File generated: {output_file}")
    print("="*80)

    return json_data


def main():
    """Main execution function for CLI"""
    # Parse arguments
    args = parse_arguments()
    return analyze_industry_workflow(EXCEL_FILE, args.month, args.output, 'Industry Data')

if __name__ == "__main__":
    main()

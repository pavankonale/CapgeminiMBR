"""
Nielsen KPI Generation - Step 1
Extracts distribution metrics from Nielsen Excel data
"""

import pandas as pd
import re
import json
from datetime import datetime


def generate_month_order(selected_month):
    """
    Dynamically generate month order from Apr of previous year to selected_month

    Args:
        selected_month: Month in format "May'26"

    Returns:
        list: Month list like ["Apr'25", "May'25", ..., "May'26"]
    """
    # Parse selected_month (e.g., "May'26")
    month_abbr, year_short = selected_month.split("'")

    # Map month abbreviations
    month_map = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
    }
    month_names = {v: k for k, v in month_map.items()}

    selected_month_num = month_map.get(month_abbr)
    selected_year = int(f"20{year_short}")

    # Start from April of previous year
    start_year = selected_year - 1
    start_month = 4  # April

    # Generate month list
    month_order = []
    current_date = datetime(start_year, start_month, 1)
    end_date = datetime(selected_year, selected_month_num, 1)

    while current_date <= end_date:
        month_name = month_names[current_date.month]
        year_str = str(current_date.year)[2:]  # Get last 2 digits
        month_order.append(f"{month_name}'{year_str}")
        # Add 1 month (handle year rollover)
        if current_date.month == 12:
            current_date = datetime(current_date.year + 1, 1, 1)
        else:
            current_date = datetime(current_date.year, current_date.month + 1, 1)

    return month_order


def generate_nielsen_kpis_workflow(excel_path, sheet_name, output_path, selected_month):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        excel_path: Path to input Excel file
        sheet_name: Sheet name to read (e.g., "Manufacturer")
        output_path: Output JSON file path
        selected_month: Month to process (e.g., "May'26") - REQUIRED, no default

    Returns:
        dict: Generated Nielsen KPI data
    """
    print("=" * 80)
    print("Generating Nielsen KPIs")
    print("=" * 80)

    # Configuration
    market_filter = "ALL INDIA/INDIA"

    manufacturers = [
        "PHILIP MORRIS",
        "GODFREY PHILLIPS",
        "ITC LTD.",
        "GUDANG GARAM INTERNATIONAL",
        "KT&G",
        "VST INDUSTRIES LIMITED",
        "PT DJARUM"
    ]

    facts_map = {
        "Numeric Dist": "Numeric Distribution Handling (C)",
        "Weighted Dist": "Wghtd Dist Handling (C)",
        "SAH Share": "Value Shr in Handlers (C) - Product",
        "Volume Share": "Share of Sales - Sales (Vol (KG/LT/000NO)) - Product"
    }

    # Dynamically generate month ordering based on selected_month
    month_order = generate_month_order(selected_month)

    # All months up to and including selected_month
    allowed_months = month_order
    print(f"[INFO] Selected month: {selected_month}")
    print(f"[INFO] Processing months: {allowed_months}")

    # Read Excel
    print(f"[INFO] Reading Excel: {excel_path}")
    print(f"[INFO] Sheet: {sheet_name}")

    df = pd.read_excel(
        excel_path,
        sheet_name=sheet_name,
        engine="openpyxl"
    )

    # Detect unnamed numeric column (if it exists)
    unnamed_cols = [c for c in df.columns if "Unnamed" in str(c)]
    if unnamed_cols:
        value_col = unnamed_cols[0]
        df = df.rename(columns={value_col: "Value"})
    # If no unnamed column, check if "Value" already exists
    elif "Value" not in df.columns:
        # Find first numeric column that's not a known text column
        known_text_cols = {"Markets", "MANUFACTURER", "REGION", "Period"}
        numeric_cols = [c for c in df.columns if c not in known_text_cols]
        if numeric_cols:
            df = df.rename(columns={numeric_cols[0]: "Value"})
        else:
            raise ValueError("No value column found in Excel sheet")

    # Filter Market & Manufacturers
    df = df[
        (df["Markets"] == market_filter) &
        (df["MANUFACTURER"].isin(manufacturers))
    ].copy()

    print(f"[INFO] Filtered rows: {len(df)}")

    # Create Month label dynamically (e.g., "Apr 25 - w/e 22/04/25" → "Apr'25")
    def extract_month(period):
        # Match format: "Apr 25 - w/e 22/04/25" or "Apr 2025"
        match = re.match(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{2,4})", str(period))
        if match:
            month_abbr = match.group(1)
            year_str = match.group(2)
            # Normalize year to 2-digit format
            if len(year_str) == 4:
                year_short = year_str[-2:]
            else:
                year_short = year_str
            return f"{month_abbr}'{year_short}"
        return None

    df["Month"] = df["Periods"].apply(extract_month)

    # Apply month cutoff - only keep data up to selected_month
    df = df[df["Month"].isin(allowed_months)]

    # JSON Builder
    final_json = {}

    for output_key, fact_name in facts_map.items():
        print(f"[INFO] Processing: {output_key}")

        fact_df = df[df["Facts"] == fact_name]
        final_json[output_key] = {}

        for mfg in manufacturers:
            mfg_df = fact_df[fact_df["MANUFACTURER"] == mfg]

            if mfg_df.empty:
                continue

            # Trend Line (ordered Apr → selected_month)
            trend = (
                mfg_df
                .set_index("Month")["Value"]
                .reindex(allowed_months)
                .dropna()
                .round(3)
                .to_dict()
            )

            if not trend:
                continue

            months = list(trend.keys())

            # Latest month now respects selected_month
            latest_month = months[-1]

            if len(months) < 2:
                pop_change = None
            else:
                previous_month = months[-2]
                pop_change = round(trend[latest_month] - trend[previous_month], 3)

            final_json[output_key][mfg] = {
                "Month": latest_month,
                "PoP_Change": pop_change,
                "Trend_Line": trend
            }

    # Write JSON Output
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(final_json, f, indent=2)

    print(f"[OK] Nielsen KPIs generated: {output_path}")
    print("=" * 80)

    return final_json


# Main (Local CLI)
if __name__ == "__main__":
    excel_path = r"C:\Users\hravikum\OneDrive - Philip Morris International\Desktop\vscode\MBRData_June26_final_updated\PMI Nielsen Dashboard.xlsx"
    sheet_name = "Manufacturer"
    selected_month = "May'26"
    output_path = "nielsen_kpi.json"

    result = generate_nielsen_kpis_workflow(excel_path, sheet_name, output_path, selected_month)

    print(f"\n[OK] Nielsen KPI JSON written to: {output_path}")
    print(json.dumps(result, indent=2))

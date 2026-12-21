"""
AWS Lambda entry point for NOR KPI Workflow
"""
from workflow_handler import run_workflow


def lambda_handler(event, context):
    """
    AWS Lambda handler

    Expected event structure:
    {
        "s3_bucket": "mbr-data-lake",
        "s3_input_prefix": "raw_data/India/2025/December/",
        "s3_output_prefix": "metadata/dynamic/India/2025/December/",  # Optional (auto-derived)
        "excel_filename": "P&L Database_Detailed.xlsx",
        "sheet_name": "Sheet1",
        "selected_month": "Dec'25"  # or "December"
    }
    """
    return run_workflow(event)

"""
AWS Lambda Entry Point for Cost Margin Workflow
Handles Lambda event and triggers 3-step workflow
"""

import json
import os
from workflow_handler import CostMarginWorkflowHandler


def lambda_handler(event, context):
    """
    Lambda function handler

    Expected event structure:
    {
        "s3_bucket": "mbr-data-lake",
        "s3_input_prefix": "raw_data/India/2025/December/",
        "s3_output_prefix": "metadata/dynamic/India/2025/December/kpi/",
        "excel_filename": "PMI P&L Database.xlsx",
        "sheet_name": "P&L",
        "selected_month": "December"
    }
    """
    print('[INFO] Lambda function invoked')
    print(f'[INFO] Event: {json.dumps(event, indent=2)}')

    # Run workflow - pass event directly to handler
    try:
        handler = CostMarginWorkflowHandler(event)
        result = handler.run_workflow()

        return {
            'statusCode': 200,
            'body': json.dumps(result, indent=2)
        }

    except Exception as e:
        print(f'[ERROR] Workflow failed: {e}')
        import traceback
        traceback.print_exc()

        return {
            'statusCode': 500,
            'body': json.dumps({
                'success': False,
                'error': str(e)
            })
        }

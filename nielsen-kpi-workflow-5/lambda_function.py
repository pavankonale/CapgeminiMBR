"""
AWS Lambda Entry Point for Nielsen KPI Workflow
Handles Lambda event, sets environment variables, and executes workflow
"""

import json
import os
from importlib import reload

from workflow_handler import NielsenWorkflowHandler


def lambda_handler(event, context):
    """
    AWS Lambda handler function

    Expected event structure (passed dynamically by Router Lambda):
    {
        "s3_bucket": "mbr-data-lake",
        "s3_input_prefix": "raw_data/India/2026/May/",
        "s3_output_prefix": "metadata/dynamic/India/2026/May/",
        "input_filename": "PMI Nielsen Dashboard.xlsx",
        "sheet_name": "Manufacturer",
        "selected_month": "May"
    }

    Returns:
        {
            "statusCode": 200,
            "body": JSON string with workflow results
        }
    """
    print('=' * 80)
    print('LAMBDA HANDLER - Nielsen KPI Workflow')
    print('=' * 80)
    print(f'Event: {json.dumps(event, indent=2)}')
    print('=' * 80)

    try:
        # Set environment variables from event
        if 's3_bucket' in event:
            os.environ['S3_BUCKET'] = event['s3_bucket']

        if 's3_input_prefix' in event:
            os.environ['S3_INPUT_PREFIX'] = event['s3_input_prefix']

        # Handle both s3_output_prefix (direct) and s3_output_base_prefix (will be derived by config)
        if 's3_output_prefix' in event:
            os.environ['S3_OUTPUT_PREFIX'] = event['s3_output_prefix']
        elif 's3_output_base_prefix' in event:
            os.environ['S3_OUTPUT_BASE_PREFIX'] = event['s3_output_base_prefix']

        if 'input_filename' in event:
            os.environ['INPUT_FILENAME'] = event['input_filename']

        if 'sheet_name' in event:
            os.environ['SHEET_NAME'] = event['sheet_name']

        if 'selected_month' in event:
            os.environ['SELECTED_MONTH'] = event['selected_month']

        if 'processing_year' in event:
            os.environ['PROCESSING_YEAR'] = event['processing_year']

        # Reload config and storage modules to pick up new environment variables
        import config as config_module
        import storage as storage_module

        reload(config_module)
        reload(storage_module)

        # Import fresh instances
        from config import Config
        from storage import StorageHandler

        # Create new config and storage with updated environment
        new_config = Config()
        new_storage = StorageHandler()

        # Execute workflow
        handler = NielsenWorkflowHandler(
            custom_config=new_config,
            custom_storage=new_storage
        )

        result = handler.run_workflow()

        print(f'[DEBUG] Workflow result: {json.dumps(result, indent=2)}')

        # Return response
        if result['success']:
            return {
                'statusCode': 200,
                'body': json.dumps(result, indent=2)
            }
        else:
            print(f'[ERROR] Workflow failed: {result.get("error", "Unknown error")}')
            if 'error_details' in result:
                print(f'[ERROR] Details: {result["error_details"]}')
            return {
                'statusCode': 500,
                'body': json.dumps(result, indent=2)
            }

    except Exception as e:
        print(f'[ERROR] Lambda handler failed: {e}')
        import traceback
        traceback.print_exc()

        return {
            'statusCode': 500,
            'body': json.dumps({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc()
            }, indent=2)
        }


# For local testing of Lambda handler
if __name__ == '__main__':
    # Test event
    test_event = {
        "s3_bucket": "mbr-data-lake",
        "s3_input_prefix": "raw_data/India/2026/May/",
        "s3_output_prefix": "metadata/dynamic/India/2026/May/",
        "input_filename": "PMI Nielsen Dashboard.xlsx",
        "sheet_name": "Manufacturer",
        "selected_month": "May"
    }

    # Mock context
    class MockContext:
        function_name = "local-test"
        memory_limit_in_mb = 2048
        invoked_function_arn = "arn:aws:lambda:local:123456789:function:local-test"
        aws_request_id = "local-test-id"

    result = lambda_handler(test_event, MockContext())
    print('\n' + '=' * 80)
    print('LAMBDA TEST RESULT')
    print('=' * 80)
    print(json.dumps(json.loads(result['body']), indent=2))

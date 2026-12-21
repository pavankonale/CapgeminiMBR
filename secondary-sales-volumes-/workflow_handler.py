"""
Universal Workflow Handler for Secondary Sales Volumes Analysis
Orchestrates three-step workflow with JSON data passing
Works in both Lambda and local environments
"""

import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

from config import config
from storage import storage

# Import core workflow functions from refactored scripts
from secondary_kpi_new import generate_secondary_kpis_workflow
from secondary_card import generate_secondary_card_workflow
from secondary_insights import generate_secondary_insights_workflow


class SecondaryWorkflowHandler:
    def __init__(self, custom_config=None, custom_storage=None, is_ytd=False):
        self.config = custom_config if custom_config else config
        self.storage = custom_storage if custom_storage else storage
        self.timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.is_ytd = is_ytd

        # Define output filenames (keeping original names as requested)
        self.output1_name = 'secondary_kpi_output.json'
        self.output2_name = 'secondary_sales_card.json'
        self.output3_name = 'secondary_structured_insights.json'

        print(f'[INFO] Running in {self.config.environment.upper()} mode')
        print(f'[INFO] YTD Mode: {self.is_ytd}')
        print(f'[INFO] Timestamp: {self.timestamp}')

    def step1_generate_kpis(self):
        """
        STEP 1: Generate Secondary Sales KPIs
        Input: TWO Excel files from S3/local (Secondary Vol + MBR)
        Output: secondary_kpi_output.json
        """
        print('\n' + '=' * 80)
        print('STEP 1: GENERATING SECONDARY SALES KPIs')
        print('=' * 80)

        try:
            # Get file paths
            secondary_file = str(self.config.secondary_file)
            ob_rf_file = str(self.config.ob_rf_file)
            output_file = str(self.config.get_output_path(self.output1_name))

            print(f'[INFO] Secondary File: {secondary_file}')
            print(f'[INFO] OB/RF File: {ob_rf_file}')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 1
            result = generate_secondary_kpis_workflow(
                secondary_path=secondary_file,
                rf_path=ob_rf_file,
                sheet_name=self.config.sheet_name,
                selected_month=self.config.selected_month,
                output_path=output_file
            )

            # Save to S3 if in Lambda
            if not self.storage.save_output_json(result, self.output1_name, 'Step 1 - Secondary KPIs'):
                return None

            print('[OK] Step 1 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 1 failed: {e}')
            traceback.print_exc()
            return None

    def step2_generate_card(self, step1_data):
        """
        STEP 2: Generate UI Card with all views (PY, OB, RF) in one JSON
        Input: secondary_kpi_output.json (from Step 1)
        Output: secondary_sales_card.json (with nested PY/OB/RF insights)
        """
        print('\n' + '=' * 80)
        print('STEP 2: GENERATING SECONDARY SALES CARD (ALL VIEWS)')
        print('=' * 80)

        try:
            output_file = str(self.config.get_output_path(self.output2_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 2 - generates all 6 combinations (Monthly/YTD × PY/OB/RF)
            result = generate_secondary_card_workflow(
                input_json_data=step1_data,
                output_path=output_file
            )

            # Save to S3 if in Lambda (already saved locally by the function)
            if self.config.is_lambda:
                if not self.storage.save_output_json(result, self.output2_name, 'Step 2 - Secondary Card'):
                    return None

            print('[OK] Step 2 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 2 failed: {e}')
            traceback.print_exc()
            return None

    def step3_generate_insights(self, step1_data):
        """
        STEP 3: Generate Structured Insights
        Input: secondary_kpi_output.json (from Step 1)
        Output: secondary_structured_insights.json
        """
        print('\n' + '=' * 80)
        print('STEP 3: GENERATING SECONDARY STRUCTURED INSIGHTS')
        print('=' * 80)

        try:
            output_file = str(self.config.get_output_path(self.output3_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] YTD Mode: {self.is_ytd}')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 3
            result = generate_secondary_insights_workflow(
                input_json_data=step1_data,
                output_path=output_file,
                is_ytd=self.is_ytd
            )

            # Save to S3 if in Lambda (already saved locally by the function)
            if self.config.is_lambda:
                if not self.storage.save_output_json(result, self.output3_name, 'Step 3 - Structured Insights'):
                    return None

            print('[OK] Step 3 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 3 failed: {e}')
            traceback.print_exc()
            return None

    def run_workflow(self):
        """
        Execute complete 3-step workflow
        Returns final result with output locations
        """
        print('\n' + '=' * 80)
        print('SECONDARY SALES VOLUMES WORKFLOW - START')
        print('=' * 80)
        print(f'Environment: {self.config.environment.upper()}')
        print(f'Timestamp: {self.timestamp}')
        print('=' * 80)

        # Download input files (Lambda only)
        if not self.storage.download_input_files():
            return {
                'success': False,
                'error': 'Failed to download/verify input files'
            }

        # Execute Step 1: Generate KPIs
        print('\n[START] Starting Step 1...')
        step1_data = self.step1_generate_kpis()
        if step1_data is None:
            return {
                'success': False,
                'error': 'Step 1 (Generate KPIs) failed'
            }

        # Execute Step 2: Generate Card (depends on Step 1)
        print('\n[START] Starting Step 2...')
        step2_data = self.step2_generate_card(step1_data)
        if step2_data is None:
            return {
                'success': False,
                'error': 'Step 2 (Generate Card) failed'
            }

        # Execute Step 3: Generate Insights (depends on Step 1)
        print('\n[START] Starting Step 3...')
        step3_data = self.step3_generate_insights(step1_data)
        if step3_data is None:
            return {
                'success': False,
                'error': 'Step 3 (Generate Insights) failed'
            }

        # Build success response
        print('\n' + '=' * 80)
        print('[SUCCESS] WORKFLOW COMPLETED SUCCESSFULLY')
        print('=' * 80)

        if self.config.is_lambda:
            result = {
                'success': True,
                'environment': 'lambda',
                'timestamp': self.timestamp,
                'detectedMonth': step1_data.get('currentMonth', 'unknown'),
                'outputs': {
                    'step1_secondary_kpis': self.storage.get_s3_uri(self.output1_name),
                    'step2_secondary_card': self.storage.get_s3_uri(self.output2_name),
                    'step3_structured_insights': self.storage.get_s3_uri(self.output3_name)
                }
            }
        else:
            result = {
                'success': True,
                'environment': 'local',
                'timestamp': self.timestamp,
                'detectedMonth': step1_data.get('currentMonth', 'unknown'),
                'outputs': {
                    'step1_secondary_kpis': str(self.config.get_output_path(self.output1_name)),
                    'step2_secondary_card': str(self.config.get_output_path(self.output2_name)),
                    'step3_structured_insights': str(self.config.get_output_path(self.output3_name))
                }
            }

        print('\n[FILES] Generated Output Files:')
        for key, path in result['outputs'].items():
            print(f'   {key}: {path}')
        print('=' * 80)

        return result


def main():
    """Main execution for CLI"""
    handler = SecondaryWorkflowHandler()
    result = handler.run_workflow()

    if result['success']:
        print('\n[SUCCESS] Workflow completed!')
        sys.exit(0)
    else:
        print(f'\n[ERROR] Workflow failed: {result.get("error", "Unknown")}')
        sys.exit(1)


if __name__ == '__main__':
    main()

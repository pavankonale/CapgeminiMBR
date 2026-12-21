"""
Universal Workflow Handler for Operating Income Analysis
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
from oi_kpi import generate_oi_kpis_workflow
from oi_card import generate_oi_card_workflow
from oi_suggestions import generate_oi_suggestions_workflow


class OperatingIncomeWorkflowHandler:
    def __init__(self, custom_config=None, custom_storage=None):
        self.config = custom_config if custom_config else config
        self.storage = custom_storage if custom_storage else storage
        self.timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Define output filenames (fixed names, no timestamps)
        self.output1_name = 'operating_income_kpi.json'
        self.output2_name = 'operating_income_card.json'
        self.output3_name = 'operating_income_insights.json'

        print(f'[INFO] Running in {self.config.environment.upper()} mode')
        print(f'[INFO] Timestamp: {self.timestamp}')

    def step1_generate_oi_kpis(self):
        """
        STEP 1: Generate Operating Income KPIs
        Input: Excel file from S3/local
        Output: oi_kpi_output.json
        """
        print('\n' + '='*80)
        print('STEP 1: GENERATING OPERATING INCOME KPIs')
        print('='*80)

        try:
            # Get file paths
            excel_file = str(self.config.input_file)
            output_file = str(self.config.get_output_path(self.output1_name))
            sheet_name = self.config.sheet_name
            selected_month = self.config.selected_month

            print(f'[INFO] Excel File: {excel_file}')
            print(f'[INFO] Sheet Name: {sheet_name}')
            print(f'[INFO] Selected Month: {selected_month}')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 1
            result = generate_oi_kpis_workflow(
                excel_path=excel_file,
                sheet_name=sheet_name,
                selected_month=selected_month,
                output_path=output_file
            )

            # Save to S3 if in Lambda
            if not self.storage.save_output_json(result, self.output1_name, 'Step 1 - OI KPIs'):
                return None

            print('[OK] Step 1 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 1 failed: {e}')
            traceback.print_exc()
            return None

    def step2_generate_card(self, step1_data):
        """
        STEP 2: Generate Card-Level JSON
        Input: oi_kpi_output.json (from Step 1)
        Output: oi_card.json
        """
        print('\n' + '='*80)
        print('STEP 2: GENERATING OI CARD JSON')
        print('='*80)

        try:
            output_file = str(self.config.get_output_path(self.output2_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 2
            result = generate_oi_card_workflow(
                input_json_data=step1_data,
                output_path=output_file
            )

            # Save to S3 if in Lambda (already saved locally by the function)
            if self.config.is_lambda:
                if not self.storage.save_output_json(result, self.output2_name, 'Step 2 - OI Card'):
                    return None

            print('[OK] Step 2 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 2 failed: {e}')
            traceback.print_exc()
            return None

    def step3_generate_insights(self, step1_data):
        """
        STEP 3: Generate Structured Insights (6 view-specific arrays)
        Input: oi_kpi_output.json (from Step 1)
        Output: operating_income_insights.json
        """
        print('\n' + '='*80)
        print('STEP 3: GENERATING OI STRUCTURED INSIGHTS (ALL 6 VIEWS)')
        print('='*80)

        try:
            output_file = str(self.config.get_output_path(self.output3_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 3
            result = generate_oi_suggestions_workflow(
                input_json_data=step1_data,
                output_path=output_file
            )

            # Save to S3 if in Lambda (already saved locally by the function)
            if self.config.is_lambda:
                if not self.storage.save_output_json(result, self.output3_name, 'Step 3 - OI Insights'):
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
        print('\n' + '='*80)
        print('OPERATING INCOME WORKFLOW - START')
        print('='*80)
        print(f'Environment: {self.config.environment.upper()}')
        print(f'Timestamp: {self.timestamp}')
        print(f'Selected Month: {self.config.selected_month}')
        print('='*80)

        # Download input file (Lambda only)
        if not self.storage.download_input_file():
            return {
                'success': False,
                'error': 'Failed to download/verify input file'
            }

        # Execute Step 1: Generate OI KPIs
        print('\n[START] Starting Step 1...')
        step1_data = self.step1_generate_oi_kpis()
        if step1_data is None:
            return {
                'success': False,
                'error': 'Step 1 (Generate OI KPIs) failed'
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
                'error': 'Step 3 (Generate Suggestions) failed'
            }

        # Build success response
        print('\n' + '='*80)
        print('[SUCCESS] WORKFLOW COMPLETED SUCCESSFULLY')
        print('='*80)

        if self.config.is_lambda:
            result = {
                'success': True,
                'environment': 'lambda',
                'timestamp': self.timestamp,
                'selectedMonth': self.config.selected_month,
                'outputs': {
                    'step1_oi_kpis': self.storage.get_s3_uri(self.output1_name),
                    'step2_oi_card': self.storage.get_s3_uri(self.output2_name),
                    'step3_oi_insights': self.storage.get_s3_uri(self.output3_name)
                }
            }
        else:
            result = {
                'success': True,
                'environment': 'local',
                'timestamp': self.timestamp,
                'selectedMonth': self.config.selected_month,
                'outputs': {
                    'step1_oi_kpis': str(self.config.get_output_path(self.output1_name)),
                    'step2_oi_card': str(self.config.get_output_path(self.output2_name)),
                    'step3_oi_insights': str(self.config.get_output_path(self.output3_name))
                }
            }

        print('\n[FILES] Generated Output Files:')
        for key, path in result['outputs'].items():
            print(f'   {key}: {path}')
        print('='*80)

        return result


def main():
    """Main execution for CLI"""
    handler = OperatingIncomeWorkflowHandler()
    result = handler.run_workflow()

    if result['success']:
        print('\n[SUCCESS] Workflow completed!')
        sys.exit(0)
    else:
        print(f'\n[ERROR] Workflow failed: {result.get("error", "Unknown")}')
        sys.exit(1)


if __name__ == '__main__':
    main()

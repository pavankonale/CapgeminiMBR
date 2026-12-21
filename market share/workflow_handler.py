"""
Universal Workflow Handler for Industry Analysis
Orchestrates three-step workflow with JSON data passing
Works in both Lambda and local environments
"""

import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

from config import Config
from storage import StorageHandler

# Import core workflow functions from refactored scripts
from analyse_industry_new import analyze_industry_workflow
from Industry_new_card import generate_cards_workflow
from industry_show_suggestions import generate_suggestions_workflow


class IndustryWorkflowHandler:
    def __init__(self, custom_config=None, custom_storage=None):
        self.config = custom_config if custom_config else Config()
        self.storage = custom_storage if custom_storage else StorageHandler(self.config)
        self.timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Define output filenames (fixed names without timestamps)
        self.output1_name = 'market_share_kpi.json'
        self.output2_name = 'market_share_card.json'
        self.output3_name = 'market_share_insights.json'

        print(f'[INFO] Running in {self.config.environment.upper()} mode')
        print(f'[INFO] Timestamp: {self.timestamp}')

    def step1_analyze_industry(self):
        """
        STEP 1: Analyze Industry Data
        Input: Excel file from S3/local
        Output: industry_analysis.json
        """
        print('\n' + '='*80)
        print('STEP 1: ANALYZING INDUSTRY DATA')
        print('='*80)

        try:
            # Get file paths
            excel_file = str(self.config.input_file)
            output_file = str(self.config.get_output_path(self.output1_name))

            # Get month parameter (YYYY-MM format)
            month_param = self.config.get_month_parameter()
            sheet_name = self.config.sheet_name

            print(f'[INFO] Excel File: {excel_file}')
            print(f'[INFO] Sheet Name: {sheet_name}')
            print(f'[INFO] Selected Month: {month_param}')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 1
            result = analyze_industry_workflow(
                excel_file=excel_file,
                month_str=month_param,
                output_file=output_file,
                sheet_name=sheet_name
            )

            # Save to S3 if in Lambda
            if not self.storage.save_output_json(result, self.output1_name, 'Step 1 - Industry Analysis'):
                return None

            print('[OK] Step 1 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 1 failed: {e}')
            traceback.print_exc()
            return None

    def step2_generate_cards(self, step1_data):
        """
        STEP 2: Generate Card-Level Insights
        Input: industry_analysis.json (from Step 1)
        Output: card_with_insights.json
        """
        print('\n' + '='*80)
        print('STEP 2: GENERATING CARD-LEVEL INSIGHTS')
        print('='*80)

        try:
            output_file = str(self.config.get_output_path(self.output2_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 2
            result = generate_cards_workflow(
                input_json_data=step1_data,
                output_file=output_file
            )

            # Save to S3 if in Lambda (already saved locally by the function)
            if self.config.is_lambda:
                if not self.storage.save_output_json(result, self.output2_name, 'Step 2 - Card Insights'):
                    return None

            print('[OK] Step 2 completed successfully')
            return result

        except Exception as e:
            print(f'[ERROR] Step 2 failed: {e}')
            traceback.print_exc()
            return None

    def step3_generate_suggestions(self, step1_data):
        """
        STEP 3: Generate Structured Insights & Suggestions
        Input: industry_analysis.json (from Step 1)
        Output: industry_structured_insights.json
        """
        print('\n' + '='*80)
        print('STEP 3: GENERATING STRUCTURED INSIGHTS')
        print('='*80)

        try:
            output_file = str(self.config.get_output_path(self.output3_name))

            print(f'[INFO] Input: Step 1 JSON data')
            print(f'[INFO] Output: {output_file}')

            # Execute Step 3
            result = generate_suggestions_workflow(
                input_json_data=step1_data,
                output_file=output_file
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
        print('\n' + '='*80)
        print('INDUSTRY ANALYSIS WORKFLOW - START')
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

        # Execute Step 1: Analyze Industry
        print('\n🔄 Starting Step 1...')
        step1_data = self.step1_analyze_industry()
        if step1_data is None:
            return {
                'success': False,
                'error': 'Step 1 (Analyze Industry) failed'
            }

        # Execute Step 2: Generate Cards (depends on Step 1)
        print('\n🔄 Starting Step 2...')
        step2_data = self.step2_generate_cards(step1_data)
        if step2_data is None:
            return {
                'success': False,
                'error': 'Step 2 (Generate Cards) failed'
            }

        # Execute Step 3: Generate Suggestions (depends on Step 1)
        print('\n🔄 Starting Step 3...')
        step3_data = self.step3_generate_suggestions(step1_data)
        if step3_data is None:
            return {
                'success': False,
                'error': 'Step 3 (Generate Suggestions) failed'
            }

        # Build success response
        print('\n' + '='*80)
        print('✅ WORKFLOW COMPLETED SUCCESSFULLY')
        print('='*80)

        if self.config.is_lambda:
            result = {
                'success': True,
                'environment': 'lambda',
                'timestamp': self.timestamp,
                'selectedMonth': self.config.selected_month,
                'outputs': {
                    'step1_industry_analysis': self.storage.get_s3_uri(self.output1_name),
                    'step2_card_insights': self.storage.get_s3_uri(self.output2_name),
                    'step3_structured_insights': self.storage.get_s3_uri(self.output3_name)
                }
            }
        else:
            result = {
                'success': True,
                'environment': 'local',
                'timestamp': self.timestamp,
                'selectedMonth': self.config.selected_month,
                'outputs': {
                    'step1_industry_analysis': str(self.config.get_output_path(self.output1_name)),
                    'step2_card_insights': str(self.config.get_output_path(self.output2_name)),
                    'step3_structured_insights': str(self.config.get_output_path(self.output3_name))
                }
            }

        print('\n📁 Generated Output Files:')
        for key, path in result['outputs'].items():
            print(f'   {key}: {path}')
        print('='*80)

        return result


def main():
    """Main execution for CLI"""
    handler = IndustryWorkflowHandler()
    result = handler.run_workflow()

    if result['success']:
        print('\n✅ [SUCCESS] Workflow completed!')
        sys.exit(0)
    else:
        print(f'\n❌ [ERROR] Workflow failed: {result.get("error", "Unknown")}')
        sys.exit(1)


if __name__ == '__main__':
    main()

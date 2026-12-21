"""
Configuration module for Secondary Sales Volumes Workflow
Detects Lambda vs Local environment and manages paths
Handles TWO input Excel files
"""

import os
from pathlib import Path


class Config:
    def __init__(self):
        self.is_lambda = self._detect_lambda()
        self.environment = 'lambda' if self.is_lambda else 'local'

        if self.is_lambda:
            self._setup_lambda_config()
        else:
            self._setup_local_config()

    def _detect_lambda(self):
        """Detect if running in AWS Lambda environment"""
        return os.environ.get('AWS_LAMBDA_FUNCTION_NAME') is not None

    def _setup_lambda_config(self):
        """Setup configuration for Lambda environment"""
        self.temp_dir = Path('/tmp')

        # S3 Configuration
        self.s3_bucket = os.environ.get('S3_BUCKET', '')
        self.s3_input_prefix = os.environ.get('S3_INPUT_PREFIX', 'input/')
        self.s3_output_prefix = os.environ.get('S3_OUTPUT_PREFIX', 'output/')

        # TWO Input file configurations
        self.secondary_filename = os.environ.get('SECONDARY_FILENAME', 'PMI Secondary Volume.xlsx')
        self.ob_rf_filename = os.environ.get('OB_RF_FILENAME', 'PMI OB and RF Volume.xlsx')
        self.sheet_name = os.environ.get('SHEET_NAME', 'Secondary Volume')
        self.selected_month = os.environ.get('SELECTED_MONTH', 'December')

        # Local paths in Lambda /tmp
        self.secondary_file = self.temp_dir / self.secondary_filename
        self.ob_rf_file = self.temp_dir / self.ob_rf_filename
        self.output_dir = self.temp_dir

        # Bedrock configuration (already set from environment variables)
        self.bedrock_token = os.environ.get('AWS_BEARER_TOKEN_BEDROCK', '')
        self.bedrock_endpoint = os.environ.get('BEDROCK_ENDPOINT', '')
        self.bedrock_model = os.environ.get('MODEL_ID', 'bedrock/us.anthropic.claude-sonnet-4-6')
        self.bedrock_region = os.environ.get('BEDROCK_REGION', 'eu-west-1')

        print(f'[CONFIG] Lambda mode: /tmp working directory')
        print(f'[CONFIG] S3 Bucket: {self.s3_bucket}')
        print(f'[CONFIG] Input Prefix: {self.s3_input_prefix}')
        print(f'[CONFIG] Secondary File: {self.secondary_filename}')
        print(f'[CONFIG] OB/RF File: {self.ob_rf_filename}')
        print(f'[CONFIG] Output: {self.s3_output_prefix}')

    def _setup_local_config(self):
        """Setup configuration for local environment"""
        # Use current directory as base
        self.base_dir = Path(__file__).parent

        # Local file paths (can be overridden by environment variables)
        self.secondary_file = Path(os.environ.get(
            'SECONDARY_FILE',
            r"C:\Users\vaggarwa4\Downloads\MBRData_Dec25\MBRData_Dec25\Secondary Vol 2024 2025.xlsx"
        ))
        self.ob_rf_file = Path(os.environ.get(
            'OB_RF_FILE',
            r"C:\Users\vaggarwa4\Downloads\MBRData_Dec25\MBRData_Dec25\PMI OB and RF Volume.xlsx"
        ))

        # Output directory - use local_test/output subdirectory (original Lambda structure)
        self.local_output_dir = self.base_dir / 'local_test' / 'output'
        self.local_output_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir = self.local_output_dir

        # S3 configuration (optional for local)
        self.s3_bucket = os.environ.get('S3_BUCKET', '')
        self.s3_input_prefix = os.environ.get('S3_INPUT_PREFIX', 'input/')
        self.s3_output_prefix = os.environ.get('S3_OUTPUT_PREFIX', 'output/')

        # Input file names
        self.secondary_filename = os.environ.get('SECONDARY_FILENAME', 'PMI Secondary Volume.xlsx')
        self.ob_rf_filename = os.environ.get('OB_RF_FILENAME', 'PMI OB and RF Volume.xlsx')
        self.sheet_name = os.environ.get('SHEET_NAME', 'Secondary Volume')
        self.selected_month = os.environ.get('SELECTED_MONTH', 'December')

        # Bedrock configuration
        self.bedrock_token = os.environ.get('AWS_BEARER_TOKEN_BEDROCK', 'enter llm token here')
        self.bedrock_endpoint = os.environ.get('BEDROCK_ENDPOINT', 'https://litellm.aiplat-dev.aws.private-pmideep.biz/bedrock')
        self.bedrock_model = os.environ.get('MODEL_ID', 'bedrock/us.anthropic.claude-sonnet-4-6')
        self.bedrock_region = os.environ.get('BEDROCK_REGION', 'eu-west-1')

        print(f'[CONFIG] Local mode: {self.base_dir}')
        print(f'[CONFIG] Secondary file: {self.secondary_file}')
        print(f'[CONFIG] OB/RF file: {self.ob_rf_file}')
        print(f'[CONFIG] Output directory: {self.output_dir}')

    def get_output_path(self, filename):
        """Get full path for output file"""
        return self.output_dir / filename


# Global config instance
config = Config()

"""
Configuration module for Industry Workflow
Detects Lambda vs Local environment and manages paths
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

        # Input file configuration
        self.input_filename = os.environ.get('INPUT_FILENAME', 'input.xlsx')
        self.sheet_name = os.environ.get('SHEET_NAME', 'Industry Data')
        self.selected_month = os.environ.get('SELECTED_MONTH', 'December')

        # Local paths in Lambda /tmp
        self.input_file = self.temp_dir / self.input_filename
        self.output_dir = self.temp_dir

        # Bedrock configuration (already set from environment variables)
        self.bedrock_token = os.environ.get('AWS_BEARER_TOKEN_BEDROCK', '')
        self.bedrock_endpoint = os.environ.get('BEDROCK_ENDPOINT', '')
        self.bedrock_model = os.environ.get('MODEL_ID', 'bedrock/us.anthropic.claude-sonnet-4-6')
        self.bedrock_region = os.environ.get('BEDROCK_REGION', 'eu-west-1')

        print(f'[CONFIG] Lambda mode: /tmp working directory')
        print(f'[CONFIG] S3 Bucket: {self.s3_bucket}')
        print(f'[CONFIG] Input: {self.s3_input_prefix}{self.input_filename}')
        print(f'[CONFIG] Output: {self.s3_output_prefix}')

    def _setup_local_config(self):
        """Setup configuration for local environment"""
        # Use current directory as base
        self.base_dir = Path(__file__).parent

        # Local file paths (can be overridden by environment variables)
        self.input_file = Path(os.environ.get(
            'INPUT_FILE',
            self.base_dir / 'PMI India Industry Segmentation.xlsx'
        ))
        self.output_dir = Path(os.environ.get('OUTPUT_DIR', self.base_dir))

        # S3 configuration (optional for local)
        self.s3_bucket = os.environ.get('S3_BUCKET', '')
        self.s3_input_prefix = os.environ.get('S3_INPUT_PREFIX', 'input/')
        self.s3_output_prefix = os.environ.get('S3_OUTPUT_PREFIX', 'output/')

        # Input file configuration
        self.input_filename = os.environ.get('INPUT_FILENAME', 'PMI India Industry Segmentation.xlsx')
        self.sheet_name = os.environ.get('SHEET_NAME', 'Industry Data')
        self.selected_month = os.environ.get('SELECTED_MONTH', 'December')

        # Bedrock configuration
        self.bedrock_token = os.environ.get('AWS_BEARER_TOKEN_BEDROCK', 'enter llm token here')
        self.bedrock_endpoint = os.environ.get('BEDROCK_ENDPOINT', 'https://litellm.aiplat-dev.aws.private-pmideep.biz/bedrock')
        self.bedrock_model = os.environ.get('MODEL_ID', 'bedrock/us.anthropic.claude-sonnet-4-6')
        self.bedrock_region = os.environ.get('BEDROCK_REGION', 'eu-west-1')

        print(f'[CONFIG] Local mode: {self.base_dir}')
        print(f'[CONFIG] Input file: {self.input_file}')
        print(f'[CONFIG] Output directory: {self.output_dir}')

    def get_output_path(self, filename):
        """Get full path for output file"""
        return self.output_dir / filename

    def get_month_parameter(self):
        """Convert month name to YYYY-MM format"""
        month_mapping = {
            'january': '01', 'february': '02', 'march': '03', 'april': '04',
            'may': '05', 'june': '06', 'july': '07', 'august': '08',
            'september': '09', 'october': '10', 'november': '11', 'december': '12'
        }

        month_lower = self.selected_month.lower()
        month_num = month_mapping.get(month_lower, '12')

        # Extract year from s3_input_prefix (e.g., "raw_data/India/2026/May/")
        import re
        year_match = re.search(r'/(\d{4})/', self.s3_input_prefix)
        year = year_match.group(1) if year_match else '2025'

        return f'{year}-{month_num}'

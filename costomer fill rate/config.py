"""
Configuration module for Fill Rate / LOGD / Innovation Workflow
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

    def _convert_month_to_short_format(self, month_str, year='2025'):
        """
        Convert month from orchestrator format to workflow format
        Examples:
          "December" -> "Dec'25"
          "November" -> "Nov'25"
          "Dec'25" -> "Dec'25" (already in correct format)
        """
        # Month mapping
        month_map = {
            "January": "Jan", "February": "Feb", "March": "Mar",
            "April": "Apr", "May": "May", "June": "Jun",
            "July": "Jul", "August": "Aug", "September": "Sep",
            "October": "Oct", "November": "Nov", "December": "Dec"
        }

        # If already in short format (e.g., "Dec'25"), return as is
        if "'" in month_str:
            return month_str

        # If full month name, convert to short format
        if month_str in month_map:
            month_abbr = month_map[month_str]
            year_short = year[-2:]  # Get last 2 digits of year
            return f"{month_abbr}'{year_short}"

        # If already abbreviated (e.g., "Dec"), add year
        if month_str in month_map.values():
            year_short = year[-2:]
            return f"{month_str}'{year_short}"

        # Fallback - return as is
        return month_str

    def _setup_lambda_config(self):
        """Setup configuration for Lambda environment"""
        self.temp_dir = Path('/tmp')

        # S3 Configuration
        self.s3_bucket = os.environ.get('S3_BUCKET', '')
        self.s3_input_prefix = os.environ.get('S3_INPUT_PREFIX', 'input/')
        self.s3_output_prefix = os.environ.get('S3_OUTPUT_PREFIX', 'output/')

        # Input file configuration
        self.input_filename = os.environ.get('INPUT_FILENAME', 'PMI Key Indicators.xlsx')
        self.sheet_name = os.environ.get('SHEET_NAME', 'PMI Key Indicators')

        # Extract year from S3 path (e.g., "raw_data/India/2026/June/" -> "2026")
        year = '2025'  # default fallback
        import re
        year_match = re.search(r'/(\d{4})/', self.s3_input_prefix)
        if year_match:
            year = year_match.group(1)

        # Convert from orchestrator format ("December") to workflow format ("Nov'25")
        month_input = os.environ.get('SELECTED_MONTH', "Nov'25")
        self.selected_month = self._convert_month_to_short_format(month_input, year)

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
            r"C:\Users\h19\OneDrive - Capgemini\Desktop\vscode\PMI Key Indicators.xlsx"
        ))
        self.output_dir = Path(os.environ.get('OUTPUT_DIR', self.base_dir))

        # S3 configuration (optional for local)
        self.s3_bucket = os.environ.get('S3_BUCKET', '')
        self.s3_input_prefix = os.environ.get('S3_INPUT_PREFIX', 'input/')
        self.s3_output_prefix = os.environ.get('S3_OUTPUT_PREFIX', 'output/')

        # Input file configuration
        self.input_filename = os.environ.get('INPUT_FILENAME', "PMI Key Indicators.xlsx")
        self.sheet_name = os.environ.get('SHEET_NAME', 'PMI Key Indicators')

        # Extract year from S3 path (e.g., "raw_data/India/2026/June/" -> "2026")
        year = '2025'  # default fallback
        import re
        year_match = re.search(r'/(\d{4})/', self.s3_input_prefix)
        if year_match:
            year = year_match.group(1)

        # Convert from orchestrator format ("December") to workflow format ("Nov'25")
        month_input = os.environ.get('SELECTED_MONTH', "Nov'25")
        self.selected_month = self._convert_month_to_short_format(month_input, year)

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


# Global config instance
config = Config()

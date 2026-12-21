"""
Configuration Management for Cost Margin Workflow
Handles environment detection and paths for both Lambda and local execution
"""

import os
from pathlib import Path


class Config:
    def __init__(self, event=None):
        # Detect environment
        self.is_lambda = bool(os.environ.get('AWS_EXECUTION_ENV'))
        self.environment = 'lambda' if self.is_lambda else 'local'

        # If event is provided, use it; otherwise fall back to env vars
        if event is None:
            event = {}

        # S3 Configuration
        self.s3_bucket = event.get('s3_bucket') or os.environ.get('S3_BUCKET', 'mbr-data-lake')
        self.s3_input_prefix = event.get('s3_input_prefix') or os.environ.get('S3_INPUT_PREFIX', 'raw_data/India/2025/December/')
        self.s3_output_prefix = event.get('s3_output_prefix') or os.environ.get('S3_OUTPUT_PREFIX', 'metadata/dynamic/India/2025/December/kpi/')

        # File Configuration
        self.excel_filename = event.get('excel_filename') or os.environ.get('EXCEL_FILENAME', 'PMI P&L Database.xlsx')
        self.sheet_name = event.get('sheet_name') or os.environ.get('SHEET_NAME', 'P&L')
        self.selected_month = event.get('selected_month') or os.environ.get('SELECTED_MONTH', 'December')

        # Paths
        if self.is_lambda:
            self.base_dir = Path('/tmp')
        else:
            self.base_dir = Path(__file__).parent

        self.input_dir = self.base_dir / 'input'
        self.output_dir = self.base_dir / 'output'

        # Ensure directories exist
        self.input_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # File paths
        self.input_file = self.input_dir / self.excel_filename

    def get_output_path(self, filename):
        """Get output file path"""
        return self.output_dir / filename

    def get_s3_input_key(self):
        """Get S3 input key"""
        return f"{self.s3_input_prefix}{self.excel_filename}"

    def get_s3_output_key(self, filename):
        """Get S3 output key"""
        return f"{self.s3_output_prefix}{filename}"

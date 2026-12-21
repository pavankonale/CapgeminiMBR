"""
S3 Storage Handler for Cost Margin Workflow
Manages file uploads/downloads for Lambda execution
"""

import boto3
import json
from pathlib import Path


class StorageHandler:
    def __init__(self, config):
        self.config = config
        self.s3_client = boto3.client('s3') if config.is_lambda else None

    def download_input_file(self):
        """Download Excel file from S3 (Lambda only)"""
        if not self.config.is_lambda:
            print('[INFO] Local mode - skipping S3 download')
            return True

        try:
            s3_key = self.config.get_s3_input_key()
            print(f'[INFO] Downloading from S3: s3://{self.config.s3_bucket}/{s3_key}')

            self.s3_client.download_file(
                self.config.s3_bucket,
                s3_key,
                str(self.config.input_file)
            )

            print(f'[OK] Downloaded to: {self.config.input_file}')
            return True

        except Exception as e:
            print(f'[ERROR] Failed to download input file: {e}')
            return False

    def save_output_json(self, data, filename, step_name):
        """Save JSON output and upload to S3 if in Lambda"""
        try:
            # Save locally first
            output_path = self.config.get_output_path(filename)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            print(f'[OK] {step_name} saved locally: {output_path}')

            # Upload to S3 if Lambda
            if self.config.is_lambda:
                s3_key = self.config.get_s3_output_key(filename)
                self.s3_client.upload_file(
                    str(output_path),
                    self.config.s3_bucket,
                    s3_key
                )
                print(f'[OK] {step_name} uploaded to S3: s3://{self.config.s3_bucket}/{s3_key}')

            return True

        except Exception as e:
            print(f'[ERROR] Failed to save {step_name}: {e}')
            return False

    def get_s3_uri(self, filename):
        """Get S3 URI for output file"""
        return f's3://{self.config.s3_bucket}/{self.config.get_s3_output_key(filename)}'

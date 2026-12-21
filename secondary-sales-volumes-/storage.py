"""
Storage handler for S3 operations
Handles download/upload of files between S3 and Lambda/local
Supports MULTIPLE input files
"""

import json
import boto3
from pathlib import Path
from config import config


class StorageHandler:
    def __init__(self):
        self.config = config
        if self.config.is_lambda:
            self.s3_client = boto3.client('s3')
        else:
            self.s3_client = None

    def download_input_files(self):
        """Download TWO input Excel files from S3 (Lambda only)"""
        if not self.config.is_lambda:
            # Local mode: verify both files exist
            if not self.config.secondary_file.exists():
                print(f'[ERROR] Secondary file not found: {self.config.secondary_file}')
                return False
            if not self.config.ob_rf_file.exists():
                print(f'[ERROR] OB/RF file not found: {self.config.ob_rf_file}')
                return False
            print(f'[INFO] Local files verified')
            print(f'[INFO]   Secondary: {self.config.secondary_file}')
            print(f'[INFO]   OB/RF: {self.config.ob_rf_file}')
            return True

        try:
            # Download Secondary Vol file
            secondary_s3_key = f'{self.config.s3_input_prefix}{self.config.secondary_filename}'
            secondary_local_path = str(self.config.secondary_file)

            print(f'[INFO] Downloading Secondary file from S3...')
            print(f'[INFO]   Bucket: {self.config.s3_bucket}')
            print(f'[INFO]   Key: {secondary_s3_key}')
            print(f'[INFO]   Local: {secondary_local_path}')

            self.s3_client.download_file(
                self.config.s3_bucket,
                secondary_s3_key,
                secondary_local_path
            )
            print(f'[OK] Secondary file downloaded successfully')

            # Download OB/RF file
            ob_rf_s3_key = f'{self.config.s3_input_prefix}{self.config.ob_rf_filename}'
            ob_rf_local_path = str(self.config.ob_rf_file)

            print(f'[INFO] Downloading OB/RF file from S3...')
            print(f'[INFO]   Bucket: {self.config.s3_bucket}')
            print(f'[INFO]   Key: {ob_rf_s3_key}')
            print(f'[INFO]   Local: {ob_rf_local_path}')

            self.s3_client.download_file(
                self.config.s3_bucket,
                ob_rf_s3_key,
                ob_rf_local_path
            )
            print(f'[OK] OB/RF file downloaded successfully')

            return True

        except Exception as e:
            print(f'[ERROR] Failed to download input files: {e}')
            import traceback
            traceback.print_exc()
            return False

    def save_output_json(self, data, filename, description):
        """
        Save JSON output to local filesystem and S3 (if Lambda)

        Args:
            data: Dictionary to save as JSON
            filename: Output filename
            description: Human-readable description for logging

        Returns:
            bool: Success status
        """
        local_path = self.config.get_output_path(filename)

        try:
            # Save locally (Lambda /tmp or local directory)
            with open(local_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f'[OK] {description} saved locally: {local_path}')

            # Upload to S3 if in Lambda
            if self.config.is_lambda and self.config.s3_bucket:
                s3_key = f'{self.config.s3_output_prefix}{filename}'

                print(f'[INFO] Uploading to S3...')
                print(f'[INFO]   Bucket: {self.config.s3_bucket}')
                print(f'[INFO]   Key: {s3_key}')

                self.s3_client.put_object(
                    Bucket=self.config.s3_bucket,
                    Key=s3_key,
                    Body=json.dumps(data, indent=2, ensure_ascii=False).encode('utf-8'),
                    ContentType='application/json'
                )
                print(f'[OK] {description} uploaded to S3')

            return True

        except Exception as e:
            print(f'[ERROR] Failed to save {description}: {e}')
            import traceback
            traceback.print_exc()
            return False

    def get_s3_uri(self, filename):
        """Get S3 URI for a given output filename"""
        if self.config.is_lambda and self.config.s3_bucket:
            return f's3://{self.config.s3_bucket}/{self.config.s3_output_prefix}{filename}'
        return str(self.config.get_output_path(filename))


# Global storage instance
storage = StorageHandler()

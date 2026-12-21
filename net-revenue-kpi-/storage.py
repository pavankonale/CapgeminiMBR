import boto3
import json
from pathlib import Path


class S3Handler:
    """Handle S3 operations for NOR KPI workflow"""

    def __init__(self, bucket: str):
        self.bucket = bucket
        self.s3_client = boto3.client("s3")

    def download_input_file(self, s3_key: str, local_path: Path):
        """Download Excel file from S3"""
        print(f"[S3] Downloading s3://{self.bucket}/{s3_key} → {local_path}")
        self.s3_client.download_file(self.bucket, s3_key, str(local_path))
        print(f"[S3] ✅ Download complete")

    def upload_json(self, local_path: Path, s3_key: str):
        """Upload JSON file to S3"""
        print(f"[S3] Uploading {local_path} → s3://{self.bucket}/{s3_key}")
        self.s3_client.upload_file(
            str(local_path),
            self.bucket,
            s3_key,
            ExtraArgs={"ContentType": "application/json"}
        )
        print(f"[S3] ✅ Upload complete")

    def read_json_from_s3(self, s3_key: str) -> dict:
        """Read JSON directly from S3"""
        print(f"[S3] Reading s3://{self.bucket}/{s3_key}")
        response = self.s3_client.get_object(Bucket=self.bucket, Key=s3_key)
        return json.loads(response["Body"].read().decode("utf-8"))

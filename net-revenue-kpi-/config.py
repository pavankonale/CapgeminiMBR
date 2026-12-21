import os
from pathlib import Path


class Config:
    """Configuration for NOR KPI workflow"""

    def __init__(self, event: dict):
        self.event = event
        self.environment = self._detect_environment()

        # S3 Configuration
        self.s3_bucket = event.get("s3_bucket", "mbr-data-lake")
        self.s3_input_prefix = event.get("s3_input_prefix", "raw_data/India/2025/December/")
        self.excel_filename = event.get("excel_filename", "PMI P&L Database.xlsx")
        self.sheet_name = event.get("sheet_name", "P&L")
        self.selected_month = event.get("selected_month", "December")

        # Parse selected month for output path derivation
        self.full_month, self.year = self._parse_selected_month(self.selected_month, self.s3_input_prefix)

        # Auto-derive output prefix from selected month
        self.s3_output_prefix = event.get(
            "s3_output_prefix",
            f"metadata/dynamic/India/{self.year}/{self.full_month}/kpi/"
        )

        # Local paths
        if self.environment == "lambda":
            self.local_input_dir = Path("/tmp/input")
            self.local_output_dir = Path("/tmp/output")
        else:
            self.local_input_dir = Path("./local_test/input")
            self.local_output_dir = Path("./local_test/output")

        self.local_input_dir.mkdir(parents=True, exist_ok=True)
        self.local_output_dir.mkdir(parents=True, exist_ok=True)

        # File paths
        self.excel_path = self.local_input_dir / self.excel_filename

        # Output JSON paths (exact names as specified)
        self.step1_output = self.local_output_dir / "nor_kpis_outputv1.json"
        self.step2_output = self.local_output_dir / "nor_kpi_card.json"
        self.step3_output = self.local_output_dir / "nor_structured_insights.json"

        # S3 output keys
        self.step1_s3_key = f"{self.s3_output_prefix}nor_kpis_outputv1.json"
        self.step2_s3_key = f"{self.s3_output_prefix}nor_kpi_card.json"
        self.step3_s3_key = f"{self.s3_output_prefix}nor_structured_insights.json"

    def _detect_environment(self) -> str:
        """Detect if running in Lambda or local"""
        if os.environ.get("AWS_EXECUTION_ENV"):
            return "lambda"
        return "local"

    def _parse_selected_month(self, selected_month: str, s3_input_prefix: str) -> tuple:
        """
        Parse selected month to extract full month name and year.

        Supports formats:
        - "Dec'25" → ("December", "2025")
        - "December" → ("December", "2026")  # Year extracted from S3 path
        """
        month_map = {
            "Jan": "January", "Feb": "February", "Mar": "March",
            "Apr": "April", "May": "May", "Jun": "June",
            "Jul": "July", "Aug": "August", "Sep": "September",
            "Oct": "October", "Nov": "November", "Dec": "December"
        }

        # Try to parse "Dec'25" format
        if "'" in selected_month:
            parts = selected_month.split("'")
            if len(parts) == 2:
                month_abbr = parts[0]
                year_short = parts[1]
                full_year = f"20{year_short}"
                full_month = month_map.get(month_abbr, month_abbr)
                return full_month, full_year

        # Extract year from S3 path (e.g., "raw_data/India/2026/May/")
        import re
        year_match = re.search(r'/(\d{4})/', s3_input_prefix)
        year_from_path = year_match.group(1) if year_match else "2025"

        # If full month name provided, use year from S3 path
        if selected_month in month_map.values():
            return selected_month, year_from_path

        # If abbreviation provided without year
        if selected_month in month_map:
            return month_map[selected_month], year_from_path

        # Default fallback
        return selected_month, year_from_path

    def get_summary(self) -> dict:
        """Return configuration summary"""
        return {
            "environment": self.environment,
            "s3_bucket": self.s3_bucket,
            "s3_input_prefix": self.s3_input_prefix,
            "s3_output_prefix": self.s3_output_prefix,
            "excel_filename": self.excel_filename,
            "sheet_name": self.sheet_name,
            "selected_month": self.selected_month,
            "parsed_month": self.full_month,
            "parsed_year": self.year,
            "step1_s3_key": self.step1_s3_key,
            "step2_s3_key": self.step2_s3_key,
            "step3_s3_key": self.step3_s3_key
        }

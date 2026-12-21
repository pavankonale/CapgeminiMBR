import json
from datetime import datetime
from config import Config
from storage import S3Handler
from nor_kpi import generate_nor_kpis_workflow
from nor_card import generate_nor_card_workflow
from nor_show_suggestions import generate_nor_insights_workflow


def run_workflow(event: dict) -> dict:
    """
    Run 3-step NOR KPI workflow:
    Step 1: Generate NOR KPIs → nor_kpis_outputv1.json
    Step 2: Generate Card → nor_kpi_card.json (uses Step 1 output)
    Step 3: Generate Insights → nor_structured_insights.json (uses Step 1 output)
    """
    start_time = datetime.now()

    # Initialize config
    config = Config(event)
    s3_handler = S3Handler(config.s3_bucket)

    print("=" * 80)
    print("NOR KPI WORKFLOW STARTED")
    print("=" * 80)
    print(json.dumps(config.get_summary(), indent=2))
    print("=" * 80)

    try:
        # ============================================================
        # STEP 1: GENERATE NOR KPIs
        # ============================================================
        print("\n[STEP 1] Generating NOR KPIs...")

        # Download Excel file
        excel_s3_key = f"{config.s3_input_prefix}{config.excel_filename}"
        s3_handler.download_input_file(excel_s3_key, config.excel_path)

        # Generate KPIs
        step1_data = generate_nor_kpis_workflow(
            excel_path=str(config.excel_path),
            sheet_name=config.sheet_name,
            selected_month=config.full_month,  # Use parsed full month name
            output_path=str(config.step1_output)
        )

        # Upload to S3
        s3_handler.upload_json(config.step1_output, config.step1_s3_key)
        print(f"[STEP 1] ✅ Complete → s3://{config.s3_bucket}/{config.step1_s3_key}")

        # ============================================================
        # STEP 2: GENERATE NOR CARD
        # ============================================================
        print("\n[STEP 2] Generating NOR Card...")

        step2_data = generate_nor_card_workflow(
            input_json_data=step1_data,
            output_path=str(config.step2_output)
        )

        s3_handler.upload_json(config.step2_output, config.step2_s3_key)
        print(f"[STEP 2] ✅ Complete → s3://{config.s3_bucket}/{config.step2_s3_key}")

        # ============================================================
        # STEP 3: GENERATE STRUCTURED INSIGHTS
        # ============================================================
        print("\n[STEP 3] Generating Structured Insights...")

        step3_data = generate_nor_insights_workflow(
            input_json_data=step1_data,
            output_path=str(config.step3_output)
        )

        s3_handler.upload_json(config.step3_output, config.step3_s3_key)
        print(f"[STEP 3] ✅ Complete → s3://{config.s3_bucket}/{config.step3_s3_key}")

        # ============================================================
        # SUCCESS RESPONSE
        # ============================================================
        elapsed_time = (datetime.now() - start_time).total_seconds()

        return {
            "statusCode": 200,
            "body": json.dumps({
                "success": True,
                "environment": config.environment,
                "timestamp": start_time.strftime("%Y%m%d_%H%M%S"),
                "selectedMonth": config.selected_month,
                "parsedMonth": config.full_month,
                "parsedYear": config.year,
                "executionTimeSeconds": round(elapsed_time, 2),
                "outputs": {
                    "step1_nor_kpis": f"s3://{config.s3_bucket}/{config.step1_s3_key}",
                    "step2_nor_card": f"s3://{config.s3_bucket}/{config.step2_s3_key}",
                    "step3_structured_insights": f"s3://{config.s3_bucket}/{config.step3_s3_key}"
                }
            })
        }

    except Exception as e:
        print(f"\n❌ WORKFLOW FAILED: {e}")
        import traceback
        traceback.print_exc()

        return {
            "statusCode": 500,
            "body": json.dumps({
                "success": False,
                "error": str(e),
                "traceback": traceback.format_exc()
            })
        }

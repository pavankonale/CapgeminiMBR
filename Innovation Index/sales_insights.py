"""
Sales Insights Generation - Step 2
Generates AI insights using Bedrock/Claude for Sales KPIs
"""

import json
import boto3
import os
import warnings

warnings.filterwarnings("ignore")


# ---------------------------------------------------------
# BEDROCK CONFIG (will be initialized from environment)
# ---------------------------------------------------------
def get_bedrock_client():
    """Initialize Bedrock client from environment variables"""
    # Set token if not already set
    if "AWS_BEARER_TOKEN_BEDROCK" not in os.environ:
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = "enter llm token here"

    bedrock_endpoint = os.environ.get(
        "BEDROCK_ENDPOINT",
        "https://litellm.aiplat-dev.aws.private-pmideep.biz/bedrock"
    )
    bedrock_region = os.environ.get("BEDROCK_REGION", "eu-west-1")

    return boto3.client(
        service_name="bedrock-runtime",
        region_name=bedrock_region,
        endpoint_url=bedrock_endpoint,
        verify=False
    )


MODEL_ID = os.environ.get("MODEL_ID", "bedrock/us.anthropic.claude-sonnet-4-6")


# ---------------------------------------------------------
# WORD LIMIT ENFORCER (HARD CAP)
# ---------------------------------------------------------
def enforce_word_limit(text, max_words=50):
    """
    Enforce strict word limit by truncating to first N words
    """
    words = text.split()
    return " ".join(words[:max_words])


# ---------------------------------------------------------
# LLM INSIGHT GENERATOR (STRICT & EXEC-SAFE)
# ---------------------------------------------------------

def generate_llm_insight(bedrock_client, kpi_name, payload):
    """
    Generates KPI-specific executive insight.
    Special handling added for Bias:
        Positive Bias = Underforecasting
        Negative Bias = Overforecasting
    """

    # =========================================================
    # CUSTOM LOGIC FOR BIAS
    # =========================================================
    if kpi_name == "Bias":

        actual_bias = payload.get("Monthly", {}).get("Actual", 0)

        if actual_bias > 0:
            bias_meaning = (
                "Positive Bias indicates underforecasting. "
                "Comment on service risk, demand not being fully captured, "
                "stock pressure, and planning alignment."
            )

        elif actual_bias < 0:
            bias_meaning = (
                "Negative Bias indicates overforecasting. "
                "Comment on inventory build-up, excess stock risk, "
                "working capital exposure, and demand planning effectiveness."
            )

        else:
            bias_meaning = (
                "Bias is neutral, indicating balanced forecasting and "
                "good alignment between demand planning and actual demand."
            )

        prompt = f"""
You are a senior Demand Planning and Commercial Excellence leader.

IMPORTANT PMI BIAS DEFINITION:
- Positive Bias = Underforecasting
- Negative Bias = Overforecasting

{bias_meaning}

Generate a concise executive-ready insight.

CRITICAL RULES:
- Do NOT repeat any numbers.
- Do NOT mention percentages.
- Do NOT mention targets explicitly.
- Focus only on business implication.
- One sentence only.
- 20-30 words maximum.
- Professional leadership language.

KPI: {kpi_name}

DATA:
{json.dumps(payload, indent=2)}

OUTPUT:
Business implication only.
"""

    # =========================================================
    # DEFAULT LOGIC FOR ALL OTHER KPIs
    # =========================================================
    else:

        prompt = f"""
You are a senior Supply Chain / Commercial Excellence leader preparing
Monthly Business Review (MBR) commentary for leadership.

Generate a concise, executive-ready insight (20-30 words only).

CRITICAL RULES:
- DO NOT repeat any numbers that are already in the data fields
- Focus on BUSINESS IMPLICATION and TREND DIRECTION only
- Use ONLY text - no percentages, no values, no metrics
- Use professional, board-level language
- Strictly 20-30 words maximum
- DO NOT include status labels like "ON TRACK" or "AT RISK"

KPI: {kpi_name}

DATA (for context - DO NOT repeat these numbers in the insight):
{json.dumps(payload, indent=2)}

OUTPUT REQUIREMENTS:
- Start directly with the business insight
- Describe business implication without repeating numbers
- Comment on trend direction (improving/declining/stable)
- Pure text only - no numeric values
- One sentence, 20-30 words
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[
            {
                "role": "user",
                "content": [{"text": prompt}]
            }
        ],
        inferenceConfig={
            "maxTokens": 150,
            "temperature": 0.2
        }
    )

    raw_output = response["output"]["message"]["content"][0]["text"].strip()

    return enforce_word_limit(raw_output, 30)

# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_sales_insights_workflow(input_json_data, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with Sales KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated insights JSON data
    """
    print("=" * 80)
    print("Generating Sales Insights")
    print("=" * 80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Add insights to each KPI
    output_json = {}

    for kpi_name, kpi_payload in input_json_data.items():
        print(f"[INFO] Processing KPI: {kpi_name}")
        enriched_payload = kpi_payload.copy()

        try:
            insight = generate_llm_insight(
                bedrock_client,
                kpi_name,
                kpi_payload
            )
        except Exception as e:
            print(f"[ERROR] Failed to generate insight for {kpi_name}: {e}")
            insight = f"ERROR: Insight generation failed ({str(e)})"

        enriched_payload["Insight"] = insight
        output_json[kpi_name] = enriched_payload

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_json, f, indent=2, ensure_ascii=False)

    print(f"[OK] Sales insights generated: {output_path}")
    print("=" * 80)

    return output_json


# ---------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":
    input_json_path = "sales_input_kpi.json"
    output_json_path = "sales_kpi_insights.json"

    # Load input JSON
    with open(input_json_path, "r", encoding="utf-8") as f:
        sales_kpis = json.load(f)

    # Generate insights
    output_json = generate_sales_insights_workflow(sales_kpis, output_json_path)

    print(f"\n[OK] Sales insights JSON written to: {output_json_path}")

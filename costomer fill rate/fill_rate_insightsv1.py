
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
# LLM INSIGHT GENERATOR (STRICT & AUDIT-SAFE)
# ---------------------------------------------------------
def generate_llm_insight(bedrock_client, kpi_name, payload):
    """
    Generates 2–3 line, exec-ready insight using ONLY provided data.
    """

    prompt = f"""
You are a senior Operations and Supply Chain leader preparing
Monthly Business Review (MBR) commentary for executive leadership.

Generate a concise, executive-ready insight (20-30 words only).

CRITICAL RULES:
- DO NOT repeat any numbers that are already in the data fields
- Focus on BUSINESS IMPLICATION and TREND DIRECTION only
- Use ONLY text - no percentages, no values, no metrics
- Use neutral, board-level language
- Strictly 20-30 words maximum
- DO NOT include status labels like "ON TRACK" or "AT RISK"

KPI Name: {kpi_name}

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
            "maxTokens": 300,
            "temperature": 0.2
        }
    )

    return response["output"]["message"]["content"][0]["text"].strip()


# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_fill_rate_insights_workflow(input_json_data, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with operations KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated insights JSON data
    """
    print("="*80)
    print("Generating Fill Rate Insights")
    print("="*80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Add insights to each KPI
    output_json = {}

    for kpi_name, kpi_payload in input_json_data.items():
        enriched_payload = kpi_payload.copy()

        enriched_payload["Insight"] = generate_llm_insight(
            bedrock_client,
            kpi_name,
            kpi_payload
        )

        output_json[kpi_name] = enriched_payload

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_json, f, indent=2, ensure_ascii=False)

    print(f"[OK] Operations KPI insights generated: {output_path}")
    print("="*80)

    return output_json


# ---------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":
    input_json_path = "C:/Users/vaggarwa4/Downloads/MBRData_Dec25/MBRData_Dec25/operations_kpis_selected.json"
    output_json_path = "operations_kpis_with_insights.json"

    # Load input JSON
    with open(input_json_path, "r", encoding="utf-8") as f:
        operations_kpis = json.load(f)

    # Generate insights
    output_json = generate_fill_rate_insights_workflow(operations_kpis, output_json_path)

    print(f"\n[OK] Operations KPI JSON with leadership-grade LLM insights written to:\n{output_json_path}")

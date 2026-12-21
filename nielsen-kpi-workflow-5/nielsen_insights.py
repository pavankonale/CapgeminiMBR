"""
Nielsen Insights Generation - Step 2
Generates AI insights using Bedrock/Claude for Nielsen KPIs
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
# WORD LIMIT ENFORCER (HARD RULE)
# ---------------------------------------------------------
def enforce_word_limit(text, max_words=50):
    """
    Enforce strict word limit by truncating to first N words
    """
    words = text.split()
    return " ".join(words[:max_words])


# ---------------------------------------------------------
# LLM INSIGHT GENERATOR (STRICT, DATA-LOCKED)
# ---------------------------------------------------------
def generate_insight_llm(bedrock_client, kpi_name, manufacturer, payload):
    """
    Generates 2-3 line, exec-ready insight using ONLY provided data.
    """

    prompt = f"""
You are a senior FMCG / Tobacco industry performance analyst.

Generate a concise, leadership-ready insight.

IMPORTANT RULES:
- Use ONLY the data shown below
- Do NOT recalculate any values
- Do NOT assume causes or competitors
- Do NOT claim uninterrupted or consecutive growth unless explicitly visible
- Language must be suitable for Board / Investor review
- STRICT LIMIT: Maximum 50 words
- Output must be 2–3 short lines within this limit

KPI: {kpi_name}
Manufacturer: {manufacturer}

DATA (authoritative, do not change):
{json.dumps(payload, indent=2)}

OUTPUT FORMAT:
- Start with status tag: ON TRACK / AT RISK / STABLE
- Mention latest value and month
- Mention PoP movement exactly as given
- Comment on overall direction across period (positive / negative / flat)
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

    # Final hard enforcement
    return enforce_word_limit(raw_output, 50)


# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_nielsen_insights_workflow(input_json_data, output_path):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with Nielsen KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated insights JSON data
    """
    print("=" * 80)
    print("Generating Nielsen Insights")
    print("=" * 80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Add insights to each KPI
    output_json = {}

    for kpi_name, manufacturers in input_json_data.items():
        print(f"[INFO] Processing KPI: {kpi_name}")
        output_json[kpi_name] = {}

        for manufacturer, payload in manufacturers.items():
            enriched_payload = payload.copy()

            try:
                insight = generate_insight_llm(
                    bedrock_client,
                    kpi_name,
                    manufacturer,
                    payload
                )
            except Exception as e:
                print(f"[ERROR] Failed to generate insight for {manufacturer}: {e}")
                insight = f"ERROR: Insight generation failed ({str(e)})"

            enriched_payload["Insight"] = insight
            output_json[kpi_name][manufacturer] = enriched_payload

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_json, f, indent=2, ensure_ascii=False)

    print(f"[OK] Nielsen insights generated: {output_path}")
    print("=" * 80)

    return output_json


# ---------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":
    input_json_path = "nielsen_kpi.json"
    output_json_path = "nielsen_insights.json"

    # Load input JSON
    with open(input_json_path, "r", encoding="utf-8") as f:
        nielsen_kpis = json.load(f)

    # Generate insights
    output_json = generate_nielsen_insights_workflow(nielsen_kpis, output_json_path)

    print(f"\n[OK] Nielsen insights JSON written to: {output_json_path}")

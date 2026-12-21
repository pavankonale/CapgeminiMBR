"""
Cost Margin Insights Generation - Step 3
Generates structured insights and suggestions using Bedrock
Includes business facts and sheet information context
"""

import json
import time
from typing import Dict, Any
import boto3
import os
import warnings
from botocore.config import Config
from botocore.exceptions import ReadTimeoutError

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------
# BEDROCK CONFIG
# ---------------------------------------------------------------------
def get_bedrock_client():
    """Initialize Bedrock client from environment variables"""
    if "AWS_BEARER_TOKEN_BEDROCK" not in os.environ:
        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = "enter llm token here"

    bedrock_endpoint = os.environ.get(
        "BEDROCK_ENDPOINT",
        "https://litellm.aiplat-dev.aws.private-pmideep.biz/bedrock"
    )
    bedrock_region = os.environ.get("BEDROCK_REGION", "eu-west-1")

    bedrock_config = Config(
        connect_timeout=60,
        read_timeout=300,
        retries={
            "max_attempts": 2,
            "mode": "adaptive"
        }
    )

    return boto3.client(
        service_name="bedrock-runtime",
        region_name=bedrock_region,
        endpoint_url=bedrock_endpoint,
        verify=False,
        config=bedrock_config
    )


MODEL_ID = os.environ.get("MODEL_ID", "bedrock/us.anthropic.claude-sonnet-4-6")

# ---------------------------------------------------------------------
# BUILD COST MARGIN PROMPT
# ---------------------------------------------------------------------
def build_cost_margin_prompt(
    kpi_json: Dict[str, Any],
    business_facts: str,
    sheet_info: str
) -> str:

    return f"""
You are a Senior Finance & Strategy Analyst for an FMCG / Nicotine business.
Your task is to generate CFO / MD-grade Cost & Margin insights (Operating Income, G&A, CI, Operating Expenses)
using ONLY the provided data.

===============================================================================
BUSINESS FACTS
===============================================================================
{business_facts}

===============================================================================
SHEET INFORMATION
===============================================================================
{sheet_info}

===============================================================================
COST MARGIN KPI JSON (ONLY NUMERICAL SOURCE)
===============================================================================
{json.dumps(kpi_json, indent=2)}

===============================================================================
ANALYTICAL REQUIREMENTS
===============================================================================
• Evaluate Operating Income, G&A, CI, and Operating Expenses (OpEx = CI + G&A + Others)
• Analyze OpEx as % of NOR trends and component breakdowns
• Explain performance vs PY, vs OB, vs RF
• Attribute movements to Volume, Price, Mix, FX
• Use Rolling 3M vs Prior 3M to assess quarter-over-quarter OpEx % momentum:
  - rolling3MAvg_opex_pct: Average OpEx % of NOR for last 3 months including selected month
  - prior3MAvg_opex_pct: Average OpEx % of NOR for 3 months before the rolling period
  - rolling3MvsPrior3M_opex_pp: Percentage point difference (NOT percentage change)
    Shows sustained cost control trend beyond monthly volatility
• Distinguish structural vs one-off drivers
• Avoid speculation or recalculation

===============================================================================
REQUIRED OUTPUT (JSON ONLY)
===============================================================================

Return a VALID JSON object using EXACTLY this schema:

{{
  "executiveSummary": {{
    "monthly": {{
      "PY": ["string"],
      "OB": ["string"],
      "RF": ["string"]
    }},
    "ytd": {{
      "PY": ["string"],
      "OB": ["string"],
      "RF": ["string"]
    }}
  }},
  "operatingIncome": {{
    "summary": "string",
    "growthVsPY": "string",
    "achievementVsOB": "string",
    "marginBehavior": "string",
    "volumeImpact": "string",
    "priceImpact": "string",
    "mixImpact": "string"
  }},
  "gAndA": {{
    "summary": "string",
    "growthVsPY": "string",
    "achievementVsOB": "string",
    "marginBehavior": "string",
    "keyDrivers": "string"
  }},
  "commercialInvestment": {{
    "summary": "string",
    "growthVsPY": "string",
    "achievementVsOB": "string",
    "marginBehavior": "string",
    "keyDrivers": "string"
  }},
  "operatingExpenses": {{
    "summary": "string",
    "opEx_as_%_of_NOR_Trend": "string",
    "pp_Change_vs_PY": "string",
    "pp_Change_vs_Last_3_Months": "string",
    "componentBreakdown": "string",
    "ytdPerformance": "string",
    "achievementVsRF_OB": "string",
    "keyRisks": "string"
  }},
  "varianceDrivers": {{
    "keyUpsides": "string",
    "structuralDrags": "string",
    "oneOffVsStructural": "string"
  }},
  "ogsmInsightCards": [
    {{
      "title": "string",
      "status": "ON TRACK | AT RISK | OFF TRACK",
      "metricSnapshot": "string",
      "insightNarrative": "string",
      "riskOrOpportunity": "string",
      "forwardSignal": "string"
    }}
  ],
  "forwardLookingRisks": {{
    "sustainability": "string",
    "costRisk": "string",
    "interventionAreas": "string"
  }}
}}

CRITICAL: executiveSummary must have 6-view structure:
- monthly.PY: 3-4 bullets analyzing Monthly performance vs Prior Year with actual values
- monthly.OB: 3-4 bullets analyzing Monthly performance vs Operating Budget with actual values
- monthly.RF: 3-4 bullets analyzing Monthly performance vs Rolling Forecast with actual values
- ytd.PY: 3-4 bullets analyzing YTD performance vs Prior Year with actual values

IMPORTANT - OpEx % of NOR is NEGATIVE (costs):
- OpEx % of NOR = -10.4% vs OB -8.4% means actual is MORE NEGATIVE (worse, not improvement)
- "More negative" = higher cost intensity = deterioration
- "Less negative" = lower cost intensity = improvement
- Use "deterioration" or "worsening" when actual is more negative than baseline
- Use "improvement" only when actual is less negative (closer to zero) than baseline
- ytd.OB: 3-4 bullets analyzing YTD performance vs Operating Budget with actual values
- ytd.RF: 3-4 bullets analyzing YTD performance vs Rolling Forecast with actual values

Rules:
- JSON only
- No markdown
- Executive, fact-based tone
- Max 3–4 lines per insight block
"""

# ---------------------------------------------------------------------
# GENERATE COST MARGIN STRUCTURED INSIGHTS (SAFE)
# ---------------------------------------------------------------------
def generate_cost_margin_structured_insights(
    bedrock_client,
    prompt: str,
    retries: int = 2
) -> Dict[str, Any]:

    last_error = None

    for attempt in range(1, retries + 2):
        try:
            response = bedrock_client.converse(
                modelId=MODEL_ID,
                messages=[{
                    "role": "user",
                    "content": [{"text": prompt}]
                }],
                inferenceConfig={
                    "maxTokens": 12000,
                    "temperature": 0.2
                }
            )

            llm_text = response["output"]["message"]["content"][0]["text"].strip()

            # Claude markdown safety
            if llm_text.startswith("```"):
                llm_text = llm_text.strip("`")
                if llm_text.lower().startswith("json"):
                    llm_text = llm_text[4:].strip()

            return json.loads(llm_text)

        except ReadTimeoutError as e:
            last_error = e
            print(f"⏳ Timeout on attempt {attempt}, retrying...")
            time.sleep(3)

        except json.JSONDecodeError as e:
            raise ValueError(
                f"❌ Invalid JSON from LLM:\n{llm_text}"
            ) from e

    raise RuntimeError(
        "❌ Cost Margin insight generation failed after retries"
    ) from last_error

# ---------------------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------------------
def generate_cost_margin_suggestions_workflow(input_json_data, output_file):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with cost margin KPI data
        output_file: Output JSON file path

    Returns:
        dict: Generated structured insights JSON data
    """
    print("="*80)
    print("Generating Cost Margin Structured Insights")
    print("="*80)

    business_facts = """
Operating Income reflects profitability after Commercial Investment and G&A.
G&A represents General & Administrative expenses.
CI represents Commercial Investment (DME, Trade & Selling Expenses, MBBF).
Others represents additional operating costs not classified as CI or G&A.
Operating Expenses (OpEx) = CI + G&A + Others, tracked as % of NOR.
OB represents committed profit targets; RF reflects latest expected run-rate performance.
"""

    sheet_info = """
Cost Margin P&L includes Actuals, PY, OB, RF and variance bridges across
Volume, Price, Mix, FX for Operating Income, G&A, CI, and Operating Expenses.
Each metric tracks monthly performance, YTD cumulative, and YTG (Year-to-Go) projections.
Operating Expenses show component breakdown (CI, G&A, Others) and monthly trend of OpEx as % of NOR.
"""

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Build prompt
    prompt = build_cost_margin_prompt(
        kpi_json=input_json_data,
        business_facts=business_facts,
        sheet_info=sheet_info
    )

    # Generate insights
    structured_insights = generate_cost_margin_structured_insights(bedrock_client, prompt)

    # Save to file
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(structured_insights, f, indent=2, ensure_ascii=False)

    print(f"[OK] Structured Cost Margin insights generated: {output_file}")
    print("="*80)

    return structured_insights

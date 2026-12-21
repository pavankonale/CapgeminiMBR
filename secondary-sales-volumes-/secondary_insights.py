"""
Secondary Sales Structured Insights Generation - Step 3
Generates detailed executive insights with structured JSON output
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
# BEDROCK CONFIG (will be initialized from environment)
# ---------------------------------------------------------------------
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

    bedrock_config = Config(
        connect_timeout=60,
        read_timeout=300,      # extended read timeout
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
# BUILD STRICT JSON-FIRST PROMPT
# ---------------------------------------------------------------------
def build_prompt(
    kpi_json: Dict[str, Any],
    business_facts: str,
    sheet_info: str,
    is_ytd: bool = False
) -> str:

    # Note: is_ytd parameter kept for backward compatibility but now we always generate all 6 views

    return f"""
You are a Senior FMCG / Nicotine Industry Insights Analyst supporting
OGSMs, MBRs, and Monthly Leadership Reviews.

Your task is to analyze Secondary Sales (IMS) KPIs and produce
EXECUTIVE-GRADE INSIGHTS in STRICT JSON FORMAT.

CRITICAL: You MUST generate insights for ALL 6 view combinations:
- Monthly PY, Monthly OB, Monthly RF
- YTD PY, YTD OB, YTD RF

Each view must have distinct, non-repetitive insights focused on its specific comparison.

========================
BUSINESS CONTEXT
========================
{business_facts}

========================
DATA STRUCTURE
========================
{sheet_info}

========================
PRE-COMPUTED KPI DATA
========================
{json.dumps(kpi_json, indent=2)}
BUSINESS DRIVER DATA (HIGH PRIORITY)

The JSON contains secondaryKPIs.businessDrivers with the following structure:

Available fields:
- topSegment: {{name, volume_Mio, sharePct}}
- topCities: [{{reportcity, volume_Mio, sharePct}}]
- topStates: [{{geostate, volume_Mio}}]
- topRegion: string
- topGrowingCities: [{{reportcity, volume_growth}}]
- topDecliningCities: [{{reportcity, volume_growth}}]
- topGrowingSKUs: [{{sku, volume_growth}}]
- topDecliningSKUs: [{{sku, volume_growth}}]
- top5CitySharePct: number
- marketConcentrationRisk: "High" | "Medium" | "Low"

These should be treated as primary evidence for explaining performance.

RF AND OB TARGET TRENDS (NEW)
The JSON now includes RF (Rolling Forecast) and OB (Operating Budget) trend data:

Monthly Trends:
- RF_Monthly_Trend: Monthly RF targets with actual CY values and growth_%_vs_RF
- OB_Monthly_Trend: Monthly OB targets with actual CY values and growth_%_vs_OB

YTD Trends:
- RF_YTD_Trend: Cumulative YTD RF targets with actual CY YTD and growth_%_vs_RF
- OB_YTD_Trend: Cumulative YTD OB targets with actual CY YTD and growth_%_vs_OB

Each trend contains:
- month: Date in YYYY-MM-DD format
- month_name: Month name (Jan, Feb, etc.)
- rf_value/ob_value: Target value for that month (Mio)
- cy_value: Actual secondary sales for that month (Mio)
- growth_%_vs_RF/growth_%_vs_OB: Performance vs target as percentage
- For YTD: rf_ytd/ob_ytd and cy_ytd showing cumulative values

Use these trends to:
- Identify months where performance exceeded or fell short of RF/OB targets
- Analyze achievement patterns throughout the year
- Compare RF vs OB variance to understand forecast accuracy
- Assess whether gaps are widening or narrowing over time

========================
ANALYTICAL REQUIREMENTS
========================
For every insight, explicitly address:
• WHAT happened (quantified where possible)
• WHY it happened (ONLY data-backed signals)
• SO WHAT (clear business implication)
• WHAT NEXT (1–2 month forward signal)

========================
INSIGHT QUALITY RULES
========================
- DO NOT provide generic analysis or commentary
- Every statement MUST include a data signal (growth %, contribution, rank, or KPI reference)
- Focus explicitly on GROWTH and always display growth numbers wherever applicable
- Drill down insights to Segment / Variant / Geography level wherever possible
- Avoid vague phrases such as "strong performance", "market dynamics", "various factors"
- If no clear driver is visible, explicitly state: "no clear driver observed in available data"
- Wherever possible, include exact numbers (%, pp change, contribution, rank shifts)

✅ PRIORITIZATION (MANDATORY)
- Prioritize insights based on BUSINESS IMPACT in the following order:
  1. Growth contribution (which segments / cities are driving maximum growth or decline)
  2. RF gap vs plan (achievementVsRF_pct and magnitude of shortfall vs forecast)
  3. Volume concentration (dependency on top cities / segments vs long tail)

- Insights MUST focus on high-impact drivers first (top contributing segments and top cities)
- If multiple insights are possible, select only those impacting the largest share of volume or growth
- Avoid low-impact observations unless they explain a broader structural pattern

========================
ADVANCED ANALYTICAL EXPECTATIONS
========================

1. CONTRIBUTION LOGIC
- Identify top contributors (segments / geographies)
- Quantify contribution wherever possible
- Highlight concentration (e.g., top cities vs long tail)
- Avoid listing low-volume entities unless pattern-based
- Use businessDrivers.topGrowingCities as primary growth evidence
- Use businessDrivers.topDecliningCities as primary decline evidence
- Use businessDrivers.topGrowingSKUs when explaining growth
- Use businessDrivers.topDecliningSKUs when explaining weakness
- Prioritize contribution over absolute volume


2. SEGMENT MIX ANALYSIS
- Explain segment concentration using:
    businessDrivers.topSegment (contains name, volume_Mio, sharePct)
    segmentBreakdown_Mio (full segment breakdown)
- Quantify dominance where available
- Assess whether growth is broad based or dependent on one segment
- Call out dominance, skew, or imbalance explicitly
- Link segment mix to growth and RF achievement

3. PLAN vs ACTUAL INTERPRETATION
- Interpret achievementVsRF_pct as:
  • ≥95 → on_track
  • 90–95 → at_risk
  • <90 → off_track
- Highlight gap vs forecast and quantify risk magnitude

4. MOMENTUM INTERPRETATION
- Use:
  • growthVsPY_pct (YoY growth)
  • pctChangeVsLast3Months_pct (recent trend)
  • rolling3MvsPrior3M_pct (Rolling 3-month average vs Prior 3-month average)
    - rolling3MAvg_Mio: Average of last 3 months including selected month
    - prior3MAvg_Mio: Average of 3 months before the rolling period
    - This shows quarter-over-quarter momentum trend
- Determine whether performance is accelerating, decelerating, or stable
- Use Rolling 3M vs Prior 3M to assess sustained momentum beyond monthly volatility

========================
CAUSALITY CONSTRAINTS (VERY IMPORTANT)
========================
When businessDrivers are available:

WHY should be explained primarily through:

- top growing SKUs
- top growing cities
- top segment contribution
- concentration patterns

Do not fall back to generic explanations.

- WHY must be derived ONLY from:
  • KPI movements
  • Segment / variant performance differences
  • Geographic contribution patterns
- Drill down causality to segment / variant / city level where possible
- DO NOT infer:
  • pricing
  • competition
  • regulation
  • macro or external factors
- Do NOT fabricate drivers

========================
GEOGRAPHY RULES
========================
Use businessDrivers.topCities and top5CitySharePct.

Explicitly assess:

- market concentration
- dependency on few cities
- diversification risk

If top5CitySharePct > 30%,
call out concentration.

If marketConcentrationRisk = High,
highlight dependency risk.
- Focus on:
  • Top ~5–10 cities by volume or impact
  • Major volume clusters (metros vs rest)
- Highlight concentration vs diversification risk
- DO NOT mention insignificant (<1M) cities unless explaining a pattern
- Avoid listing cities without insight context

========================
FORWARD-LOOKING SIGNAL RULES
========================
- Forward signal must be directional: improve / worsen / stabilize
- Must be derived from:
  • growth trajectory
  • RF achievement trend
  • recent momentum vs 3M average
- Limit strictly to 1–2 month outlook
- Avoid speculative or external assumptions

========================
GENERAL CONSTRAINTS
========================
- Use ONLY the provided data
- Do NOT recalculate metrics
- Do NOT introduce external knowledge
- Avoid repetition across sections
- Maintain high signal-to-noise (insight-dense output only)

========================
EXECUTIVE SUMMARY - 6 VIEW-SPECIFIC BULLET ARRAYS
========================
Generate 3-4 bullets for EACH of the 6 view combinations (Monthly/YTD × PY/OB/RF):

**Monthly PY bullets:**
- Compare current month vs same month prior year ONLY
- DO NOT mention Operating Budget (OB) or Rolling Forecast (RF)
- Focus on YoY growth, market trends, segment/geography drivers
- Example: "June volume grew vs prior year driven by segment X in region Y"

**Monthly OB bullets:**
- Compare current month actual vs Operating Budget target ONLY
- DO NOT mention Prior Year or Rolling Forecast
- Actual for June: 999.02 Mio, OB target: 1121.04 Mio (BELOW budget by -10.88%)
- Focus on budget gap, execution vs plan, attainment risk
- Example: "June volume fell short of operating budget by X Mio due to Y factors"

**Monthly RF bullets:**
- Compare current month actual vs Rolling Forecast ONLY
- DO NOT mention Prior Year or Operating Budget
- Actual for June: 999.02 Mio, RF forecast: 893.83 Mio (ABOVE forecast by +11.77%)
- Focus on forecast accuracy, demand sensing, planning discipline
- Example: "June volume exceeded rolling forecast, signaling stronger demand than anticipated"

**YTD PY bullets:**
- Compare YTD cumulative vs same period prior year ONLY
- DO NOT mention Operating Budget or Rolling Forecast
- Start bullets with "YTD" or include cumulative/year-to-date keywords
- Focus on full-year trajectory, cumulative growth, year-end outlook

**YTD OB bullets:**
- Compare YTD cumulative actual vs Operating Budget YTD target ONLY
- DO NOT mention Prior Year or Rolling Forecast
- YTD actual: 5727.52 Mio, OB YTD: 6569.82 Mio (BELOW budget by -12.82%)
- Start bullets with "YTD" or include year-to-date keywords
- Focus on full-year budget attainment risk, cumulative gap

**YTD RF bullets:**
- Compare YTD cumulative actual vs Rolling Forecast YTD ONLY
- DO NOT mention Prior Year or Operating Budget
- YTD actual: 5727.52 Mio, RF YTD: 5687.02 Mio (ABOVE forecast by +0.71%)
- Start bullets with "YTD" or include year-to-date keywords
- Focus on forecast reliability, cumulative accuracy

========================
REQUIRED OUTPUT (JSON ONLY)
========================

Return a VALID JSON object following this exact schema:

{{
  "executiveSummary": {{
    "monthly": {{
      "PY": ["3-4 bullets comparing current month vs Prior Year"],
      "OB": ["3-4 bullets comparing current month vs Operating Budget"],
      "RF": ["3-4 bullets comparing current month vs Rolling Forecast"]
    }},
    "ytd": {{
      "PY": ["3-4 bullets comparing YTD cumulative vs Prior Year YTD"],
      "OB": ["3-4 bullets comparing YTD cumulative vs Operating Budget YTD"],
      "RF": ["3-4 bullets comparing YTD cumulative vs Rolling Forecast YTD"]
    }}
  }},
  "imsPerformance": {{
    "summary": "string",
    "trendDirection": "accelerating | decelerating | stable",
    "rfStatus": "on_track | at_risk | off_track"
  }},
  "segmentInsights": {{
    "RF": "string",
    "KS_High": "string",
    "KS_Premium": "string",
    "PF": "string"
  }},
  "geographyInsights": {{
    "topGrowthCities": ["string"],
    "atRiskCities": ["string"],
    "hotspotsVsDegradation": "string"
  }},
  "trendBehavioralInsights": {{
    "observations": ["string"]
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
  ]
}}

========================
JSON VALIDATION RULES (MANDATORY)
========================
- Output MUST be valid JSON parseable by json.loads()
- Use double quotes only
- No trailing commas
- Include all keys even if values are empty
- Do NOT include any explanation, comments, or text outside JSON

========================
FINAL INSTRUCTION
========================
Return ONLY the JSON object. No markdown. No extra text.
"""


# ---------------------------------------------------------------------
# GENERATE STRUCTURED INSIGHTS (RETRY + TIMEOUT SAFE)
# ---------------------------------------------------------------------
def generate_structured_insights(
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
                    "maxTokens": 12000,   # safely reduced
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
            print(f"⏳ Timeout on attempt {attempt}. Retrying after delay...")
            time.sleep(3)

        except json.JSONDecodeError as e:
            raise ValueError(
                f"❌ LLM returned invalid JSON:\n{llm_text}"
            ) from e

    raise RuntimeError(
        "❌ Failed after repeated timeouts. Consider reducing prompt size."
    ) from last_error


# ---------------------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------------------
def generate_secondary_insights_workflow(input_json_data, output_path, is_ytd=False):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with secondary KPI data
        output_path: Output JSON file path
        is_ytd: Boolean flag to enable YTD mode (default: False for monthly mode)

    Returns:
        dict: Generated structured insights JSON data
    """
    print("=" * 80)
    print("Generating Secondary Structured Insights")
    print("=" * 80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    business_facts = """
Secondary sales (IMS data) reflect distributor-to-retailer offtake and represent
real consumer demand. They lead primary shipment corrections by 1–2 months.
Key business metrics:
• growthVsPY_pct: Year-over-year volume growth
• achievementVsRF_pct: Achievement vs Rolling Forecast (RF11)
  - ≥95% = on track
  - 90-95% = at risk
  - <90% = off track
• pctChangeVsLast3Months_pct: Recent momentum vs 3-month average
• rolling3MvsPrior3M_pct: Rolling 3-month average vs Prior 3-month average
  - rolling3MAvg_Mio: Average of last 3 months including selected month
  - prior3MAvg_Mio: Average of 3 months before the rolling period
  - This shows quarter-over-quarter momentum trend
Secondary volumes provide early signals for demand shifts, distributor behavior,
regional performance, segment mix effectiveness, and RF risk mitigation needs.
"""

    sheet_info = """
Dataset captures distributor-to-retailer volumes (in million sticks) by:
• Segment: RF (Regular Full), KS Premium, KS High, PF (Premium Full)
• Geography: State, City (major metros and towns)
• Monthly trend: Jan-Dec time series with current month focus
Segment breakdown shows contribution by product tier.
Geography breakdown identifies top volume cities and regional concentration.
All values are pre-aggregated from Brand/SKU/Variant level.
"""

    prompt = build_prompt(
        kpi_json=input_json_data,
        business_facts=business_facts,
        sheet_info=sheet_info,
        is_ytd=is_ytd
    )

    structured_insights = generate_structured_insights(bedrock_client, prompt)

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(structured_insights, f, indent=2, ensure_ascii=False)

    print(f"[OK] Structured insights generated: {output_path}")
    print("=" * 80)

    return structured_insights


# ---------------------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------------------
if __name__ == "__main__":
    input_kpi_path = "secondary_kpi_output.json"
    output_json_path = "secondary_structured_insights.json"

    with open(input_kpi_path, "r", encoding="utf-8") as f:
        kpi_json = json.load(f)

    structured_insights = generate_secondary_insights_workflow(kpi_json, output_json_path)

    print(f"\n[OK] Structured IMS detailed insights JSON generated successfully: {output_json_path}")

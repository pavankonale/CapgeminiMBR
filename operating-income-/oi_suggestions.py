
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
# LOAD OI KPI JSON
# ---------------------------------------------------------------------
def load_oi_kpi_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ---------------------------------------------------------
# GENERATE STRUCTURED INSIGHTS (6 VIEWS)
# ---------------------------------------------------------
def generate_oi_insights_llm(bedrock_client, kpi_data: dict, view_type: str, is_ytd: bool) -> list:
    """
    Generate view-specific insights for Operating Income.

    Returns: List of 3-4 detailed bullets with numbers for a specific view.
    """

    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})

    # Extract actual data values for context
    month_name = monthly.get('Month', 'Unknown')

    # Monthly values
    oi_actual_m = monthly.get('OI_Actual', 0)
    oi_py_m = monthly.get('OI_Previous_Year', 0)
    oi_ob_m = monthly.get('OI_OB', 0)
    oi_rf_m = monthly.get('OI_RF', 0)
    growth_py_m = monthly.get('Monthly_Growth_%', 0)
    growth_ob_m = monthly.get('Growth_%_vs_OB', 0)
    growth_rf_m = monthly.get('Growth_%_vs_RF', 0)

    # YTD values
    oi_actual_ytd = ytd.get('OI_Actual', 0)
    oi_py_ytd = ytd.get('OI_Previous_Year', 0)
    oi_ob_ytd = ytd.get('OI_OB', 0)
    oi_rf_ytd = ytd.get('OI_RF', 0)
    growth_py_ytd = ytd.get('Growth_%', 0)
    growth_ob_ytd = ytd.get('Growth_%_vs_OB', 0)
    growth_rf_ytd = ytd.get('Growth_%_vs_RF', 0)

    # Drivers
    oi_by_price_m = monthly.get('OI_by_Price', 0)
    oi_by_volume_m = monthly.get('OI_by_Volume', 0)
    oi_by_mix_m = monthly.get('OI_by_Mix', 0)
    oi_by_fx_m = monthly.get('OI_by_FX', 0)

    ytd_drivers = ytd.get('YTD_OI_Drivers', {})
    oi_by_price_ytd = ytd_drivers.get('Price', 0)
    oi_by_volume_ytd = ytd_drivers.get('Volume', 0)
    oi_by_mix_ytd = ytd_drivers.get('Mix', 0)
    oi_by_fx_ytd = ytd_drivers.get('FX', 0)

    # Build view-specific prompt
    if view_type == "PY":
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Operating Income performance vs Prior Year ONLY.

ACTUAL DATA:
- YTD Actual OI: {oi_actual_ytd:.2f} M
- YTD PY OI: {oi_py_ytd:.2f} M
- YTD Growth vs PY: {growth_py_ytd:+.2f}%
- YTD Drivers: Price {oi_by_price_ytd:.2f} M | Volume {oi_by_volume_ytd:.2f} M | Mix {oi_by_mix_ytd:.2f} M | FX {oi_by_fx_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual OI vs Prior Year YTD ONLY
- DO NOT mention Operating Budget or Rolling Forecast
- Focus on year-to-date growth trajectory, cumulative drivers, margin trends
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points
- Explain what's driving YTD YoY performance (price/volume/mix)

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Operating Income performance vs Prior Year ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual OI: {oi_actual_m:.2f} M
- PY OI: {oi_py_m:.2f} M
- Growth vs PY: {growth_py_m:+.2f}%
- Monthly Drivers: Price {oi_by_price_m:.2f} M | Volume {oi_by_volume_m:.2f} M | Mix {oi_by_mix_m:.2f} M | FX {oi_by_fx_m:.2f} M

INSTRUCTIONS:
- Compare current month actual OI vs Prior Year ONLY
- DO NOT mention Operating Budget or Rolling Forecast
- Focus on YoY growth drivers (price, volume, mix), margin trends
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points
- Explain what's driving the YoY change

Return JSON array: ["bullet 1", "bullet 2", "bullet 3"]
"""

    elif view_type == "OB":
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Operating Income performance vs Operating Budget ONLY.

ACTUAL DATA:
- YTD Actual OI: {oi_actual_ytd:.2f} M
- YTD OB Target: {oi_ob_ytd:.2f} M
- YTD Growth vs OB: {growth_ob_ytd:+.2f}%
- YTD Drivers: Price {oi_by_price_ytd:.2f} M | Volume {oi_by_volume_ytd:.2f} M | Mix {oi_by_mix_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual OI vs Operating Budget YTD ONLY
- DO NOT mention Prior Year or Rolling Forecast
- Focus on cumulative budget gap, full-year attainment risk, H2 implications
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Operating Income performance vs Operating Budget ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual OI: {oi_actual_m:.2f} M
- OB Target: {oi_ob_m:.2f} M
- Growth vs OB: {growth_ob_m:+.2f}%
- Monthly Drivers: Price {oi_by_price_m:.2f} M | Volume {oi_by_volume_m:.2f} M | Mix {oi_by_mix_m:.2f} M

INSTRUCTIONS:
- Compare current month actual OI vs Operating Budget ONLY
- DO NOT mention Prior Year or Rolling Forecast
- Focus on budget gap, execution vs plan, attainment risk
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["bullet 1", "bullet 2", "bullet 3"]
"""

    else:  # RF
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Operating Income performance vs Rolling Forecast ONLY.

ACTUAL DATA:
- YTD Actual OI: {oi_actual_ytd:.2f} M
- YTD RF Target: {oi_rf_ytd:.2f} M
- YTD Growth vs RF: {growth_rf_ytd:+.2f}%
- YTD Drivers: Price {oi_by_price_ytd:.2f} M | Volume {oi_by_volume_ytd:.2f} M | Mix {oi_by_mix_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual OI vs Rolling Forecast YTD ONLY
- DO NOT mention Prior Year or Operating Budget
- Focus on cumulative forecast accuracy, planning baseline, H2 calibration
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Operating Income performance vs Rolling Forecast ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual OI: {oi_actual_m:.2f} M
- RF Target: {oi_rf_m:.2f} M
- Growth vs RF: {growth_rf_m:+.2f}%
- Monthly Drivers: Price {oi_by_price_m:.2f} M | Volume {oi_by_volume_m:.2f} M | Mix {oi_by_mix_m:.2f} M

INSTRUCTIONS:
- Compare current month actual OI vs Rolling Forecast ONLY
- DO NOT mention Prior Year or Operating Budget
- Focus on forecast accuracy, planning discipline, demand sensing
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["bullet 1", "bullet 2", "bullet 3"]
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 1500, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()

    # Strip markdown code fences if present
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        bullets = json.loads(llm_text)
        if isinstance(bullets, list):
            return bullets
        else:
            return ["Operating Income performance data available."]
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse LLM response as JSON: {e}")
        return ["Operating Income performance data available."]


# ---------------------------------------------------------------------
# GENERATE RICH INSIGHT SECTIONS
# ---------------------------------------------------------------------
def generate_oi_performance(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate OI performance analysis covering summary, growth vs PY, achievement vs OB/RF.
    """
    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})

    prompt = f"""
Analyze Operating Income performance using the provided data:

MONTHLY DATA:
- Month: {monthly.get('Month', 'Unknown')}
- Actual OI: {monthly.get('OI_Actual', 0):.2f} M
- PY OI: {monthly.get('OI_Previous_Year', 0):.2f} M
- OB Target: {monthly.get('OI_OB', 0):.2f} M
- RF Target: {monthly.get('OI_RF', 0):.2f} M
- Growth vs PY: {monthly.get('Monthly_Growth_%', 0):+.2f}%
- Growth vs OB: {monthly.get('Growth_%_vs_OB', 0):+.2f}%
- Growth vs RF: {monthly.get('Growth_%_vs_RF', 0):+.2f}%

YTD DATA:
- Actual OI: {ytd.get('OI_Actual', 0):.2f} M
- PY OI: {ytd.get('OI_Previous_Year', 0):.2f} M
- OB Target: {ytd.get('OI_OB', 0):.2f} M
- RF Target: {ytd.get('OI_RF', 0):.2f} M
- Growth vs PY: {ytd.get('Growth_%', 0):+.2f}%
- Growth vs OB: {ytd.get('Growth_%_vs_OB', 0):+.2f}%
- Growth vs RF: {ytd.get('Growth_%_vs_RF', 0):+.2f}%

Generate insights covering:
1. Summary: Overall OI performance assessment (monthly and YTD context)
2. Growth vs PY: YoY performance drivers and trends
3. Achievement vs OB: Budget attainment status and gaps
4. Alignment vs RF: Forecast accuracy and planning implications

Return JSON:
{{
  "summary": "3-4 sentences on overall OI performance",
  "growthVsPY": "3-4 sentences on YoY growth analysis",
  "achievementVsOB": "3-4 sentences on OB attainment",
  "alignmentVsRF": "3-4 sentences on RF accuracy"
}}
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 2000, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError:
        return {"summary": "OI performance analysis available.", "growthVsPY": "YoY analysis available.",
                "achievementVsOB": "OB analysis available.", "alignmentVsRF": "RF analysis available."}


def generate_profitability_analysis(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate profitability analysis covering margin behavior and PVM impacts.
    """
    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_OI_Drivers', {})

    prompt = f"""
Analyze Operating Income profitability drivers:

MONTHLY DRIVERS:
- Price: {monthly.get('OI_by_Price', 0):.2f} M
- Volume: {monthly.get('OI_by_Volume', 0):.2f} M
- Mix: {monthly.get('OI_by_Mix', 0):.2f} M
- FX: {monthly.get('OI_by_FX', 0):.2f} M

YTD DRIVERS:
- Price: {ytd_drivers.get('Price', 0):.2f} M
- Volume: {ytd_drivers.get('Volume', 0):.2f} M
- Mix: {ytd_drivers.get('Mix', 0):.2f} M
- FX: {ytd_drivers.get('FX', 0):.2f} M

Generate insights covering:
1. Margin behavior: OI% trends, compression/expansion drivers
2. Volume impact: Scale leverage and contribution analysis
3. Price impact: Pricing realization and quality
4. Mix impact: Portfolio composition effects on profitability
5. Commercial investment impact: Trade spend and promotional effects (if data available)
6. G&A impact: Overhead cost trends (if data available)

Return JSON:
{{
  "marginBehavior": "3-4 sentences on margin trends",
  "volumeImpact": "3-4 sentences on volume contribution",
  "priceImpact": "3-4 sentences on price realization",
  "mixImpact": "3-4 sentences on mix effects",
  "commercialInvestmentImpact": "2-3 sentences on CI effects or 'No data available'",
  "gAndAImpact": "2-3 sentences on G&A trends or 'No data available'"
}}
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 2500, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError:
        return {"marginBehavior": "Margin analysis available.", "volumeImpact": "Volume analysis available.",
                "priceImpact": "Price analysis available.", "mixImpact": "Mix analysis available.",
                "commercialInvestmentImpact": "No data available.", "gAndAImpact": "No data available."}


def generate_variance_drivers(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate variance driver analysis covering key upsides, structural drags, one-off vs structural.
    """
    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_OI_Drivers', {})

    prompt = f"""
Analyze Operating Income variance drivers:

MONTHLY:
- OI Actual: {monthly.get('OI_Actual', 0):.2f} M
- OI PY: {monthly.get('OI_Previous_Year', 0):.2f} M
- OI OB: {monthly.get('OI_OB', 0):.2f} M
- Monthly Drivers: Price {monthly.get('OI_by_Price', 0):.2f}M, Volume {monthly.get('OI_by_Volume', 0):.2f}M, Mix {monthly.get('OI_by_Mix', 0):.2f}M, FX {monthly.get('OI_by_FX', 0):.2f}M

YTD:
- OI Actual: {ytd.get('OI_Actual', 0):.2f} M
- OI PY: {ytd.get('OI_Previous_Year', 0):.2f} M
- OI OB: {ytd.get('OI_OB', 0):.2f} M
- YTD Drivers: Price {ytd_drivers.get('Price', 0):.2f}M, Volume {ytd_drivers.get('Volume', 0):.2f}M, Mix {ytd_drivers.get('Mix', 0):.2f}M, FX {ytd_drivers.get('FX', 0):.2f}M

Generate insights covering:
1. Key upsides: Primary positive variance drivers
2. Structural drags: Persistent negative drivers
3. One-off vs structural: Distinguish between temporary and persistent variances

Return JSON:
{{
  "keyUpsides": "3-4 sentences on positive drivers",
  "structuralDrags": "3-4 sentences on persistent headwinds",
  "oneOffVsStructural": "3-4 sentences distinguishing temporary vs persistent variances"
}}
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 2000, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError:
        return {"keyUpsides": "Upside analysis available.", "structuralDrags": "Drag analysis available.",
                "oneOffVsStructural": "Variance classification available."}


def generate_monthly_momentum(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate monthly momentum analysis covering latest month, short-term signal, volatility.
    """
    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})

    prompt = f"""
Analyze Operating Income monthly momentum:

LATEST MONTH ({monthly.get('Month', 'Unknown')}):
- Actual: {monthly.get('OI_Actual', 0):.2f} M
- PY: {monthly.get('OI_Previous_Year', 0):.2f} M
- Growth vs PY: {monthly.get('Monthly_Growth_%', 0):+.2f}%
- Drivers: Price {monthly.get('OI_by_Price', 0):.2f}M, Volume {monthly.get('OI_by_Volume', 0):.2f}M, Mix {monthly.get('OI_by_Mix', 0):.2f}M

YTD CONTEXT:
- YTD Actual: {ytd.get('OI_Actual', 0):.2f} M
- YTD Growth: {ytd.get('Growth_%', 0):+.2f}%

Generate insights covering:
1. Latest month: Current month performance assessment and key drivers
2. Short-term signal: Forward indicators for next 1-2 months
3. Volatility read: Pattern analysis and trend assessment

Return JSON:
{{
  "latestMonth": "3-4 sentences on current month performance",
  "shortTermSignal": "3-4 sentences on forward-looking indicators",
  "volatilityRead": "3-4 sentences on pattern and volatility assessment"
}}
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 2000, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError:
        return {"latestMonth": "Current month analysis available.", "shortTermSignal": "Forward signal available.",
                "volatilityRead": "Volatility analysis available."}


def generate_forward_looking_risks(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate forward-looking risk analysis covering sustainability, cost risk, intervention areas.
    """
    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_OI_Drivers', {})

    prompt = f"""
Analyze Operating Income forward-looking risks:

CURRENT PERFORMANCE:
- YTD OI: {ytd.get('OI_Actual', 0):.2f} M (Growth: {ytd.get('Growth_%', 0):+.2f}%)
- YTD vs OB: {ytd.get('Growth_%_vs_OB', 0):+.2f}%
- Latest Month: {monthly.get('OI_Actual', 0):.2f} M (Growth: {monthly.get('Monthly_Growth_%', 0):+.2f}%)

YTD DRIVERS:
- Price: {ytd_drivers.get('Price', 0):.2f} M
- Volume: {ytd_drivers.get('Volume', 0):.2f} M
- Mix: {ytd_drivers.get('Mix', 0):.2f} M
- FX: {ytd_drivers.get('FX', 0):.2f} M

Generate insights covering:
1. Sustainability: Can current trajectory continue? Key risks to H2
2. Cost risk: Emerging cost pressures or control issues
3. Intervention areas: Priority actions needed to address risks

Return JSON:
{{
  "sustainability": "3-4 sentences on trajectory sustainability and H2 risks",
  "costRisk": "3-4 sentences on cost pressures and control",
  "interventionAreas": "3-4 sentences on priority corrective actions"
}}
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 2000, "temperature": 0.2}
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError:
        return {"sustainability": "Sustainability analysis available.", "costRisk": "Cost risk analysis available.",
                "interventionAreas": "Intervention recommendations available."}


# ---------------------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------------------
def generate_oi_suggestions_workflow(input_json_data, output_path):
    """
    Generate Operating Income structured insights JSON with 6 view-specific arrays.

    Args:
        input_json_data: Dictionary with OI KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated structured insights JSON data
    """
    print("="*80)
    print("GENERATING OI STRUCTURED INSIGHTS (ALL 6 VIEWS)")
    print("="*80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Generate all 6 view-specific insight arrays
    print("[INFO] Generating Monthly PY insights...")
    monthly_py = generate_oi_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=False)

    print("[INFO] Generating Monthly OB insights...")
    monthly_ob = generate_oi_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=False)

    print("[INFO] Generating Monthly RF insights...")
    monthly_rf = generate_oi_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=False)

    print("[INFO] Generating YTD PY insights...")
    ytd_py = generate_oi_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=True)

    print("[INFO] Generating YTD OB insights...")
    ytd_ob = generate_oi_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=True)

    print("[INFO] Generating YTD RF insights...")
    ytd_rf = generate_oi_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=True)

    print("[INFO] Generating OI performance insights...")
    oi_performance = generate_oi_performance(bedrock_client, input_json_data)

    print("[INFO] Generating profitability analysis...")
    profitability_analysis = generate_profitability_analysis(bedrock_client, input_json_data)

    print("[INFO] Generating variance drivers...")
    variance_drivers = generate_variance_drivers(bedrock_client, input_json_data)

    print("[INFO] Generating monthly momentum...")
    monthly_momentum = generate_monthly_momentum(bedrock_client, input_json_data)

    print("[INFO] Generating forward-looking risks...")
    forward_looking_risks = generate_forward_looking_risks(bedrock_client, input_json_data)

    # Build structured output
    output = {
        "executiveSummary": {
            "monthly": {
                "PY": monthly_py,
                "OB": monthly_ob,
                "RF": monthly_rf
            },
            "ytd": {
                "PY": ytd_py,
                "OB": ytd_ob,
                "RF": ytd_rf
            }
        },
        "oiPerformance": oi_performance,
        "profitabilityAnalysis": profitability_analysis,
        "varianceDrivers": variance_drivers,
        "monthlyMomentum": monthly_momentum,
        "forwardLookingRisks": forward_looking_risks
    }

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"[OK] OI structured insights (6 views) generated: {output_path}")
    print("="*80)

    return output


# ---------------------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------------------
if __name__ == "__main__":

    input_path = "oi_kpi_output.json"
    output_path = "operating_income_insights.json"

    with open(input_path, "r", encoding="utf-8") as f:
        kpi_data = json.load(f)

    result = generate_oi_suggestions_workflow(kpi_data, output_path)

    print(f"\n[OK] Insights generated: {output_path}")

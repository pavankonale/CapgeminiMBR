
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
# LOAD NOR KPI JSON
# ---------------------------------------------------------------------
def load_nor_kpi_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ---------------------------------------------------------
# GENERATE STRUCTURED INSIGHTS (6 VIEWS)
# ---------------------------------------------------------
def generate_nor_insights_llm(bedrock_client, kpi_data: dict, view_type: str, is_ytd: bool) -> list:
    """
    Generate view-specific insights for Net Revenue.

    Returns: List of 3-4 detailed bullets with numbers for a specific view.
    """

    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})

    # Extract actual data values for context
    month_name = monthly.get('Month', 'Unknown')

    # Monthly values
    nor_actual_m = monthly.get('NOR_Actual', 0)
    nor_py_m = monthly.get('NOR_Previous_Year', 0)
    nor_ob_m = monthly.get('NOR_OB', 0)
    nor_rf_m = monthly.get('NOR_RF', 0)
    growth_py_m = monthly.get('Monthly_Growth_%', 0)
    growth_ob_m = monthly.get('Growth_%_vs_OB', 0)
    growth_rf_m = monthly.get('Growth_%_vs_RF', 0)

    # YTD values
    nor_actual_ytd = ytd.get('NOR_Actual', 0)
    nor_py_ytd = ytd.get('NOR_Previous_Year', 0)
    nor_ob_ytd = ytd.get('NOR_OB', 0)
    nor_rf_ytd = ytd.get('NOR_RF', 0)
    growth_py_ytd = ytd.get('Growth_%', 0)
    growth_ob_ytd = ytd.get('Growth_%_vs_OB', 0)
    growth_rf_ytd = ytd.get('Growth_%_vs_RF', 0)

    # Drivers
    nor_by_price_m = monthly.get('NOR_by_Price', 0)
    nor_by_volume_m = monthly.get('NOR_by_Volume', 0)
    nor_by_mix_m = monthly.get('NOR_by_Mix', 0)
    nor_by_fx_m = monthly.get('NOR_by_FX', 0)

    ytd_drivers = ytd.get('YTD_NOR_Drivers', {})
    nor_by_price_ytd = ytd_drivers.get('Price', 0)
    nor_by_volume_ytd = ytd_drivers.get('Volume', 0)
    nor_by_mix_ytd = ytd_drivers.get('Mix', 0)
    nor_by_fx_ytd = ytd_drivers.get('FX', 0)

    # Build view-specific prompt
    if view_type == "PY":
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Net Revenue performance vs Prior Year ONLY.

ACTUAL DATA:
- YTD Actual NOR: {nor_actual_ytd:.2f} M
- YTD PY NOR: {nor_py_ytd:.2f} M
- YTD Growth vs PY: {growth_py_ytd:+.2f}%
- YTD Drivers: Price {nor_by_price_ytd:.2f} M | Volume {nor_by_volume_ytd:.2f} M | Mix {nor_by_mix_ytd:.2f} M | FX {nor_by_fx_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual NOR vs Prior Year YTD ONLY
- DO NOT mention Operating Budget or Rolling Forecast
- Focus on year-to-date growth trajectory, cumulative drivers, value realization trends
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points
- Explain what's driving YTD YoY performance (price/volume/mix/fx)

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Net Revenue performance vs Prior Year ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual NOR: {nor_actual_m:.2f} M
- PY NOR: {nor_py_m:.2f} M
- Growth vs PY: {growth_py_m:+.2f}%
- Monthly Drivers: Price {nor_by_price_m:.2f} M | Volume {nor_by_volume_m:.2f} M | Mix {nor_by_mix_m:.2f} M | FX {nor_by_fx_m:.2f} M

INSTRUCTIONS:
- Compare current month actual NOR vs Prior Year ONLY
- DO NOT mention Operating Budget or Rolling Forecast
- Focus on YoY growth drivers (price, volume, mix, fx), value realization trends
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points
- Explain what's driving the YoY change

Return JSON array: ["bullet 1", "bullet 2", "bullet 3"]
"""

    elif view_type == "OB":
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Net Revenue performance vs Operating Budget ONLY.

ACTUAL DATA:
- YTD Actual NOR: {nor_actual_ytd:.2f} M
- YTD OB Target: {nor_ob_ytd:.2f} M
- YTD Growth vs OB: {growth_ob_ytd:+.2f}%
- YTD Drivers: Price {nor_by_price_ytd:.2f} M | Volume {nor_by_volume_ytd:.2f} M | Mix {nor_by_mix_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual NOR vs Operating Budget YTD ONLY
- DO NOT mention Prior Year or Rolling Forecast
- Focus on cumulative budget gap, full-year attainment risk, H2 implications
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Net Revenue performance vs Operating Budget ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual NOR: {nor_actual_m:.2f} M
- OB Target: {nor_ob_m:.2f} M
- Growth vs OB: {growth_ob_m:+.2f}%
- Monthly Drivers: Price {nor_by_price_m:.2f} M | Volume {nor_by_volume_m:.2f} M | Mix {nor_by_mix_m:.2f} M

INSTRUCTIONS:
- Compare current month actual NOR vs Operating Budget ONLY
- DO NOT mention Prior Year or Rolling Forecast
- Focus on budget gap, execution vs plan, attainment risk
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["bullet 1", "bullet 2", "bullet 3"]
"""

    else:  # RF
        if is_ytd:
            prompt = f"""
Generate 3-4 detailed bullets analyzing YTD Net Revenue performance vs Rolling Forecast ONLY.

ACTUAL DATA:
- YTD Actual NOR: {nor_actual_ytd:.2f} M
- YTD RF Target: {nor_rf_ytd:.2f} M
- YTD Growth vs RF: {growth_rf_ytd:+.2f}%
- YTD Drivers: Price {nor_by_price_ytd:.2f} M | Volume {nor_by_volume_ytd:.2f} M | Mix {nor_by_mix_ytd:.2f} M

INSTRUCTIONS:
- Start every bullet with "YTD" or use cumulative language
- Compare YTD cumulative actual NOR vs Rolling Forecast YTD ONLY
- DO NOT mention Prior Year or Operating Budget
- Focus on cumulative forecast accuracy, planning baseline, H2 calibration
- Include actual numbers and percentages in bullets
- Each bullet 20-40 words with specific data points

Return JSON array: ["YTD bullet 1", "YTD bullet 2", "YTD bullet 3"]
"""
        else:
            prompt = f"""
Generate 3-4 detailed bullets analyzing Monthly Net Revenue performance vs Rolling Forecast ONLY.

ACTUAL DATA:
- Month: {month_name}
- Actual NOR: {nor_actual_m:.2f} M
- RF Target: {nor_rf_m:.2f} M
- Growth vs RF: {growth_rf_m:+.2f}%
- Monthly Drivers: Price {nor_by_price_m:.2f} M | Volume {nor_by_volume_m:.2f} M | Mix {nor_by_mix_m:.2f} M

INSTRUCTIONS:
- Compare current month actual NOR vs Rolling Forecast ONLY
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
            return ["Net Revenue performance data available."]
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse LLM response as JSON: {e}")
        return ["Net Revenue performance data available."]


# ---------------------------------------------------------------------
# GENERATE RICH INSIGHT SECTIONS
# ---------------------------------------------------------------------
def generate_topline_performance(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate topline performance analysis covering summary, growth vs PY, achievement vs OB/RF.
    """
    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})

    prompt = f"""
Analyze Net Revenue topline performance using the provided data:

MONTHLY DATA:
- Month: {monthly.get('Month', 'Unknown')}
- Actual NOR: {monthly.get('NOR_Actual', 0):.2f} M
- PY NOR: {monthly.get('NOR_Previous_Year', 0):.2f} M
- OB Target: {monthly.get('NOR_OB', 0):.2f} M
- RF Target: {monthly.get('NOR_RF', 0):.2f} M
- Growth vs PY: {monthly.get('Monthly_Growth_%', 0):+.2f}%
- Growth vs OB: {monthly.get('Growth_%_vs_OB', 0):+.2f}%
- Growth vs RF: {monthly.get('Growth_%_vs_RF', 0):+.2f}%

YTD DATA:
- Actual NOR: {ytd.get('NOR_Actual', 0):.2f} M
- PY NOR: {ytd.get('NOR_Previous_Year', 0):.2f} M
- OB Target: {ytd.get('NOR_OB', 0):.2f} M
- RF Target: {ytd.get('NOR_RF', 0):.2f} M
- Growth vs PY: {ytd.get('Growth_%', 0):+.2f}%
- Growth vs OB: {ytd.get('Growth_%_vs_OB', 0):+.2f}%
- Growth vs RF: {ytd.get('Growth_%_vs_RF', 0):+.2f}%

Generate insights covering:
1. Summary: Overall NOR topline performance assessment
2. Growth vs PY: YoY performance drivers and trends
3. Achievement vs OB: Budget attainment status and gaps
4. Alignment vs RF: Forecast accuracy and planning implications

Return JSON:
{{
  "summary": "3-4 sentences on overall topline performance",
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
        return {"summary": "Topline performance analysis available.", "growthVsPY": "YoY analysis available.",
                "achievementVsOB": "OB analysis available.", "alignmentVsRF": "RF analysis available."}


def generate_quality_of_growth(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate quality of growth analysis covering volume, price, mix, sales allowance, NOR per '000s.
    """
    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_NOR_Drivers', {})

    prompt = f"""
Analyze Net Revenue quality of growth:

MONTHLY DRIVERS:
- Price: {monthly.get('NOR_by_Price', 0):.2f} M
- Volume: {monthly.get('NOR_by_Volume', 0):.2f} M
- Mix: {monthly.get('NOR_by_Mix', 0):.2f} M
- FX: {monthly.get('NOR_by_FX', 0):.2f} M

YTD DRIVERS:
- Price: {ytd_drivers.get('Price', 0):.2f} M
- Volume: {ytd_drivers.get('Volume', 0):.2f} M
- Mix: {ytd_drivers.get('Mix', 0):.2f} M
- FX: {ytd_drivers.get('FX', 0):.2f} M

Generate insights covering:
1. Volume: Volume contribution and scale dynamics
2. Price: Pricing realization and quality
3. Mix: Portfolio composition effects
4. Sales Allowance Impact: Trade investment effects on net realization
5. NOR per '000s: Unit economics and value per unit trends

Return JSON:
{{
  "volume": "3-4 sentences on volume contribution",
  "price": "3-4 sentences on price realization",
  "mix": "3-4 sentences on mix effects",
  "salesAllowanceImpact": "3-4 sentences on trade investment impact",
  "norPer000s": "3-4 sentences on unit economics"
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
        return {"volume": "Volume analysis available.", "price": "Price analysis available.",
                "mix": "Mix analysis available.", "salesAllowanceImpact": "SA analysis available.",
                "norPer000s": "Unit economics available."}


def generate_variance_drivers(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate variance driver analysis covering real vs FX, key upsides, structural drags.
    """
    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_NOR_Drivers', {})

    prompt = f"""
Analyze Net Revenue variance drivers:

MONTHLY:
- NOR Actual: {monthly.get('NOR_Actual', 0):.2f} M
- NOR PY: {monthly.get('NOR_Previous_Year', 0):.2f} M
- NOR OB: {monthly.get('NOR_OB', 0):.2f} M
- Monthly Drivers: Price {monthly.get('NOR_by_Price', 0):.2f}M, Volume {monthly.get('NOR_by_Volume', 0):.2f}M, Mix {monthly.get('NOR_by_Mix', 0):.2f}M, FX {monthly.get('NOR_by_FX', 0):.2f}M

YTD:
- NOR Actual: {ytd.get('NOR_Actual', 0):.2f} M
- NOR PY: {ytd.get('NOR_Previous_Year', 0):.2f} M
- NOR OB: {ytd.get('NOR_OB', 0):.2f} M
- YTD Drivers: Price {ytd_drivers.get('Price', 0):.2f}M, Volume {ytd_drivers.get('Volume', 0):.2f}M, Mix {ytd_drivers.get('Mix', 0):.2f}M, FX {ytd_drivers.get('FX', 0):.2f}M

Generate insights covering:
1. Real vs FX: Separate FX impact from underlying real performance
2. Key upsides: Primary positive variance drivers
3. Structural drags: Persistent negative drivers

Return JSON:
{{
  "realVsFx": "3-4 sentences separating FX from real performance",
  "keyUpsides": "3-4 sentences on positive drivers",
  "structuralDrags": "3-4 sentences on persistent headwinds"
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
        return {"realVsFx": "FX analysis available.", "keyUpsides": "Upside analysis available.",
                "structuralDrags": "Drag analysis available."}


def generate_monthly_momentum(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate monthly momentum analysis covering latest month, short-term signal, volatility.
    """
    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})

    prompt = f"""
Analyze Net Revenue monthly momentum:

LATEST MONTH ({monthly.get('Month', 'Unknown')}):
- Actual: {monthly.get('NOR_Actual', 0):.2f} M
- PY: {monthly.get('NOR_Previous_Year', 0):.2f} M
- Growth vs PY: {monthly.get('Monthly_Growth_%', 0):+.2f}%
- Drivers: Price {monthly.get('NOR_by_Price', 0):.2f}M, Volume {monthly.get('NOR_by_Volume', 0):.2f}M, Mix {monthly.get('NOR_by_Mix', 0):.2f}M

YTD CONTEXT:
- YTD Actual: {ytd.get('NOR_Actual', 0):.2f} M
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
    Generate forward-looking risk analysis covering sustainability, margin risk, intervention areas.
    """
    nor_data = kpi_data.get('NOR Abs and Growth', kpi_data.get('NOR (Net Operating Revenue)', {}))
    monthly = nor_data.get('Monthly', {})
    ytd = nor_data.get('YTD', {})
    ytd_drivers = ytd.get('YTD_NOR_Drivers', {})

    prompt = f"""
Analyze Net Revenue forward-looking risks:

CURRENT PERFORMANCE:
- YTD NOR: {ytd.get('NOR_Actual', 0):.2f} M (Growth: {ytd.get('Growth_%', 0):+.2f}%)
- YTD vs OB: {ytd.get('Growth_%_vs_OB', 0):+.2f}%
- Latest Month: {monthly.get('NOR_Actual', 0):.2f} M (Growth: {monthly.get('Monthly_Growth_%', 0):+.2f}%)

YTD DRIVERS:
- Price: {ytd_drivers.get('Price', 0):.2f} M
- Volume: {ytd_drivers.get('Volume', 0):.2f} M
- Mix: {ytd_drivers.get('Mix', 0):.2f} M
- FX: {ytd_drivers.get('FX', 0):.2f} M

Generate insights covering:
1. Sustainability: Can current trajectory continue? Key risks to H2
2. Margin risk: Value realization and quality concerns
3. Intervention areas: Priority actions needed to address risks

Return JSON:
{{
  "sustainability": "3-4 sentences on trajectory sustainability and H2 risks",
  "marginRisk": "3-4 sentences on value realization risks",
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
        return {"sustainability": "Sustainability analysis available.", "marginRisk": "Margin risk analysis available.",
                "interventionAreas": "Intervention recommendations available."}


# ---------------------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------------------
def generate_nor_insights_workflow(input_json_data, output_path):
    """
    Generate Net Revenue structured insights JSON with 6 view-specific arrays.

    Args:
        input_json_data: Dictionary with NOR KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated structured insights JSON data
    """
    print("="*80)
    print("GENERATING NOR STRUCTURED INSIGHTS (ALL 6 VIEWS)")
    print("="*80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Generate all 6 view-specific insight arrays
    print("[INFO] Generating Monthly PY insights...")
    monthly_py = generate_nor_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=False)

    print("[INFO] Generating Monthly OB insights...")
    monthly_ob = generate_nor_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=False)

    print("[INFO] Generating Monthly RF insights...")
    monthly_rf = generate_nor_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=False)

    print("[INFO] Generating YTD PY insights...")
    ytd_py = generate_nor_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=True)

    print("[INFO] Generating YTD OB insights...")
    ytd_ob = generate_nor_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=True)

    print("[INFO] Generating YTD RF insights...")
    ytd_rf = generate_nor_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=True)

    print("[INFO] Generating topline performance...")
    topline_performance = generate_topline_performance(bedrock_client, input_json_data)

    print("[INFO] Generating quality of growth...")
    quality_of_growth = generate_quality_of_growth(bedrock_client, input_json_data)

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
        "toplinePerformance": topline_performance,
        "qualityOfGrowth": quality_of_growth,
        "varianceDrivers": variance_drivers,
        "monthlyMomentum": monthly_momentum,
        "forwardLookingRisks": forward_looking_risks
    }

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"[OK] NOR structured insights (6 views) generated: {output_path}")
    print("="*80)

    return output


# ---------------------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------------------
if __name__ == "__main__":

    input_path = "nor_kpis_outputv1.json"
    output_path = "nor_structured_insights.json"

    with open(input_path, "r", encoding="utf-8") as f:
        kpi_data = json.load(f)

    result = generate_nor_insights_workflow(kpi_data, output_path)

    print(f"\n[OK] Insights generated: {output_path}")

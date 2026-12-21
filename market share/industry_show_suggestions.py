
import json
import os
import warnings
from typing import Dict, Any
import boto3
from botocore.config import Config
from botocore.exceptions import ReadTimeoutError, ClientError

warnings.filterwarnings("ignore")

# ============================================================
# BEDROCK CONFIGURATION
# ============================================================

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
        retries={"max_attempts": 2, "mode": "adaptive"}
    )

    return boto3.client(
        service_name="bedrock-runtime",
        region_name=bedrock_region,
        endpoint_url=bedrock_endpoint,
        verify=False,
        config=bedrock_config
    )

MODEL_ID = os.environ.get("MODEL_ID", "bedrock/us.anthropic.claude-sonnet-4-6")

# ============================================================
# LOAD KPI DATA
# ============================================================

def load_industry_kpi_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ============================================================
# REQUIRED OUTPUT SCHEMA
# ============================================================

REQUIRED_SCHEMA_KEYS = {
    "executiveSummary",
    "industryOverview",
    "marketShareAnalysis",
    "priceTierStructure",
    "mixEvolutionInsights",
    "competitiveSubstitution",
    "brandLevelDynamics",
    "forwardSignals",
    "strategicImplications"
}

# ============================================================
# SCHEMA VALIDATION
# ============================================================

def validate_output_schema(output: Dict[str, Any]) -> None:
    if not isinstance(output, dict):
        raise ValueError("Output is not a JSON object")

    missing = REQUIRED_SCHEMA_KEYS - output.keys()
    extra = output.keys() - REQUIRED_SCHEMA_KEYS

    if missing:
        raise ValueError(f"Missing keys: {missing}")
    if extra:
        raise ValueError(f"Unexpected keys: {extra}")

# ============================================================
# SAFE JSON EXTRACTION (CRITICAL FIX)
# ============================================================

def extract_json_from_text(text: str) -> Dict[str, Any]:
    if not text or not text.strip():
        raise ValueError("Model returned empty response")

    text = text.strip()

    # Fast path
    if text.startswith("{") and text.endswith("}"):
        return json.loads(text)

    # Extract embedded JSON
    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or end <= start:
        raise ValueError("No JSON object found in model output")

    return json.loads(text[start:end + 1])

# ============================================================
# BUILD HARD-LOCKED PROMPT
# ============================================================

def build_prompt(kpi_json: Dict[str, Any], business_facts: str, sheet_info: str, is_ytd: bool = False) -> str:
    # Use only the is_ytd parameter, do NOT auto-detect from data
    ytd_mode = is_ytd

    mode_instruction = """
========================
YTD MODE (YEAR-TO-DATE ANALYSIS)
========================
YOU ARE ANALYZING **YTD (YEAR-TO-DATE)** MARKET SHARE PERFORMANCE.

CRITICAL YTD REQUIREMENT:
- ALL executiveSummary bullets MUST start with "YTD" or contain YTD-related keywords
- Keywords: year-to-date, cumulative, YoY, full year, year-end
- Focus on cumulative performance from January to current month
- Compare against same YTD period in prior year
- Assess full-year trajectory and year-end outlook

YTD-SPECIFIC ANALYTICAL FOCUS:
- YTD market share gains/losses (cumulative pp changes vs same YTD period PY)
- Year-to-date momentum and sustainability
- Full-year forecast implications based on YTD trends
- YTD segment mix evolution
- Cumulative competitive positioning changes
""" if ytd_mode else """
========================
MONTHLY MODE (CURRENT MONTH ANALYSIS)
========================
YOU ARE ANALYZING **CURRENT MONTH** MARKET SHARE PERFORMANCE.

CRITICAL MONTHLY REQUIREMENT:
- Focus on CURRENT MONTH performance only
- Do NOT mention YTD, year-to-date, or cumulative metrics
- Compare current month vs same month prior year
- Analyze month-over-month changes
- Assess recent monthly trends
"""

    return f"""
You are a Senior Tobacco Industry Competitive Strategy Analyst specializing in market share dynamics.

{mode_instruction}

========================
CRITICAL INSTRUCTION (MANDATORY)
========================
YOU MUST GENERATE INSIGHTS USING **ONLY** THE PROVIDED DATA BELOW.
DO NOT invent player names, brand names, or fabricate any numbers.
ONLY use the actual players, segments, and numeric values from the PRE-COMPUTED INDUSTRY DATA section.

The data contains:
- Actual TMO players: ITC, GPI, PMI, VST (use ONLY these names)
- Actual segments with price tiers (e.g., "RF HIGH - INR 10", "KS PREMIUM - INR 17")
- Actual market share percentages, volumes, and growth rates
- Monthly trends with real data points

DO NOT CREATE:
- Fictional brand names (e.g., "Challenger Alpha", "Legacy Leader")
- Made-up metrics or percentages
- Generic market analysis
- Any data not present in the JSON below

========================
BUSINESS FACTS
========================
{business_facts}

========================
SHEET INFORMATION
========================
{sheet_info}

========================
PRE-COMPUTED INDUSTRY DATA (YOUR ONLY DATA SOURCE)
========================
{json.dumps(kpi_json, indent=2)}

========================
ANALYTICAL REQUIREMENTS
========================
For every insight, explicitly address:
• WHAT happened (quantified with actual market share % and percentage point changes from the data above)
• WHY it happened (ONLY data-backed signals from volume, segment mix, player dynamics in the data above)
• SO WHAT (clear competitive implication)
• WHAT NEXT (1–2 month forward signal based on trends in the data above)

========================
INSIGHT QUALITY RULES
========================
- DO NOT provide generic analysis or commentary
- Every statement MUST include a data signal (market share %, pp change, volume growth, segment contribution)
- Focus explicitly on MARKET SHARE MOVEMENTS and always display actual percentage values + pp changes
- Drill down to Player / Segment / Format / Price Tier level wherever possible
- Avoid vague phrases such as "strong performance", "competitive pressure", "market dynamics"
- If no clear driver is visible, explicitly state: "no clear driver observed in available data"
- Wherever possible, include exact numbers (MS %, pp change, volume Mio, segment share %)

✅ PRIORITIZATION (MANDATORY)
- Prioritize insights based on COMPETITIVE IMPACT in the following order:
  1. PMI market share movement (current vs previous month, vs same month PY - pp changes)
  2. Competitor share shifts (which players gaining/losing, threat level assessment)
  3. Segment mix dynamics (which segments driving share changes - RF, KS Premium, KS High, etc.)
  4. Format/Price tier shifts (premiumization vs downtrading signals)

- Insights MUST focus on high-impact players and segments first (PMI, ITC, GPI as top 3)
- If multiple insights are possible, select only those impacting the largest share movements
- Avoid low-impact observations unless they explain a broader structural pattern

========================
ADVANCED ANALYTICAL EXPECTATIONS
========================

1. MARKET SHARE MOVEMENT ANALYSIS
- Always quantify in percentage points (pp), not percentage change
  Example: Share moving from 10.5% to 12.3% = +1.8 pp gain (NOT +17.1% growth)
- Compare current month vs previous month (MoM movement)
- Compare current month vs same month last year (YoY movement)
- Assess 3-month trend to determine momentum (accelerating/stable/decelerating)
- Use Rolling 3M vs Prior 3M to assess quarter-over-quarter market share momentum:
  • rolling3MAvg_ms_pp: Average market share for last 3 months including selected month
  • prior3MAvg_ms_pp: Average market share for 3 months before the rolling period
  • rolling3MvsPrior3M_ms_pp: Percentage point difference (NOT percentage change)
    Shows sustained market share trend beyond monthly volatility
- Flag any player with >0.5 pp monthly movement as significant

2. PLAYER DYNAMICS INTERPRETATION
- PMI Performance: Current share, MoM change, YoY change, momentum, key drivers
- Competitor Movements: For each major player (ITC, GPI, VST), quantify share shifts and threat level
  • Threat level HIGH: Player gaining >1 pp YoY or >0.5 pp MoM at PMI's expense
  • Threat level MEDIUM: Player stable or gaining modestly (<0.5 pp MoM)
  • Threat level LOW: Player losing share
- Explain WHY players are gaining/losing (segment strength, format shifts, price tier performance)

3. SEGMENT MIX CONTRIBUTION
- Identify which segments (RF, KS Premium, KS High, PF, etc.) are driving PMI share gains/losses
- Quantify segment contribution to total volume and share
- Flag if PMI is strong in declining segments or weak in growing segments
- Assess segment mix quality (premiumization vs mass-market dependency)

4. FORMAT AND PRICE TIER ANALYSIS
- Track format shifts (Regular Full vs King Size, Capsule vs Non-Capsule)
- Assess price tier movements using "PMI – Price Category GSPR"
- Flag premiumization trends (growth in Premium tiers) or downtrading signals (growth in Value tiers)
- Explain how format/tier shifts impact competitive positioning

========================
DATA USAGE CONSTRAINTS (CRITICAL - NON-NEGOTIABLE)
========================
✅ YOU MUST USE ONLY:
  • Actual TMO player names from playerKPIs section: ITC, GPI, PMI, VST
  • Actual market share values: currentMonthMarketShare_pct, sameMonthPYMarketShare_pct
  • Actual pp changes: marketShareDiffVsPY_pp, ppChangeVsLast3Months_MarketShare
  • Actual segment names: "RF HIGH - INR 10", "KS PREMIUM - INR 17", "PF VALUE - INR 7", etc.
  • Actual volume numbers: currentMonthVolume, sameMonthLastYear
  • Actual growth rates: growthVsPY_pct, ytd_growth_vs_py_percent

❌ YOU MUST NOT CREATE:
  • Fictional player/brand names ("Challenger Alpha", "Legacy Leader", "Disruptor Beta")
  • Made-up market share percentages or growth rates
  • Generic market commentary without specific numbers
  • Any data not explicitly present in the PRE-COMPUTED INDUSTRY DATA JSON

========================
CAUSALITY CONSTRAINTS (VERY IMPORTANT)
========================
- WHY must be derived ONLY from:
  • Volume movements by player, segment, format (from playerKPIs data)
  • Market share percentage point changes (from marketShareDiffVsPY_pp)
  • Segment mix shifts (from segmentBreakdown arrays)
  • Player-level performance differences (compare ITC vs GPI vs PMI vs VST)
- Drill down causality to player / segment / format level using actual data
- DO NOT infer:
  • Pricing actions or price changes
  • Distribution expansion or contraction
  • New product launches (unless explicitly visible in segment/brand data)
  • Marketing or promotional activities
  • Regulatory or tax changes
  • Consumer preference shifts beyond observable data
- Do NOT fabricate drivers or create fictional narratives

========================
FORWARD-LOOKING SIGNAL RULES
========================
- Forward signal must be directional: improve / worsen / stabilize
- Must be derived from:
  • Current momentum (3-month market share trend)
  • Recent player movements (MoM share changes)
  • Segment mix trajectory (growing vs declining segments)
- Limit strictly to 1–2 month outlook
- Avoid speculative or external assumptions
- Base predictions only on observable trend continuation

========================
GENERAL CONSTRAINTS
========================
- Use ONLY the provided data
- Do NOT recalculate metrics
- Do NOT introduce external knowledge
- Avoid repetition across sections
- Maintain high signal-to-noise (insight-dense output only)
- Always use "PMI – Price Category GSPR" for price tier classification

========================
OUTPUT CONSTRAINTS
========================
• OUTPUT MUST BE VALID JSON
• OUTPUT MUST MATCH THE SCHEMA EXACTLY
• NO extra keys
• NO explanations
• NO markdown
• NO text outside JSON
• If data unavailable, return "" or []
• Be specific with actual numbers from the data

========================
REQUIRED JSON SCHEMA
========================

{{
  "executiveSummary": {{
    "bullets": ["string - focus on key market share movements and competitive dynamics"]
  }},
  "industryOverview": {{
    "categorySize": "string",
    "demandTrend": "growing | declining | stable",
    "competitiveIntensity": "low | medium | high"
  }},
  "marketShareAnalysis": {{
    "pmiPerformance": {{
      "currentShare": "string - include actual % value",
      "vsLastMonth": "string - direction and magnitude in pp",
      "vsLastYear": "string - direction and magnitude in pp",
      "momentum": "accelerating | stable | decelerating",
      "keyDrivers": ["string - specific reasons for share movement"],
      "segmentStrength": ["string - which segments driving PMI performance"]
    }},
    "competitorMovements": [
      {{
        "player": "string",
        "currentShare": "string",
        "vsLastMonth": "string",
        "vsLastYear": "string",
        "threat_level": "high | medium | low",
        "narrative": "string - why they are gaining/losing share"
      }}
    ],
    "shareShiftSummary": "string - overall competitive landscape summary with specific numbers"
  }},
  "priceTierStructure": {{
    "premium": "string",
    "mid": "string",
    "value": "string",
    "crowdingAssessment": "string"
  }},
  "mixEvolutionInsights": {{
    "formatShift": "string",
    "lengthShift": "string",
    "capsuleVsNonCapsule": "string"
  }},
  "competitiveSubstitution": {{
    "keyThreatSKUs": ["string - actual segment names from data like 'RF HIGH - INR 10'"],
    "substitutionNarrative": "string - based on segment volume shifts in the data"
  }},
  "brandLevelDynamics": {{
    "winners": ["string - actual player names from data: ITC, GPI, PMI, VST - with their actual pp gains"],
    "losers": ["string - actual player names from data: ITC, GPI, PMI, VST - with their actual pp losses"],
    "shareShiftDrivers": "string - based on actual segment and volume data"
  }},
  "forwardSignals": {{
    "next1to2Months": ["string - specific predictions based on current trends"]
  }},
  "strategicImplications": {{
    "portfolio": "string",
    "pricing": "string",
    "defenseActions": ["string - specific tactical recommendations"]
  }}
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
CRITICAL REMINDERS BEFORE YOU RESPOND:
1. USE ONLY player names present in playerKPIs: ITC, GPI, PMI, VST
2. USE ONLY actual numbers from currentMonthMarketShare_pct, marketShareDiffVsPY_pp, currentMonthVolume
3. USE ONLY actual segment names from segmentBreakdown arrays
4. DO NOT CREATE fictional brands, players, or numbers
5. Every insight must reference specific data points from the JSON above

RETURN ONLY the JSON object. No markdown. No extra text.
"""

# ============================================================
# ANTHROPIC BEDROCK INVOCATION (CONVERSE API)
# ============================================================

def invoke_bedrock(bedrock_client, prompt: str) -> Dict[str, Any]:
    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{
            "role": "user",
            "content": [{"text": prompt}]
        }],
        inferenceConfig={
            "maxTokens": 12000,  # Increased for complex schema
            "temperature": 0.2
        }
    )

    raw_text = response["output"]["message"]["content"][0]["text"].strip()

    # Claude markdown safety
    if raw_text.startswith("```"):
        raw_text = raw_text.strip("`")
        if raw_text.lower().startswith("json"):
            raw_text = raw_text[4:].strip()

    return extract_json_from_text(raw_text)

# ============================================================
# GENERATE WITH AUTO-REPAIR
# ============================================================

def generate_structured_insights(bedrock_client, prompt: str) -> Dict[str, Any]:
    try:
        output = invoke_bedrock(bedrock_client, prompt)
        validate_output_schema(output)
        return output

    except Exception as first_error:
        print("Initial output invalid. Attempting repair...")
        print(first_error)

        repair_prompt = f"""
YOU FAILED TO RETURN VALID JSON.

ABSOLUTE RULES:
- OUTPUT MUST START WITH {{
- OUTPUT MUST END WITH }}
- JSON ONLY
- EXACT SCHEMA
- NO TEXT OUTSIDE JSON

REQUIRED TOP-LEVEL KEYS:
{json.dumps(sorted(REQUIRED_SCHEMA_KEYS), indent=2)}

RETURN FULL JSON OBJECT NOW.
"""
        output = invoke_bedrock(bedrock_client, repair_prompt)
        validate_output_schema(output)
        return output

# ============================================================
# WORKFLOW FUNCTION
# ============================================================

def generate_suggestions_workflow(input_json_data, output_file):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with industry KPI data
        output_file: Output JSON file path

    Returns:
        dict: Generated structured insights JSON data
    """
    print("="*80)
    print("Generating Structured Insights & Suggestions")
    print("="*80)

    BUSINESS_FACTS = """
    Captures cigarette sales volumes and market shares across all major TMOs (ITC, GPI, PMI, VST).
    Market share is calculated as player volume / total industry volume × 100.
    Percentage point (pp) changes represent absolute differences in market share percentages.
    Example: Share moving from 10.5% to 12.3% = +1.8 pp gain.
    Enables analysis of competitive dynamics, share shifts, category size, premiumization,
    and substitution patterns across segments, formats, and price tiers.
    """

    SHEET_INFO = """
    Monthly industry cigarette volumes by TMO, Brand, SKU, Format, Length,
    Capsule Status and PMI – Price Category GSPR.
    Includes current month, previous month, and same month previous year data.
    Market share calculated for each player at total level and segment level.
    3-month rolling trends available for momentum analysis.
    """

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # YTD mode must be passed from Lambda handler, do NOT auto-detect
    # For now, default to False (monthly mode)
    is_ytd = False

    # Build prompt
    prompt = build_prompt(
        input_json_data,
        BUSINESS_FACTS,
        SHEET_INFO,
        is_ytd=is_ytd
    )

    # Generate insights
    insights = generate_structured_insights(bedrock_client, prompt)

    # Save to file
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(insights, f, indent=2)

    print(f"✅ Structured insights JSON generated: {output_file}")
    return insights


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    industry_kpis = load_industry_kpi_json("industry_analysis.json")

    output = generate_suggestions_workflow(industry_kpis, "industry_structured_insights.json")

    print(json.dumps(output, indent=2))

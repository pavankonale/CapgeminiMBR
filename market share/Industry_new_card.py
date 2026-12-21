
"""
PMI India – Card Level Insight Generator
---------------------------------------
Input  : industry_analysis.json (computed KPI JSON)
Output : card_with_insights.json (UI-ready card JSON with insights)

Design Principles:
- Deterministic structure first
- LLM used only for insights
- Safe fallbacks
- Card-level + sub-card-level insights
"""

import json
import boto3
import os
import warnings
from datetime import datetime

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
# CONSTANT FALLBACK INSIGHTS (UI SAFE)
# ---------------------------------------------------------
FALLBACK = {
    "industry": "Automated industry insights are currently unavailable; please review KPI values directly.",
    "segment": "Segment-level insight could not be generated automatically.",
    "trend": "Trend insight could not be generated automatically.",
    "player": "Player performance insight could not be generated automatically."
}

TARGET_PLAYERS = ["ITC", "GPI", "PMI", "VST"]

# ---------------------------------------------------------
# UTILS
# ---------------------------------------------------------
def format_pct(v):
    return f"{v:+.2f}%" if v is not None else "N/A"

def is_card_json(data: dict) -> bool:
    return "cards" in data and "metadata" in data

# ---------------------------------------------------------
# LLM SAFETY WRAPPER
# ---------------------------------------------------------
def invoke_llm(bedrock_client, prompt: str, max_tokens=300) -> list:
    try:
        response = bedrock_client.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": max_tokens, "temperature": 0.3},
        )
        text = response["output"]["message"]["content"][0]["text"]
        return [line.strip() for line in text.split("\n") if line.strip()]
    except Exception:
        return []

# ---------------------------------------------------------
# INDUSTRY CARD INSIGHTS
# ---------------------------------------------------------
def generate_industry_insights(bedrock_client, industry_kpis: dict, is_ytd: bool = False) -> dict:
    # Extract Rolling 3M data
    rolling3m_avg = industry_kpis.get("rolling3MAvg_ms_pp")
    prior3m_avg = industry_kpis.get("prior3MAvg_ms_pp")
    rolling3m_vs_prior3m = industry_kpis.get("rolling3MvsPrior3M_ms_pp")

    if is_ytd:
        # YTD-focused insights
        prompt = f"""
You are a senior business analyst.

Generate exactly 4 YTD insights:
1. Overall YTD industry performance vs prior year
2. YTD segment contribution and mix
3. Year-to-date trend trajectory
4. YTD rolling 3-month momentum

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- START each insight with "YTD" or include YTD keywords (year-to-date, cumulative, YoY, full year)
- DO NOT repeat numbers that are already displayed in the UI
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone
- Plain text only
- One insight per line
- No bullets or numbering

DATA (for context - do NOT repeat these numbers in insights):
Current Month Volume: {industry_kpis["currentMonthVolume"]}
Growth vs PY: {format_pct(industry_kpis["growthVsPY_pct"])}
Change vs Last 3M: {format_pct(industry_kpis["pctChangeVsLast3Months_pct"])}
Rolling 3M Avg Market Share: {rolling3m_avg}% (pp)
Prior 3M Avg Market Share: {prior3m_avg}% (pp)
Rolling 3M vs Prior 3M: {format_pct(rolling3m_vs_prior3m) if rolling3m_vs_prior3m is not None else "N/A"} (pp)
"""
    else:
        # Monthly insights
        prompt = f"""
You are a senior business analyst.

Generate exactly 4 insights:
1. Overall industry performance
2. Segment contribution
3. Monthly trend pattern
4. Rolling 3-month vs Prior 3-month market share trend

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- Focus on CURRENT MONTH performance only
- Do NOT mention YTD, year-to-date, or cumulative metrics
- DO NOT repeat numbers that are already displayed in the UI
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone
- Plain text only
- One insight per line
- No bullets or numbering

DATA (for context - do NOT repeat these numbers in insights):
Current Month Volume: {industry_kpis["currentMonthVolume"]}
Growth vs PY: {format_pct(industry_kpis["growthVsPY_pct"])}
Change vs Last 3M: {format_pct(industry_kpis["pctChangeVsLast3Months_pct"])}
Rolling 3M Avg Market Share: {rolling3m_avg}% (pp)
Prior 3M Avg Market Share: {prior3m_avg}% (pp)
Rolling 3M vs Prior 3M: {format_pct(rolling3m_vs_prior3m) if rolling3m_vs_prior3m is not None else "N/A"} (pp)
"""
    insights = invoke_llm(bedrock_client, prompt, max_tokens=400)

    return {
        "keyInsights": insights or [FALLBACK["industry"]],
        "segmentInsight": insights[1] if len(insights) > 1 else FALLBACK["segment"],
        "trendInsight": insights[2] if len(insights) > 2 else FALLBACK["trend"],
        "rolling3MInsight": insights[3] if len(insights) > 3 else FALLBACK["trend"],
    }

# ---------------------------------------------------------
# PLAYER CARD INSIGHTS
# ---------------------------------------------------------
def generate_player_insights(bedrock_client, player: str, kpis: dict, is_ytd: bool = False) -> list:
    # Get top segment info if available
    top_segment_info = ""
    if "segmentBreakdown" in kpis and len(kpis["segmentBreakdown"]) > 0:
        top_seg = kpis["segmentBreakdown"][0]
        top_segment_info = f"\nTop Segment: {top_seg['segment']} ({top_seg['segment_share_percent']}% share)"

    if is_ytd:
        # YTD-focused insights
        prompt = f"""
Generate exactly 2 YTD insights for {player}:

1. YTD cumulative performance vs prior year
2. Year-to-date market share trajectory and full-year outlook

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- START each insight with "YTD" or include YTD keywords (year-to-date, cumulative, YoY, full year)
- DO NOT repeat numbers that are already displayed in the UI
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone
- Plain text only
- One insight per line
- No bullets or numbering

DATA (for context - do NOT repeat these numbers in insights):
Current Month Volume: {kpis["currentMonthVolume"]}
Growth vs PY: {format_pct(kpis["growthVsPY_pct"])}
YTD Growth: {format_pct(kpis["ytd_growth_vs_py_percent"])}
Market Share: {kpis["ytd_share_of_market_percent"]}%{top_segment_info}
"""
    else:
        # Monthly insights
        prompt = f"""
Generate exactly 2 insights for {player}:

1. Current month performance vs last year
2. Recent trend and market share momentum

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- Focus on CURRENT MONTH performance only
- Do NOT mention YTD, year-to-date, or cumulative metrics
- DO NOT repeat numbers that are already displayed in the UI
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone
- Plain text only
- One insight per line
- No bullets or numbering

DATA (for context - do NOT repeat these numbers in insights):
Current Month Volume: {kpis["currentMonthVolume"]}
Growth vs PY: {format_pct(kpis["growthVsPY_pct"])}
Market Share: {kpis.get("currentMonthMarketShare_pct", 0)}%{top_segment_info}
"""
    return invoke_llm(bedrock_client, prompt, max_tokens=200) or [FALLBACK["player"]]

# ---------------------------------------------------------
# CARD JSON GENERATOR
# ---------------------------------------------------------
def generate_card_level_json(bedrock_client, data: dict, is_ytd: bool = False) -> dict:
    industry_kpis = data["industryKPIs"]
    player_kpis = data["playerKPIs"]

    # ---------------- Industry Card ----------------
    industry_insights = generate_industry_insights(bedrock_client, industry_kpis, is_ytd=is_ytd)

    # Extract Rolling 3M data for card structure
    rolling3m_avg = industry_kpis.get("rolling3MAvg_ms_pp")
    prior3m_avg = industry_kpis.get("prior3MAvg_ms_pp")
    rolling3m_vs_prior3m = industry_kpis.get("rolling3MvsPrior3M_ms_pp")

    # Determine trend
    trend_rolling3m = "flat"
    if rolling3m_vs_prior3m is not None:
        if rolling3m_vs_prior3m > 0.5:
            trend_rolling3m = "increase"
        elif rolling3m_vs_prior3m < -0.5:
            trend_rolling3m = "decrease"

    industry_card = {
        "type": "industry",
        "month": data["currentMonth"],
        "unit": data["unit"],
        "kpis": industry_kpis,
        "insights": industry_insights["keyInsights"],
        "segmentInsight": industry_insights["segmentInsight"],
        "trendInsight": industry_insights["trendInsight"],
        "rolling3MvsPrior3M": {
            "label": "Rolling 3M vs Prior 3M Market Share",
            "rolling3MAvg_ms_pp": f"{rolling3m_avg:.2f}%" if rolling3m_avg is not None else "N/A",
            "prior3MAvg_ms_pp": f"{prior3m_avg:.2f}%" if prior3m_avg is not None else "N/A",
            "value": f"{rolling3m_vs_prior3m:+.2f} pp" if rolling3m_vs_prior3m is not None else "N/A",
            "trend": trend_rolling3m,
            "insight": industry_insights["rolling3MInsight"]
        }
    }

    # ---------------- Player Cards ----------------
    player_cards = {}

    for player in TARGET_PLAYERS:
        if player not in player_kpis:
            continue

        player_cards[player] = {
            "type": "player",
            "player": player,
            "kpis": player_kpis[player],
            "insights": generate_player_insights(bedrock_client, player, player_kpis[player], is_ytd=is_ytd)
        }

    return {
        "metadata": {
            "generatedAt": datetime.utcnow().isoformat(),
            "currentMonth": data["currentMonth"],
            "unit": data["unit"],
            "source": "Industry KPI Analysis",
            "llmEnabled": True
        },
        "cards": {
            "industry": industry_card,
            "players": player_cards
        }
    }

# ---------------------------------------------------------
# WORKFLOW FUNCTION
# ---------------------------------------------------------
def generate_cards_workflow(input_json_data, output_file):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with industry KPI data
        output_file: Output JSON file path

    Returns:
        dict: Generated card JSON data
    """
    print("="*80)
    print("Generating Card-Level Insights")
    print("="*80)

    # Safety: skip if already card JSON
    if is_card_json(input_json_data):
        print("Input is already card JSON. Writing as-is.")
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(input_json_data, f, indent=2)
        return input_json_data

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # YTD mode must be passed from Lambda handler, do NOT auto-detect
    # This function should receive is_ytd parameter from caller
    # For now, default to False (monthly mode)
    is_ytd = False

    # Generate cards
    print(f"[MODE] Generating insights in {'YTD' if is_ytd else 'Monthly'} mode")
    output = generate_card_level_json(bedrock_client, input_json_data, is_ytd=is_ytd)

    # Save to file
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

    print(f"✅ Card-level insight JSON generated: {output_file}")
    return output


# ---------------------------------------------------------
# MAIN
# ---------------------------------------------------------
def main():
    INPUT_JSON = "industry_analysis.json"
    OUTPUT_JSON = "card_with_insights_for_industry.json"

    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    return generate_cards_workflow(data, OUTPUT_JSON)

if __name__ == "__main__":
    main()

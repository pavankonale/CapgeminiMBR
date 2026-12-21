"""
Secondary Sales Card Generation - Step 2
Generates UI-ready KPI card with AI insights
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
# CONSTANT FALLBACK MESSAGE (GLOBAL, UI SAFE)
# ---------------------------------------------------------
FALLBACK_INSIGHT = (
    "Automated performance insights are currently unavailable; "
    "please review KPI values directly."
)


# ---------------------------------------------------------
# STEP 1: DETERMINISTIC CARD GENERATION (NO AI)
# ---------------------------------------------------------
def build_card_deterministically(data: dict) -> dict:
    kpi = data["secondaryKPIs"]

    actual = kpi["ccVolumeAbs_Mio"]
    achievement = kpi["achievementVsRF_pct"]
    yoy = kpi["growthVsPY_pct"]
    py_value = kpi.get("previousYearValue_Mio")
    pct_change_3m = kpi.get("pctChangeVsLast3Months_pct")
    last3_avg = kpi.get("last3MonthsAvg_Mio")
    achievement_value = kpi.get("achievement_Mio")
    rf_value = kpi.get("rf_forecast_Mio")

    # NEW: Rolling 3M vs Prior 3M
    rolling3m_avg = kpi.get("rolling3MAvg_Mio")
    prior3m_avg = kpi.get("prior3MAvg_Mio")
    rolling3m_vs_prior3m = kpi.get("rolling3MvsPrior3M_pct")

    trend = "increase" if yoy > 0 else "decrease" if yoy < 0 else "flat"
    trend_3m = "increase" if pct_change_3m and pct_change_3m > 0 else "decrease" if pct_change_3m and pct_change_3m < 0 else "flat"
    trend_rolling3m = "increase" if rolling3m_vs_prior3m and rolling3m_vs_prior3m > 0 else "decrease" if rolling3m_vs_prior3m and rolling3m_vs_prior3m < 0 else "flat"
    status = (
        "on_track" if achievement >= 100
        else "at_risk" if achievement >= 90
        else "off_track"
    )

    month = datetime.strptime(data["currentMonth"], "%Y-%m-%d")
    subtitle = f"{month.strftime('%B %Y')} | {data['unit'].replace('_', ' ').title()}"

    return {
        "id": "kpi-cc-volume-dec-2025",
        "title": "CC Volume",
        "subtitle": subtitle,

        "actual": {
            "label": "Current Month Volume (Mio Sticks)",
            "value": f"{actual:.2f}",
            "trend": trend,
            "insight": ""  # filled by orchestrator
        },

        "target": {
            "label": "Achievement vs Rolling Forecast",
            "value": f"{achievement:.2f}%",
            "achievement_Mio": f"{achievement_value:.2f}" if achievement_value else None,
            "rf_forecast_Mio": f"{rf_value:.2f}" if rf_value else None,
            "status": status,
            "insight": ""  # filled by orchestrator
        },

        "advanceIndicator": {
            "label": "Growth vs Prior Year",
            "value": f"{yoy:+.2f}%",
            "previousYearValue": f"{py_value:.2f}" if py_value else None,
            "trend": trend,
            "insight": ""  # filled by orchestrator
        },

        "trendVsLast3Months": {
            "label": "% Change vs Last 3 Months Avg",
            "value": f"{pct_change_3m:+.2f}%" if pct_change_3m else "N/A",
            "last3MonthsAvg_Mio": f"{last3_avg:.2f}" if last3_avg else None,
            "trend": trend_3m,
            "insight": ""  # filled by orchestrator
        },

        "rolling3MvsPrior3M": {
            "label": "Rolling 3M vs Prior 3M",
            "rolling3MAvg_Mio": f"{rolling3m_avg:.2f}" if rolling3m_avg else None,
            "prior3MAvg_Mio": f"{prior3m_avg:.2f}" if prior3m_avg else None,
            "value": f"{rolling3m_vs_prior3m:+.2f}%" if rolling3m_vs_prior3m else "N/A",
            "trend": trend_rolling3m,
            "insight": ""  # filled by orchestrator
        },

        "segmentMix": {
            "items": [
                {
                    "segment": s["mapping"],
                    "value": s["grand_total"],
                    "status": "on_track"
                }
                for s in kpi["segmentBreakdown_Mio"]
            ],
            "insight": ""  # filled by orchestrator
        },

        "chartData": [
            {
                "period": datetime.strptime(r["month"], "%Y-%m-%d").strftime("%b-%y"),
                "value": r["grand_total"]
            }
            for r in kpi["monthlyTrend_Mio"]
        ],

        "PY_Full_Year_Trend": kpi.get("PY_Full_Year_Trend", []),
        "CY_Full_Year_Trend": kpi.get("CY_Full_Year_Trend", []),
        "PY_Full_Year_Trend_YTD": kpi.get("PY_Full_Year_Trend_YTD", []),
        "CY_Full_Year_Trend_YTD": kpi.get("CY_Full_Year_Trend_YTD", []),

        # NEW: RF and OB Trends (Monthly and YTD with growth %)
        "RF_Monthly_Trend": kpi.get("RF_Monthly_Trend", []),
        "OB_Monthly_Trend": kpi.get("OB_Monthly_Trend", []),
        "RF_YTD_Trend": kpi.get("RF_YTD_Trend", []),
        "OB_YTD_Trend": kpi.get("OB_YTD_Trend", []),

        "keyInsights": []
    }


# ---------------------------------------------------------
# STEP 2: LLM CALL 1 — FIELD-LEVEL INSIGHTS (NO NUMBERS)
# ---------------------------------------------------------
def generate_field_insights_llm(bedrock_client, kpi_data: dict, is_ytd: bool = False) -> dict:
    """Generate interpretation-focused insights for each field (10-15 words, no numbers)"""

    kpi = kpi_data["secondaryKPIs"]

    # Use only the is_ytd parameter, do NOT auto-detect from data
    ytd_mode = is_ytd

    if ytd_mode:
        # YTD-specific insights prompt
        prompt = f"""
You are a senior business analyst. Generate SHORT, YTD-FOCUSED insights for each metric.

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- DO NOT include ANY numbers, percentages, or numeric values in your insights
- DO NOT use numeric descriptors: avoid words like "double-digit", "triple-digit", "significant", "strong" followed by numbers
- Use ONLY qualitative language: "improved", "accelerating", "declining", "stable", "robust", "challenging"
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone as appropriate
- NO bullets, NO numbering, NO quotes
- START each insight with "YTD" or include YTD-related keywords (year-to-date, cumulative, YoY, full year)

Generate exactly 6 YTD insights in this order:

1. YTD Cumulative Volume (value: {kpi['ccVolumeAbs_Mio']:.2f}M, YoY growth: {'+' if kpi['growthVsPY_pct'] > 0 else ''}{kpi['growthVsPY_pct']:.2f}%)
   → What does this cumulative YTD performance signal?

2. YTD Achievement vs RF (achievement: {kpi['achievementVsRF_pct']:.2f}%, gap: {kpi.get('rf_forecast_Mio', 0) - kpi.get('achievement_Mio', 0):.0f}M)
   → What does this YTD gap imply for full-year outlook?

3. YTD Growth vs Prior Year ({kpi['growthVsPY_pct']:+.2f}% cumulative growth)
   → What does this year-to-date momentum indicate?

4. YTD Trend Analysis ({kpi.get('pctChangeVsLast3Months_pct', 0):+.2f}% recent trend)
   → What does this signal for year-to-date trajectory?

5. YTD Rolling 3M vs Prior 3M ({kpi.get('rolling3MvsPrior3M_pct', 0):+.2f}% sustained change)
   → What does this YTD trend confirm?

6. YTD Segment Mix (top segments: {', '.join([s['mapping'] for s in kpi['segmentBreakdown_Mio'][:3]])})
   → What does the year-to-date portfolio composition imply?

OUTPUT FORMAT:
Line 1: <YTD insight 1>
Line 2: <YTD insight 2>
Line 3: <YTD insight 3>
Line 4: <YTD insight 4>
Line 5: <YTD insight 5>
Line 6: <YTD insight 6>
"""
    else:
        # Monthly insights prompt (existing)
        prompt = f"""
You are a senior business analyst. Generate SHORT, INTERPRETATION-FOCUSED insights for each metric.

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- DO NOT include ANY numbers, percentages, or numeric values in your insights
- DO NOT use numeric descriptors: avoid words like "double-digit", "triple-digit", "significant", "strong" followed by numbers
- Use ONLY qualitative language: "improved", "accelerating", "declining", "stable", "robust", "challenging"
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone as appropriate
- NO bullets, NO numbering, NO quotes

Generate exactly 6 insights in this order:

1. Current Month Volume (value: {kpi['ccVolumeAbs_Mio']:.2f}M, trend: {'+' if kpi['growthVsPY_pct'] > 0 else ''}{kpi['growthVsPY_pct']:.2f}% YoY)
   → What does this performance level signal?

2. Achievement vs RF (achievement: {kpi['achievementVsRF_pct']:.2f}%, gap: {kpi.get('rf_forecast_Mio', 0) - kpi.get('achievement_Mio', 0):.0f}M)
   → What does this gap imply for business?

3. Growth vs Prior Year ({kpi['growthVsPY_pct']:+.2f}% growth)
   → What does this YoY momentum indicate?

4. Trend vs Last 3 Months ({kpi.get('pctChangeVsLast3Months_pct', 0):+.2f}% vs 3M avg)
   → What does this recent trend signal?

5. Rolling 3M vs Prior 3M ({kpi.get('rolling3MvsPrior3M_pct', 0):+.2f}% change)
   → What does this sustained trend confirm?

6. Segment Mix (top segments: {', '.join([s['mapping'] for s in kpi['segmentBreakdown_Mio'][:3]])})
   → What does the portfolio composition imply?

OUTPUT FORMAT:
Line 1: <insight 1>
Line 2: <insight 2>
Line 3: <insight 3>
Line 4: <insight 4>
Line 5: <insight 5>
Line 6: <insight 6>
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 400, "temperature": 0.2},
    )

    text = response["output"]["message"]["content"][0]["text"].strip()
    insights = [line.strip() for line in text.split("\n") if line.strip()]

    return {
        "actual": insights[0] if len(insights) >= 1 else "Peak performance signals strong close",
        "target": insights[1] if len(insights) >= 2 else "Forecast gap requires intervention",
        "advanceIndicator": insights[2] if len(insights) >= 3 else "Exceptional growth reflects scale transformation",
        "trendVsLast3Months": insights[3] if len(insights) >= 4 else "Accelerating momentum; monitor sustainability",
        "rolling3MvsPrior3M": insights[4] if len(insights) >= 5 else "Sustained structural demand lift confirmed",
        "segmentMix": insights[5] if len(insights) >= 6 else "Portfolio composition analyzed"
    }


# ---------------------------------------------------------
# HELPER: CALCULATE DIRECTIONAL CONTEXT (NO NUMBERS)
# ---------------------------------------------------------
def calculate_directional_context(kpi_data: dict, is_ytd: bool = False, view_type: str = 'PY') -> dict:
    """Calculate qualitative directional signals without exposing numbers"""

    kpi = kpi_data["secondaryKPIs"]

    # Base metrics
    yoy_growth = kpi['growthVsPY_pct']
    achievement_vs_rf = kpi['achievementVsRF_pct']
    trend_3m = kpi.get('pctChangeVsLast3Months_pct', 0)
    rolling_3m_vs_prior = kpi.get('rolling3MvsPrior3M_pct', 0)

    # Directional signals
    context = {
        "yoy_direction": "growing" if yoy_growth > 5 else "declining" if yoy_growth < -5 else "stable",
        "yoy_strength": "strongly" if abs(yoy_growth) > 15 else "moderately" if abs(yoy_growth) > 5 else "slightly",
        "trend_3m_direction": "accelerating" if trend_3m > 3 else "decelerating" if trend_3m < -3 else "stable",
        "rolling_direction": "improving" if rolling_3m_vs_prior > 0 else "weakening" if rolling_3m_vs_prior < -3 else "stable",
        "time_context": "YTD cumulative" if is_ytd else "Current month"
    }

    # View-specific performance vs target/forecast
    if view_type == 'OB':
        # Calculate actual OB achievement from OB trends
        if is_ytd:
            # YTD OB: Get last non-zero entry from OB_YTD_Trend
            ob_ytd_trend = kpi.get('OB_YTD_Trend', [])
            current_ob = next((item for item in reversed(ob_ytd_trend) if item.get('cy_ytd', 0) != 0), None)
            if current_ob:
                ob_achievement = 100 + current_ob.get('growth_%_vs_OB', 0)
            else:
                ob_achievement = achievement_vs_rf  # Fallback to RF
        else:
            # Monthly OB: Get last non-zero entry from OB_Monthly_Trend
            ob_monthly_trend = kpi.get('OB_Monthly_Trend', [])
            current_ob = next((item for item in reversed(ob_monthly_trend) if item.get('cy_value', 0) != 0), None)
            if current_ob:
                ob_achievement = 100 + current_ob.get('growth_%_vs_OB', 0)
            else:
                ob_achievement = achievement_vs_rf  # Fallback to RF

        context["vs_target_status"] = "exceeding operating budget" if ob_achievement > 100 else "below operating budget" if ob_achievement < 95 else "near operating budget"
        context["vs_target_gap"] = "significantly" if abs(100 - ob_achievement) > 10 else "moderately" if abs(100 - ob_achievement) > 5 else "marginally"

    elif view_type == 'RF':
        context["vs_target_status"] = "exceeding rolling forecast" if achievement_vs_rf > 100 else "below rolling forecast" if achievement_vs_rf < 95 else "near rolling forecast"
        context["vs_target_gap"] = "significantly" if abs(100 - achievement_vs_rf) > 10 else "moderately" if abs(100 - achievement_vs_rf) > 5 else "marginally"

    else:  # PY
        context["vs_target_status"] = "on track" if achievement_vs_rf > 95 else "at risk" if achievement_vs_rf > 85 else "off track"
        context["vs_target_gap"] = "significantly" if abs(100 - achievement_vs_rf) > 10 else "moderately" if abs(100 - achievement_vs_rf) > 5 else "marginally"

    return context


# ---------------------------------------------------------
# STEP 3: LLM CALL 2 — KEY INSIGHTS SYNTHESIS (CROSS-METRIC)
# ---------------------------------------------------------
def generate_key_insights_llm(bedrock_client, kpi_data: dict, field_insights: dict, is_ytd: bool = False, view_type: str = 'PY') -> list:
    """Generate 3-4 executive summary bullets synthesizing full card context

    Args:
        bedrock_client: Bedrock client instance
        kpi_data: KPI data dictionary
        field_insights: Field-level insights
        is_ytd: YTD mode flag
        view_type: 'PY' | 'OB' | 'RF' - determines comparison context
    """

    # Use only the is_ytd parameter, do NOT auto-detect from data
    ytd_mode = is_ytd

    # Calculate directional context
    context = calculate_directional_context(kpi_data, is_ytd=ytd_mode, view_type=view_type)

    if ytd_mode:
        if view_type == 'OB':
            # YTD OB synthesis prompt with directional context
            prompt = f"""
You are a CFO reviewing YTD Secondary Sales performance vs Operating Budget. Synthesize the KPI data into 3-4 STRATEGIC year-to-date insights.

PERFORMANCE CONTEXT (qualitative signals):
- Performance vs Operating Budget: {context['vs_target_status']} ({context['vs_target_gap']})
- YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. YTD overall performance status vs OB (use the vs_target_status signal + primary driver)
2. YTD momentum assessment vs OB (use yoy and trend signals to describe trajectory)
3. Key YTD risk or opportunity vs OB (use rolling momentum + segment insights)
4. Full-year signal (what these YTD trends vs OB mean for year-end)

RULES:
- Each bullet: 15-20 words (one sentence)
- START each bullet with "YTD" or include YTD-related keywords (year-to-date, cumulative, YoY, full year)
- Use the directional signals above to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors like double-digit
- Focus on STRATEGIC implications and actionable insights

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting
"""
        elif view_type == 'RF':
            # YTD RF synthesis prompt with directional context
            prompt = f"""
You are a CFO reviewing YTD Secondary Sales performance vs Rolling Forecast. Synthesize the KPI data into 3-4 STRATEGIC year-to-date insights.

PERFORMANCE CONTEXT (qualitative signals):
- Performance vs Rolling Forecast: {context['vs_target_status']} ({context['vs_target_gap']})
- YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. YTD overall performance status vs RF (use the vs_target_status signal + primary driver)
2. YTD momentum assessment vs RF (use yoy and trend signals to describe trajectory)
3. Key YTD risk or opportunity vs RF (use rolling momentum + segment insights)
4. Full-year signal (what these YTD trends vs RF mean for year-end)

RULES:
- Each bullet: 15-20 words (one sentence)
- START each bullet with "YTD" or include YTD-related keywords (year-to-date, cumulative, YoY, full year)
- Use the directional signals above to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors like double-digit
- Focus on STRATEGIC implications and actionable insights

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting
"""
        else:
            # YTD PY synthesis prompt with directional context
            prompt = f"""You are a CFO reviewing YTD Secondary Sales cumulative performance. Synthesize into 3-4 STRATEGIC year-to-date insights.

PERFORMANCE CONTEXT (qualitative signals):
- YTD Performance Status: {context['vs_target_status']}
- Cumulative YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. YTD overall cumulative status (use vs_target_status - focus on year-to-date achievement)
2. YTD momentum vs prior year (use yoy signals - discuss cumulative growth trajectory)
3. YTD risk/opportunity (use rolling momentum - identify full-year outlook concerns)
4. Full-year signal (what YTD trends indicate for year-end delivery)

CRITICAL:
- Focus on CUMULATIVE YTD performance vs PRIOR YEAR only
- Do NOT mention Operating Budget or Rolling Forecast
- Every bullet must include YTD-related keywords

RULES:
- Each bullet: 15-20 words
- Use directional signals to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors
- Actionable, executive-ready language

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting"""
    else:
        if view_type == 'OB':
            # Monthly OB synthesis prompt with directional context
            prompt = f"""
You are a CFO reviewing current month Secondary Sales performance vs Operating Budget. Synthesize into 3-4 STRATEGIC insights.

PERFORMANCE CONTEXT (qualitative signals):
- Performance vs Operating Budget: {context['vs_target_status']} ({context['vs_target_gap']})
- YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. Current month status vs OB (use vs_target_status signal - focus on budget gap, NOT prior year)
2. Momentum vs OB (use growth signals - frame relative to BUDGET targets, not PY)
3. Risk/opportunity vs OB (use rolling momentum - discuss budget attainment risk)
4. Forward signal (what to monitor for next month's OB performance)

CRITICAL:
- Focus ONLY on Operating Budget comparison - do NOT mention "prior year" or "YoY"
- Do NOT mention YTD or cumulative - this is MONTHLY view only
- Each insight must be specific to OB context (budget gaps, budget targets, budget attainment)

RULES:
- Each bullet: 15-20 words (one sentence)
- Use directional signals to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors
- Actionable, executive-ready language

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting
"""
        elif view_type == 'RF':
            # Monthly RF synthesis prompt with directional context
            prompt = f"""
You are a CFO reviewing current month Secondary Sales performance vs Rolling Forecast. Synthesize into 3-4 STRATEGIC insights.

PERFORMANCE CONTEXT (qualitative signals):
- Performance vs Rolling Forecast: {context['vs_target_status']} ({context['vs_target_gap']})
- YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. Current month status vs RF (use vs_target_status signal - focus on forecast beat/miss, NOT prior year)
2. Momentum vs RF (use growth signals - frame relative to FORECAST accuracy, not PY)
3. Risk/opportunity vs RF (use rolling momentum - discuss forecast reliability and demand sensing)
4. Forward signal (what to monitor for next month's RF accuracy)

CRITICAL:
- Focus ONLY on Rolling Forecast comparison - do NOT mention "prior year" or "YoY"
- Do NOT mention YTD or cumulative - this is MONTHLY view only
- Each insight must be specific to RF context (forecast accuracy, demand sensing, planning discipline)

RULES:
- Each bullet: 15-20 words (one sentence)
- Use directional signals to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors
- Actionable, executive-ready language

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting
"""
        else:
            # Monthly PY synthesis prompt with directional context
            prompt = f"""
You are a CFO reviewing current month Secondary Sales performance vs Prior Year. Synthesize into 3-4 STRATEGIC insights.

PERFORMANCE CONTEXT (qualitative signals):
- Performance Status: {context['vs_target_status']}
- YoY Growth: {context['yoy_strength']} {context['yoy_direction']}
- Recent Trend: {context['trend_3m_direction']}
- Rolling 3M Momentum: {context['rolling_direction']}

STRUCTURE (3-4 bullets covering):
1. Current month status vs PY (use vs_target_status - focus on year-over-year comparison)
2. Momentum vs PY (use yoy signals - discuss growth trajectory relative to last year)
3. Risk/opportunity vs PY (use rolling momentum - identify sustainability concerns)
4. Forward signal (what to monitor in upcoming months based on PY trends)

CRITICAL:
- Focus ONLY on Prior Year comparison (month-over-month YoY)
- Do NOT mention Operating Budget (OB) or Rolling Forecast (RF)
- Do NOT mention YTD or cumulative - this is MONTHLY view only

RULES:
- Each bullet: 15-20 words (one sentence)
- Use directional signals to make insights specific and differentiated
- NO percentages, NO numbers, NO numeric descriptors
- Actionable, executive-ready language

OUTPUT FORMAT:
- Return ONLY the insights as plain sentences
- One insight per line
- NO prefixes, bullets, or markdown formatting
"""

    # Validate prompt before sending
    if not prompt or len(prompt.strip()) == 0:
        raise ValueError(f"Empty prompt generated for view_type={view_type}, is_ytd={is_ytd}")

    # Log prompt for debugging
    print(f"  [DEBUG] {view_type} {'YTD' if is_ytd else 'Monthly'} prompt ({len(prompt)} chars)")

    try:
        response = bedrock_client.converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 400, "temperature": 0.2},
        )
    except Exception as api_error:
        print(f"  [ERROR] Bedrock API call failed for {view_type} {'YTD' if is_ytd else 'Monthly'}")
        print(f"  Context values: {context}")
        print(f"  Prompt preview: {prompt[:500]}...")
        raise api_error

    text = response["output"]["message"]["content"][0]["text"].strip()
    insights = [line.strip() for line in text.split("\n") if line.strip()]

    # Return insights with fallback (3-4 bullets for all views)
    if len(insights) >= 3:
        return insights[:4]
    else:
        # Fallback messages based on view type
        if view_type == 'OB':
            return [
                "Performance vs operating budget reflects market dynamics and channel execution quality",
                "Sustained momentum requires strategic focus on distributor capability and route-to-market strength",
                "Monitor segment mix evolution and demand patterns into next planning cycle"
            ]
        elif view_type == 'RF':
            return [
                "Performance vs rolling forecast demonstrates planning discipline and demand sensing maturity",
                "Operational execution signals consistent channel management and distributor engagement strength",
                "Monitor forecast accuracy trends and demand sustainability into next period"
            ]
        else:
            return [
                "Strong performance but forecast gap requires attention",
                "Sustained momentum confirmed through rolling period analysis",
                "Monitor demand sustainability into next planning cycle"
            ]


# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_secondary_card_workflow(input_json_data, output_path):
    """
    Core workflow function - can be called from Lambda or CLI
    Generates ONE card JSON with insights for ALL 6 combinations (Monthly/YTD × PY/OB/RF)

    Args:
        input_json_data: Dictionary with secondary KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated card JSON data with all 6 insight combinations
    """
    print("=" * 80)
    print("Generating Secondary Sales Card (ALL 6 COMBINATIONS: Monthly/YTD × PY/OB/RF)")
    print("=" * 80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Step 1: Build card structure with all values (deterministic)
    card = build_card_deterministically(input_json_data)

    try:
        # Step 2: Generate field-level insights for BOTH monthly and YTD
        print("[LLM Step 1/2] Generating field-level insights for Monthly and YTD...")

        field_insights_monthly = generate_field_insights_llm(bedrock_client, input_json_data, is_ytd=False)
        field_insights_ytd = generate_field_insights_llm(bedrock_client, input_json_data, is_ytd=True)

        # Route field insights (using monthly for now - could make these mode-aware too)
        card["actual"]["insight"] = field_insights_monthly.get("actual", "Peak performance signals strong close")
        card["target"]["insight"] = field_insights_monthly.get("target", "Forecast gap requires intervention")
        card["advanceIndicator"]["insight"] = field_insights_monthly.get("advanceIndicator", "Exceptional growth reflects scale transformation")
        card["trendVsLast3Months"]["insight"] = field_insights_monthly.get("trendVsLast3Months", "Accelerating momentum; monitor sustainability")
        card["rolling3MvsPrior3M"]["insight"] = field_insights_monthly.get("rolling3MvsPrior3M", "Sustained structural demand lift confirmed")
        card["segmentMix"]["insight"] = field_insights_monthly.get("segmentMix", "Portfolio composition analyzed")

        # Step 3: Generate key insights for ALL 6 combinations
        print("[LLM Step 2/2] Generating key insights for all 6 combinations...")

        keyInsights_all = {
            "monthly": {},
            "ytd": {}
        }

        # Monthly: PY, OB, RF
        for view_type in ['PY', 'OB', 'RF']:
            print(f"  → Generating Monthly {view_type} keyInsights...")
            keyInsights_all["monthly"][view_type] = generate_key_insights_llm(
                bedrock_client, input_json_data, field_insights_monthly,
                is_ytd=False, view_type=view_type
            )

        # YTD: PY, OB, RF
        for view_type in ['PY', 'OB', 'RF']:
            print(f"  → Generating YTD {view_type} keyInsights...")
            keyInsights_all["ytd"][view_type] = generate_key_insights_llm(
                bedrock_client, input_json_data, field_insights_ytd,
                is_ytd=True, view_type=view_type
            )

        # Store all 6 combinations
        card["keyInsights"] = keyInsights_all

        print("[OK] All 6 insight combinations generated successfully")

    except Exception as e:
        print("[ERROR] LLM insights generation failed - returning null insights")
        print(f"Reason: {e}")
        import traceback
        traceback.print_exc()

        # Return empty/null insights so issue is visible for debugging
        card["actual"]["insight"] = None
        card["target"]["insight"] = None
        card["advanceIndicator"]["insight"] = None
        card["trendVsLast3Months"]["insight"] = None
        card["rolling3MvsPrior3M"]["insight"] = None
        card["segmentMix"]["insight"] = None

        # Empty insights for all 6 combinations
        card["keyInsights"] = {
            "monthly": {
                "PY": [],
                "OB": [],
                "RF": []
            },
            "ytd": {
                "PY": [],
                "OB": [],
                "RF": []
            }
        }

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(card, f, indent=2, ensure_ascii=False)

    print(f"[OK] Secondary card generated: {output_path}")
    print("=" * 80)

    return card


# ---------------------------------------------------------
# MAIN (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":
    input_json_path = "secondary_kpi_output.json"
    output_json_path = "secondary_sales_card.json"

    with open(input_json_path, "r", encoding="utf-8") as f:
        computed_kpi_json = json.load(f)

    card_json = generate_secondary_card_workflow(computed_kpi_json, output_json_path)

    print(f"\n[OK] UI‑ready KPI card generated successfully: {output_json_path}")

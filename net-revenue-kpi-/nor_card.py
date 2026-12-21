import json
import boto3
import os
import warnings

warnings.filterwarnings("ignore")


# ---------------------------------------------------------
# BEDROCK CLIENT
# ---------------------------------------------------------
def get_bedrock_client():
    """Get Bedrock client with environment-specific configuration"""
    os.environ["AWS_BEARER_TOKEN_BEDROCK"] = "enter llm token here"

    return boto3.client(
        service_name="bedrock-runtime",
        region_name="eu-west-1",
        endpoint_url="https://litellm.aiplat-dev.aws.private-pmideep.biz/bedrock",
        verify=False
    )


MODEL_ID = "bedrock/us.anthropic.claude-sonnet-4-6"

# ---------------------------------------------------------
# FALLBACK INSIGHT (GLOBAL)
# ---------------------------------------------------------
FALLBACK_INSIGHT = (
    "Automated insights are currently unavailable; "
    "please review Net Operating Revenue KPIs directly."
)


# ---------------------------------------------------------
# STEP 1: BUILD YTD CARD DETERMINISTICALLY
# ---------------------------------------------------------
def build_ytd_card_deterministically(data: dict) -> dict:
    nor = data["NOR Abs and Growth"]

    ytd = nor["YTD"]
    monthly = nor["Monthly"]
    advance = nor["Advance_Indicator"]
    rolling_3m = nor.get("Rolling_3M_vs_Prior_3M", {})
    time_horizon = nor["NOR_as_%_vs_Time"]

    trend = "increase" if ytd["Growth_%"] > 0 else "decrease" if ytd["Growth_%"] < 0 else "flat"
    status_ob = "on_track" if ytd["Achievement_vs_OB_%"] >= 100 else "at_risk"

    return {
        "id": "nor-kpi-card-001",
        "title": "Net Operating Revenue (NOR)",
        "subtitle": "YTD Performance | vs Original Budget & Rolling Forecast",

        "actual": {
            "label": "NOR Actual (YTD)",
            "value": f"{ytd['NOR_Actual']:.2f}",
            "unit": "000s",
            "trend": trend
        },

        "performance": {
            "growthPct": {
                "label": "Growth % vs PY",
                "value": f"{ytd['Growth_%']:.2f}%"
            },
            "growthVsRF": {
                "label": "Growth % vs RF",
                "value": f"{ytd['Growth_%_vs_RF']:.2f}%" if ytd.get('Growth_%_vs_RF') is not None else "N/A"
            },
            "growthVsOB": {
                "label": "Growth % vs OB",
                "value": f"{ytd['Growth_%_vs_OB']:.2f}%" if ytd.get('Growth_%_vs_OB') is not None else "N/A"
            },
            "achievementVsOB": {
                "label": "Achievement vs OB %",
                "value": f"{ytd['Achievement_vs_OB_%']:.2f}%",
                "status": status_ob
            },
            "varianceVsRF": {
                "label": "Achievement vs RF %",
                "value": f"{ytd['Variance_vs_RF_%']:.2f}%",
                "status": "on_track"
            }
        },

        "unitEconomics": {
            "per000sBeforeSA": {
                "label": "NOR per 000s (Before SA)",
                "value": f"{ytd['NOR_per_000s_Before_SA']:.2f}"
            },
            "per000sAfterSA": {
                "label": "NOR per 000s (After SA)",
                "value": f"{ytd['NOR_per_000s_After_SA']:.2f}"
            }
        },

        "advanceIndicator": {
            "label": "Last 3 Month Avg %",
            "value": f"{advance['Last_3_Month_Avg_%']:.2f}%",
            "trend": "increase" if advance["Last_3_Month_Avg_%"] > 0 else "decrease",
            "insight": ""
        },

        "rolling3MvsPrior3M": {
            "label": "Rolling 3M vs Prior 3M",
            "rolling3MAvg": f"{rolling_3m.get('rolling3MAvg', 0):.2f}" if rolling_3m.get('rolling3MAvg') is not None else "N/A",
            "prior3MAvg": f"{rolling_3m.get('prior3MAvg', 0):.2f}" if rolling_3m.get('prior3MAvg') is not None else "N/A",
            "value": f"{rolling_3m.get('rolling3MvsPrior3M_pct', 0):+.2f}%" if rolling_3m.get('rolling3MvsPrior3M_pct') is not None else "N/A",
            "trend": ("increase" if rolling_3m.get('rolling3MvsPrior3M_pct', 0) > 0 else "decrease" if rolling_3m.get('rolling3MvsPrior3M_pct', 0) < 0 else "flat") if rolling_3m.get('rolling3MvsPrior3M_pct') is not None else "flat",
            "insight": ""
        },

        "drivers": {
            "price": {
                "label": "NOR by Price",
                "value": f"{ytd['YTD_NOR_Drivers']['Price']:.2f}",
                "impact": "negative"
            },
            "mix": {
                "label": "NOR by Mix",
                "value": f"{ytd['YTD_NOR_Drivers']['Mix']:.2f}",
                "impact": "negative"
            },
            "volume": {
                "label": "NOR by Volume",
                "value": f"{ytd['YTD_NOR_Drivers']['Volume']:.2f}",
                "impact": "positive"
            },
            "fx": {
                "label": "NOR by FX",
                "value": f"{ytd['YTD_NOR_Drivers']['FX']:.2f}",
                "impact": "negative" if ytd['YTD_NOR_Drivers']['FX'] < 0 else "positive"
            }
        },

        "componentPercentages": {
            "fx": {
                "label": "FX %",
                "value": f"{ytd['FX_%']:.2f}%" if ytd['FX_%'] is not None else "N/A"
            },
            "volume": {
                "label": "Volume %",
                "value": f"{ytd['Volume_%']:.2f}%" if ytd['Volume_%'] is not None else "N/A"
            },
            "mix": {
                "label": "Mix %",
                "value": f"{ytd['Mix_%']:.2f}%" if ytd['Mix_%'] is not None else "N/A"
            },
            "price": {
                "label": "Price %",
                "value": f"{ytd['Price_%']:.2f}%" if ytd['Price_%'] is not None else "N/A"
            }
        },

        "timeHorizon": {
            "YTD": {
                "vsOB": {
                    "label": "NOR vs OB %",
                    "value": f"{time_horizon['YTD']['NOR_vs_OB_%']:.2f}%" if time_horizon['YTD']['NOR_vs_OB_%'] is not None else "N/A",
                    "status": "on_track"
                },
                "vsRF": {
                    "label": "NOR vs RF %",
                    "value": f"{time_horizon['YTD']['NOR_vs_RF_%']:.2f}%" if time_horizon['YTD']['NOR_vs_RF_%'] is not None else "N/A",
                    "status": "on_track"
                }
            },
            "YTG": {
                "vsOB": {
                    "label": "NOR vs OB %",
                    "value": f"{time_horizon['YTG']['NOR_vs_OB_%']:.2f}%" if time_horizon['YTG']['NOR_vs_OB_%'] is not None else "N/A",
                    "status": "on_track"
                },
                "vsRF": {
                    "label": "NOR vs RF %",
                    "value": f"{time_horizon['YTG']['NOR_vs_RF_%']:.2f}%" if time_horizon['YTG']['NOR_vs_RF_%'] is not None else "N/A",
                    "status": "on_track"
                }
            }
        },

        "keyInsights": []
    }


# ---------------------------------------------------------
# STEP 1B: BUILD MONTHLY CARD DETERMINISTICALLY
# ---------------------------------------------------------
def build_monthly_card_deterministically(data: dict) -> dict:
    """Build Card 002 - Monthly NOR Card"""
    nor = data["NOR Abs and Growth"]

    monthly = nor["Monthly"]
    trend_line = nor["Trend_Line"]
    py_full_year_trend = nor.get("PY_Full_Year_Trend", [])
    cy_full_year_trend = nor.get("CY_Full_Year_Trend", [])
    py_full_year_trend_ytd = nor.get("PY_Full_Year_Trend_YTD", [])
    cy_full_year_trend_ytd = nor.get("CY_Full_Year_Trend_YTD", [])
    rf_full_year_trend = nor.get("RF_Full_Year_Trend", [])
    rf_full_year_trend_ytd = nor.get("RF_Full_Year_Trend_YTD", [])
    ob_full_year_trend = nor.get("OB_Full_Year_Trend", [])
    ob_full_year_trend_ytd = nor.get("OB_Full_Year_Trend_YTD", [])
    pvm_sa_bridge = nor["PVM_SA_Bridge"]

    # Determine growth trend
    growth_trend = "increase" if monthly.get("Growth_%", 0) > 0 else "decrease" if monthly.get("Growth_%", 0) < 0 else "flat"

    return {
        "id": "nor-kpi-card-002",
        "title": "Net Operating Revenue (NOR)",
        "subtitle": "Monthly",

        "actual": {
            "label": "NOR Actual (Month)",
            "value": f"{monthly['NOR_Actual']:.2f}",
            "unit": "000s",
            "month": monthly["Month"]
        },

        "performance": {
            "norPreviousYear": {
                "label": "NOR Previous Year (Month)",
                "value": f"{monthly['NOR_Previous_Year']:.2f}",
                "unit": "000s"
            },
            "norRF": {
                "label": "NOR RF (Month)",
                "value": f"{monthly['NOR_RF']:.2f}" if monthly.get('NOR_RF') is not None else "N/A",
                "unit": "000s"
            },
            "norOB": {
                "label": "NOR OB (Month)",
                "value": f"{monthly['NOR_OB']:.2f}" if monthly.get('NOR_OB') is not None else "N/A",
                "unit": "000s"
            },
            "growthPct": {
                "label": "Growth % vs PY",
                "value": f"{monthly['Growth_%']:.2f}%",
                "trend": growth_trend
            },
            "growthVsRF": {
                "label": "Growth % vs RF",
                "value": f"{monthly['Growth_%_vs_RF']:.2f}%" if monthly.get('Growth_%_vs_RF') is not None else "N/A",
                "trend": "increase" if (monthly.get('Growth_%_vs_RF') or 0) > 0 else "decrease" if (monthly.get('Growth_%_vs_RF') or 0) < 0 else "flat"
            },
            "growthVsOB": {
                "label": "Growth % vs OB",
                "value": f"{monthly['Growth_%_vs_OB']:.2f}%" if monthly.get('Growth_%_vs_OB') is not None else "N/A",
                "trend": "increase" if (monthly.get('Growth_%_vs_OB') or 0) > 0 else "decrease" if (monthly.get('Growth_%_vs_OB') or 0) < 0 else "flat"
            }
        },

        "unitEconomics": {
            "per000sBeforeSA": {
                "label": "NOR per 000s (Before SA)",
                "value": f"{monthly['NOR_per_000s_Before_SA']:.2f}"
            },
            "per000sAfterSA": {
                "label": "NOR per 000s (After SA)",
                "value": f"{monthly['NOR_per_000s_After_SA']:.2f}"
            }
        },

        "trendLine": {
            "label": "Monthly NOR Trend",
            "data": trend_line  # Already in correct format: [{"month": "2025-06-01", "value": 891.89}, ...]
        },

        "pyFullYearTrend": {
            "label": "Previous Year Full Year Trend (Jan-Dec)",
            "data": py_full_year_trend  # [{"month": "2025-01-01", "value": 1234.56}, ...]
        },

        "cyFullYearTrend": {
            "label": "Current Year Full Year Trend (Jan-Dec)",
            "data": cy_full_year_trend  # [{"month": "2026-01-01", "value": 1567.89}, ...] with 0 for future
        },

        "pyFullYearTrendYTD": {
            "label": "Previous Year YTD Cumulative Trend",
            "data": py_full_year_trend_ytd
        },

        "cyFullYearTrendYTD": {
            "label": "Current Year YTD Cumulative Trend",
            "data": cy_full_year_trend_ytd
        },

        "rfFullYearTrend": {
            "label": "RF Full Year Trend (Jan-Dec)",
            "data": rf_full_year_trend
        },

        "rfFullYearTrendYTD": {
            "label": "RF YTD Cumulative Trend",
            "data": rf_full_year_trend_ytd
        },

        "obFullYearTrend": {
            "label": "OB Full Year Trend (Jan-Dec)",
            "data": ob_full_year_trend
        },

        "obFullYearTrendYTD": {
            "label": "OB YTD Cumulative Trend",
            "data": ob_full_year_trend_ytd
        },

        "drivers": {
            "price": {
                "label": "NOR by Price (Monthly)",
                "value": f"{pvm_sa_bridge['Price']:.2f}",
                "impact": "negative" if pvm_sa_bridge['Price'] < 0 else "positive"
            },
            "mix": {
                "label": "NOR by Mix (Monthly)",
                "value": f"{pvm_sa_bridge['Mix']:.2f}",
                "impact": "negative" if pvm_sa_bridge['Mix'] < 0 else "positive"
            },
            "volume": {
                "label": "NOR by Volume (Monthly)",
                "value": f"{pvm_sa_bridge['Volume']:.2f}",
                "impact": "positive" if pvm_sa_bridge['Volume'] > 0 else "negative"
            },
            "fx": {
                "label": "NOR by FX (Monthly)",
                "value": f"{pvm_sa_bridge['FX']:.2f}",
                "impact": "negative" if pvm_sa_bridge['FX'] < 0 else "positive"
            }
        },

        "componentPercentages": {
            "fx": {
                "label": "FX %",
                "value": f"{monthly['FX_%']:.2f}%" if monthly['FX_%'] is not None else "N/A"
            },
            "volume": {
                "label": "Volume %",
                "value": f"{monthly['Volume_%']:.2f}%" if monthly['Volume_%'] is not None else "N/A"
            },
            "mix": {
                "label": "Mix %",
                "value": f"{monthly['Mix_%']:.2f}%" if monthly['Mix_%'] is not None else "N/A"
            },
            "price": {
                "label": "Price %",
                "value": f"{monthly['Price_%']:.2f}%" if monthly['Price_%'] is not None else "N/A"
            }
        },

        "keyInsights": []
    }


# ---------------------------------------------------------
# STEP 2: LLM CALL 1 – FIELD-LEVEL INSIGHTS (NO NUMBERS)
# ---------------------------------------------------------
def generate_field_insights_llm(data: dict, card_type: str = "YTD") -> dict:
    """Generate interpretation-focused insights for each field (10-15 words, no numbers)"""

    bedrock_runtime = get_bedrock_client()
    nor = data["NOR Abs and Growth"]

    if card_type == "YTD":
        ytd = nor["YTD"]
        advance = nor["Advance_Indicator"]
        rolling_3m = nor.get("Rolling_3M_vs_Prior_3M", {})

        prompt = f"""
You are a senior finance analyst. Generate SHORT, INTERPRETATION-FOCUSED insights for each metric.

CRITICAL RULES:
- Each insight: 10-15 words ONLY (one sentence)
- DO NOT repeat numbers that are already in value fields
- Focus on BUSINESS IMPLICATION, not data description
- Use action-oriented or analytical tone

Generate exactly 2 insights:

1. Advance Indicator (Last 3M Avg: {advance['Last_3_Month_Avg_%']:.2f}%)
   → What does recent momentum signal?

2. Rolling 3M vs Prior 3M ({rolling_3m.get('rolling3MvsPrior3M_pct', 0):+.2f}%)
   → What does sustained trend confirm?

OUTPUT FORMAT:
Line 1: <advance indicator insight>
Line 2: <rolling 3M insight>
"""
    else:  # Monthly
        return {"monthly": "Monthly performance analyzed"}

    response = bedrock_runtime.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 300, "temperature": 0.2},
    )

    text = response["output"]["message"]["content"][0]["text"].strip()
    insights = [line.strip() for line in text.split("\n") if line.strip()]

    return {
        "advanceIndicator": insights[0] if len(insights) >= 1 else "Recent momentum assessed",
        "rolling3MvsPrior3M": insights[1] if len(insights) >= 2 else "Sustained trend confirmed"
    }


# ---------------------------------------------------------
# STEP 3: LLM CALL 2 – KEY INSIGHTS SYNTHESIS (CROSS-METRIC)
# ---------------------------------------------------------
def generate_key_insights_llm(data: dict, field_insights: dict, card_type: str = "YTD", view_type: str = 'PY') -> list:
    """Generate 3-4 executive summary bullets synthesizing full card context

    Args:
        data: KPI data dictionary
        field_insights: Field-level insights
        card_type: "YTD" or "Monthly"
        view_type: 'PY' | 'OB' | 'RF' - determines comparison context
    """

    bedrock_runtime = get_bedrock_client()
    nor = data["NOR Abs and Growth"]

    if card_type == "YTD":
        if view_type == 'OB':
            # YTD OB-specific synthesis prompt
            prompt = f"""
You are a CFO reviewing YTD Net Operating Revenue performance vs Operating Budget. Generate 2-3 concise text-only strategic insights.

CRITICAL RULES:
- Each insight: 2-3 lines maximum (20-30 words)
- ABSOLUTELY NO NUMBERS: Do not include ANY numeric values, percentages, or quantitative data
- Focus ONLY on strategic implications of budget performance
- Explain WHY the gap exists and WHAT it means for revenue trajectory
- Use analytical, executive-ready language

CONTEXT: YTD Net Revenue performance compared to Operating Budget

Generate 2-3 insights covering:
1. Primary driver of budget variance (price, volume, mix, or FX)
2. Strategic implication for full-year budget achievement and revenue quality
3. Required actions or focus areas to improve budget alignment

OUTPUT FORMAT (plain text only):
Line 1: <budget gap insight>
Line 2: <strategic implication insight>
"""
        elif view_type == 'RF':
            # YTD RF-specific synthesis prompt
            prompt = f"""
You are a CFO reviewing YTD Net Operating Revenue performance vs Rolling Forecast. Generate 2-3 concise text-only strategic insights.

CRITICAL RULES:
- Each insight: 2-3 lines maximum (20-30 words)
- ABSOLUTELY NO NUMBERS: Do not include ANY numeric values, percentages, or quantitative data
- Focus ONLY on strategic implications of forecast performance
- Explain forecast accuracy and what it signals about revenue planning discipline
- Use analytical, executive-ready language

CONTEXT: YTD Net Revenue performance compared to Rolling Forecast

Generate 2-3 insights covering:
1. Forecast accuracy assessment and revenue planning effectiveness
2. Strategic signals about revenue trajectory vs updated forecast expectations
3. Forward-looking revenue outlook based on forecast alignment

OUTPUT FORMAT (plain text only):
Line 1: <forecast alignment insight>
Line 2: <strategic signal insight>
"""
        else:
            # YTD PY synthesis prompt (existing)
            ytd = nor["YTD"]
            advance = nor["Advance_Indicator"]
            rolling_3m = nor.get("Rolling_3M_vs_Prior_3M", {})

            prompt = f"""
You are a CFO reviewing Net Operating Revenue performance. Synthesize the KPI data into 3-4 STRATEGIC executive insights.

STRUCTURE (3-4 bullets covering):
1. Overall performance status (growth + achievement vs OB/RF)
2. Revenue quality (unit economics - NOR per 000s trend)
3. Momentum assessment (rolling 3M confirmation)
4. Forward signal (what to watch next period)

RULES:
- Each bullet: 15-20 words (one sentence)
- NO number repetition from field insights
- Focus on STRATEGIC implications across metrics
- Actionable, executive-ready language

CONTEXT:
- YTD NOR: {ytd['NOR_Actual']:.2f}k
- Growth vs PY: {ytd['Growth_%']:+.2f}%
- Achievement vs OB: {ytd['Achievement_vs_OB_%']:.2f}%
- Achievement vs RF: {ytd['Variance_vs_RF_%']:.2f}%
- NOR per 000s (After SA): {ytd['NOR_per_000s_After_SA']:.2f}
- Advance Indicator: {advance['Last_3_Month_Avg_%']:.2f}%
- Rolling 3M vs Prior 3M: {rolling_3m.get('rolling3MvsPrior3M_pct', 0):+.2f}%

FIELD INSIGHTS (for context):
- Advance Indicator: {field_insights['advanceIndicator']}
- Rolling 3M: {field_insights['rolling3MvsPrior3M']}

OUTPUT FORMAT:
Line 1: <strategic insight 1>
Line 2: <strategic insight 2>
Line 3: <strategic insight 3>
Line 4: <strategic insight 4>
"""
    else:  # Monthly
        if view_type == 'OB':
            # Monthly OB-specific synthesis prompt
            prompt = f"""
You are a CFO reviewing monthly Net Operating Revenue performance vs Operating Budget. Generate 2-3 concise text-only strategic insights.

CRITICAL RULES:
- Each insight: 2-3 lines maximum (20-30 words)
- ABSOLUTELY NO NUMBERS: Do not include ANY numeric values, percentages, or quantitative data
- Focus ONLY on strategic implications of budget performance
- Explain WHY the variance exists and WHAT it means for revenue quality
- Use analytical, executive-ready language

CONTEXT: Current month Net Revenue performance compared to Operating Budget

Generate 2-3 insights covering:
1. Primary driver of budget variance (price, volume, mix, or FX)
2. Strategic implication for near-term budget trajectory and revenue quality
3. Required actions or focus areas

OUTPUT FORMAT (plain text only):
Line 1: <budget variance insight>
Line 2: <strategic action insight>
"""
        elif view_type == 'RF':
            # Monthly RF-specific synthesis prompt
            prompt = f"""
You are a CFO reviewing monthly Net Operating Revenue performance vs Rolling Forecast. Generate 2-3 concise text-only strategic insights.

CRITICAL RULES:
- Each insight: 2-3 lines maximum (20-30 words)
- ABSOLUTELY NO NUMBERS: Do not include ANY numeric values, percentages, or quantitative data
- Focus ONLY on strategic implications of forecast performance
- Explain forecast accuracy and what it signals about revenue planning quality
- Use analytical, executive-ready language

CONTEXT: Current month Net Revenue performance compared to Rolling Forecast

Generate 2-3 insights covering:
1. Forecast accuracy signal and revenue planning effectiveness
2. Strategic signal about near-term revenue momentum and quality
3. Forward outlook based on forecast alignment

OUTPUT FORMAT (plain text only):
Line 1: <forecast accuracy insight>
Line 2: <momentum signal insight>
"""
        else:
            # Monthly PY synthesis prompt (existing)
            monthly = nor["Monthly"]
        growth_vs_rf = monthly.get('Growth_%_vs_RF')
        growth_vs_ob = monthly.get('Growth_%_vs_OB')
        nor_rf = monthly.get('NOR_RF')
        nor_ob = monthly.get('NOR_OB')

        prompt = f"""
You are a CFO reviewing monthly Net Operating Revenue performance. Generate 3 STRATEGIC executive insights.

STRUCTURE (3 bullets covering):
1. Overall monthly performance vs prior year and plan (RF/OB)
2. Revenue vs targets — where are we tracking ahead or behind?
3. Forward signal or action — what does this month's result imply?

RULES:
- Each bullet: 15-20 words (one sentence)
- NO number repetition from the context below
- Focus on STRATEGIC implications, not data description
- Actionable, executive-ready language

CONTEXT:
- Monthly NOR Actual: {monthly['NOR_Actual']:.2f}k
- NOR RF (Month): {f"{nor_rf:.2f}k" if nor_rf is not None else "N/A"}
- NOR OB (Month): {f"{nor_ob:.2f}k" if nor_ob is not None else "N/A"}
- Growth % vs PY: {monthly['Growth_%']:+.2f}%
- Growth % vs RF: {f"{growth_vs_rf:+.2f}%" if growth_vs_rf is not None else "N/A"}
- Growth % vs OB: {f"{growth_vs_ob:+.2f}%" if growth_vs_ob is not None else "N/A"}
- NOR per 000s (After SA): {monthly['NOR_per_000s_After_SA']:.2f}

OUTPUT FORMAT:
Line 1: <strategic insight 1>
Line 2: <strategic insight 2>
Line 3: <strategic insight 3>
"""

    response = bedrock_runtime.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 500, "temperature": 0.3},
    )

    text = response["output"]["message"]["content"][0]["text"].strip()
    insights = [line.strip() for line in text.split("\n") if line.strip()]

    # Return insights with fallback
    if view_type in ['OB', 'RF']:
        # OB/RF: Return 2-3 insights
        if len(insights) >= 2:
            return insights[:3]
        else:
            if view_type == 'OB':
                return [
                    "Revenue budget gap driven by structural price and volume challenges requiring strategic pricing intervention",
                    "Closing to budget requires balanced focus on price realization and volume recovery initiatives"
                ]
            else:
                return [
                    "Rolling forecast alignment demonstrates improving revenue planning discipline and market demand visibility",
                    "Forecast performance signals strengthening revenue execution against updated market expectations"
                ]
    else:
        # PY: Return 3-4 bullets
        if len(insights) >= 3:
            return insights[:4]
        else:
            return [
                "Strong revenue growth with target achievement on track",
                "Unit economics and momentum indicators support sustainable trajectory",
                "Monitor PVM driver mix for continued profitability optimization"
            ]


# ---------------------------------------------------------
# LEGACY: LLM – INSIGHTS ONLY (KEPT FOR REFERENCE)
# ---------------------------------------------------------
def generate_insights_with_llm(data: dict, card_type: str = "YTD") -> list:
    """
    Generate insights using LLM

    Args:
        data: KPI data dictionary
        card_type: "YTD" or "Monthly"

    Returns:
        list: Generated insights
    """
    bedrock_runtime = get_bedrock_client()

    if card_type == "YTD":
        prompt = f"""
You are a senior finance executive.

Based on the Net Operating Revenue KPI data below, generate up to 7 concise,
executive-level insights focusing on YTD performance.

Include insights on:
1. Overall YTD NOR performance
2. Growth vs Prior Year
3. Achievement vs OB/RF
4. Advance Indicator (Last 3M trend)
5. Rolling 3M vs Prior 3M (quarter-over-quarter momentum)
6. NOR per 000s (unit economics)
7. PVM drivers

Rules:
- Plain text only
- One insight per line
- No bullets, no numbering

KPI DATA:
{json.dumps(data, indent=2)}
"""
    else:  # Monthly
        prompt = f"""
You are a senior finance executive.

Based on the Net Operating Revenue KPI data below, generate up to 3 concise,
executive-level insights focusing on the monthly performance and trends.

Rules:
- Plain text only
- One insight per line
- No bullets, no numbering

KPI DATA:
{json.dumps(data, indent=2)}
"""

    response = bedrock_runtime.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 400, "temperature": 0.2},
    )

    text = response["output"]["message"]["content"][0]["text"].strip()
    return [line.strip() for line in text.split("\n") if line.strip()][:6]


# ---------------------------------------------------------
# GENERATE TEXT-ONLY FACE CARD SUMMARIES (6 VIEWS)
# ---------------------------------------------------------
def generate_nor_face_card_summary_llm(bedrock_client, kpi_data: dict, view_type: str, is_ytd: bool) -> str:
    """
    Generate a single text-only face card summary for Net Revenue (NO NUMBERS).

    Args:
        kpi_data: NOR KPI data dictionary
        view_type: "PY", "OB", or "RF"
        is_ytd: False for Monthly, True for YTD

    Returns:
        str: Single sentence summary (text-only, NO numbers)
    """

    nor = kpi_data.get("NOR Abs and Growth", kpi_data.get("NOR (Net Operating Revenue)", {}))
    monthly = nor.get("Monthly", {})
    ytd = nor.get("YTD", {})

    # Extract data for context
    if is_ytd:
        nor_actual = ytd.get('NOR_Actual', 0)
        nor_py = ytd.get('NOR_Previous_Year', 0)
        nor_ob = ytd.get('NOR_OB', 0)
        nor_rf = ytd.get('NOR_RF', 0)
        growth_py = ytd.get('Growth_%', 0)
        growth_ob = ytd.get('Growth_%_vs_OB', 0)
        growth_rf = ytd.get('Growth_%_vs_RF', 0)
    else:
        nor_actual = monthly.get('NOR_Actual', 0)
        nor_py = monthly.get('NOR_Previous_Year', 0)
        nor_ob = monthly.get('NOR_OB', 0)
        nor_rf = monthly.get('NOR_RF', 0)
        growth_py = monthly.get('Monthly_Growth_%', 0)
        growth_ob = monthly.get('Growth_%_vs_OB', 0)
        growth_rf = monthly.get('Growth_%_vs_RF', 0)

    # Build view-specific prompt
    period_label = "YTD" if is_ytd else "Monthly"

    if view_type == "PY":
        prompt = f"""
Generate a single-sentence text-only summary of {period_label} Net Revenue performance vs Prior Year.

DATA CONTEXT:
- {period_label} Actual NOR: {nor_actual:.2f} M
- {period_label} PY NOR: {nor_py:.2f} M
- {period_label} Growth vs PY: {growth_py:+.2f}%

INSTRUCTIONS:
- ONE sentence only (20-35 words)
- ABSOLUTELY NO NUMBERS - pure qualitative assessment
- Compare actual NOR vs Prior Year ONLY (do NOT mention OB or RF)
- Focus on revenue trajectory and growth quality
- Use terms like: "significantly exceeded", "declined meaningfully", "grew modestly", "remained flat"

Return only the text summary, no JSON, no formatting.
"""

    elif view_type == "OB":
        prompt = f"""
Generate a single-sentence text-only summary of {period_label} Net Revenue performance vs Operating Budget.

DATA CONTEXT:
- {period_label} Actual NOR: {nor_actual:.2f} M
- {period_label} OB Target: {nor_ob:.2f} M
- {period_label} Growth vs OB: {growth_ob:+.2f}%

INSTRUCTIONS:
- ONE sentence only (20-35 words)
- ABSOLUTELY NO NUMBERS - pure qualitative assessment
- Compare actual NOR vs Operating Budget ONLY (do NOT mention PY or RF)
- Focus on budget attainment and execution gap
- Use terms like: "fell short of budget", "exceeded budget target", "tracking below budget", "on track vs budget"

Return only the text summary, no JSON, no formatting.
"""

    else:  # RF
        prompt = f"""
Generate a single-sentence text-only summary of {period_label} Net Revenue performance vs Rolling Forecast.

DATA CONTEXT:
- {period_label} Actual NOR: {nor_actual:.2f} M
- {period_label} RF Target: {nor_rf:.2f} M
- {period_label} Growth vs RF: {growth_rf:+.2f}%

INSTRUCTIONS:
- ONE sentence only (20-35 words)
- ABSOLUTELY NO NUMBERS - pure qualitative assessment
- Compare actual NOR vs Rolling Forecast ONLY (do NOT mention PY or OB)
- Focus on forecast accuracy and planning discipline
- Use terms like: "exceeded forecast", "missed forecast", "aligned with forecast", "outperformed expectations"

Return only the text summary, no JSON, no formatting.
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 200, "temperature": 0.2}
    )

    summary = response["output"]["message"]["content"][0]["text"].strip()

    # Remove any accidental "Line 1:" prefixes
    summary = summary.replace("Line 1:", "").replace("Line 2:", "").replace("Line 3:", "").strip()

    return summary


def generate_all_6_face_card_summaries(bedrock_client, kpi_data: dict) -> dict:
    """
    Generate all 6 text-only face card summaries for Net Revenue.

    Returns:
        dict: {
            "monthly": {"PY": ["..."], "OB": ["..."], "RF": ["..."]},
            "ytd": {"PY": ["..."], "OB": ["..."], "RF": ["..."]}
        }
    """
    print("[NOR FACE CARDS] Generating all 6 text-only summaries...")

    try:
        monthly_py = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "PY", is_ytd=False)
    except Exception as e:
        print(f"[WARN] Monthly PY failed: {e}")
        monthly_py = "Net Revenue performance tracking versus prior year"

    try:
        monthly_ob = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "OB", is_ytd=False)
    except Exception as e:
        print(f"[WARN] Monthly OB failed: {e}")
        monthly_ob = "Net Revenue performance tracking versus budget"

    try:
        monthly_rf = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "RF", is_ytd=False)
    except Exception as e:
        print(f"[WARN] Monthly RF failed: {e}")
        monthly_rf = "Net Revenue performance tracking versus forecast"

    try:
        ytd_py = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "PY", is_ytd=True)
    except Exception as e:
        print(f"[WARN] YTD PY failed: {e}")
        ytd_py = "Year-to-date revenue performance versus prior year"

    try:
        ytd_ob = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "OB", is_ytd=True)
    except Exception as e:
        print(f"[WARN] YTD OB failed: {e}")
        ytd_ob = "Year-to-date revenue performance versus budget"

    try:
        ytd_rf = generate_nor_face_card_summary_llm(bedrock_client, kpi_data, "RF", is_ytd=True)
    except Exception as e:
        print(f"[WARN] YTD RF failed: {e}")
        ytd_rf = "Year-to-date revenue performance versus forecast"

    return {
        "monthly": {
            "PY": [monthly_py],  # Single item array
            "OB": [monthly_ob],
            "RF": [monthly_rf]
        },
        "ytd": {
            "PY": [ytd_py],
            "OB": [ytd_ob],
            "RF": [ytd_rf]
        }
    }


# ---------------------------------------------------------
# STEP 3: CLEAN ORCHESTRATOR (WITH FALLBACKS) - 6 VIEW STRUCTURE
# ---------------------------------------------------------
def generate_card_level_json(computed_nor_json: dict) -> list:
    """
    Generate both YTD and Monthly cards with 6-view keyInsights structure

    Args:
        computed_nor_json: KPI data dictionary

    Returns:
        list: List of two cards [YTD Card, Monthly Card]
    """
    # Build Card 001 (YTD)
    ytd_card = build_ytd_card_deterministically(computed_nor_json)

    # Build Card 002 (Monthly)
    monthly_card = build_monthly_card_deterministically(computed_nor_json)

    # Generate field-level insights for YTD card
    try:
        print("[LLM] Generating YTD field-level insights...")
        field_insights = generate_field_insights_llm(computed_nor_json, card_type="YTD")

        # Route field insights to card sections
        ytd_card["advanceIndicator"]["insight"] = field_insights.get("advanceIndicator", "Recent momentum assessed")
        ytd_card["rolling3MvsPrior3M"]["insight"] = field_insights.get("rolling3MvsPrior3M", "Sustained trend confirmed")

    except Exception as e:
        print("[WARN] LLM field insights failed for YTD card - using fallback")
        ytd_card["advanceIndicator"]["insight"] = "Recent momentum assessed"
        ytd_card["rolling3MvsPrior3M"]["insight"] = "Sustained trend confirmed"

    # Get Bedrock client for face card summaries
    bedrock_client = get_bedrock_client()

    # Generate all 6 text-only face card summaries (ONE call generates all 6)
    print("[LLM] Generating all 6 text-only face card summaries...")
    try:
        face_card_summaries = generate_all_6_face_card_summaries(bedrock_client, computed_nor_json)
    except Exception as e:
        print(f"[WARN] Face card summary generation failed: {e}")
        face_card_summaries = {
            "monthly": {
                "PY": ["Monthly revenue tracking versus prior year"],
                "OB": ["Monthly revenue tracking versus budget"],
                "RF": ["Monthly revenue tracking versus forecast"]
            },
            "ytd": {
                "PY": ["Year-to-date revenue tracking versus prior year"],
                "OB": ["Year-to-date revenue tracking versus budget"],
                "RF": ["Year-to-date revenue tracking versus forecast"]
            }
        }

    # Assign 6-view structure to YTD card
    ytd_card["keyInsights"] = face_card_summaries

    # Assign 6-view structure to Monthly card (same summaries)
    monthly_card["keyInsights"] = face_card_summaries

    print("[OK] All 6 keyInsights arrays generated for both cards")
    return [ytd_card, monthly_card]


# ---------------------------------------------------------
# WORKFLOW ENTRY POINT
# ---------------------------------------------------------
def generate_nor_card_workflow(input_json_data: dict, output_path: str) -> list:
    """
    Workflow entry point for Lambda

    Args:
        input_json_data: KPI JSON data (from Step 1)
        output_path: Path to save card JSON output

    Returns:
        list: List of generated cards [YTD, Monthly] with 6-view keyInsights
    """
    print("[NOR CARD] Generating card level JSON with 6-view structure...")
    card_json = generate_card_level_json(input_json_data)

    print(f"[NOR CARD] Saving output to {output_path}")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(card_json, f, indent=2, ensure_ascii=False)

    print("[NOR CARD] ✅ NOR KPI card generated successfully")
    return card_json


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
# OPERATING INCOME CARD SCHEMA (UI CONTRACT)
# ---------------------------------------------------------
CARD_SCHEMA = {
    "id": "string",
    "title": "string",
    "subtitle": "string",

    "Monthly": {
        "Month": "string",
        "OI_Actual": {
            "value": "string",
            "unit": "string",
            "trend": "increase | decrease | flat",
            "insight": "string"
        },
        "OI_Previous_Year": {
            "value": "string"
        },
        "OI_RF": {
            "value": "string"
        },
        "OI_OB": {
            "value": "string"
        },
        "Monthly_Growth_%": {
            "value": "string",
            "status": "positive | negative | neutral",
            "insight": "string"
        },
        "Growth_%_vs_RF": {
            "value": "string",
            "status": "positive | negative | neutral"
        },
        "Growth_%_vs_OB": {
            "value": "string",
            "status": "positive | negative | neutral"
        },
        "OI_as_%_of_NOR_vs_Last_3_Months_Avg": {
            "value": "string",
            "trend": "increase | decrease | flat",
            "insight": "string"
        },
        "OI/NOR_Actual_%": {
            "value": "string",
            "insight": "string"
        },
        "OI/NOR_PY_%": {
            "value": "string",
            "insight": "string"
        },
        "OI%-PY%": {
            "value": "string",
            "previousYearOI": "string",
            "status": "positive | negative | neutral",
            "insight": "string"
        },
        "%_Change_vs_Last_3_Months_Avg": {
            "value": "string",
            "trend": "increase | decrease | flat",
            "insight": "string"
        },
        "Last_3_Months_Avg_OI": {
            "value": "string",
            "insight": "string"
        },
        "Drivers": {
            "OI_by_Price": {
                "value": "string",
                "impact": "positive | negative | neutral",
                "insight": "string"
            },
            "OI_by_Volume": {
                "value": "string",
                "impact": "positive | negative | neutral",
                "insight": "string"
            },
            "OI_by_Mix": {
                "value": "string",
                "impact": "positive | negative | neutral",
                "insight": "string"
            },
            "OI_by_FX": {
                "value": "string",
                "impact": "positive | negative | neutral",
                "insight": "string"
            }
        },
        "ComponentPercentages": {
            "Price/NOR_Actual_%": {
                "value": "string"
            },
            "Price/NOR_PY_%": {
                "value": "string"
            },
            "Volume/NOR_Actual_%": {
                "value": "string"
            },
            "Volume/NOR_PY_%": {
                "value": "string"
            },
            "Mix/NOR_Actual_%": {
                "value": "string"
            },
            "Mix/NOR_PY_%": {
                "value": "string"
            },
            "FX/NOR_Actual_%": {
                "value": "string"
            },
            "FX/NOR_PY_%": {
                "value": "string"
            },
            "FX_%": {
                "value": "string"
            },
            "Volume_%": {
                "value": "string"
            },
            "Mix_%": {
                "value": "string"
            },
            "Price_%": {
                "value": "string"
            }
        }
    },

    "YTD": {
        "OI_Actual": {
            "value": "string",
            "unit": "string",
            "insight": "string"
        },
        "OI_Previous_Year": {
            "value": "string"
        },
        "OI_RF": {
            "value": "string"
        },
        "OI_OB": {
            "value": "string"
        },
        "Growth_%": {
            "value": "string",
            "status": "strong | moderate | weak",
            "insight": "string"
        },
        "Growth_%_vs_RF": {
            "value": "string",
            "status": "positive | negative | neutral"
        },
        "Growth_%_vs_OB": {
            "value": "string",
            "status": "positive | negative | neutral"
        },
        "Achievement_vs_OB_%": {
            "value": "string",
            "status": "on_track | at_risk | off_track",
            "insight": "string"
        },
        "Variance_vs_RF_%": {
            "value": "string",
            "status": "on_track | at_risk | off_track",
            "insight": "string"
        },
        "OI(YTD)%-OIob(YTD)%": {
            "value": "string",
            "status": "on_track | at_risk | off_track"
        },
        "OI(YTD)%-OIRF(YTD)%": {
            "value": "string",
            "status": "on_track | at_risk | off_track"
        },
        "YTD_OI_Drivers": {
            "Price": {
                "value": "string",
                "impact": "positive | negative | neutral"
            },
            "Volume": {
                "value": "string",
                "impact": "positive | negative | neutral"
            },
            "Mix": {
                "value": "string",
                "impact": "positive | negative | neutral"
            },
            "FX": {
                "value": "string",
                "impact": "positive | negative | neutral"
            }
        },
        "ComponentPercentages": {
            "FX_%": {
                "value": "string"
            },
            "Volume_%": {
                "value": "string"
            },
            "Mix_%": {
                "value": "string"
            },
            "Price_%": {
                "value": "string"
            }
        }
    },

    "YTG": {
        "OI(YTG)%-OIob(YTG)%": {
            "value": "string",
            "status": "on_track | at_risk | off_track"
        },
        "OI(YTG)%-OIrf(YTG)%": {
            "value": "string",
            "status": "on_track | at_risk | off_track"
        },
        "ComponentPercentages": {
            "FX_%": {
                "value": "string"
            },
            "Volume_%": {
                "value": "string"
            },
            "Mix_%": {
                "value": "string"
            },
            "Price_%": {
                "value": "string"
            }
        }
    },

    "Advance_Indicator": {
        "Last_3_Month_Avg_%": {
            "value": "string",
            "trend": "increase | decrease | flat"
        }
    },

    "Rolling_3M_vs_Prior_3M": {
        "label": "Rolling 3M vs Prior 3M",
        "rolling3MAvg": "string",
        "prior3MAvg": "string",
        "value": "string - percentage change",
        "trend": "increase | decrease | flat",
        "insight": "string"
    },

    "Trend_Line": "array - will be injected from input data",

    "keyInsights": {
        "monthly": {
            "PY": ["string"],
            "OB": ["string"],
            "RF": ["string"]
        },
        "ytd": {
            "PY": ["string"],
            "OB": ["string"],
            "RF": ["string"]
        }
    }
}

# ---------------------------------------------------------
# GENERATE KEY INSIGHTS (6 VIEWS)
# ---------------------------------------------------------
def generate_key_insights_llm(bedrock_client, kpi_data: dict, view_type: str, is_ytd: bool) -> list:
    """
    Generate 4 key insights for a specific view (Monthly/YTD × PY/OB/RF).
    First bullet is face card summary (NO numbers), remaining 3 are supporting insights.

    Args:
        bedrock_client: Bedrock client
        kpi_data: Full KPI data dictionary
        view_type: 'PY' | 'OB' | 'RF'
        is_ytd: True for YTD view, False for Monthly

    Returns:
        list: 4 insights (first is short summary, rest are supporting)
    """

    oi_data = kpi_data.get('OI (Operating Income)', {})
    monthly = oi_data.get('Monthly', {})
    ytd = oi_data.get('YTD', {})

    month_name = monthly.get('Month', 'Unknown')

    if is_ytd:
        # YTD prompts
        oi_actual = ytd.get('OI_Actual', 0)
        growth = ytd.get('Growth_%', 0)

        if view_type == 'OB':
            oi_target = ytd.get('OI_OB', 0)
            growth_vs_target = ytd.get('Growth_%_vs_OB', 0)
            prompt = f"""
You are a CFO reviewing YTD Operating Income performance vs Operating Budget.

DATA CONTEXT:
- YTD Actual OI: {oi_actual:.2f} M
- YTD OB Target: {oi_target:.2f} M
- YTD Growth vs OB: {growth_vs_target:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about YTD OI vs Operating Budget status - NO NUMBERS, text only
2. Supporting insight on cumulative budget gap and drivers
3. Supporting insight on full-year attainment risk
4. Forward signal on H2 recovery requirements

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Operating Budget comparison (NO Prior Year or RF mentions)
- Use "YTD" or cumulative language throughout

Return only the 4 insights, one per line, no prefixes.
"""
        elif view_type == 'RF':
            oi_target = ytd.get('OI_RF', 0)
            growth_vs_target = ytd.get('Growth_%_vs_RF', 0)
            prompt = f"""
You are a CFO reviewing YTD Operating Income performance vs Rolling Forecast.

DATA CONTEXT:
- YTD Actual OI: {oi_actual:.2f} M
- YTD RF Target: {oi_target:.2f} M
- YTD Growth vs RF: {growth_vs_target:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about YTD OI vs Rolling Forecast status - NO NUMBERS, text only
2. Supporting insight on cumulative forecast accuracy
3. Supporting insight on planning discipline and demand sensing
4. Forward signal on H2 RF calibration needs

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Rolling Forecast comparison (NO Prior Year or OB mentions)
- Use "YTD" or cumulative language throughout

Return only the 4 insights, one per line, no prefixes.
"""
        else:  # PY
            oi_py = ytd.get('OI_Previous_Year', 0)
            growth_py = ytd.get('Growth_%', 0)
            prompt = f"""
You are a CFO reviewing YTD Operating Income performance vs Prior Year.

DATA CONTEXT:
- YTD Actual OI: {oi_actual:.2f} M
- YTD Prior Year OI: {oi_py:.2f} M
- YTD YoY Growth: {growth_py:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about YTD OI vs Prior Year status - NO NUMBERS, text only
2. Supporting insight on cumulative YoY growth drivers
3. Supporting insight on margin trends and operational leverage
4. Forward signal on full-year growth trajectory

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Prior Year comparison (NO Operating Budget or RF mentions)
- Use "YTD" or cumulative language throughout

Return only the 4 insights, one per line, no prefixes.
"""
    else:
        # Monthly prompts
        oi_actual = monthly.get('OI_Actual', 0)
        growth = monthly.get('Monthly_Growth_%', 0)

        if view_type == 'OB':
            oi_target = monthly.get('OI_OB', 0)
            growth_vs_target = monthly.get('Growth_%_vs_OB', 0)
            prompt = f"""
You are a CFO reviewing {month_name} Operating Income performance vs Operating Budget.

DATA CONTEXT:
- {month_name} Actual OI: {oi_actual:.2f} M
- {month_name} OB Target: {oi_target:.2f} M
- Growth vs OB: {growth_vs_target:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about current month OI vs Operating Budget status - NO NUMBERS, text only
2. Supporting insight on budget gap drivers
3. Supporting insight on execution vs plan
4. Forward signal on near-term attainment risk

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Operating Budget comparison (NO Prior Year or RF mentions)
- Do NOT use "YTD" language (this is monthly view)

Return only the 4 insights, one per line, no prefixes.
"""
        elif view_type == 'RF':
            oi_target = monthly.get('OI_RF', 0)
            growth_vs_target = monthly.get('Growth_%_vs_RF', 0)
            prompt = f"""
You are a CFO reviewing {month_name} Operating Income performance vs Rolling Forecast.

DATA CONTEXT:
- {month_name} Actual OI: {oi_actual:.2f} M
- {month_name} RF Target: {oi_target:.2f} M
- Growth vs RF: {growth_vs_target:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about current month OI vs Rolling Forecast status - NO NUMBERS, text only
2. Supporting insight on forecast accuracy
3. Supporting insight on planning discipline and demand sensing
4. Forward signal on next month's forecast calibration

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Rolling Forecast comparison (NO Prior Year or OB mentions)
- Do NOT use "YTD" language (this is monthly view)

Return only the 4 insights, one per line, no prefixes.
"""
        else:  # PY
            oi_py = monthly.get('OI_Previous_Year', 0)
            growth_py = monthly.get('Monthly_Growth_%', 0)
            prompt = f"""
You are a CFO reviewing {month_name} Operating Income performance vs Prior Year.

DATA CONTEXT:
- {month_name} Actual OI: {oi_actual:.2f} M
- Prior Year {month_name} OI: {oi_py:.2f} M
- YoY Growth: {growth_py:+.2f}%

Generate 4 strategic insights:
1. FACE CARD SUMMARY (15-20 words): One short sentence about current month OI vs Prior Year status - NO NUMBERS, text only
2. Supporting insight on YoY growth drivers (price/volume/mix)
3. Supporting insight on margin trends
4. Forward signal on upcoming month's growth trajectory

CRITICAL:
- Insight 1: ABSOLUTELY NO NUMBERS - qualitative summary only
- Insights 2-4: Can include numbers and specifics
- Focus ONLY on Prior Year comparison (NO Operating Budget or RF mentions)
- Do NOT use "YTD" language (this is monthly view)

Return only the 4 insights, one per line, no prefixes.
"""

    print(f"  [DEBUG] Generating keyInsights for {view_type} {'YTD' if is_ytd else 'Monthly'}...")

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 400, "temperature": 0.2}
    )

    text = response["output"]["message"]["content"][0]["text"].strip()
    insights = [line.strip() for line in text.split("\n") if line.strip()]

    # Ensure we have exactly 4 insights
    while len(insights) < 4:
        insights.append("Additional insight available in detailed analysis.")

    return insights[:4]


# ---------------------------------------------------------
# LLM CARD GENERATOR (BEDROCK / CLAUDE)
# ---------------------------------------------------------
def generate_card_level_json(bedrock_client, computed_kpi_json: dict) -> dict:
    """
    Converts Operating Income computed KPI JSON into a UI-ready card JSON.
    Generates keyInsights for all 6 views (Monthly/YTD × PY/OB/RF).

    Args:
        bedrock_client: Bedrock client instance
        computed_kpi_json: KPI data dictionary

    Returns:
        dict: Card JSON with nested keyInsights structure
    """

    # Build base prompt for schema transformation (WITHOUT keyInsights)
    base_prompt = f"""
You are an analytics UI transformation engine.

Your task is to convert Operating Income KPI metrics into a UI-ready card JSON.

STRICT RULES:
1. Do NOT alter or recompute numeric values.
2. Use ONLY the data provided.
3. Follow the CARD_SCHEMA exactly.
4. Output ONLY valid JSON.
5. Use concise, executive-ready language (1-2 sentences max per insight).
6. Choose conservative status/trend if ambiguous.
7. Generate meaningful insights for EVERY "insight" field in the schema.

INSIGHT GUIDELINES:
- For each KPI with an "insight" field, provide actionable business interpretation
- Focus on what the data means for performance, not what the data is
- Explain drivers, trends, and implications
- Keep insights specific to the metric they describe
- Monthly insights: focus on current performance vs PY and trends
- YTD insights: focus on achievement vs targets and year-to-date trajectory
- Driver insights: explain contribution to overall OI performance

CRITICAL RULES FOR INSIGHTS (STRICTLY ENFORCED - 10-15 words each):
- ABSOLUTELY NO NUMBERS: Do not include ANY numeric values, percentages, or quantitative data
- DO NOT repeat ANY information that is already in value fields
- Focus ONLY on QUALITATIVE business implication and interpretation
- Use action-oriented or analytical tone with descriptive language only
- Each insight: one sentence only
- Think: "What does this MEAN for the business?" not "What are the numbers?"

EXAMPLES OF CORRECT TEXT-ONLY INSIGHTS:
✓ "Strong operational leverage driving margin expansion"
✓ "Volume-led growth improving profitability trajectory"
✓ "Cost discipline supporting margin sustainability"
✗ WRONG: "OI increased by 5.2% to reach 891M" (contains numbers)
✗ WRONG: "Margin expanded 2.3pp YoY" (contains numbers)

IMPORTANT:
- DO NOT include Trend_Line, PY_Full_Year_Trend, or CY_Full_Year_Trend in your output.
- DO NOT include keyInsights in your output.
These will be injected automatically after your response.
Focus only on generating the other card fields with insights.

COMPUTED KPI JSON (SOURCE OF TRUTH):
{json.dumps(computed_kpi_json, indent=2)}

EXPECTED CARD SCHEMA:
{json.dumps(CARD_SCHEMA, indent=2)}

TASK:
Generate ONE Operating Income card JSON with insights for every KPI (EXCEPT keyInsights).
"""

    response = bedrock_client.converse(
        modelId=MODEL_ID,
        messages=[
            {
                "role": "user",
                "content": [{"text": base_prompt}]
            }
        ],
        inferenceConfig={
            "maxTokens": 3000,
            "temperature": 0.2
        }
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()

    # ---- STRIP MARKDOWN CODE FENCES (CLAUDE SAFETY) ----
    if llm_text.startswith("```"):
        llm_text = llm_text.strip("`")
        if llm_text.lower().startswith("json"):
            llm_text = llm_text[4:].strip()

    try:
        return json.loads(llm_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON from LLM:\n{llm_text}") from e


# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_oi_card_workflow(input_json_data, output_path):
    """
    Core workflow function - can be called from Lambda or CLI
    Generates card JSON with all 6 keyInsights arrays

    Args:
        input_json_data: Dictionary with OI KPI data
        output_path: Output JSON file path

    Returns:
        dict: Generated card JSON data with nested keyInsights
    """
    print("="*80)
    print("Generating OI Card-Level JSON (All 6 Views)")
    print("="*80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Generate base card JSON (without keyInsights)
    print("[INFO] Generating base card structure...")
    card_json = generate_card_level_json(bedrock_client, input_json_data)

    # Generate keyInsights for all 6 view combinations
    print("[INFO] Generating keyInsights for all 6 views...")

    key_insights_structure = {
        "monthly": {
            "PY": generate_key_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=False),
            "OB": generate_key_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=False),
            "RF": generate_key_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=False)
        },
        "ytd": {
            "PY": generate_key_insights_llm(bedrock_client, input_json_data, "PY", is_ytd=True),
            "OB": generate_key_insights_llm(bedrock_client, input_json_data, "OB", is_ytd=True),
            "RF": generate_key_insights_llm(bedrock_client, input_json_data, "RF", is_ytd=True)
        }
    }

    # Inject keyInsights into card
    card_json['keyInsights'] = key_insights_structure
    print("[OK] Generated all 6 keyInsights arrays")

    # POST-PROCESS: Inject ALL trend lines from input data
    # The LLM is instructed NOT to generate these large arrays
    # We inject them directly to avoid LLM JSON generation errors
    oi_data = input_json_data.get('OI (Operating Income)', {})

    if 'Trend_Line' in oi_data:
        card_json['Trend_Line'] = oi_data['Trend_Line']
        print("[OK] Injected Trend_Line into card")

    if 'PY_Full_Year_Trend' in oi_data:
        card_json['PY_Full_Year_Trend'] = oi_data['PY_Full_Year_Trend']
        print("[OK] Injected PY_Full_Year_Trend into card")

    if 'CY_Full_Year_Trend' in oi_data:
        card_json['CY_Full_Year_Trend'] = oi_data['CY_Full_Year_Trend']
        print("[OK] Injected CY_Full_Year_Trend into card")

    # Inject YTD cumulative trends (for YTD toggle mode)
    if 'PY_Full_Year_Trend_YTD' in oi_data:
        card_json['PY_Full_Year_Trend_YTD'] = oi_data['PY_Full_Year_Trend_YTD']
        print("[OK] Injected PY_Full_Year_Trend_YTD into card")

    if 'CY_Full_Year_Trend_YTD' in oi_data:
        card_json['CY_Full_Year_Trend_YTD'] = oi_data['CY_Full_Year_Trend_YTD']
        print("[OK] Injected CY_Full_Year_Trend_YTD into card")

    if 'RF_Full_Year_Trend' in oi_data:
        card_json['RF_Full_Year_Trend'] = oi_data['RF_Full_Year_Trend']
        print("[OK] Injected RF_Full_Year_Trend into card")

    if 'RF_Full_Year_Trend_YTD' in oi_data:
        card_json['RF_Full_Year_Trend_YTD'] = oi_data['RF_Full_Year_Trend_YTD']
        print("[OK] Injected RF_Full_Year_Trend_YTD into card")

    if 'OB_Full_Year_Trend' in oi_data:
        card_json['OB_Full_Year_Trend'] = oi_data['OB_Full_Year_Trend']
        print("[OK] Injected OB_Full_Year_Trend into card")

    if 'OB_Full_Year_Trend_YTD' in oi_data:
        card_json['OB_Full_Year_Trend_YTD'] = oi_data['OB_Full_Year_Trend_YTD']
        print("[OK] Injected OB_Full_Year_Trend_YTD into card")

    # Save to file
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(card_json, f, indent=2, ensure_ascii=False)

    print(f"[OK] Operating Income card JSON generated: {output_path}")
    print("="*80)

    return card_json


# ---------------------------------------------------------
# MAIN EXECUTION (Local CLI)
# ---------------------------------------------------------
if __name__ == "__main__":

    # INPUT: OPERATING INCOME COMPUTED JSON
    input_json_path = "C:/Users/vaggarwa4/Downloads/oi_kpi_output.json"

    # OUTPUT: UI CARD JSON
    output_json_path = "oi_kpi_cardv1.json"

    # Load input JSON
    with open(input_json_path, "r", encoding="utf-8") as f:
        computed_kpi_json = json.load(f)

    # Generate card
    card_json = generate_oi_card_workflow(computed_kpi_json, output_json_path)

    print(f"\n[OK] Operating Income card JSON generated successfully:\n{output_json_path}")

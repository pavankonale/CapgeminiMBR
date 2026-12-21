"""
Cost Margin Card Generation - Step 2
Generates UI-ready KPI card with AI insights using Bedrock
"""

import json
import boto3
import os
import warnings

warnings.filterwarnings("ignore")

# ---------------------------------------------------------
# BEDROCK CONFIG
# ---------------------------------------------------------
def get_bedrock_client():
    """Initialize Bedrock client from environment variables"""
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
# CARD SCHEMA
# ---------------------------------------------------------
CARD_SCHEMA = {
    "Operating_Income": {
        "Monthly": {
            "Month": "string",
            "OI_Actual": {"value": "string", "trend": "increase | decrease | flat"},
            "Growth_vs_PY": {"value": "string", "previousYearOI": "string", "status": "positive | negative | neutral"},
            "OI_%_of_NOR_vs_PY": {"value": "string", "status": "positive | negative | neutral"}
        },
        "YTD": {
            "OI_Actual": {"value": "string"},
            "Growth_vs_PY": {"value": "string", "status": "positive | negative | neutral"},
            "Achievement_vs_OB": {"value": "string", "status": "on_track | at_risk | off_track"}
        },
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
    },
    "GA": {
        "Monthly": {
            "Month": "string",
            "GA_Actual": {"value": "string", "trend": "increase | decrease | flat"},
            "Growth_vs_PY": {"value": "string", "previousYearGA": "string", "status": "positive | negative | neutral"},
            "GA_%_of_NOR_vs_PY": {"value": "string", "status": "positive | negative | neutral"}
        },
        "YTD": {
            "GA_Actual": {"value": "string"},
            "Growth_vs_PY": {"value": "string", "status": "positive | negative | neutral"},
            "Achievement_vs_OB": {"value": "string", "status": "on_track | at_risk | off_track"}
        },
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
    },
    "CI": {
        "Monthly": {
            "Month": "string",
            "CI_Actual": {"value": "string", "trend": "increase | decrease | flat"},
            "Growth_vs_PY": {"value": "string", "previousYearCI": "string", "status": "positive | negative | neutral"},
            "CI_%_of_NOR_vs_PY": {"value": "string", "status": "positive | negative | neutral"}
        },
        "YTD": {
            "CI_Actual": {"value": "string"},
            "Growth_vs_PY": {"value": "string", "status": "positive | negative | neutral"},
            "Achievement_vs_OB": {"value": "string", "status": "on_track | at_risk | off_track"}
        },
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
    },
    "Operating_Expenses": {
        "face_card": {
            "current_month_OpEx_%_of_NOR": {"value": "string", "trend": "increase | decrease | flat"},
            "previous_year_OpEx_%_of_NOR": {"value": "string", "pp_change": "string"},
            "OpEx_RF": {"value": "string"},
            "OpEx_OB": {"value": "string"},
            "OpEx_%_of_NOR_RF": {"value": "string"},
            "OpEx_%_of_NOR_OB": {"value": "string"},
            "pp_Change_vs_RF": {"value": "string", "status": "on_track | at_risk | off_track"},
            "pp_Change_vs_OB": {"value": "string", "status": "on_track | at_risk | off_track"},
            "monthly_trend": "array - will be injected from input data"
        },
        "detailed_card": {
            "pp_Change_vs_Last_3_Months": {"value": "string", "status": "on_track | at_risk | off_track"},
            "YTD": {
                "OpEx_%_of_NOR": "string",
                "achievement_vs_RF": {"value": "string", "pp_vs_RF": "string", "status": "on_track | at_risk | off_track"},
                "achievement_vs_OB": {"value": "string", "pp_vs_OB": "string", "status": "on_track | at_risk | off_track"}
            },
            "YTG": {
                "OpEx_%_of_NOR": "string",
                "pp_vs_RF": "string",
                "pp_vs_OB": "string"
            },
            "rolling3MvsPrior3M": {
                "label": "Rolling 3M vs Prior 3M OpEx % of NOR",
                "rolling3MAvg_opex_pct": "string",
                "prior3MAvg_opex_pct": "string",
                "value": "string - percentage point change",
                "trend": "increase | decrease | flat",
                "insight": "string"
            },
            "component_breakdown_absolute": [
                {"component": "string", "actual": "string", "previous_year": "string", "growth_%": "string"}
            ],
            "component_breakdown_%_of_NOR": [
                {"component": "string", "actual_%": "string", "PY_%": "string", "pp_change": "string"}
            ]
        },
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
}

# ---------------------------------------------------------
# LLM CARD GENERATOR (6-VIEW)
# ---------------------------------------------------------
def generate_card_level_json(bedrock_client, computed_kpi_json: dict) -> dict:
    """Converts Cost Margin computed KPI JSON into a UI-ready card JSON with 6-view insights

    Args:
        bedrock_client: Bedrock client instance
        computed_kpi_json: KPI data dictionary

    Returns:
        dict: Card JSON with 6-view keyInsights structure (monthly.PY/OB/RF, ytd.PY/OB/RF)
    """

    prompt = f"""
You are an analytics UI transformation engine.

Your task is to convert Cost Margin KPI metrics (Operating Income, G&A, CI, Operating Expenses)
into a UI-ready card JSON.

STRICT RULES:
1. Do NOT alter or recompute numeric values.
2. Use ONLY the data provided.
3. Follow the CARD_SCHEMA exactly.
4. Output ONLY valid JSON.
5. Use concise, executive-ready language.
6. Choose conservative status/trend if ambiguous.
7. For Operating_Expenses, create face_card and detailed_card as specified in schema.

CRITICAL RULES FOR 6-VIEW keyInsights STRUCTURE:
- Generate 6 DISTINCT insight arrays (one per view):
  * monthly.PY: 1 text-only insight (15-25 words) - Monthly performance vs Prior Year
  * monthly.OB: 1 text-only insight (15-25 words) - Monthly performance vs Operating Budget
  * monthly.RF: 1 text-only insight (15-25 words) - Monthly performance vs Rolling Forecast
  * ytd.PY: 1 text-only insight (15-25 words) - YTD performance vs Prior Year
  * ytd.OB: 1 text-only insight (15-25 words) - YTD performance vs Operating Budget
  * ytd.RF: 1 text-only insight (15-25 words) - YTD performance vs Rolling Forecast
- NO NUMBERS in keyInsights - only qualitative strategic assessment
- Focus on BUSINESS IMPLICATION, not data description
- Each insight: one sentence only, action-oriented tone

IMPORTANT: DO NOT include Monthly_Trend, PY_Full_Year_Trend, or CY_Full_Year_Trend arrays in your output.
These large arrays will be injected automatically from the input data after your response.
Focus only on generating the other card fields with 6-view insights.

COMPUTED KPI JSON (SOURCE OF TRUTH):
{json.dumps(computed_kpi_json, indent=2)}

EXPECTED CARD SCHEMA:
{json.dumps(CARD_SCHEMA, indent=2)}

TASK:
Generate ONE Cost Margin card JSON with OI, G&A, CI, and Operating_Expenses sections.
Each section must have keyInsights with 6-view structure: monthly.PY/OB/RF and ytd.PY/OB/RF.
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
            "maxTokens": 3000,
            "temperature": 0.2
        }
    )

    llm_text = response["output"]["message"]["content"][0]["text"].strip()

    # Extract JSON from markdown if present
    if "```json" in llm_text:
        llm_text = llm_text.split("```json")[1].split("```")[0].strip()
    elif "```" in llm_text:
        llm_text = llm_text.split("```")[1].split("```")[0].strip()

    try:
        card_json = json.loads(llm_text)
        return card_json
    except json.JSONDecodeError as e:
        print(f"[ERROR] LLM output is not valid JSON: {e}")
        print(f"[DEBUG] LLM output: {llm_text}")
        raise


# ---------------------------------------------------------
# WORKFLOW FUNCTION (Lambda-compatible)
# ---------------------------------------------------------
def generate_cost_margin_card_workflow(input_json_data, output_file):
    """
    Core workflow function - can be called from Lambda or CLI

    Args:
        input_json_data: Dictionary with cost margin KPI data
        output_file: Output JSON file path

    Returns:
        dict: Generated card JSON data with 6-view insights
    """
    print("=" * 80)
    print("Generating Cost Margin Card (6-view)")
    print("=" * 80)

    # Initialize Bedrock client
    bedrock_client = get_bedrock_client()

    # Generate card with 6-view insights
    card_json = generate_card_level_json(bedrock_client, input_json_data)

    # POST-PROCESS: Inject trend lines from input data
    # The LLM is instructed NOT to generate these large arrays
    # We inject them directly to avoid LLM JSON generation errors
    opex_data = input_json_data.get('Operating_Expenses', {})

    if 'Monthly_Trend' in opex_data and 'Operating_Expenses' in card_json:
        if 'face_card' not in card_json['Operating_Expenses']:
            card_json['Operating_Expenses']['face_card'] = {}
        card_json['Operating_Expenses']['face_card']['monthly_trend'] = opex_data['Monthly_Trend']
        print("[OK] Injected Monthly_Trend into Operating_Expenses card")

    if 'PY_Full_Year_Trend' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['PY_Full_Year_Trend'] = opex_data['PY_Full_Year_Trend']
        print("[OK] Injected PY_Full_Year_Trend into Operating_Expenses card")

    if 'CY_Full_Year_Trend' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['CY_Full_Year_Trend'] = opex_data['CY_Full_Year_Trend']
        print("[OK] Injected CY_Full_Year_Trend into Operating_Expenses card")

    # Inject YTD cumulative trends (for YTD toggle mode)
    if 'PY_Full_Year_Trend_YTD' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['PY_Full_Year_Trend_YTD'] = opex_data['PY_Full_Year_Trend_YTD']
        print("[OK] Injected PY_Full_Year_Trend_YTD into Operating_Expenses card")

    if 'CY_Full_Year_Trend_YTD' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['CY_Full_Year_Trend_YTD'] = opex_data['CY_Full_Year_Trend_YTD']
        print("[OK] Injected CY_Full_Year_Trend_YTD into Operating_Expenses card")

    if 'RF_Full_Year_Trend' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['RF_Full_Year_Trend'] = opex_data['RF_Full_Year_Trend']
        print("[OK] Injected RF_Full_Year_Trend into Operating_Expenses card")

    if 'RF_Full_Year_Trend_YTD' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['RF_Full_Year_Trend_YTD'] = opex_data['RF_Full_Year_Trend_YTD']
        print("[OK] Injected RF_Full_Year_Trend_YTD into Operating_Expenses card")

    if 'OB_Full_Year_Trend' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['OB_Full_Year_Trend'] = opex_data['OB_Full_Year_Trend']
        print("[OK] Injected OB_Full_Year_Trend into Operating_Expenses card")

    if 'OB_Full_Year_Trend_YTD' in opex_data and 'Operating_Expenses' in card_json:
        card_json['Operating_Expenses']['OB_Full_Year_Trend_YTD'] = opex_data['OB_Full_Year_Trend_YTD']
        print("[OK] Injected OB_Full_Year_Trend_YTD into Operating_Expenses card")

    # Save to file
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(card_json, f, indent=2, ensure_ascii=False)

    print(f"[OK] Cost Margin card generated: {output_file}")
    print("=" * 80)

    return card_json

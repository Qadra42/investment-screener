"""
Criteria Parsing Node - Extracts structured criteria using tool use.

RESPONSIBILITY:
This node takes natural language input from the user and converts it
into a structured InvestmentCriteria object using the LLM.

FLOW:
1. Receives raw_input from the user
2. Builds context with previous criteria (if refinement)
3. Calls LLM with forced tool use
4. Validates output
5. Returns structured criteria or validation errors

IMPROVEMENTS IMPLEMENTED:
- Uses centralized LLM client (with automatic retry)
- Validates that sufficient criteria are provided
- Logs all extractions for analysis
- Supports intelligent refinement of previous criteria
"""

import json
import logging
from typing import Any

from anthropic import Anthropic

from state import ScreenerState, InvestmentCriteria
from validators import validate_criteria
from config import get_config

logger = logging.getLogger(__name__)


# =============================================================================
# TOOL DEFINITION
# =============================================================================

# This tool defines the schema the LLM must use to structure criteria.
# We use forced tool_choice to guarantee this format.
CRITERIA_TOOL = {
    "name": "extract_investment_criteria",
    "description": (
        "Extract structured investment criteria from natural language input. "
        "Call this tool with the parsed criteria."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "sector": {
                "type": ["string", "null"],
                "description": (
                    "Target sector. One of: 'Saas', 'Fintech', 'Healthtech', "
                    "'Logistics Software', 'Cybersecurity', 'HR Tech', 'CleanTech', "
                    "'E-commerce Software', or null if not specified"
                )
            },
            "geography": {
                "type": ["string", "null"],
                "description": (
                    "Target country. One of: 'Germany', 'France', 'Spain', 'UK', 'Netherlands', 'Italy', 'Sweden', 'Poland', "
                    "or null for all Europe"
                )
            },
            "revenue_min": {
                "type": ["number", "null"],
                "description": "Minimum revenue in millions EUR"
            },
            "revenue_max": {
                "type": ["number", "null"],
                "description": "Maximum revenue in millions EUR"
            },
            "growth_min": {
                "type": ["number", "null"],
                "description": (
                    "Minimum YoY growth percentage. "
                    "'Strong growth' = 25, 'moderate growth' = 15"
                )
            },
            "profitability_required": {
                "type": "boolean",
                "description": "True if user wants profitable companies (positive EBITDA)"
            },
            "risk_tolerance": {
                "type": ["string", "null"],
                "enum": ["low", "medium", "high", None],
                "description": (
                    "Risk tolerance: 'low' for conservative/stable, "
                    "'medium' for balanced, 'high' for aggressive/growth-focused"
                )
            },
            "validation_error": {
                "type": ["string", "null"],
                "description": (
                    "Set ONLY if input has no actionable criteria "
                    "or is too vague. Otherwise, null."
                )
            }
        },
        "required": ["profitability_required"]
    }
}


# =============================================================================
# SYSTEM PROMPT
# =============================================================================

SYSTEM_PROMPT = """You are an investment analysis assistant that extracts structured criteria from natural language inputs.

## Extraction Rules

### 1. Sector
Map to one of the following (or null if not specified):
- "Saas" - includes: SaaS, vertical software, B2B software, software as a service
- "Fintech" - includes: fintech, financial technology, payments, banking software
- "Healthtech" - includes: healthtech, medical software, health technology, medtech
- "Logistics Software" - includes: logistics, supply chain, transportation software
- "Cybersecurity" - includes: cybersecurity, security software, infosec
- "HR Tech" - includes: HR tech, human resources software, recruiting software, HCM
- "CleanTech" - includes: cleantech, green tech, sustainability software, energy tech
- "E-commerce Software" - includes: e-commerce, ecommerce, online retail software, marketplace

### 2. Geography
Map to one of the following (or null for all Europe):
- "Germany" - includes: German, DE
- "France" - includes: French, FR
- "Spain" - includes: Spanish, ES
- "UK" - includes: United Kingdom, UK, Britain
- "Netherlands" - includes: Dutch, NL, Holland
- "Italy" - includes: Italian, IT
- "Sweden" - includes: Swedish, SE
- "Poland" - includes: Polish, PL

### 3. Revenue
Extract min/max limits in millions EUR:
- "€10-50M" → revenue_min=10, revenue_max=50
- "more than €20M" → revenue_min=20
- "up to €100M" → revenue_max=100
- "around €30M" → revenue_min=25, revenue_max=35 (±15% range)

### 4. Growth
Map terms to percentages:
- "strong growth" → 25
- "exceptional growth" → 40
- "moderate growth" → 15
- "steady growth" → 10
- Specific percentages as stated (e.g., "20% growth" → 20)

### 5. Profitability
Set to true if user mentions:
- "profitable", "profitability"
- "positive margins", "healthy margins"
- "EBITDA positive", "positive EBITDA"
- "no losses", "not losing money"

### 6. Risk Tolerance
Map expressions to levels:
- LOW: "low risk", "conservative", "stable", "reduce risk", "prioritize profitability", "safe"
- MEDIUM: "balanced", "moderate risk", "mixed"
- HIGH: "high growth", "aggressive", "early stage ok", "growth-focused", "risky ok"

## Refinement Handling

If previous_criteria is provided, MERGE the new feedback:
- Only overwrite fields EXPLICITLY mentioned in the new input
- Keep existing values for unmentioned fields
- "Reduce risk" implies: risk_tolerance → "low" AND profitability_required → true

## Validation

Set validation_error ONLY if:
- Input is a greeting without criteria ("Hello", "Hi there")
- Input is completely irrelevant ("What time is it?")
- NO actionable criteria exist at all

Do NOT set validation_error if:
- Partial criteria exist (some null fields are OK)
- User asks for something general like "Find good companies" (use defaults)"""


# =============================================================================
# MAIN NODE
# =============================================================================

def criteria_parser_node(state: ScreenerState) -> dict[str, Any]:
    """
    Parses natural language input into structured investment criteria.

    This node:
    1. Builds message with previous context if refinement
    2. Calls LLM with forced tool use
    3. Validates that criteria are usable
    4. Returns criteria or validation errors

    Args:
        state: Current screener state

    Returns:
        Dict with state updates:
        - criteria: Parsed InvestmentCriteria
        - validation_errors: List of errors if any
        - should_continue: Whether to continue to the next node
    """
    config = get_config()
    client = Anthropic()

    # =========================================================================
    # STEP 1: Build message with context
    # =========================================================================

    user_message_parts = [f"User input: {state.raw_input}"]

    # If refinement, include previous criteria for merging
    if state.criteria:
        previous = {
            "sector": state.criteria.sector,
            "geography": state.criteria.geography,
            "revenue_min": state.criteria.revenue_min,
            "revenue_max": state.criteria.revenue_max,
            "growth_min": state.criteria.growth_min,
            "profitability_required": state.criteria.profitability_required,
            "risk_tolerance": state.criteria.risk_tolerance,
        }
        user_message_parts.append(
            f"\nPrevious criteria (merge with these): {json.dumps(previous, indent=2)}"
        )

    # Include feedback history for context
    if state.feedback_history:
        user_message_parts.append(
            f"\nFeedback history: {json.dumps(state.feedback_history)}"
        )

    # Indicate if refinement
    if state.iteration > 0:
        user_message_parts.append(
            f"\nThis is refinement #{state.iteration} - merge with previous criteria."
        )

    user_message = "\n".join(user_message_parts)

    # =========================================================================
    # STEP 2: Call LLM with tool use
    # =========================================================================

    try:
        response = client.messages.create(
            model=config.model.model_name,
            max_tokens=config.model.max_tokens_parser,
            system=SYSTEM_PROMPT,
            tools=[CRITERIA_TOOL],
            tool_choice={"type": "tool", "name": "extract_investment_criteria"},
            messages=[{"role": "user", "content": user_message}]
        )

        # Extract tool usage
        tool_use = None
        for block in response.content:
            if hasattr(block, "type") and block.type == "tool_use":
                tool_use = block
                break

        if not tool_use:
            logger.error(
                "LLM did not return tool_use",
                extra={"node": "criteria_parser", "raw_content": str(response.content)}
            )
            return {
                "validation_errors": ["Internal error: LLM did not return structured response"],
                "should_continue": False
            }

        extracted = tool_use.input

    except Exception as e:
        logger.error(f"LLM call failed: {e}", extra={"node": "criteria_parser"})
        return {
            "validation_errors": [f"Model communication error: {e}"],
            "should_continue": False
        }

    # =========================================================================
    # STEP 3: Check LLM validation error
    # =========================================================================

    if extracted.get("validation_error"):
        logger.info(
            f"LLM rejected input: {extracted['validation_error']}",
            extra={"node": "criteria_parser", "raw_input": state.raw_input}
        )
        return {
            "validation_errors": [extracted["validation_error"]],
            "should_continue": False
        }

    # =========================================================================
    # STEP 4: Build InvestmentCriteria object
    # =========================================================================

    try:
        criteria = InvestmentCriteria(
            sector=extracted.get("sector"),
            geography=extracted.get("geography"),
            revenue_min=extracted.get("revenue_min"),
            revenue_max=extracted.get("revenue_max"),
            growth_min=extracted.get("growth_min"),
            profitability_required=extracted.get("profitability_required", False),
            risk_tolerance=extracted.get("risk_tolerance"),
            raw_criteria=state.raw_input
        )
    except Exception as e:
        logger.error(
            f"Error building InvestmentCriteria: {e}",
            extra={"node": "criteria_parser", "extracted": extracted}
        )
        return {
            "validation_errors": [f"Error processing criteria: {e}"],
            "should_continue": False
        }

    # =========================================================================
    # STEP 5: Validate criteria
    # =========================================================================

    validation_result = validate_criteria(criteria)

    if not validation_result.is_valid:
        return {
            "validation_errors": validation_result.issues,
            "should_continue": False
        }

    # =========================================================================
    # STEP 6: Log successful extraction
    # =========================================================================

    logger.info(
        f"Criteria extracted: sector={criteria.sector}, geo={criteria.geography}, "
        f"revenue=€{criteria.revenue_min or '?'}M-€{criteria.revenue_max or '?'}M"
    )

    return {
        "criteria": criteria,
        "validation_errors": [],
        "should_continue": True
    }

"""
Scoring Node - Strategic company evaluation using LLM.

RESPONSIBILITY:
This node receives filtered companies and scores them on three dimensions:
1. Financial Health (40%)
2. Growth Trajectory (35%)
3. Strategic Fit (25%)

FLOW:
1. Receives filtered companies from the retriever
2. Prepares context with criteria and company data
3. Calls LLM with tool use to structure scores
4. VALIDATES each score (critical for hallucination control)
5. Sorts by total score and generates shortlist

IMPROVEMENTS IMPLEMENTED:
- Mathematical validation of total_score (never trust the LLM)
- Red flag validation (must match actual data)
- Score range validation (0-10)
- Detailed logging of each scored company
- Detection and correction of inconsistencies
"""

import json
import logging
import random
from typing import Any

from anthropic import Anthropic

from state import ScreenerState, ScoredCompany
from validators import validate_scored_company, validate_company_exists
from config import get_config

logger = logging.getLogger(__name__)


# =============================================================================
# TOOL DEFINITION
# =============================================================================

# This tool forces the LLM to return scores in a structured format.
# Range constraints are defined directly in the schema.
SCORER_TOOL = {
    "name": "submit_company_scores",
    "description": (
        "Submit scores for all evaluated companies. "
        "Call once with scores for ALL companies."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "scored_companies": {
                "type": "array",
                "description": "Array of companies with their scores",
                "items": {
                    "type": "object",
                    "properties": {
                        "company_id": {
                            "type": "string",
                            "description": "The company ID"
                        },
                        "financial_score": {
                            "type": "number",
                            "minimum": 0,
                            "maximum": 10,
                            "description": "Financial health score (0-10)"
                        },
                        "growth_score": {
                            "type": "number",
                            "minimum": 0,
                            "maximum": 10,
                            "description": "Growth trajectory score (0-10)"
                        },
                        "strategic_score": {
                            "type": "number",
                            "minimum": 0,
                            "maximum": 10,
                            "description": "Strategic fit score (0-10)"
                        },
                        "total_score": {
                            "type": "number",
                            "minimum": 0,
                            "maximum": 10,
                            "description": (
                                "Weighted total: "
                                "(financial * 0.4) + (growth * 0.35) + (strategic * 0.25)"
                            )
                        },
                        "red_flags": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of identified risk factors"
                        },
                        "reasoning": {
                            "type": "string",
                            "description": "2-3 sentence explanation of the score"
                        }
                    },
                    "required": [
                        "company_id",
                        "financial_score",
                        "growth_score",
                        "strategic_score",
                        "total_score",
                        "reasoning"
                    ]
                }
            }
        },
        "required": ["scored_companies"]
    }
}


# =============================================================================
# SYSTEM PROMPTS (A/B Testing)
# =============================================================================

# Variant A: Detailed with tables (current)
SYSTEM_PROMPT_A = """You are an investment analyst evaluating acquisition targets against specific criteria.

## Scoring Dimensions (all scores 0-10)

### 1. Financial Health (40% weight)
Evaluate financial strength based on margins and debt.

| Score | EBITDA Margin | D/E Ratio | Description |
|-------|---------------|-----------|-------------|
| 8-10  | >20%         | <0.5      | Financially strong and stable |
| 5-7   | 10-20%       | 0.5-1.5   | Healthy with room for improvement |
| 2-4   | 0-10%        | 1.5-2.0   | Tight margins, high debt |
| 0-1   | <0%          | >2.0      | Operating losses or dangerous debt |

### 2. Growth Trajectory (35% weight)
Evaluate growth momentum.

| Score | YoY Growth      | Description |
|-------|-----------------|-------------|
| 8-10  | >40%           | Exceptional growth |
| 6-7   | 25-40%         | Strong growth |
| 4-5   | 10-25%         | Moderate growth |
| 2-3   | 0-10%          | Slow growth |
| 0-1   | <0%            | Declining revenue |

### 3. Strategic Fit (25% weight)
Evaluate how well the company meets the investor's criteria.

Consider:
- Does the sector match exactly?
- Is the geography desired?
- Is the size (revenue) within the target range?
- Does the risk profile align with the investor's tolerance?

## Automatic Red Flags (You MUST identify these)

ALWAYS flag these red flags when applicable:
- debt_equity_ratio > 2.0 → "High leverage risk"
- revenue_growth_yoy < 0 → "Declining revenue"
- ebitda_margin < 0 → "Unprofitable operations"
- debt_equity_ratio > 1.5 AND ebitda_margin < 10 → "Weak financial position"

## Risk Tolerance Adjustments

If risk_tolerance = "low":
- Heavily penalize any red flag
- Prioritize stability over growth
- Companies with losses must have a very low total score

If risk_tolerance = "high":
- Be more permissive with losses if growth is strong
- Growth weighs more than current profitability
- Early-stage companies with high growth can have a good score

If profitability_required = true:
- Companies with negative EBITDA must have a low total score (<4)

## Total Score Calculation

IMPORTANT: total_score MUST be calculated as:
total_score = (financial_score * 0.4) + (growth_score * 0.35) + (strategic_score * 0.25)

Example:
- financial_score = 7.0
- growth_score = 8.0
- strategic_score = 6.0
- total_score = (7.0 * 0.4) + (8.0 * 0.35) + (6.0 * 0.25) = 2.8 + 2.8 + 1.5 = 7.1

## Final Instructions

1. Evaluate ALL provided companies
2. Be consistent in how you apply criteria
3. Reasoning should explain key factors in 2-3 sentences
4. Verify your total_score calculation before submitting"""

# Variant B: Concise, less prescriptive (test if LLM performs better with freedom)
SYSTEM_PROMPT_B = """You are an investment analyst scoring acquisition targets.

Score each company on three dimensions (0-10 scale):
1. **Financial Health (40%)**: Based on EBITDA margin and debt/equity ratio
2. **Growth Trajectory (35%)**: Based on YoY revenue growth
3. **Strategic Fit (25%)**: How well it matches the investor's criteria

Calculate total_score = (financial * 0.4) + (growth * 0.35) + (strategic * 0.25)

Flag red flags when: D/E > 2.0, negative growth, negative EBITDA, or D/E > 1.5 with margin < 10%.

If risk_tolerance is "low", penalize red flags heavily.
If profitability_required is true, unprofitable companies score < 4.

Provide 2-3 sentence reasoning for each company."""


def get_prompt_variant() -> tuple[str, str]:
    """
    Select prompt variant for A/B testing.

    Uses config.ab_test.variant_b_weight to determine selection.

    Returns:
        Tuple of (prompt_text, variant_name)
    """
    config = get_config()

    if random.random() < config.ab_test.variant_b_weight:
        logger.info("A/B Test: Using variant B (concise prompt)")
        return SYSTEM_PROMPT_B, "B"

    logger.info("A/B Test: Using variant A (detailed prompt)")
    return SYSTEM_PROMPT_A, "A"


# =============================================================================
# MAIN NODE
# =============================================================================

def scorer_node(state: ScreenerState) -> dict[str, Any]:
    """
    Scores filtered companies using LLM evaluation.

    This node is where the LLM applies "business judgment" to
    evaluate how good each company is according to criteria.

    CRITICAL: We validate ALL LLM outputs because:
    - The LLM can miscalculate total_score
    - The LLM can forget mandatory red flags
    - The LLM can give scores out of range

    Args:
        state: Current state with filtered companies

    Returns:
        Dict with:
        - scored_companies: List of validated ScoredCompany objects
        - shortlist: Top N companies
        - should_continue: Whether to continue to the next node
    """
    config = get_config()
    client = Anthropic()

    # =========================================================================
    # PRE-VALIDATIONS
    # =========================================================================

    if not state.filtered_companies:
        logger.info("No companies to score")
        return {
            "scored_companies": [],
            "shortlist": [],
            "should_continue": False
        }

    if not state.criteria:
        logger.error("No criteria available for scoring")
        return {
            "validation_errors": ["No criteria available for scoring"],
            "should_continue": False
        }

    # =========================================================================
    # PREPARE DATA FOR LLM
    # =========================================================================

    # Criteria dictionary for the prompt
    criteria_dict = {
        "sector": state.criteria.sector,
        "geography": state.criteria.geography,
        "revenue_min": state.criteria.revenue_min,
        "revenue_max": state.criteria.revenue_max,
        "growth_min": state.criteria.growth_min,
        "profitability_required": state.criteria.profitability_required,
        "risk_tolerance": state.criteria.risk_tolerance,
        "raw_criteria": state.criteria.raw_criteria
    }

    # Serialized company data
    companies_data = [
        {
            "id": c.id,
            "name": c.name,
            "country": c.country,
            "sector": c.sector,
            "revenue_eur": c.revenue_eur,
            "revenue_growth_yoy": c.revenue_growth_yoy,
            "ebitda_margin": c.ebitda_margin,
            "debt_equity_ratio": c.debt_equity_ratio,
            "employee_count": c.employee_count,
            "founded_year": c.founded_year,
            "description": c.description
        }
        for c in state.filtered_companies
    ]

    # Lookup for subsequent validation
    company_lookup = {c.id: c for c in state.filtered_companies}

    # =========================================================================
    # BUILD LLM MESSAGE
    # =========================================================================

    user_message = f"""## Investment Criteria
{json.dumps(criteria_dict, indent=2, ensure_ascii=False)}

## Feedback History
{json.dumps(state.feedback_history, ensure_ascii=False) if state.feedback_history else "None"}

## Companies to Evaluate ({len(companies_data)} companies)
{json.dumps(companies_data, indent=2, ensure_ascii=False)}

Please evaluate the {len(companies_data)} companies and submit scores using the tool."""

    # =========================================================================
    # CALL LLM (with A/B test)
    # =========================================================================

    # Select prompt variant for A/B testing
    system_prompt, variant = get_prompt_variant()

    try:
        response = client.messages.create(
            model=config.model.model_name,
            max_tokens=config.model.max_tokens_scorer,
            system=system_prompt,
            tools=[SCORER_TOOL],
            tool_choice={"type": "tool", "name": "submit_company_scores"},
            messages=[{"role": "user", "content": user_message}]
        )

        # Extract tool usage
        tool_use = None
        for block in response.content:
            if hasattr(block, "type") and block.type == "tool_use":
                tool_use = block
                break

        if not tool_use:
            logger.error("LLM did not return tool_use in scorer")
            return {
                "validation_errors": ["Internal error: scorer did not return structured response"],
                "should_continue": False
            }

        raw_scores = tool_use.input.get("scored_companies", [])

    except Exception as e:
        logger.error(f"Scoring failed: {e}")
        return {
            "validation_errors": [f"Scoring error: {e}"],
            "should_continue": False
        }

    # =========================================================================
    # VALIDATE AND CORRECT EACH SCORE
    # =========================================================================

    scored_companies: list[ScoredCompany] = []
    validation_issues_total: list[str] = []

    for raw_score in raw_scores:
        company_id = raw_score.get("company_id", "unknown")

        # Validate company exists
        exists_result = validate_company_exists(company_id, company_lookup)
        if not exists_result.is_valid:
            logger.warning(f"Company {company_id} not found - ignoring")
            validation_issues_total.extend(exists_result.issues or [])
            continue

        company = company_lookup[company_id]

        # Validate and correct full score
        is_valid, scored, issues = validate_scored_company(raw_score, company)

        if scored is None:
            logger.error(f"Could not create ScoredCompany for {company_id}")
            continue

        if not is_valid:
            # Log issues but use corrected value
            logger.warning(
                f"Score for {company.name} corrected",
                extra={"issues": issues}
            )
            validation_issues_total.extend(issues)

        scored_companies.append(scored)

        # Log scoring
        logger.info(
            f"Scored: {company.name} → {scored.total_score:.1f}/10 "
            f"(fin={scored.financial_score}, grow={scored.growth_score}, strat={scored.strategic_score})"
        )

    # =========================================================================
    # SORT AND CREATE SHORTLIST
    # =========================================================================

    # Sort by total_score descending
    scored_companies.sort(key=lambda x: x.total_score, reverse=True)

    # Create shortlist (top N)
    shortlist = scored_companies[:config.shortlist_size]

    # Summary log
    logger.info(
        f"Scoring completed: {len(scored_companies)} companies, "
        f"{len(validation_issues_total)} corrections applied",
        extra={
            "total_companies": len(scored_companies),
            "corrections_applied": len(validation_issues_total),
            "top_company": shortlist[0].company.name if shortlist else "N/A"
        }
    )

    return {
        "scored_companies": scored_companies,
        "shortlist": shortlist,
        "should_continue": True
    }

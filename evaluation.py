"""
LLM-as-Judge Evaluation Module.

This module evaluates system output quality using another LLM as judge.
Unlike hardcoded heuristics, LLM-as-Judge understands semantics and
scales to any domain without keyword maintenance.

USAGE:
    - Configure sample_rate in config.py (default: 100% for demo)
    - In production, use 5-10% sampling to reduce costs
    - Results are logged for quality monitoring

WHY LLM-AS-JUDGE?
    - Understands semantics ("German" = "Germany" = "DE")
    - No hardcoded keyword lists to maintain
    - Can evaluate nuanced quality (reasoning, relevance)
    - Industry standard for LLM evaluation
"""

import json
import logging
import random
from dataclasses import dataclass

from anthropic import Anthropic

from config import get_config
from state import InvestmentCriteria, ScoredCompany

logger = logging.getLogger(__name__)


# =============================================================================
# EVALUATION RESULT
# =============================================================================

@dataclass
class EvaluationResult:
    """Result of LLM-as-Judge evaluation."""

    # Overall score (0.0 to 1.0)
    score: float

    # Whether it passed the threshold
    passed: bool

    # Individual dimension scores
    dimensions: dict[str, float]

    # Specific issues found
    issues: list[str]

    # Judge's reasoning
    reasoning: str


# =============================================================================
# JUDGE PROMPTS
# =============================================================================

CRITERIA_JUDGE_PROMPT = """You are evaluating an AI system that extracts investment criteria from natural language.

## User Query
{query}

## Extracted Criteria
{criteria}

## Evaluation Task
Rate how well the system extracted the criteria. Consider:

1. **COMPLETENESS** (0.0-1.0): Did it extract everything the user mentioned?
   - Sector, geography, revenue ranges, growth requirements
   - Risk tolerance, profitability requirements

2. **ACCURACY** (0.0-1.0): Are the extracted values correct?
   - "strong growth" should map to ~25%
   - Revenue ranges should match what user said
   - Geography should be normalized correctly

3. **NO_HALLUCINATION** (0.0-1.0): Did it avoid inventing things?
   - Only extract what was explicitly or clearly implied
   - Don't add criteria the user didn't mention

## Response
Respond with JSON only, no other text:
{{"completeness": 0.0, "accuracy": 0.0, "no_hallucination": 0.0, "issues": [], "reasoning": ""}}"""


SCORING_JUDGE_PROMPT = """You are evaluating an AI system that scores companies for investment.

## Investment Criteria
{criteria}

## Companies Scored (showing top results)
{scored_summary}

## Evaluation Task
Rate how well the system scored the companies. Consider:

1. **CONSISTENCY** (0.0-1.0): Do scores match the actual data?
   - High growth (>40%) should have high growth scores (>=7)
   - Negative growth should have low growth scores (<=3)
   - Strong financials (EBITDA>20%, D/E<0.5) should score high

2. **RED_FLAGS** (0.0-1.0): Were risks properly identified?
   - D/E > 2.0 must have leverage/debt flag
   - Negative EBITDA must have unprofitable flag
   - Negative growth must have declining flag

3. **RANKING_LOGIC** (0.0-1.0): Does the ranking make sense?
   - Best companies at top
   - Companies with red flags ranked lower (if low risk tolerance)
   - Ranking aligns with stated criteria

## Response
Respond with JSON only, no other text:
{{"consistency": 0.0, "red_flags": 0.0, "ranking_logic": 0.0, "issues": [], "reasoning": ""}}"""


OUTPUT_JUDGE_PROMPT = """You are evaluating an AI-generated investment report.

## Original Query
{query}

## Generated Report
{output}

## Companies in Shortlist
{company_names}

## Evaluation Task
Rate the quality of the report. Consider:

1. **COMPLETENESS** (0.0-1.0): Does it cover all shortlisted companies?
   - Each company should be mentioned
   - Key metrics should be included (revenue, growth, margins)

2. **CLARITY** (0.0-1.0): Is it clear and well-structured?
   - Good formatting (headers, lists)
   - Easy to understand
   - Professional tone

3. **USEFULNESS** (0.0-1.0): Would an investor find this helpful?
   - Explains why companies are ranked
   - Highlights differentiators
   - Mentions relevant risks

## Response
Respond with JSON only, no other text:
{{"completeness": 0.0, "clarity": 0.0, "usefulness": 0.0, "issues": [], "reasoning": ""}}"""


# =============================================================================
# CORE EVALUATION FUNCTIONS
# =============================================================================

def _call_judge(prompt: str) -> dict:
    """Call the LLM judge and parse response."""
    config = get_config()
    client = Anthropic()

    model = config.evaluation.judge_model or config.model.model_name

    try:
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        # Extract JSON from response
        text = response.content[0].text.strip()

        # Handle potential markdown code blocks
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()

        return json.loads(text)

    except json.JSONDecodeError as e:
        logger.error(f"Judge returned invalid JSON: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.error(f"Judge call failed: {e}")
        return {"error": str(e)}


def evaluate_criteria_extraction(
    raw_input: str,
    criteria: InvestmentCriteria
) -> EvaluationResult:
    """
    Evaluate how well criteria were extracted from user input.

    Args:
        raw_input: Original user query
        criteria: Extracted InvestmentCriteria

    Returns:
        EvaluationResult with scores and issues
    """
    criteria_dict = {
        "sector": criteria.sector,
        "geography": criteria.geography,
        "revenue_min": criteria.revenue_min,
        "revenue_max": criteria.revenue_max,
        "growth_min": criteria.growth_min,
        "profitability_required": criteria.profitability_required,
        "risk_tolerance": criteria.risk_tolerance,
    }

    prompt = CRITERIA_JUDGE_PROMPT.format(
        query=raw_input,
        criteria=json.dumps(criteria_dict, indent=2)
    )

    result = _call_judge(prompt)

    if "error" in result:
        return EvaluationResult(
            score=0.5,
            passed=False,
            dimensions={},
            issues=[f"Evaluation error: {result['error']}"],
            reasoning="Could not complete evaluation"
        )

    dimensions = {
        "completeness": result.get("completeness", 0),
        "accuracy": result.get("accuracy", 0),
        "no_hallucination": result.get("no_hallucination", 0),
    }

    # Weighted average
    weights = {"completeness": 0.4, "accuracy": 0.35, "no_hallucination": 0.25}
    score = sum(dimensions[k] * weights[k] for k in dimensions)

    config = get_config()

    return EvaluationResult(
        score=score,
        passed=score >= config.evaluation.pass_threshold,
        dimensions=dimensions,
        issues=result.get("issues", []),
        reasoning=result.get("reasoning", "")
    )


def evaluate_scoring(
    criteria: InvestmentCriteria,
    scored: list[ScoredCompany]
) -> EvaluationResult:
    """
    Evaluate how well companies were scored.

    Args:
        criteria: Investment criteria used
        scored: List of scored companies

    Returns:
        EvaluationResult with scores and issues
    """
    criteria_dict = {
        "sector": criteria.sector,
        "geography": criteria.geography,
        "revenue_range": f"€{criteria.revenue_min or '?'}M - €{criteria.revenue_max or '?'}M",
        "growth_min": criteria.growth_min,
        "profitability_required": criteria.profitability_required,
        "risk_tolerance": criteria.risk_tolerance,
    }

    # Prepare scored summary (abbreviated)
    scored_summary = [
        {
            "rank": i + 1,
            "name": s.company.name,
            "total_score": round(s.total_score, 1),
            "financial_score": round(s.financial_score, 1),
            "growth_score": round(s.growth_score, 1),
            "strategic_score": round(s.strategic_score, 1),
            "revenue_growth_yoy": s.company.revenue_growth_yoy,
            "ebitda_margin": s.company.ebitda_margin,
            "debt_equity_ratio": s.company.debt_equity_ratio,
            "red_flags": s.red_flags,
        }
        for i, s in enumerate(scored[:5])  # Top 5 only
    ]

    prompt = SCORING_JUDGE_PROMPT.format(
        criteria=json.dumps(criteria_dict, indent=2),
        scored_summary=json.dumps(scored_summary, indent=2)
    )

    result = _call_judge(prompt)

    if "error" in result:
        return EvaluationResult(
            score=0.5,
            passed=False,
            dimensions={},
            issues=[f"Evaluation error: {result['error']}"],
            reasoning="Could not complete evaluation"
        )

    dimensions = {
        "consistency": result.get("consistency", 0),
        "red_flags": result.get("red_flags", 0),
        "ranking_logic": result.get("ranking_logic", 0),
    }

    # Equal weights for scoring evaluation
    score = sum(dimensions.values()) / len(dimensions)

    config = get_config()

    return EvaluationResult(
        score=score,
        passed=score >= config.evaluation.pass_threshold,
        dimensions=dimensions,
        issues=result.get("issues", []),
        reasoning=result.get("reasoning", "")
    )


def evaluate_output(
    raw_input: str,
    output: str,
    scored: list[ScoredCompany]
) -> EvaluationResult:
    """
    Evaluate the quality of the generated report.

    Args:
        raw_input: Original user query
        output: Generated markdown report
        scored: Shortlisted companies

    Returns:
        EvaluationResult with scores and issues
    """
    company_names = [s.company.name for s in scored]

    prompt = OUTPUT_JUDGE_PROMPT.format(
        query=raw_input,
        output=output[:2000],  # Truncate if very long
        company_names=", ".join(company_names)
    )

    result = _call_judge(prompt)

    if "error" in result:
        return EvaluationResult(
            score=0.5,
            passed=False,
            dimensions={},
            issues=[f"Evaluation error: {result['error']}"],
            reasoning="Could not complete evaluation"
        )

    dimensions = {
        "completeness": result.get("completeness", 0),
        "clarity": result.get("clarity", 0),
        "usefulness": result.get("usefulness", 0),
    }

    # Equal weights
    score = sum(dimensions.values()) / len(dimensions)

    config = get_config()

    return EvaluationResult(
        score=score,
        passed=score >= config.evaluation.pass_threshold,
        dimensions=dimensions,
        issues=result.get("issues", []),
        reasoning=result.get("reasoning", "")
    )


# =============================================================================
# SESSION EVALUATION
# =============================================================================

def should_evaluate() -> bool:
    """
    Determine if this request should be evaluated based on sample rate.

    Returns:
        True if should evaluate, False otherwise
    """
    config = get_config()
    return random.random() < config.evaluation.sample_rate


def evaluate_session(
    raw_input: str,
    criteria: InvestmentCriteria | None,
    scored: list[ScoredCompany],
    output: str
) -> dict[str, EvaluationResult]:
    """
    Evaluate a complete screening session.

    This is the main entry point for evaluation. Call after each
    successful screening (respecting sample_rate).

    Args:
        raw_input: Original user query
        criteria: Extracted criteria (None if extraction failed)
        scored: Scored companies (empty if no results)
        output: Generated report

    Returns:
        Dict with evaluation results for each stage
    """
    results = {}

    # Evaluate criteria extraction (if we have criteria)
    if criteria:
        results["criteria"] = evaluate_criteria_extraction(raw_input, criteria)
        logger.info(
            f"Criteria evaluation: {results['criteria'].score:.0%}",
            extra={"dimensions": results["criteria"].dimensions}
        )

    # Evaluate scoring (if we have scored companies)
    if scored and criteria:
        results["scoring"] = evaluate_scoring(criteria, scored)
        logger.info(
            f"Scoring evaluation: {results['scoring'].score:.0%}",
            extra={"dimensions": results["scoring"].dimensions}
        )

    # Evaluate output (if we have output and scored companies)
    if output and scored:
        results["output"] = evaluate_output(raw_input, output, scored)
        logger.info(
            f"Output evaluation: {results['output'].score:.0%}",
            extra={"dimensions": results["output"].dimensions}
        )

    return results


def get_overall_score(results: dict[str, EvaluationResult]) -> float:
    """Calculate overall score from evaluation results."""
    if not results:
        return 0.0

    scores = [r.score for r in results.values()]
    return sum(scores) / len(scores)

"""
Validators for LLM outputs.

This module is CRITICAL for controlling model hallucinations.
NEVER blindly trust what the LLM returns.

Validators verify:
1. That mathematical calculations are correct
2. That referenced data exists
3. That there is consistency between related fields
4. That detected red flags are correct

PHILOSOPHY:
- The LLM is good for judgment and reasoning
- The LLM is bad for math and consistency
- We validate what we can verify programmatically
- We silently correct when possible
- We log all corrections for analysis
"""

import logging
from dataclasses import dataclass
from typing import Any

from state import Company, ScoredCompany, InvestmentCriteria
from config import get_config

logger = logging.getLogger(__name__)


# =============================================================================
# VALIDATION RESULT
# =============================================================================

@dataclass
class ValidationResult:
    """
    Result of a validation.

    Contains:
    - is_valid: Whether the original value was correct
    - corrected_value: Corrected value (if applicable)
    - issues: List of issues found
    """
    is_valid: bool
    corrected_value: Any = None
    issues: list[str] | None = None

    @staticmethod
    def ok(value: Any = None) -> "ValidationResult":
        """Creates a successful result."""
        return ValidationResult(is_valid=True, corrected_value=value)

    @staticmethod
    def fail(corrected: Any, issues: list[str]) -> "ValidationResult":
        """Creates a failed result with correction."""
        return ValidationResult(
            is_valid=False,
            corrected_value=corrected,
            issues=issues
        )


# =============================================================================
# SCORE VALIDATION
# =============================================================================

def validate_total_score(
    claimed_total: float,
    financial_score: float,
    growth_score: float,
    strategic_score: float,
    company_id: str | None = None
) -> ValidationResult:
    """
    Validates that total_score is the correct calculation.

    The LLM frequently miscalculates the weighted average.
    This function:
    1. Recalculates the correct score
    2. Compares with what the LLM said
    3. If there's a difference, uses the correct value

    Args:
        claimed_total: What the LLM claims is the total
        financial_score: Financial score (0-10)
        growth_score: Growth score (0-10)
        strategic_score: Strategic score (0-10)
        company_id: Company ID (for logging)

    Returns:
        ValidationResult with the corrected score if necessary
    """
    config = get_config()

    # Calculate expected value using the correct formula
    expected = config.scoring.calculate_expected_total(
        financial_score,
        growth_score,
        strategic_score
    )

    # Check if within tolerance
    difference = abs(expected - claimed_total)
    is_valid = difference <= config.scoring.score_tolerance

    if is_valid:
        return ValidationResult.ok(claimed_total)

    # Log the correction
    logger.warning(
        f"Total score corrected: company={company_id}, "
        f"LLM={claimed_total:.2f} → correct={expected:.2f}"
    )

    return ValidationResult.fail(
        corrected=round(expected, 2),
        issues=[
            f"Incorrect total score: LLM said {claimed_total:.2f}, "
            f"but correct calculation is {expected:.2f} "
            f"(fin={financial_score}*0.4 + grow={growth_score}*0.35 + strat={strategic_score}*0.25)"
        ]
    )


def validate_score_range(
    score: float,
    score_name: str,
    min_val: float = 0.0,
    max_val: float = 10.0
) -> ValidationResult:
    """
    Validates that a score is within the allowed range.

    If the LLM returns a score out of range (e.g., 11 or -2),
    we clamp it to the valid range.

    Args:
        score: The score to validate
        score_name: Score name for logging
        min_val: Minimum allowed value
        max_val: Maximum allowed value

    Returns:
        ValidationResult with the corrected score if necessary
    """
    if min_val <= score <= max_val:
        return ValidationResult.ok(score)

    # Clamp to valid range
    corrected = max(min_val, min(max_val, score))

    logger.warning(f"{score_name} out of range: {score} → {corrected}")

    return ValidationResult.fail(
        corrected=corrected,
        issues=[f"{score_name} out of range: {score} → {corrected}"]
    )


# =============================================================================
# RED FLAG VALIDATION
# =============================================================================

def validate_red_flags(
    claimed_flags: list[str],
    company: Company
) -> ValidationResult:
    """
    Validates that red flags are consistent with data.

    This function verifies that:
    1. Mandatory red flags are present (based on thresholds)
    2. No hallucinated red flags exist
    3. Red flags are correct for the data

    IMPORTANT: Red flags have thresholds defined in config.
    If data exceeds the threshold, the red flag MUST be present.

    Args:
        claimed_flags: Red flags identified by the LLM
        company: Company data

    Returns:
        ValidationResult with corrected flags if necessary
    """
    config = get_config()
    expected_flags: list[str] = []
    issues: list[str] = []

    # Verify mandatory red flags based on data
    # These ARE red flags, regardless of what the LLM says

    # 1. High leverage (D/E > 2.0)
    if company.debt_equity_ratio > config.scoring.threshold_high_debt:
        expected_flags.append("High leverage risk")

    # 2. Declining revenue
    if company.revenue_growth_yoy < 0:
        expected_flags.append("Declining revenue")

    # 3. Unprofitable operations
    if company.ebitda_margin < 0:
        expected_flags.append("Unprofitable operations")

    # 4. Weak financial position (D/E > 1.5 AND margin < 10%)
    if (company.debt_equity_ratio > config.scoring.threshold_weak_position_debt and
        company.ebitda_margin < config.scoring.threshold_weak_position_margin):
        expected_flags.append("Weak financial position")

    # Verify that all expected flags are present
    # (normalize for case-insensitive comparison)
    claimed_normalized = [f.lower().strip() for f in claimed_flags]
    expected_normalized = [f.lower().strip() for f in expected_flags]

    # Flags that should be there but aren't
    missing_flags = []
    for flag in expected_flags:
        if flag.lower().strip() not in claimed_normalized:
            missing_flags.append(flag)
            issues.append(f"Missing red flag: '{flag}' should be present")

    # Flags that are there but shouldn't be (possible hallucination)
    # Note: We only mark as suspicious, we don't remove
    # because the LLM might have identified something valid
    for claimed in claimed_flags:
        if claimed.lower().strip() not in expected_normalized:
            # Only log, not necessarily incorrect
            if claimed.strip():  # Ignore empty strings
                issues.append(f"Additional red flag (review): '{claimed}'")

    if not missing_flags:
        return ValidationResult.ok(claimed_flags)

    # Add missing flags
    corrected_flags = list(claimed_flags) + missing_flags

    logger.warning(f"Red flags corrected for {company.name}: added {missing_flags}")

    return ValidationResult.fail(
        corrected=corrected_flags,
        issues=issues
    )


# =============================================================================
# CRITERIA VALIDATION
# =============================================================================

def validate_criteria(criteria: InvestmentCriteria) -> ValidationResult:
    """
    Validates that investment criteria are usable.

    Verifies:
    1. That at least one criterion is specified
    2. That ranges are valid (min < max)
    3. That values are within reasonable ranges

    Args:
        criteria: Criteria extracted from user input

    Returns:
        ValidationResult indicating if criteria are valid
    """
    config = get_config()
    issues: list[str] = []

    # Count specified criteria
    criteria_count = sum([
        criteria.sector is not None,
        criteria.geography is not None,
        criteria.revenue_min is not None,
        criteria.revenue_max is not None,
        criteria.growth_min is not None,
        criteria.profitability_required,
        criteria.risk_tolerance is not None
    ])

    if criteria_count < config.criteria.min_criteria_required:
        issues.append(
            f"At least {config.criteria.min_criteria_required} criterion/criteria required. "
            f"Only {criteria_count} specified. "
            "Please indicate sector, geography, revenue range, or minimum growth."
        )

    # Validate revenue range
    if criteria.revenue_min is not None and criteria.revenue_max is not None:
        if criteria.revenue_min > criteria.revenue_max:
            issues.append(
                f"Invalid revenue range: minimum ({criteria.revenue_min}M) "
                f"is greater than maximum ({criteria.revenue_max}M)"
            )

    # Validate that growth_min is reasonable
    if criteria.growth_min is not None:
        if criteria.growth_min > 100:
            issues.append(
                f"Unrealistic minimum growth: {criteria.growth_min}%. "
                "Few companies grow more than 100% annually."
            )
        if criteria.growth_min < -50:
            issues.append(
                f"Extreme negative minimum growth: {criteria.growth_min}%. "
                "Are you sure you want companies in severe decline?"
            )

    # Validate known sector
    if criteria.sector is not None:
        valid_sectors = config.criteria.valid_sectors
        if not any(criteria.sector.lower() in s.lower() for s in valid_sectors):
            issues.append(
                f"Unrecognized sector '{criteria.sector}'. "
                f"Available sectors: {', '.join(valid_sectors)}"
            )

    # Validate known geography
    if criteria.geography is not None:
        valid_geos = config.criteria.valid_geographies
        if criteria.geography not in valid_geos:
            issues.append(
                f"Geography '{criteria.geography}' not available. "
                f"Options: {', '.join(valid_geos)}"
            )

    if issues:
        logger.warning(f"Invalid criteria: {'; '.join(issues)}")
        return ValidationResult.fail(corrected=None, issues=issues)

    return ValidationResult.ok(criteria)


# =============================================================================
# COMPANY_ID VALIDATION
# =============================================================================

def validate_company_exists(
    company_id: str,
    valid_companies: dict[str, Company]
) -> ValidationResult:
    """
    Validates that company_id exists in the dataset.

    The LLM might invent IDs that don't exist.
    This function detects it.

    Args:
        company_id: ID to validate
        valid_companies: Dict of ID → Company

    Returns:
        ValidationResult
    """
    if company_id in valid_companies:
        return ValidationResult.ok(company_id)

    logger.warning(f"Company ID does not exist: {company_id}")

    return ValidationResult.fail(
        corrected=None,
        issues=[f"Company ID '{company_id}' does not exist in the dataset"]
    )


# =============================================================================
# FULL SCORED COMPANY VALIDATION
# =============================================================================

def validate_scored_company(
    raw_score: dict[str, Any],
    company: Company
) -> tuple[bool, ScoredCompany | None, list[str]]:
    """
    Validates and corrects LLM output for a scored company.

    This function:
    1. Validates that all scores are in range
    2. Recalculates total_score
    3. Verifies red flags
    4. Returns a corrected ScoredCompany

    Args:
        raw_score: Dict with LLM output
        company: Original Company

    Returns:
        Tuple of (is_valid, corrected_ScoredCompany, list_of_issues)
    """
    all_issues: list[str] = []

    # Extract scores
    financial = float(raw_score.get("financial_score", 0))
    growth = float(raw_score.get("growth_score", 0))
    strategic = float(raw_score.get("strategic_score", 0))
    claimed_total = float(raw_score.get("total_score", 0))
    claimed_flags = raw_score.get("red_flags", [])
    reasoning = raw_score.get("reasoning", "")

    # Validate individual score ranges
    fin_result = validate_score_range(financial, "financial_score")
    if not fin_result.is_valid:
        financial = fin_result.corrected_value
        all_issues.extend(fin_result.issues or [])

    growth_result = validate_score_range(growth, "growth_score")
    if not growth_result.is_valid:
        growth = growth_result.corrected_value
        all_issues.extend(growth_result.issues or [])

    strat_result = validate_score_range(strategic, "strategic_score")
    if not strat_result.is_valid:
        strategic = strat_result.corrected_value
        all_issues.extend(strat_result.issues or [])

    # Validate total_score
    total_result = validate_total_score(
        claimed_total, financial, growth, strategic, company.id
    )
    if not total_result.is_valid:
        claimed_total = total_result.corrected_value
        all_issues.extend(total_result.issues or [])

    # Validate red flags
    flags_result = validate_red_flags(claimed_flags, company)
    if not flags_result.is_valid:
        claimed_flags = flags_result.corrected_value
        all_issues.extend(flags_result.issues or [])

    # Create corrected ScoredCompany
    try:
        scored = ScoredCompany(
            company=company,
            total_score=claimed_total,
            financial_score=financial,
            growth_score=growth,
            strategic_score=strategic,
            red_flags=claimed_flags,
            reasoning=reasoning
        )
        return (len(all_issues) == 0, scored, all_issues)
    except Exception as e:
        return (False, None, [f"Error creating ScoredCompany: {e}"])

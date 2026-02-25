"""
Retriever Node - Deterministic company filtering.

RESPONSIBILITY:
This node filters the company dataset based on structured criteria.
It is 100% DETERMINISTIC - it does not use an LLM.

FLOW:
1. Receives structured criteria from the parser
2. Applies exact boolean filters
3. If no results, generates intelligent suggestions
4. Returns filtered companies

WHY NOT USE AN LLM HERE?
- Speed: <1ms vs 2-5 seconds with LLM
- Cost: $0 vs $0.01+ per query
- Reproducibility: 100% deterministic, same inputs = same outputs
- Testability: Easy to unit test without mocks

IMPROVEMENTS IMPLEMENTED:
- Proactive detection of impossible criteria
- Dataset analysis for intelligent suggestions
- Detailed logging of which companies were filtered and why
- Metrics for each filter for debugging
"""

import logging
from typing import Any
from dataclasses import dataclass

from state import ScreenerState, Company, InvestmentCriteria

logger = logging.getLogger(__name__)


# =============================================================================
# FILTER RESULT
# =============================================================================

@dataclass
class FilterResult:
    """
    Result of applying a filter to a company.

    Useful for understanding exactly which filter excluded each company.
    """
    passed: bool
    filter_name: str
    reason: str | None = None

    @staticmethod
    def ok(filter_name: str) -> "FilterResult":
        return FilterResult(passed=True, filter_name=filter_name)

    @staticmethod
    def fail(filter_name: str, reason: str) -> "FilterResult":
        return FilterResult(passed=False, filter_name=filter_name, reason=reason)


# =============================================================================
# DATASET ANALYSIS
# =============================================================================

@dataclass
class DatasetStats:
    """
    Dataset statistics for generating intelligent suggestions.

    We calculate this once to know what ranges exist
    and suggest adjustments when there are no results.
    """
    total_companies: int
    countries: set[str]
    sectors: set[str]
    revenue_min: float
    revenue_max: float
    growth_min: float
    growth_max: float
    profitable_count: int
    unprofitable_count: int

    @classmethod
    def from_companies(cls, companies: list[Company]) -> "DatasetStats":
        """Calculates dataset statistics."""
        if not companies:
            return cls(
                total_companies=0,
                countries=set(),
                sectors=set(),
                revenue_min=0,
                revenue_max=0,
                growth_min=0,
                growth_max=0,
                profitable_count=0,
                unprofitable_count=0
            )

        return cls(
            total_companies=len(companies),
            countries={c.country for c in companies},
            sectors={c.sector for c in companies},
            revenue_min=min(c.revenue_eur for c in companies),
            revenue_max=max(c.revenue_eur for c in companies),
            growth_min=min(c.revenue_growth_yoy for c in companies),
            growth_max=max(c.revenue_growth_yoy for c in companies),
            profitable_count=sum(1 for c in companies if c.ebitda_margin >= 0),
            unprofitable_count=sum(1 for c in companies if c.ebitda_margin < 0)
        )


# =============================================================================
# FILTERING FUNCTIONS
# =============================================================================

def filter_by_geography(company: Company, geography: str | None) -> FilterResult:
    """
    Filters by geography (country).

    Case-insensitive exact match.
    """
    if geography is None:
        return FilterResult.ok("geography")

    if company.country.lower() == geography.lower():
        return FilterResult.ok("geography")

    return FilterResult.fail(
        "geography",
        f"Country {company.country} does not match {geography}"
    )


def filter_by_sector(company: Company, sector: str | None) -> FilterResult:
    """
    Filters by sector.

    Case-insensitive partial match (allows "SaaS" for "Saas").
    """
    if sector is None:
        return FilterResult.ok("sector")

    if sector.lower() in company.sector.lower():
        return FilterResult.ok("sector")

    return FilterResult.fail(
        "sector",
        f"Sector {company.sector} does not match {sector}"
    )


def filter_by_revenue_min(company: Company, revenue_min: float | None) -> FilterResult:
    """
    Filters by minimum revenue.
    """
    if revenue_min is None:
        return FilterResult.ok("revenue_min")

    if company.revenue_eur >= revenue_min:
        return FilterResult.ok("revenue_min")

    return FilterResult.fail(
        "revenue_min",
        f"Revenue €{company.revenue_eur}M < minimum €{revenue_min}M"
    )


def filter_by_revenue_max(company: Company, revenue_max: float | None) -> FilterResult:
    """
    Filters by maximum revenue.
    """
    if revenue_max is None:
        return FilterResult.ok("revenue_max")

    if company.revenue_eur <= revenue_max:
        return FilterResult.ok("revenue_max")

    return FilterResult.fail(
        "revenue_max",
        f"Revenue €{company.revenue_eur}M > maximum €{revenue_max}M"
    )


def filter_by_growth(company: Company, growth_min: float | None) -> FilterResult:
    """
    Filters by minimum growth.
    """
    if growth_min is None:
        return FilterResult.ok("growth_min")

    if company.revenue_growth_yoy >= growth_min:
        return FilterResult.ok("growth_min")

    return FilterResult.fail(
        "growth_min",
        f"Growth {company.revenue_growth_yoy}% < minimum {growth_min}%"
    )


def filter_by_profitability(company: Company, profitability_required: bool) -> FilterResult:
    """
    Filters by profitability (positive EBITDA).
    """
    if not profitability_required:
        return FilterResult.ok("profitability")

    if company.ebitda_margin >= 0:
        return FilterResult.ok("profitability")

    return FilterResult.fail(
        "profitability",
        f"EBITDA margin {company.ebitda_margin}% is negative"
    )


def apply_all_filters(company: Company, criteria: InvestmentCriteria) -> list[FilterResult]:
    """
    Applies all filters to a company.

    Returns a list of results for each filter.
    """
    return [
        filter_by_geography(company, criteria.geography),
        filter_by_sector(company, criteria.sector),
        filter_by_revenue_min(company, criteria.revenue_min),
        filter_by_revenue_max(company, criteria.revenue_max),
        filter_by_growth(company, criteria.growth_min),
        filter_by_profitability(company, criteria.profitability_required),
    ]


# =============================================================================
# IMPOSSIBLE CRITERIA DETECTION
# =============================================================================

def detect_impossible_criteria(
    criteria: InvestmentCriteria,
    stats: DatasetStats
) -> list[str]:
    """
    Proactively detects if criteria are impossible to meet.

    This allows notifying the user BEFORE filtering,
    saving time and improving user experience.

    Returns a list of detected problems (empty if all OK).
    """
    problems: list[str] = []

    # Check geography
    if criteria.geography and criteria.geography not in stats.countries:
        problems.append(
            f"Geography '{criteria.geography}' does not exist in the dataset. "
            f"Available countries: {', '.join(sorted(stats.countries))}"
        )

    # Check sector
    if criteria.sector:
        sector_exists = any(criteria.sector.lower() in s.lower() for s in stats.sectors)
        if not sector_exists:
            problems.append(
                f"Sector '{criteria.sector}' does not exist in the dataset. "
                f"Available sectors: {', '.join(sorted(stats.sectors))}"
            )

    # Check revenue range
    if criteria.revenue_min and criteria.revenue_min > stats.revenue_max:
        problems.append(
            f"Minimum revenue €{criteria.revenue_min}M exceeds the dataset maximum (€{stats.revenue_max}M)"
        )

    if criteria.revenue_max and criteria.revenue_max < stats.revenue_min:
        problems.append(
            f"Maximum revenue €{criteria.revenue_max}M is less than the dataset minimum (€{stats.revenue_min}M)"
        )

    # Check growth
    if criteria.growth_min and criteria.growth_min > stats.growth_max:
        problems.append(
            f"Minimum growth {criteria.growth_min}% exceeds the dataset maximum ({stats.growth_max}%)"
        )

    # Check profitability
    if criteria.profitability_required and stats.profitable_count == 0:
        problems.append(
            "Profitability is required but there are no profitable companies in the dataset"
        )

    return problems


# =============================================================================
# SUGGESTION GENERATION
# =============================================================================

def generate_relaxation_suggestions(
    criteria: InvestmentCriteria,
    companies: list[Company],
    filter_stats: dict[str, int]
) -> str:
    """
    Generates intelligent suggestions to relax criteria.

    Analyzes which filters removed most companies and suggests
    specific adjustments based on actual data.
    """
    stats = DatasetStats.from_companies(companies)
    suggestions: list[str] = []

    # Suggest expanding geography if it was too restrictive
    if criteria.geography and filter_stats.get("geography", 0) > 0:
        other_countries = stats.countries - {criteria.geography}
        if other_countries:
            suggestions.append(
                f"Geography: Expand to {', '.join(sorted(other_countries))} "
                f"(there are {len(other_countries)} more countries)"
            )

    # Suggest adjusting revenue
    if criteria.revenue_min is not None or criteria.revenue_max is not None:
        suggestions.append(
            f"Revenue: The dataset has companies from €{stats.revenue_min}M to €{stats.revenue_max}M"
        )

    # Suggest adjusting growth
    if criteria.growth_min is not None and filter_stats.get("growth_min", 0) > 0:
        suggestions.append(
            f"Growth: Reduce minimum (maximum in dataset: {stats.growth_max}%)"
        )

    # Suggest removing profitability requirement
    if criteria.profitability_required and filter_stats.get("profitability", 0) > 0:
        suggestions.append(
            f"Profitability: {stats.unprofitable_count} companies are unprofitable "
            "(consider removing this requirement)"
        )

    if suggestions:
        return "**Suggestions to get results:**\n- " + "\n- ".join(suggestions)

    return "Try broadening your search criteria."


# =============================================================================
# MAIN NODE
# =============================================================================

def retriever_node(state: ScreenerState) -> dict[str, Any]:
    """
    Filters companies based on structured criteria.

    This node is DETERMINISTIC - it does not use an LLM.
    Given the same input, it always produces the same output.

    Process:
    1. Validate that criteria exist
    2. Detect impossible criteria (proactive)
    3. Apply filters to each company
    4. If no results, generate suggestions
    5. Return filtered companies

    Args:
        state: State with criteria and company dataset

    Returns:
        Dict with:
        - filtered_companies: List of companies passing filters
        - output_message: Message if no results
        - should_continue: Whether to continue to the next node
    """
    # =========================================================================
    # INITIAL VALIDATION
    # =========================================================================

    if not state.criteria:
        logger.error("No criteria available for filtering")
        return {
            "filtered_companies": [],
            "validation_errors": ["No criteria available for filtering"],
            "should_continue": False
        }

    criteria = state.criteria
    companies = state.companies

    logger.info(
        f"Filtering {len(companies)} companies: sector={criteria.sector}, geo={criteria.geography}"
    )

    # =========================================================================
    # CALCULATE DATASET STATISTICS
    # =========================================================================

    stats = DatasetStats.from_companies(companies)

    # =========================================================================
    # PROACTIVE IMPOSSIBLE CRITERIA DETECTION
    # =========================================================================

    impossible_problems = detect_impossible_criteria(criteria, stats)

    if impossible_problems:
        logger.warning(f"Impossible criteria: {impossible_problems}")
        return {
            "filtered_companies": [],
            "output_message": (
                "**The specified criteria cannot be met:**\n\n" +
                "\n".join(f"- {p}" for p in impossible_problems)
            ),
            "should_continue": False
        }

    # =========================================================================
    # APPLY FILTERS
    # =========================================================================

    filtered: list[Company] = []
    filter_stats: dict[str, int] = {}  # Count of companies excluded by each filter
    exclusion_reasons: list[str] = []  # For detailed logging

    for company in companies:
        results = apply_all_filters(company, criteria)

        # Check if it passes all filters
        failed_filters = [r for r in results if not r.passed]

        if not failed_filters:
            filtered.append(company)
        else:
            # Register which filter excluded it (the first one that failed)
            first_failure = failed_filters[0]
            filter_stats[first_failure.filter_name] = filter_stats.get(first_failure.filter_name, 0) + 1
            exclusion_reasons.append(f"{company.name}: {first_failure.reason}")

    # =========================================================================
    # LOG RESULTS
    # =========================================================================

    logger.info(f"Filtered: {len(filtered)}/{len(companies)} companies pass")

    if exclusion_reasons and len(exclusion_reasons) <= 10:
        # Only log details if there are few exclusions
        for reason in exclusion_reasons:
            logger.debug(f"Excluded: {reason}")

    # =========================================================================
    # HANDLE NO RESULTS CASE
    # =========================================================================

    if not filtered:
        suggestions = generate_relaxation_suggestions(criteria, companies, filter_stats)

        # Build informative message
        exclusion_summary = "\n".join(
            f"- {name}: {count} companies excluded"
            for name, count in sorted(filter_stats.items(), key=lambda x: -x[1])
        )

        error_msg = (
            f"**No companies found matching all criteria.**\n\n"
            f"**Filters that excluded companies:**\n{exclusion_summary}\n\n"
            f"{suggestions}"
        )

        logger.info("No results, generating suggestions")

        return {
            "filtered_companies": [],
            "output_message": error_msg,
            "should_continue": False
        }

    # =========================================================================
    # RETURN FILTERED COMPANIES
    # =========================================================================

    return {
        "filtered_companies": filtered,
        "should_continue": True
    }

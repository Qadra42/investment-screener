"""
Tests for the deterministic retriever node.

The retriever is 100% deterministic - same inputs always produce same outputs.
This makes it ideal for unit testing without mocks.
"""

import pytest

from state import Company, InvestmentCriteria, ScreenerState
from nodes.retriever import (
    retriever_node,
    filter_by_geography,
    filter_by_sector,
    filter_by_revenue_min,
    filter_by_revenue_max,
    filter_by_growth,
    filter_by_profitability,
    detect_impossible_criteria,
    DatasetStats,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def sample_company() -> Company:
    """A typical company for testing."""
    return Company(
        id="test-001",
        name="TestCorp",
        country="Germany",
        sector="Saas",
        revenue_eur=25.0,
        revenue_growth_yoy=30.0,
        ebitda_margin=15.0,
        debt_equity_ratio=0.5,
        employee_count=100,
        founded_year=2018,
        description="A test company"
    )


@pytest.fixture
def sample_companies() -> list[Company]:
    """A small dataset for testing filtering."""
    return [
        Company(
            id="de-saas-001",
            name="German SaaS Co",
            country="Germany",
            sector="Saas",
            revenue_eur=30.0,
            revenue_growth_yoy=40.0,
            ebitda_margin=20.0,
            debt_equity_ratio=0.4,
            employee_count=150,
            founded_year=2017,
            description="German SaaS company"
        ),
        Company(
            id="fr-fintech-001",
            name="French Fintech",
            country="France",
            sector="Fintech",
            revenue_eur=50.0,
            revenue_growth_yoy=25.0,
            ebitda_margin=10.0,
            debt_equity_ratio=0.8,
            employee_count=200,
            founded_year=2016,
            description="French fintech company"
        ),
        Company(
            id="de-saas-002",
            name="Another German SaaS",
            country="Germany",
            sector="Saas",
            revenue_eur=15.0,
            revenue_growth_yoy=60.0,
            ebitda_margin=-5.0,  # Unprofitable
            debt_equity_ratio=1.2,
            employee_count=80,
            founded_year=2020,
            description="Early stage German SaaS"
        ),
    ]


# =============================================================================
# INDIVIDUAL FILTER TESTS
# =============================================================================

class TestGeographyFilter:
    """Tests for geography filtering."""

    def test_matches_exact_country(self, sample_company):
        result = filter_by_geography(sample_company, "Germany")
        assert result.passed is True

    def test_matches_case_insensitive(self, sample_company):
        result = filter_by_geography(sample_company, "germany")
        assert result.passed is True

    def test_rejects_different_country(self, sample_company):
        result = filter_by_geography(sample_company, "France")
        assert result.passed is False

    def test_none_geography_passes_all(self, sample_company):
        result = filter_by_geography(sample_company, None)
        assert result.passed is True


class TestSectorFilter:
    """Tests for sector filtering."""

    def test_matches_exact_sector(self, sample_company):
        result = filter_by_sector(sample_company, "Saas")
        assert result.passed is True

    def test_matches_partial_case_insensitive(self, sample_company):
        result = filter_by_sector(sample_company, "saas")
        assert result.passed is True

    def test_rejects_different_sector(self, sample_company):
        result = filter_by_sector(sample_company, "Fintech")
        assert result.passed is False


class TestRevenueFilters:
    """Tests for revenue filtering."""

    def test_revenue_min_passes_when_above(self, sample_company):
        result = filter_by_revenue_min(sample_company, 20.0)
        assert result.passed is True  # 25.0 >= 20.0

    def test_revenue_min_fails_when_below(self, sample_company):
        result = filter_by_revenue_min(sample_company, 30.0)
        assert result.passed is False  # 25.0 < 30.0

    def test_revenue_max_passes_when_below(self, sample_company):
        result = filter_by_revenue_max(sample_company, 30.0)
        assert result.passed is True  # 25.0 <= 30.0

    def test_revenue_max_fails_when_above(self, sample_company):
        result = filter_by_revenue_max(sample_company, 20.0)
        assert result.passed is False  # 25.0 > 20.0


class TestGrowthFilter:
    """Tests for growth filtering."""

    def test_passes_when_above_minimum(self, sample_company):
        result = filter_by_growth(sample_company, 25.0)
        assert result.passed is True  # 30.0 >= 25.0

    def test_fails_when_below_minimum(self, sample_company):
        result = filter_by_growth(sample_company, 35.0)
        assert result.passed is False  # 30.0 < 35.0


class TestProfitabilityFilter:
    """Tests for profitability filtering."""

    def test_profitable_company_passes(self, sample_company):
        result = filter_by_profitability(sample_company, profitability_required=True)
        assert result.passed is True  # 15.0% margin

    def test_unprofitable_company_fails_when_required(self, sample_companies):
        unprofitable = sample_companies[2]  # -5% margin
        result = filter_by_profitability(unprofitable, profitability_required=True)
        assert result.passed is False

    def test_unprofitable_passes_when_not_required(self, sample_companies):
        unprofitable = sample_companies[2]
        result = filter_by_profitability(unprofitable, profitability_required=False)
        assert result.passed is True


# =============================================================================
# IMPOSSIBLE CRITERIA DETECTION
# =============================================================================

class TestImpossibleCriteriaDetection:
    """Tests for proactive impossible criteria detection."""

    def test_detects_nonexistent_geography(self, sample_companies):
        stats = DatasetStats.from_companies(sample_companies)
        criteria = InvestmentCriteria(
            geography="Japan",  # Not in dataset
            raw_criteria="test"
        )
        problems = detect_impossible_criteria(criteria, stats)
        assert len(problems) == 1
        assert "Japan" in problems[0]

    def test_detects_revenue_above_max(self, sample_companies):
        stats = DatasetStats.from_companies(sample_companies)
        criteria = InvestmentCriteria(
            revenue_min=1000.0,  # Way above max
            raw_criteria="test"
        )
        problems = detect_impossible_criteria(criteria, stats)
        assert len(problems) == 1
        assert "1000" in problems[0]

    def test_valid_criteria_returns_empty(self, sample_companies):
        stats = DatasetStats.from_companies(sample_companies)
        criteria = InvestmentCriteria(
            geography="Germany",
            sector="Saas",
            raw_criteria="test"
        )
        problems = detect_impossible_criteria(criteria, stats)
        assert len(problems) == 0


# =============================================================================
# FULL NODE INTEGRATION TEST
# =============================================================================

class TestRetrieverNode:
    """Integration tests for the full retriever node."""

    def test_filters_by_geography_and_sector(self, sample_companies):
        """Test that multiple criteria are applied correctly."""
        criteria = InvestmentCriteria(
            geography="Germany",
            sector="Saas",
            raw_criteria="German SaaS companies"
        )
        state = ScreenerState(
            companies=sample_companies,
            criteria=criteria
        )

        result = retriever_node(state)

        assert result["should_continue"] is True
        assert len(result["filtered_companies"]) == 2  # Both German SaaS companies

    def test_returns_empty_with_suggestions_when_no_match(self, sample_companies):
        """Test intelligent suggestions when no companies match."""
        criteria = InvestmentCriteria(
            geography="Germany",
            sector="Fintech",  # No German fintech in sample
            raw_criteria="German Fintech"
        )
        state = ScreenerState(
            companies=sample_companies,
            criteria=criteria
        )

        result = retriever_node(state)

        assert result["should_continue"] is False
        assert len(result["filtered_companies"]) == 0
        assert "output_message" in result
        assert "Suggestions" in result["output_message"]

    def test_profitability_filter_reduces_results(self, sample_companies):
        """Test that profitability requirement filters correctly."""
        criteria = InvestmentCriteria(
            geography="Germany",
            sector="Saas",
            profitability_required=True,
            raw_criteria="Profitable German SaaS"
        )
        state = ScreenerState(
            companies=sample_companies,
            criteria=criteria
        )

        result = retriever_node(state)

        assert result["should_continue"] is True
        # Only 1 profitable German SaaS (de-saas-002 has -5% margin)
        assert len(result["filtered_companies"]) == 1
        assert result["filtered_companies"][0].id == "de-saas-001"

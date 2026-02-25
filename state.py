"""Pydantic state models for the investment screening assistant."""

from typing import Literal
from pydantic import BaseModel, Field


class Company(BaseModel):
    """Represents a company in the mock dataset."""

    id: str
    name: str
    country: str
    sector: str
    revenue_eur: float = Field(description="Annual revenue in millions EUR")
    revenue_growth_yoy: float = Field(description="Year-over-year revenue growth as percentage")
    ebitda_margin: float = Field(description="EBITDA margin as percentage")
    debt_equity_ratio: float = Field(description="Debt to equity ratio")
    employee_count: int
    founded_year: int
    description: str


class InvestmentCriteria(BaseModel):
    """Structured investment criteria extracted from natural language input."""

    sector: str | None = Field(default=None, description="Target sector/industry")
    geography: str | None = Field(default=None, description="Target country or region")
    revenue_min: float | None = Field(default=None, description="Minimum revenue in millions EUR")
    revenue_max: float | None = Field(default=None, description="Maximum revenue in millions EUR")
    growth_min: float | None = Field(default=None, description="Minimum YoY growth percentage")
    profitability_required: bool = Field(default=False, description="Whether positive EBITDA is required")
    risk_tolerance: Literal["low", "medium", "high"] | None = Field(
        default=None,
        description="Investor's risk tolerance level"
    )
    raw_criteria: str = Field(description="Original natural language criteria")


class ScoredCompany(BaseModel):
    """A company with scoring results and reasoning."""

    company: Company
    total_score: float = Field(ge=0, le=10, description="Overall score from 0-10")
    financial_score: float = Field(ge=0, le=10, description="Financial health score (40% weight)")
    strategic_score: float = Field(ge=0, le=10, description="Strategic fit score (25% weight)")
    growth_score: float = Field(ge=0, le=10, description="Growth trajectory score (35% weight)")
    red_flags: list[str] = Field(default_factory=list, description="Identified risk factors")
    reasoning: str = Field(description="Explanation of the scoring")


class ScreenerState(BaseModel):
    """Main state object passed through the LangGraph workflow."""

    raw_input: str = Field(default="", description="Current user input")
    criteria: InvestmentCriteria | None = Field(default=None, description="Parsed investment criteria")
    companies: list[Company] = Field(default_factory=list, description="Full company dataset")
    filtered_companies: list[Company] = Field(default_factory=list, description="Companies after filtering")
    scored_companies: list[ScoredCompany] = Field(default_factory=list, description="Companies with scores")
    shortlist: list[ScoredCompany] = Field(default_factory=list, description="Final ranked shortlist")
    feedback_history: list[str] = Field(default_factory=list, description="History of user refinements")
    validation_errors: list[str] = Field(default_factory=list, description="Any validation errors")
    output_message: str = Field(default="", description="Generated output for user")
    iteration: int = Field(default=0, description="Current iteration count")
    should_continue: bool = Field(default=True, description="Whether to continue processing")

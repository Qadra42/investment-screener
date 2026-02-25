"""
Centralized configuration for the Investment Screener.

This module centralizes ALL system configuration to:
1. Make changes easy without touching logic code
2. Keep the system maintainable and testable

IMPORTANT: All environment variables are read here.
If you need to add new configuration, do it in this file.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()


# =============================================================================
# MODEL CONFIGURATION
# =============================================================================

@dataclass
class ModelConfig:
    """
    Anthropic model configuration.

    To change models, just update the model_name field.
    For production A/B testing, you'd add canary_model + canary_percentage
    fields and persist metrics to compare performance.
    """
    model_name: str = "claude-sonnet-4-20250514"

    # Max tokens per node type
    max_tokens_parser: int = 1024      # Criteria are short
    max_tokens_scorer: int = 4096      # Scoring multiple companies
    max_tokens_output: int = 2048      # Final report


# =============================================================================
# A/B TESTING CONFIGURATION
# =============================================================================

@dataclass
class ABTestConfig:
    """
    Configuration for prompt A/B testing.

    Currently only used in scorer node to compare prompt variants.
    """
    # Probability of using variant B (0.0 - 1.0)
    variant_b_weight: float = 0.1  # 10% traffic to variant B

    @property
    def variant_a_weight(self) -> float:
        return 1.0 - self.variant_b_weight


@dataclass
class EvaluationConfig:
    """
    Configuration for LLM-as-Judge evaluation.

    In production, you'd sample 5-10% of requests.
    For demo/testing, we evaluate 100%.
    """
    # Probability of evaluating a request (0.0 - 1.0)
    sample_rate: float = 1.0  # 100% for demo, use 0.05-0.10 in production

    # Minimum score to pass evaluation
    pass_threshold: float = 0.7

    # Model to use for judging (can be different from main model)
    judge_model: str | None = None  # None = use main model


# =============================================================================
# SCORING CONFIGURATION
# =============================================================================

@dataclass
class ScoringConfig:
    """
    Weights and thresholds for company scoring.

    These values define how total_score is calculated and
    what constitutes a "red flag". They're here so you can
    tune them without modifying scorer logic.
    """
    # Dimension weights (must sum to 1.0)
    weight_financial: float = 0.40   # Financial health
    weight_growth: float = 0.35      # Growth trajectory
    weight_strategic: float = 0.25   # Strategic fit

    # Automatic red flag thresholds
    # Used in both prompts and validation
    threshold_high_debt: float = 2.0           # D/E ratio > this = "High leverage risk"
    threshold_weak_position_debt: float = 1.5  # D/E > this AND margin < 10% = "Weak position"
    threshold_weak_position_margin: float = 10.0

    # Score validation tolerance
    # If LLM miscalculates total_score, we detect it
    score_tolerance: float = 0.5  # Max allowed difference

    def calculate_expected_total(
        self,
        financial: float,
        growth: float,
        strategic: float
    ) -> float:
        """
        Calculate expected total score.

        Used to VERIFY that the LLM calculated correctly.
        Never blindly trust model output.
        """
        return (
            financial * self.weight_financial +
            growth * self.weight_growth +
            strategic * self.weight_strategic
        )

    def validate_total_score(
        self,
        claimed: float,
        financial: float,
        growth: float,
        strategic: float
    ) -> tuple[bool, float]:
        """
        Validate that the LLM's total_score is correct.

        Returns:
            - (True, claimed) if within tolerance
            - (False, expected) if discrepancy (use correct value)
        """
        expected = self.calculate_expected_total(financial, growth, strategic)
        is_valid = abs(expected - claimed) <= self.score_tolerance
        return (is_valid, expected if not is_valid else claimed)


# =============================================================================
# CRITERIA CONFIGURATION
# =============================================================================

@dataclass
class CriteriaConfig:
    """
    Configuration for criteria parsing and validation.

    Defines valid sectors/geographies and mappings
    from natural language to structured values.
    """
    # Valid sectors in dataset
    valid_sectors: list[str] = field(default_factory=lambda: [
        "Saas",
        "Fintech",
        "Healthtech",
        "Logistics Software",
        "Cybersecurity",
        "HR Tech",
        "CleanTech",
        "E-commerce Software"
    ])

    # Valid countries in dataset
    valid_geographies: list[str] = field(default_factory=lambda: [
        "Germany",
        "France",
        "Spain",
        "UK",
        "Netherlands",
        "Italy",
        "Sweden",
        "Poland"
    ])

    # Minimum criteria required to process
    # If user specifies nothing, we reject
    min_criteria_required: int = 1


# =============================================================================
# GLOBAL CONFIGURATION
# =============================================================================
@dataclass
class AppConfig:
    """
    Main application configuration.

    Groups all sub-configurations and reads values
    from environment variables when appropriate.
    """
    model: ModelConfig = field(default_factory=ModelConfig)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    criteria: CriteriaConfig = field(default_factory=CriteriaConfig)
    ab_test: ABTestConfig = field(default_factory=ABTestConfig)
    evaluation: EvaluationConfig = field(default_factory=EvaluationConfig)

    # Anthropic API Key (REQUIRED)
    anthropic_api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""))

    # Max companies in shortlist
    shortlist_size: int = 5

    def __post_init__(self):
        """Validate configuration on init."""
        if not self.anthropic_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY is not configured. "
                "Add your API key to the .env file"
            )


# =============================================================================
# GLOBAL INSTANCE
# =============================================================================

def load_config() -> AppConfig:
    """
    Load and return application configuration.

    Usage:
        from config import load_config
        config = load_config()
        model = config.model.model_name
    """
    return AppConfig()


# Singleton for quick access (optional)
# Useful when you don't want to pass config everywhere
_config: AppConfig | None = None

def get_config() -> AppConfig:
    """
    Get global configuration (singleton).

    Lazily initialized on first call.
    """
    global _config
    if _config is None:
        _config = load_config()
    return _config

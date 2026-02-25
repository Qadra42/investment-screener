"""Output generator node - LLM-based generation of investor-friendly results."""

import json
from typing import Any

from anthropic import Anthropic

from state import ScreenerState
from config import get_config


# =============================================================================
# PROMPT TEMPLATE
# =============================================================================

OUTPUT_GENERATOR_PROMPT = """You are an investment analyst presenting a ranked shortlist of acquisition targets to an investor.

## Your Task
Generate a clear, professional summary of the screening results that helps the investor understand:
1. Which companies made the shortlist and why
2. Key differentiators between top candidates
3. Any concerns or red flags to consider
4. What criteria drove the ranking

## Output Structure
Your response should follow this format:

```
# Investment Screening Results

## Search Criteria Summary
[Brief 1-2 sentence summary of what was searched for]

## Ranked Shortlist

### 1. [Company Name] - Score: X.X/10
**Key Metrics:** Revenue €XXM | Growth XX% | EBITDA Margin XX%
[2-3 sentence explanation of why this company ranked here, highlighting strengths]
(if applicable) ⚠️ Considerations: [any red flags]

### 2. [Company Name] - Score: X.X/10
[... same format ...]

[Continue for all companies in shortlist]

## Ranking Logic
[2-3 sentences explaining what factors most influenced the ranking]

## Changes from Previous Search (only if iteration > 0)
[Explain what changed due to the refinement and how it affected rankings]

## Next Steps
[1-2 suggestions for how the investor might want to refine or proceed]
```

## Guidelines
- Use investor-friendly language (avoid overly technical jargon)
- Be direct about concerns - investors appreciate honesty
- Highlight what makes top candidates stand out
- If there are borderline cases, explain why they did/didn't make top rankings
- For refinements: explicitly note what changed from the previous iteration

---

## Input Data

### Investment Criteria
{criteria_json}

### Scored Companies (already ranked by total_score)
{scored_companies_json}

### Iteration
{iteration}

### Feedback History
{feedback_history}

---

Generate the investor report now. Use markdown formatting."""


def _format_output_prompt(
    criteria: dict,
    scored_companies: list[dict],
    iteration: int,
    feedback_history: list[str]
) -> str:
    """Format the output generator prompt with the given inputs."""
    return OUTPUT_GENERATOR_PROMPT.format(
        criteria_json=json.dumps(criteria, indent=2),
        scored_companies_json=json.dumps(scored_companies, indent=2),
        iteration=iteration,
        feedback_history=json.dumps(feedback_history) if feedback_history else "[]"
    )


def output_generator_node(state: ScreenerState) -> dict[str, Any]:
    """Generate investor-friendly output from scored results.

    Returns a dict with updates to apply to the state.
    """
    if not state.shortlist:
        # No results to present
        if state.output_message:
            # Already have an error message from retriever
            return {"should_continue": False}
        return {
            "output_message": "No companies matched your criteria. Please try broadening your search.",
            "should_continue": False
        }

    if not state.criteria:
        return {
            "output_message": "Error: No criteria available for output generation.",
            "should_continue": False
        }

    config = get_config()
    client = Anthropic()

    # Prepare criteria dict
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

    # Prepare scored companies data
    scored_data = [
        {
            "company": {
                "name": sc.company.name,
                "country": sc.company.country,
                "sector": sc.company.sector,
                "revenue_eur": sc.company.revenue_eur,
                "revenue_growth_yoy": sc.company.revenue_growth_yoy,
                "ebitda_margin": sc.company.ebitda_margin,
                "debt_equity_ratio": sc.company.debt_equity_ratio,
                "description": sc.company.description
            },
            "total_score": sc.total_score,
            "financial_score": sc.financial_score,
            "growth_score": sc.growth_score,
            "strategic_score": sc.strategic_score,
            "red_flags": sc.red_flags,
            "reasoning": sc.reasoning
        }
        for sc in state.shortlist
    ]

    prompt = _format_output_prompt(
        criteria=criteria_dict,
        scored_companies=scored_data,
        iteration=state.iteration,
        feedback_history=state.feedback_history
    )

    try:
        response = client.messages.create(
            model=config.model.model_name,
            max_tokens=config.model.max_tokens_output,
            messages=[{"role": "user", "content": prompt}]
        )
        output_text = response.content[0].text.strip()
    except Exception as e:
        # Fallback to basic output if LLM fails
        output_text = _generate_fallback_output(state)

    return {
        "output_message": output_text,
        "should_continue": False
    }


def _generate_fallback_output(state: ScreenerState) -> str:
    """Generate basic output if LLM fails."""
    lines = ["# Investment Screening Results\n"]

    if state.criteria:
        lines.append(f"**Criteria:** {state.criteria.raw_criteria}\n")

    lines.append("## Ranked Shortlist\n")

    for i, sc in enumerate(state.shortlist, 1):
        c = sc.company
        lines.append(f"### {i}. {c.name} - Score: {sc.total_score:.1f}/10")
        lines.append(f"**Revenue:** €{c.revenue_eur}M | **Growth:** {c.revenue_growth_yoy}% | **EBITDA:** {c.ebitda_margin}%")
        lines.append(f"{sc.reasoning}")
        if sc.red_flags:
            lines.append(f"⚠️ {', '.join(sc.red_flags)}")
        lines.append("")

    return "\n".join(lines)

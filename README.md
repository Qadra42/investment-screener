# Investment Screening Assistant

An LLM-powered investment screening assistant that helps investors find and evaluate acquisition targets through natural language conversation.

## Quick Start

```bash
cd investment-screener
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

echo "ANTHROPIC_API_KEY=your-key-here" > .env

python main.py
```

## Demo Queries

```
Find saas companies in Germany with €10-50M revenue and strong growth
```

Then refine:
```
Reduce risk and prioritize profitability
```

## Project Structure

```
investment-screener/
├── main.py              # Entry point (Textual TUI)
├── graph.py             # LangGraph workflow (4 nodes)
├── state.py             # Pydantic state models
├── config.py            # Centralized configuration
├── validators.py        # Anti-hallucination validation
├── evaluation.py        # LLM-as-Judge quality evaluation
├── nodes/
│   ├── criteria_parser.py   # LLM: parses natural language
│   ├── retriever.py         # Deterministic: filters dataset
│   ├── scorer.py            # LLM: scores companies
│   └── output_generator.py  # LLM: generates report
├── data/
│   └── companies.py     # Mock dataset (44 companies)
└── tests/
    └── test_retriever.py    # Unit tests for deterministic retriever
```

## Architecture

### Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  User: "Find German SaaS companies with €10-50M revenue"                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  1. CRITERIA PARSER (LLM)                                                   │
│     • Forced tool_choice → guaranteed JSON                                  │
│     • Extracts: {sector: "Saas", geography: "Germany", revenue: 10-50}     │
│     • On refinement: merges with previous criteria                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  2. RETRIEVER (Deterministic - NO LLM)                                      │
│     • Boolean filters on 44 companies                                       │
│     • Cost: $0 | Latency: <1ms | 100% reproducible                         │
│     • Detects impossible criteria proactively                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  3. SCORER (LLM + Validation)                                               │
│     • Evaluates each company on 3 dimensions:                               │
│       - Financial Health (40%): EBITDA margin, D/E ratio                    │
│       - Growth Trajectory (35%): Revenue growth YoY                         │
│       - Strategic Fit (25%): Match with investor criteria                   │
│     • All scores validated and corrected (anti-hallucination)               │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  4. OUTPUT GENERATOR (LLM)                                                  │
│     • Generates investor-friendly Markdown report                           │
│     • Explains ranking and highlights red flags                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  User sees ranked results → Can refine → Back to step 1                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Why LangGraph?

| Problem with linear chains | LangGraph solution |
|---------------------------|-------------------|
| Can't stop early on errors | Conditional edges route to END |
| No state between steps | Typed Pydantic state flows through |
| Hard to debug | Can inspect state at any node |
| No support for cycles | Refinement loops naturally |

```python
# Conditional routing example
workflow.add_conditional_edges(
    "criteria_parser",
    should_continue_after_parse,  # Returns "retriever" or "end"
    {"retriever": "retriever", "end": END}
)
```

### LLM vs Deterministic: The Core Design Decision

> **Use LLMs for judgment. Use code for computation.**

| Task | Who handles it | Why |
|------|---------------|-----|
| "strong growth" → 25% | LLM | Requires interpretation |
| revenue >= 10 AND <= 50 | Code | Exact matching, reproducible |
| "strategic fit" evaluation | LLM | Requires judgment |
| total_score calculation | Code | Math must be correct |
| Red flag detection | Both | LLM suggests, code validates |

The retriever is **100% deterministic** because:
- Same query = same results (testable)
- Zero cost, <1ms latency
- No hallucination possible

### State Management

All state flows through a single Pydantic model:

```python
class ScreenerState(BaseModel):
    raw_input: str                      # User's natural language query
    criteria: InvestmentCriteria | None # Parsed structured criteria
    companies: list[Company]            # Full dataset (44)
    filtered_companies: list[Company]   # After retriever
    scored_companies: list[ScoredCompany]
    shortlist: list[ScoredCompany]      # Top 5
    should_continue: bool               # Flow control
    validation_errors: list[str]        # Errors to show user
    iteration: int                      # Refinement count
    feedback_history: list[str]         # Previous queries
```

## Anti-Hallucination Strategy

LLMs hallucinate, especially with math. Five validation layers:

| Layer | What it catches | Example |
|-------|----------------|---------|
| 1. Forced tool use | Malformed output | Guarantees JSON structure |
| 2. Math validation | Wrong calculations | LLM says 7.5, correct is 7.1 → use 7.1 |
| 3. Red flag validation | Missing risks | D/E > 2.0 must have "High leverage" flag |
| 4. Score clamping | Out of range | Score of 11 → clamped to 10 |
| 5. ID validation | Invented data | Reject company IDs not in dataset |

```python
# Example: Math validation
def validate_total_score(financial, growth, strategic, claimed_total):
    expected = (financial * 0.40) + (growth * 0.35) + (strategic * 0.25)
    if abs(expected - claimed_total) > 0.5:
        return expected  # Use our calculation, not LLM's
    return claimed_total
```

## LLM-as-Judge Evaluation

Quality is evaluated using another LLM as judge - no hardcoded heuristics:

```python
@dataclass
class EvaluationConfig:
    sample_rate: float = 1.0   # 100% for demo (use 0.05-0.10 in production)
    pass_threshold: float = 0.7
```

**Why LLM-as-Judge?**
- Understands semantics ("German" = "Germany" = "DE")
- No keyword lists to maintain
- Can evaluate subjective quality (clarity, usefulness)
- Industry standard for LLM evaluation

**Three evaluation dimensions:**
1. **Criteria Extraction**: Completeness, accuracy, no hallucination
2. **Scoring**: Consistency with data, red flag detection, ranking logic
3. **Output**: Completeness, clarity, usefulness

Results shown in the status bar after each search (runs in background).

## Testing

```bash
pytest tests/ -v
```

The retriever is 100% deterministic → 22 unit tests with no mocks needed.

## Dependencies

```
anthropic>=0.39.0
langgraph>=0.2.0
pydantic>=2.0.0
python-dotenv>=1.0.0
textual>=0.47.0
rich>=13.0.0
```

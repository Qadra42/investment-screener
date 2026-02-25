"""
TUI for the Investment Screening Assistant using Textual.
Contains all UI components and display logic.
"""

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, VerticalScroll
from textual.widgets import Header, Footer, Input, Static, ProgressBar
from textual import work

from state import ScreenerState
from graph import screener_app
from data.companies import get_all_companies
from evaluation import evaluate_session, should_evaluate, get_overall_score
from config import get_config

# =============================================================================
# CONSTANTS
# =============================================================================

SPINNER_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
PIPELINE_STAGES = ["PARSER", "RETRIEVER", "SCORER", "OUTPUT"]
STAGE_MESSAGES = {
    "PARSER": "Extracting criteria from text",
    "RETRIEVER": "Filtering companies",
    "SCORER": "Evaluating and scoring",
    "OUTPUT": "Generating results",
}

# =============================================================================
# MAIN APPLICATION
# =============================================================================

class InvestmentScreenerApp(App):
    """Main Textual application for investment screening."""

    CSS = """
    Screen {
        layout: vertical;
    }

    #status-bar {
        height: 3;
        padding: 0 1;
        margin: 0 1;
    }

    #status-text {
        width: 100%;
        height: 1;
    }

    #progress-container {
        width: 100%;
        height: 1;
        margin-top: 1;
    }

    ProgressBar {
        width: 100%;
        padding: 0;
    }

    ProgressBar > .bar--bar {
        color: $success;
    }

    ProgressBar > .bar--complete {
        color: $success;
    }

    #main-area {
        height: 1fr;
        layout: horizontal;
    }

    #criteria-box {
        width: 24;
        height: 100%;
        border: solid $primary;
        padding: 1;
        margin: 0 0 0 1;
    }

    #criteria-box Static {
        width: 100%;
    }

    #results-box {
        width: 1fr;
        height: 100%;
        border: solid $success;
        padding: 1;
        margin: 0 1 0 1;
    }

    #input-box {
        height: 3;
        padding: 0 1;
        margin: 0 1;
    }

    Input {
        width: 100%;
    }

    .title {
        text-style: bold;
        color: $text;
    }

    .hidden {
        display: none;
    }
    """

    BINDINGS = [
        Binding("ctrl+c", "quit", "Quit", show=True),
        Binding("ctrl+l", "clear_search", "Clear", show=True),
    ]

    TITLE = "Investment Screener"

    def __init__(self) -> None:
        super().__init__()
        self.state = ScreenerState()
        self.iteration = 0
        self._spinner_index = 0
        self._spinner_timer = None
        self._current_stage = None
        self._is_processing = False
        self._log_message = ""
        self._last_query = ""
        self._last_evaluation = None
        self._evaluation_running = False

    def compose(self) -> ComposeResult:
        """Compose the UI."""
        yield Header()

        # Status bar with spinner and progress
        with Container(id="status-bar", classes="hidden"):
            yield Static(id="status-text")
            with Container(id="progress-container"):
                yield ProgressBar(total=100, show_eta=False, id="progress-bar")

        # Main area: Criteria + Results
        with Horizontal(id="main-area"):
            yield VerticalScroll(Static(id="criteria-content"), id="criteria-box")
            yield VerticalScroll(Static(id="results-content"), id="results-box")

        # Input
        with Container(id="input-box"):
            yield Input(
                placeholder="Enter criteria (e.g., 'German SaaS companies with €10-50M revenue')...",
                id="search-input"
            )

        yield Footer()

    def on_mount(self) -> None:
        """Initialize on mount."""
        # Note: API key is validated in config.py on import
        # If we reach here, the key is already verified
        if not get_config().anthropic_api_key:
            self.query_one("#results-content", Static).update(
                "[bold red]Error: ANTHROPIC_API_KEY not configured[/bold red]\n\n"
                "Create a .env file with your API key."
            )
            return

        # Load companies
        self.state.companies = get_all_companies()

        # Initialize panels
        self.update_criteria_panel(None)
        self.show_welcome()

        # Focus on input
        self.query_one("#search-input", Input).focus()

    def update_criteria_panel(self, criteria) -> None:
        """Update the criteria panel."""
        content = self.query_one("#criteria-content", Static)

        if criteria is None:
            text = "[bold cyan]🎯 Criteria[/bold cyan]\n\n[dim]Waiting for input...[/dim]"
        else:
            lines = ["[bold cyan]🎯 Criteria[/bold cyan]\n"]

            if criteria.geography:
                lines.append(f"[yellow]Country:[/yellow] {criteria.geography}")
            if criteria.sector:
                lines.append(f"[yellow]Sector:[/yellow] {criteria.sector}")
            if criteria.revenue_min is not None or criteria.revenue_max is not None:
                rev_min = f"€{criteria.revenue_min}M" if criteria.revenue_min else "—"
                rev_max = f"€{criteria.revenue_max}M" if criteria.revenue_max else "∞"
                lines.append(f"[yellow]Revenue:[/yellow] {rev_min} - {rev_max}")
            if criteria.growth_min is not None:
                lines.append(f"[yellow]Growth:[/yellow] ≥{criteria.growth_min}%")
            if criteria.profitability_required:
                lines.append("[yellow]Profitable:[/yellow] Yes")
            if criteria.risk_tolerance:
                risk_icons = {"low": "🛡️", "medium": "⚖️", "high": "🚀"}
                icon = risk_icons.get(criteria.risk_tolerance, "")
                lines.append(f"[yellow]Risk:[/yellow] {icon} {criteria.risk_tolerance}")

            lines.append("")
            lines.append(f"[dim]Iteration: {self.iteration}[/dim]")
            text = "\n".join(lines)

        content.update(text)

    def show_welcome(self) -> None:
        """Show welcome message."""
        welcome = """[bold cyan]📊 Investment Screener[/bold cyan]

[dim]Describe investment criteria in natural language.[/dim]

[bold]Examples:[/bold]
• "German SaaS companies €10-50M revenue"
• "High-growth fintech in France"
• "UK cybersecurity, low risk"

[bold]Refinement:[/bold]
• "Reduce risk, prioritize profitability"
• "Focus on Netherlands only"

[dim]Type below and press Enter[/dim]"""
        self.query_one("#results-content", Static).update(welcome)

    def _start_spinner(self) -> None:
        """Start the animated spinner."""
        self._is_processing = True
        self._spinner_index = 0
        self._log_message = ""
        self.query_one("#status-bar").remove_class("hidden")
        self.query_one("#progress-bar", ProgressBar).update(progress=0)
        self._spinner_timer = self.set_interval(0.1, self._update_spinner)

    def _stop_spinner(self) -> None:
        """Stop the animated spinner."""
        self._is_processing = False
        if self._spinner_timer:
            self._spinner_timer.stop()
            self._spinner_timer = None
        self._current_stage = None

        # Show evaluation in status bar, or hide if not running
        if self._last_evaluation:
            self._show_evaluation_in_status()
        elif not self._evaluation_running:
            # Only hide if no background evaluation is running
            self.query_one("#status-bar").add_class("hidden")

    def _show_evaluation_in_status(self) -> None:
        """Display LLM-as-Judge evaluation in the status bar."""
        self._evaluation_running = False  # Mark evaluation as complete

        if not self._last_evaluation:
            return

        eval_results = self._last_evaluation

        # Calculate overall score using the helper
        overall = get_overall_score(eval_results)

        # Determine color and grade (stricter thresholds)
        if overall >= 0.9:
            color, icon, grade = "green", "✓", "Excellent"
        elif overall >= 0.75:
            color, icon, grade = "cyan", "●", "Good"
        elif overall >= 0.6:
            color, icon, grade = "yellow", "●", "Fair"
        else:
            color, icon, grade = "red", "⚠", "Review"

        # Build status text
        stage_scores = []
        stage_names = {"criteria": "Parse", "scoring": "Score", "output": "Output"}
        for stage, result in eval_results.items():
            name = stage_names.get(stage, stage[:5])
            stage_scores.append(f"{name}:{result.score:.0%}")

        scores_str = " │ ".join(stage_scores)

        status_text = (
            f"[bold {color}]🔍 LLM-JUDGE {icon} {overall:.0%} ({grade})[/bold {color}]  "
            f"[dim]{scores_str}[/dim]"
        )

        self.query_one("#status-text", Static).update(status_text)
        self.query_one("#progress-bar", ProgressBar).update(progress=100)

    def _update_spinner(self) -> None:
        """Update spinner animation frame."""
        if not self._is_processing:
            return

        self._spinner_index = (self._spinner_index + 1) % len(SPINNER_FRAMES)
        spinner_char = SPINNER_FRAMES[self._spinner_index]

        # Build status text with spinner and log message
        stage_idx = PIPELINE_STAGES.index(self._current_stage) + 1 if self._current_stage in PIPELINE_STAGES else 0
        stage_info = f"[dim]({stage_idx}/{len(PIPELINE_STAGES)})[/dim]" if stage_idx > 0 else ""

        # Use log message if available, otherwise use stage message
        display_msg = self._log_message or STAGE_MESSAGES.get(self._current_stage, "Processing")

        status_text = f"[bold yellow]{spinner_char}[/bold yellow] {display_msg} {stage_info}"
        self.query_one("#status-text", Static).update(status_text)

    def _log(self, message: str) -> None:
        """Update the streaming log message."""
        self._log_message = message

    def _update_progress(self, stage: str) -> None:
        """Update progress bar based on current stage."""
        self._current_stage = stage
        if stage in PIPELINE_STAGES:
            stage_idx = PIPELINE_STAGES.index(stage)
            # Calculate progress (each stage is 25%)
            progress = (stage_idx / len(PIPELINE_STAGES)) * 100
            self.query_one("#progress-bar", ProgressBar).update(progress=progress)

    def _complete_progress(self) -> None:
        """Set progress to 100%."""
        self.query_one("#progress-bar", ProgressBar).update(progress=100)

    def show_loading(self, stage: str = "PARSER") -> None:
        """Show loading state with animated spinner."""
        self._current_stage = stage
        self._update_progress(stage)

    def show_error(self, errors: list[str]) -> None:
        """Show error message."""
        error_text = "\n".join([f"[red]• {e}[/red]" for e in errors])
        self.query_one("#results-content", Static).update(
            f"[bold red]❌ Error[/bold red]\n\n{error_text}\n\n"
            "[dim]Try different criteria.[/dim]"
        )

    def show_results(self, state: ScreenerState) -> None:
        """Show results with improved formatting."""
        if not state.shortlist:
            # Show output_message if exists (may have suggestions)
            if state.output_message:
                self.query_one("#results-content", Static).update(state.output_message)
            else:
                self.query_one("#results-content", Static).update(
                    "[yellow]No companies found.[/yellow]\n\n"
                    "[dim]Try broader criteria.[/dim]"
                )
            return

        lines = ["[bold cyan]📊 Ranked Results[/bold cyan]\n"]

        for i, sc in enumerate(state.shortlist, 1):
            c = sc.company

            # Color based on score
            if sc.total_score >= 7:
                score_color = "green"
                score_icon = "●"
            elif sc.total_score >= 5:
                score_color = "yellow"
                score_icon = "●"
            else:
                score_color = "red"
                score_icon = "●"

            # Line 1: Ranking, name, country, score
            lines.append(
                f"[bold white]#{i}[/bold white] [bold]{c.name}[/bold] "
                f"[dim]({c.country})[/dim]"
                f"    [{score_color}]{score_icon} {sc.total_score:.1f}/10[/{score_color}]"
            )

            # Line 2: Sector and key metrics
            lines.append(
                f"   [cyan]{c.sector}[/cyan] │ "
                f"€{c.revenue_eur:.0f}M │ "
                f"+{c.revenue_growth_yoy:.0f}% YoY │ "
                f"{c.ebitda_margin:.0f}% EBITDA"
            )

            # Line 3: Detailed scores
            lines.append(
                f"   [dim]Scores: Fin={sc.financial_score:.1f} "
                f"Grow={sc.growth_score:.1f} "
                f"Strat={sc.strategic_score:.1f}[/dim]"
            )

            # Line 4: Red flags if any
            if sc.red_flags:
                flags_str = ", ".join(sc.red_flags)
                lines.append(f"   [bold red]⚠ {flags_str}[/bold red]")
            else:
                lines.append(f"   [green]✓ No red flags[/green]")

            # Line 5: Reasoning (full)
            if sc.reasoning:
                lines.append(f"   [italic dim]{sc.reasoning}[/italic dim]")

            lines.append("")  # Space between companies

        # Final summary
        lines.append("─" * 50)
        lines.append(
            f"[dim]Total: {len(state.scored_companies)} companies evaluated, "
            f"showing top {len(state.shortlist)}[/dim]"
        )

        self.query_one("#results-content", Static).update("\n".join(lines))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        """Handle input submission."""
        query = event.value.strip()
        if not query:
            return

        if query.lower() in ("quit", "exit", "q"):
            self.exit()
            return

        if query.lower() == "clear":
            self.action_clear_search()
            event.input.value = ""
            return

        event.input.value = ""
        self.run_screening(query)

    @work(thread=True)
    def run_screening(self, query: str) -> None:
        """Execute the screening workflow with progress updates."""
        self._last_query = query
        self._last_evaluation = None  # Clear old evaluation before new search

        # Start spinner animation and clear results
        self.call_from_thread(self._start_spinner)
        self.call_from_thread(
            lambda: self.query_one("#results-content", Static).update("[dim]Processing...[/dim]")
        )
        self.call_from_thread(self._log, f"Parsing: \"{query[:40]}{'...' if len(query) > 40 else ''}\"")
        self.call_from_thread(self.show_loading, "PARSER")

        # Prepare state
        if self.iteration > 0:
            self.state.feedback_history.append(query)
            self.state.iteration = self.iteration

        state_dict = self.state.model_dump()
        state_dict["raw_input"] = query
        state_dict["should_continue"] = True
        state_dict["validation_errors"] = []

        try:
            # Stream graph execution to get node updates
            for event in screener_app.stream(state_dict):
                # event is a dict with node_name: output
                for node_name, output in event.items():
                    # Update state with node output
                    for key, value in output.items():
                        state_dict[key] = value

                    # Generate log messages based on node output
                    self._emit_log_for_node(node_name, output, state_dict)

                    # Map node names to stages and update progress
                    stage_map = {
                        "criteria_parser": "PARSER",
                        "retriever": "RETRIEVER",
                        "scorer": "SCORER",
                        "output": "OUTPUT",
                    }
                    if node_name in stage_map:
                        next_stage_idx = PIPELINE_STAGES.index(stage_map[node_name]) + 1
                        if next_stage_idx < len(PIPELINE_STAGES):
                            next_stage = PIPELINE_STAGES[next_stage_idx]
                            self.call_from_thread(self._update_progress, next_stage)

            # Complete progress
            self.call_from_thread(self._log, "Done! Rendering results...")
            self.call_from_thread(self._complete_progress)
            self.state = ScreenerState(**state_dict)

            if self.state.validation_errors:
                self.call_from_thread(self.show_error, self.state.validation_errors)
                self._evaluation_running = False
            else:
                # Show results to user (criteria panel already updated during streaming)
                self.call_from_thread(self.show_results, self.state)
                self.iteration += 1

                # Run LLM-as-Judge evaluation in BACKGROUND (non-blocking)
                if should_evaluate():
                    self._evaluation_running = True
                    self._run_background_evaluation()
                else:
                    self._evaluation_running = False

        except Exception as e:
            self.call_from_thread(self._log, f"Error: {str(e)[:50]}")
            self.call_from_thread(self.show_error, [str(e)])

        finally:
            # Always stop spinner
            self.call_from_thread(self._stop_spinner)

    def _emit_log_for_node(self, node_name: str, output: dict, state_dict: dict) -> None:
        """Generate and emit log messages based on node outputs."""
        if node_name == "criteria_parser":
            criteria = output.get("criteria")
            if criteria:
                # Show criteria panel IMMEDIATELY when parsed
                self.call_from_thread(self.update_criteria_panel, criteria)

                parts = []
                if hasattr(criteria, 'sector') and criteria.sector:
                    parts.append(criteria.sector)
                if hasattr(criteria, 'geography') and criteria.geography:
                    parts.append(criteria.geography)
                if parts:
                    self.call_from_thread(self._log, f"Criteria: {', '.join(parts)}")
                else:
                    self.call_from_thread(self._log, "Criteria parsed successfully")

        elif node_name == "retriever":
            filtered = output.get("filtered_companies", [])
            total = len(state_dict.get("companies", []))
            if filtered:
                self.call_from_thread(self._log, f"Found {len(filtered)}/{total} matching companies")
            else:
                self.call_from_thread(self._log, "No companies match filters")

        elif node_name == "scorer":
            scored = output.get("scored_companies", [])
            shortlist = output.get("shortlist", [])
            if scored:
                top_company = shortlist[0].company.name if shortlist else "N/A"
                self.call_from_thread(self._log, f"Scored {len(scored)} companies. Top: {top_company}")

        elif node_name == "output":
            self.call_from_thread(self._log, "Generating final report...")

    def _run_background_evaluation(self) -> None:
        """Run LLM-as-Judge evaluation in background thread."""
        import threading

        # Capture state NOW (before thread starts) to avoid race conditions
        query = self._last_query
        criteria = self.state.criteria
        scored = self.state.scored_companies
        output = self.state.output_message or ""

        def evaluate_in_background():
            try:
                # Show "evaluating" status
                self.call_from_thread(self._show_evaluating_status)

                # Run evaluation (this is the slow part)
                self._last_evaluation = evaluate_session(
                    raw_input=query,
                    criteria=criteria,
                    scored=scored,
                    output=output
                )

                # Update status bar with results
                self.call_from_thread(self._show_evaluation_in_status)

            except Exception as e:
                # Log the error and show it briefly
                import logging
                logging.getLogger(__name__).error(f"Evaluation failed: {e}")
                self.call_from_thread(self._show_evaluation_error, str(e))

        # Start background thread
        thread = threading.Thread(target=evaluate_in_background, daemon=True)
        thread.start()

    def _show_evaluation_error(self, error: str) -> None:
        """Show evaluation error in status bar."""
        self._evaluation_running = False  # Mark evaluation as complete
        status_text = f"[red]🔍 Evaluation failed: {error[:50]}[/red]"
        self.query_one("#status-text", Static).update(status_text)
        self.query_one("#status-bar").remove_class("hidden")

    def _show_evaluating_status(self) -> None:
        """Show 'evaluating...' in status bar while LLM-as-Judge runs."""
        status_text = "[dim]🔍 Running LLM-as-Judge evaluation...[/dim]"
        self.query_one("#status-text", Static).update(status_text)
        self.query_one("#status-bar").remove_class("hidden")
        # Show indeterminate progress
        self.query_one("#progress-bar", ProgressBar).update(progress=50)

    def action_clear_search(self) -> None:
        """Clear and reset."""
        self.state = ScreenerState()
        self.state.companies = get_all_companies()
        self.iteration = 0
        self._last_query = ""
        self._last_evaluation = None
        self._evaluation_running = False
        self.query_one("#status-bar").add_class("hidden")
        self.update_criteria_panel(None)
        self.show_welcome()

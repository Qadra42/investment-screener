"""LangGraph graph definition for the investment screener."""

from typing import Literal

from langgraph.graph import StateGraph, END

from state import ScreenerState
from nodes.criteria_parser import criteria_parser_node
from nodes.retriever import retriever_node
from nodes.scorer import scorer_node
from nodes.output_generator import output_generator_node


def should_continue_after_parse(state: ScreenerState) -> Literal["retriever", "end"]:
    """Route after criteria parsing - continue if valid, end if errors."""
    if state.validation_errors or not state.should_continue:
        return "end"
    return "retriever"


def should_continue_after_filter(state: ScreenerState) -> Literal["scorer", "end"]:
    """Route after filtering - continue if we have results, end if empty."""
    if not state.filtered_companies or not state.should_continue:
        return "end"
    return "scorer"


def should_continue_after_score(state: ScreenerState) -> Literal["output", "end"]:
    """Route after scoring - continue if we have scores, end if failed."""
    if not state.scored_companies or not state.should_continue:
        return "end"
    return "output"


def build_screener_graph() -> StateGraph:
    """Build and return the investment screener graph."""

    # Create the graph with our state schema
    graph = StateGraph(ScreenerState)

    # Add nodes
    graph.add_node("criteria_parser", criteria_parser_node)
    graph.add_node("retriever", retriever_node)
    graph.add_node("scorer", scorer_node)
    graph.add_node("output", output_generator_node)

    # Set entry point
    graph.set_entry_point("criteria_parser")

    # Add conditional edges
    graph.add_conditional_edges(
        "criteria_parser",
        should_continue_after_parse,
        {
            "retriever": "retriever",
            "end": END
        }
    )

    graph.add_conditional_edges(
        "retriever",
        should_continue_after_filter,
        {
            "scorer": "scorer",
            "end": END
        }
    )

    graph.add_conditional_edges(
        "scorer",
        should_continue_after_score,
        {
            "output": "output",
            "end": END
        }
    )

    # Output always goes to end
    graph.add_edge("output", END)

    return graph


def compile_graph():
    """Build and compile the graph for execution."""
    graph = build_screener_graph()
    return graph.compile()


# Pre-compiled graph for import
screener_app = compile_graph()

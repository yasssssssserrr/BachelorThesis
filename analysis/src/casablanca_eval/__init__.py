"""Evaluation and multi-scenario comparison package for CasablancaBox simulations."""

from casablanca_eval.loader import discover_table, load_trips
from casablanca_eval.metrics import (
    DISPLAY_LABELS,
    MODALITIES,
    ComparisonResult,
    ScenarioResult,
    compare_scenarios,
    evaluate_scenario,
    parse_sequence,
    summarize_transit_occupancy,
)

__all__ = [
    "DISPLAY_LABELS",
    "MODALITIES",
    "ComparisonResult",
    "ScenarioResult",
    "compare_scenarios",
    "discover_table",
    "evaluate_scenario",
    "load_trips",
    "parse_sequence",
    "summarize_transit_occupancy",
]

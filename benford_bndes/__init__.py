"""Análise da Lei de Benford aplicada aos desembolsos do BNDES."""

from .benford import (
    DIGIT_TESTS,
    BenfordResult,
    analyze,
    analyze_all,
    benford_table,
    expected_probabilities,
    extract_digits,
    summarize,
)

__all__ = [
    "DIGIT_TESTS",
    "BenfordResult",
    "analyze",
    "analyze_all",
    "benford_table",
    "expected_probabilities",
    "extract_digits",
    "summarize",
]
__version__ = "0.1.0"

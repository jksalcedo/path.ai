"""Backward-compatible import shim.

The decision-tree engine now lives alongside the rule-based engine in
``app.model.matching_engine`` so both share the Stage B implementation.
"""
from app.model.matching_engine import JsonDecisionTreeEngine

__all__ = ["JsonDecisionTreeEngine"]

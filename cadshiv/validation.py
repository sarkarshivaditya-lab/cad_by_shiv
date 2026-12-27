"""Analytical checks; inputs use N, mm and MPa."""
from __future__ import annotations

import math


def cantilever_tip_deflection(force_n: float, length_mm: float, youngs_modulus_mpa: float, second_moment_mm4: float) -> float:
    if min(force_n, length_mm, youngs_modulus_mpa, second_moment_mm4) <= 0:
        raise ValueError("Force, length, modulus and second moment must be positive.")
    return force_n * length_mm**3 / (3.0 * youngs_modulus_mpa * second_moment_mm4)

def cantilever_max_bending_stress(force_n: float, length_mm: float, extreme_fiber_mm: float, second_moment_mm4: float) -> float:
    if min(length_mm, extreme_fiber_mm, second_moment_mm4) <= 0:
        raise ValueError("Geometry terms must be positive.")
    return force_n * length_mm * extreme_fiber_mm / second_moment_mm4

def yield_factor_of_safety(yield_strength_mpa: float, max_von_mises_mpa: float) -> float:
    if yield_strength_mpa <= 0 or max_von_mises_mpa <= 0:
        raise ValueError("Strength values must be positive.")
    return yield_strength_mpa / max_von_mises_mpa

def relative_error(actual: float, reference: float) -> float:
    if math.isclose(reference, 0.0):
        raise ValueError("Reference value cannot be zero.")
    return abs(actual - reference) / abs(reference)

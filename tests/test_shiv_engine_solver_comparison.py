from __future__ import annotations

import numpy as np
import pytest

from scripts.run_shiv_engine_solver_comparison import (
    _component_mean,
    _relative_difference_percent,
    _sum_vector,
)


def test_component_mean_uses_selected_nodes_and_component() -> None:
    values = np.array([[1.0, 4.0, 7.0], [3.0, 6.0, 9.0], [100.0, 0.0, 0.0]])
    mask = np.array([True, True, False])

    assert _component_mean(values, mask, 0, "displacement") == 2.0
    assert _component_mean(values, mask, 1, "stress") == 5.0


def test_component_mean_rejects_empty_or_non_finite_selection() -> None:
    with pytest.raises(ValueError, match="no finite values"):
        _component_mean(np.array([1.0, 2.0]), np.array([False, False]), 0, "Sxx")
    with pytest.raises(ValueError, match="no finite values"):
        _component_mean(
            np.array([1.0, np.nan]), np.array([True, True]), 0, "Sxx"
        )


def test_sum_vector_sums_only_selected_boundary_nodes() -> None:
    values = np.array([[500.0, 0.0, 0.0], [500.0, 0.0, 0.0], [99.0, 0.0, 0.0]])
    mask = np.array([True, True, False])

    assert _sum_vector(values, mask, "displacement loads") == [1000.0, 0.0, 0.0]


def test_sum_vector_rejects_non_vector_fields() -> None:
    with pytest.raises(ValueError, match="N x 3"):
        _sum_vector(np.array([1.0, 2.0]), np.array([True, True]), "loads")


def test_relative_difference_is_symmetric_and_scale_aware() -> None:
    assert _relative_difference_percent(-10.0, -10.1) == pytest.approx(
        0.9900990099
    )
    assert _relative_difference_percent(0.0, 0.0) == 0.0

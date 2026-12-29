from __future__ import annotations

import numpy as np
import pytest

from scripts.run_shiv_engine_solver_comparison import (
    _component_mean,
    _elmer_boundary_areas,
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


def test_elmer_boundary_areas_integrate_both_end_faces(tmp_path) -> None:
    mesh_dir = tmp_path / "mesh"
    mesh_dir.mkdir()
    nodes = [
        "1 -1 0 0 0",
        "2 -1 0 10 0",
        "3 -1 0 10 10",
        "4 -1 0 0 10",
        "5 -1 200 0 0",
        "6 -1 200 10 0",
        "7 -1 200 10 10",
        "8 -1 200 0 10",
    ]
    boundaries = [
        "1 10 1 0 303 1 2 3",
        "2 10 1 0 303 1 3 4",
        "3 11 2 0 303 5 6 7",
        "4 11 2 0 303 5 7 8",
    ]
    (mesh_dir / "mesh.nodes").write_text("\n".join(nodes) + "\n")
    (mesh_dir / "mesh.boundary").write_text("\n".join(boundaries) + "\n")

    assert _elmer_boundary_areas(mesh_dir, 10, 11) == {
        "fixed_x_min_area_mm2": pytest.approx(100.0),
        "loaded_x_max_area_mm2": pytest.approx(100.0),
    }

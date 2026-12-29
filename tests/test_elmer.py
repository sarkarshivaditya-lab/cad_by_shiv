from pathlib import Path

import numpy as np
import pytest

from cadshiv.config import Material
from cadshiv.elmer import (
    _parse_mesh_boundaries,
    _parse_mesh_elements,
    _parse_mesh_names,
    _render_sif,
)


def test_parse_mesh_names_separates_bodies_and_boundaries(tmp_path: Path) -> None:
    names = tmp_path / "mesh.names"
    names.write_text(
        "! ----- names for bodies -----\n"
        "$ CAD_VOLUME_1 = 1\n"
        "! ----- names for boundaries -----\n"
        "$ CAD_FACE_2 = 2\n"
        "$ CAD_FACE_3 = 3\n",
        encoding="utf-8",
    )
    assert _parse_mesh_names(names) == {
        "bodies": {"CAD_VOLUME_1": 1},
        "boundaries": {"CAD_FACE_2": 2, "CAD_FACE_3": 3},
    }


def test_parse_mesh_names_rejects_duplicate_boundary_names(tmp_path: Path) -> None:
    names = tmp_path / "mesh.names"
    names.write_text(
        "! names for boundaries\n$ CAD_FACE_2 = 2\n$ CAD_FACE_2 = 3\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate Elmer boundary name"):
        _parse_mesh_names(names)


def test_render_sif_uses_all_resolved_groups_and_material() -> None:
    material = Material("Test Steel", 200000.0, 0.3, 7850.0, 250.0)
    sif = _render_sif([1, 4], [2, 3], [5], material, 12.5)
    assert "Target Bodies(2) = {1, 4}" in sif
    assert "Target Boundaries(2) = {2, 3}" in sif
    assert "Target Boundaries(1) = {5}" in sif
    assert "Youngs Modulus = Real 200000" in sif
    assert "Poisson Ratio = Real 0.3" in sif
    assert "Normal Force = Real -12.5" in sif
    assert "Linear System Abort Not Converged = Logical True" in sif


def test_parse_mesh_elements_and_pressure_boundary_resultant(tmp_path: Path) -> None:
    elements = tmp_path / "mesh.elements"
    elements.write_text("1 1 504 1 2 3 4\n", encoding="utf-8")
    count, face_opposites = _parse_mesh_elements(elements, {1})
    assert count == 1
    assert face_opposites[(2, 3, 4)] == 1

    nodes = {
        1: np.array([0.0, 0.0, 0.0]),
        2: np.array([1.0, 0.0, 0.0]),
        3: np.array([1.0, 1.0, 0.0]),
        4: np.array([1.0, 0.0, 1.0]),
    }
    boundaries = tmp_path / "mesh.boundary"
    boundaries.write_text(
        "1 10 1 1 303 1 2 3\n"
        "2 20 1 2 303 2 3 4\n",
        encoding="utf-8",
    )
    result = _parse_mesh_boundaries(
        boundaries, nodes, face_opposites, {10}, {20}, 10.0
    )
    assert result["support_node_ids"] == {1, 2, 3}
    assert result["pressure_facets"] == 1
    assert result["pressure_area_mm2"] == pytest.approx(0.5)
    assert result["applied_force_n"] == pytest.approx([-5.0, 0.0, 0.0])


def test_parse_mesh_boundaries_rejects_an_empty_selected_group(tmp_path: Path) -> None:
    nodes = {
        1: np.array([0.0, 0.0, 0.0]),
        2: np.array([1.0, 0.0, 0.0]),
        3: np.array([1.0, 1.0, 0.0]),
        4: np.array([1.0, 0.0, 1.0]),
    }
    boundaries = tmp_path / "mesh.boundary"
    boundaries.write_text("1 10 1 1 303 1 2 3\\n", encoding="utf-8")
    with pytest.raises(ValueError, match="boundary groups are empty"):
        _parse_mesh_boundaries(
            boundaries, nodes, {(2, 3, 4): 1}, {10}, {20}, 10.0
        )


def test_parse_mesh_elements_rejects_non_linear_tetrahedra(tmp_path: Path) -> None:
    elements = tmp_path / "mesh.elements"
    elements.write_text("1 1 510 1 2 3 4 5 6 7 8 9 10\n", encoding="utf-8")
    with pytest.raises(ValueError, match="only four-node tetrahedra"):
        _parse_mesh_elements(elements, {1})

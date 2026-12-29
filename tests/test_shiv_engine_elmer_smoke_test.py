from pathlib import Path

import pytest

from scripts.run_shiv_engine_elmer_smoke_test import (
    _parse_mesh_names,
    _render_sif,
)


def test_parse_mesh_names_separates_body_and_boundary_ids(tmp_path: Path) -> None:
    names = tmp_path / "mesh.names"
    names.write_text(
        "! ----- names for bodies -----\n"
        "$ BAR_VOLUME = 1\n"
        "! ----- names for boundaries -----\n"
        "$ FIXED_X_MIN = 2\n"
        "$ LOAD_X_MAX = 3\n",
        encoding="utf-8",
    )

    assert _parse_mesh_names(names) == {
        "bodies": {"BAR_VOLUME": 1},
        "boundaries": {"FIXED_X_MIN": 2, "LOAD_X_MAX": 3},
    }


def test_parse_mesh_names_rejects_duplicate_names(tmp_path: Path) -> None:
    names = tmp_path / "mesh.names"
    names.write_text(
        "! names for boundaries\n"
        "$ FIXED_X_MIN = 2\n"
        "$ FIXED_X_MIN = 4\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Duplicate Elmer boundary name"):
        _parse_mesh_names(names)


def test_sif_uses_resolved_ids_and_compressive_normal_force() -> None:
    sif = _render_sif(body_id=7, fixed_boundary_id=8, loaded_boundary_id=9)

    assert 'Target Bodies(1) = 7' in sif
    assert 'Target Boundaries(1) = 8' in sif
    assert 'Target Boundaries(1) = 9' in sif
    assert 'Normal Force = Real -10' in sif
    assert 'Youngs Modulus = Real 200000' in sif
    assert 'Poisson Ratio = Real 0.3' in sif
    assert 'Post File = "elmer_result.vtu"' in sif
    assert 'vtu: Save Bulk Only = Logical True' in sif
    assert 'ResultOutputSolver' not in sif
    assert 'Linear System Preconditioning = ILU1' in sif
    assert 'Linear System Max Iterations = 10000' in sif
    assert 'Linear System Convergence Tolerance = 1.0e-8' in sif

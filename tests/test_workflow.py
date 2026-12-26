import pytest

from cadshiv.config import Material
from cadshiv.workflow import run_named_face_static_analysis


@pytest.fixture
def material():
    return Material("Test Steel", 200000.0, 0.3, 7850.0, 250.0)


def test_static_workflow_requires_existing_mesh_and_manifest(tmp_path, material):
    with pytest.raises(FileNotFoundError):
        run_named_face_static_analysis(
            tmp_path / "missing.msh", tmp_path / "missing.faces.json", tmp_path / "out",
            material, ["support"], ["pressure"], 1.0,
        )


def test_static_workflow_requires_support_and_pressure_faces(tmp_path, material):
    mesh = tmp_path / "part.msh"
    manifest = tmp_path / "part.faces.json"
    mesh.write_text("mesh placeholder")
    manifest.write_text("{}")
    with pytest.raises(ValueError, match="[Aa]t least one support face"):
        run_named_face_static_analysis(mesh, manifest, tmp_path / "out", material, [], ["pressure"], 1.0)


@pytest.mark.parametrize("pressure", [0.0, -1.0, float("inf"), float("nan")])
def test_static_workflow_rejects_invalid_pressure(tmp_path, material, pressure):
    mesh = tmp_path / "part.msh"
    manifest = tmp_path / "part.faces.json"
    mesh.write_text("mesh placeholder")
    manifest.write_text("{}")
    with pytest.raises(ValueError, match="finite and positive"):
        run_named_face_static_analysis(mesh, manifest, tmp_path / "out", material, ["support"], ["pressure"], pressure)


def test_static_workflow_rejects_duplicate_face_ids(tmp_path, material):
    mesh = tmp_path / "part.msh"
    manifest = tmp_path / "part.faces.json"
    mesh.write_text("mesh placeholder")
    manifest.write_text("{}")
    with pytest.raises(ValueError, match="must be unique"):
        run_named_face_static_analysis(mesh, manifest, tmp_path / "out", material, ["support", "support"], ["pressure"], 1.0)
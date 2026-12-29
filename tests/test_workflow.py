import pytest

from cadshiv.config import Material
from cadshiv.workflow import parse_support_total_force, run_named_face_static_analysis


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


def test_parse_support_total_force(tmp_path):
    dat = tmp_path / "case.dat"
    dat.write_text(
        " total force (fx,fy,fz) for set SUPPORT_1\n"
        " 1.250000E-03 -2.500000E-03 3.750000E-03\n"
    )
    assert parse_support_total_force(dat) == pytest.approx([0.00125, -0.0025, 0.00375])


def test_parse_support_total_force_rejects_missing_vector(tmp_path):
    dat = tmp_path / "case.dat"
    dat.write_text("CalculiX completed without a support total.\n")
    with pytest.raises(ValueError, match="Could not find support total-force"):
        parse_support_total_force(dat)



def test_static_solver_dispatch_defaults_to_calculix(monkeypatch):
    import cadshiv.workflow as workflow

    calls = []
    monkeypatch.setattr(
        workflow, "run_named_face_static_analysis",
        lambda *args: calls.append(("CalculiX", args)) or "calculix-result",
    )

    result = workflow.run_named_face_static_analysis_with_solver(
        "CalculiX", "mesh.msh", "faces.json", "out", object(),
        ["support"], ["pressure"], 1.0,
    )

    assert result == "calculix-result"
    assert calls[0][0] == "CalculiX"


def test_static_solver_dispatches_elmer(monkeypatch):
    import cadshiv.elmer
    import cadshiv.workflow as workflow

    calls = []
    monkeypatch.setattr(
        cadshiv.elmer, "run_named_face_static_analysis_elmer",
        lambda *args: calls.append(args) or "elmer-result",
    )

    result = workflow.run_named_face_static_analysis_with_solver(
        "Elmer FEM", "mesh.msh", "faces.json", "out", object(),
        ["support"], ["pressure"], 1.0,
    )

    assert result == "elmer-result"
    assert calls[0][:3] == ("mesh.msh", "faces.json", "out")


def test_static_solver_dispatch_rejects_unknown_backend():
    import cadshiv.workflow as workflow
    import pytest

    with pytest.raises(ValueError, match="Unsupported static solver"):
        workflow.run_named_face_static_analysis_with_solver(
            "Unknown", "mesh.msh", "faces.json", "out", object(),
            ["support"], ["pressure"], 1.0,
        )

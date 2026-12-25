import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "run_cantilever_benchmark.py"
SPEC = importlib.util.spec_from_file_location("run_cantilever_benchmark", MODULE_PATH)
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)


def test_run_case_meshes_exports_and_solves_in_order(tmp_path, monkeypatch):
    mesh_path = tmp_path / "case.msh"
    input_path = tmp_path / "case.inp"
    calls = []

    def fake_mesh(step_path, output_path, element_size):
        calls.append(("mesh", Path(step_path), Path(output_path), element_size))
        return {"nodes": 12, "tetrahedra": 24}

    def fake_export(source, destination, material, *, cantilever_load_n):
        calls.append(("export", Path(source), Path(destination), material, cantilever_load_n))

    def fake_solver(source):
        calls.append(("solve", Path(source)))

    monkeypatch.setattr(benchmark, "RUNS", tmp_path)
    monkeypatch.setattr(benchmark, "STEP_PATH", tmp_path / "beam.step")
    monkeypatch.setattr(benchmark, "mesh_step", fake_mesh)
    monkeypatch.setattr(benchmark, "export_calculix_inp", fake_export)
    monkeypatch.setattr(benchmark, "run_calculix", fake_solver)

    material = object()
    result = benchmark.run_case(0.5, "case", material)

    assert result == {"nodes": 12, "tetrahedra": 24}
    assert calls == [
        ("mesh", tmp_path / "beam.step", mesh_path, 0.5),
        ("export", mesh_path, input_path, material, benchmark.LOAD_N),
        ("solve", input_path),
    ]

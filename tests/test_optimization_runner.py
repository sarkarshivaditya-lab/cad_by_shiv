import pytest

import cadshiv.optimization.runner as runner
from cadshiv.config import Material
from cadshiv.optimization.mesh_data import OptimizationMesh
from cadshiv.optimization.runner import OptimizationIteration


def _mesh():
    nodes = {
        1: (0.0, 0.0, 0.0), 2: (1.0, 0.0, 0.0),
        3: (0.0, 1.0, 0.0), 4: (0.0, 0.0, 1.0),
        5: (0.0, 0.0, -1.0), 6: (0.0, 0.0, -2.0),
        7: (0.0, 0.0, -3.0),
    }
    tetrahedra = {
        1: (1, 2, 3, 4), 2: (1, 3, 2, 5),
        3: (1, 3, 5, 6), 4: (1, 5, 6, 7),
    }
    return OptimizationMesh(
        nodes=nodes,
        tetrahedra=tetrahedra,
        volumes={1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0},
        adjacency={1: (), 2: (), 3: (), 4: ()},
        element_incidence={node: () for node in nodes},
        support_nodes=frozenset({1}),
        pressure_faces=((4, 1),),
        protected_elements=frozenset({1, 4}),
    )


def _setup(tmp_path, monkeypatch):
    mesh_path = tmp_path / "source.msh"
    manifest_path = tmp_path / "source.faces.json"
    mesh_path.write_text("mesh")
    manifest_path.write_text("manifest")
    monkeypatch.setattr(runner, "load_optimization_mesh", lambda *_: _mesh())
    monkeypatch.setattr(runner, "sensitivity_neighborhoods", lambda *_: {
        element: ((element, 1.0),) for element in range(1, 5)
    })
    return mesh_path, manifest_path


def test_runner_progressively_reduces_volume_and_returns_solved_final_state(
    tmp_path, monkeypatch
):
    mesh_path, manifest_path = _setup(tmp_path, monkeypatch)
    solved = []

    def fake_solve(mesh, mesh_path, material, supports, pressures, pressure,
                   output_dir, active, timeout, iteration):
        solved.append(set(active))
        # Element 2 has the highest energy density, followed by 3, then 1/4.
        energies = {1: 1.0, 2: 8.0, 3: 4.0, 4: 0.5}
        return (
            OptimizationIteration(
                iteration, len(active), len(active) / 4,
                2 * sum(energies[e] for e in active),
                sum(energies[e] for e in active),
            ),
            output_dir / f"i{iteration}.inp",
            output_dir / f"i{iteration}.frd",
            energies,
        )

    monkeypatch.setattr(runner, "_solve_state", fake_solve)
    result = runner.run_beso_optimization(
        mesh_path, manifest_path, tmp_path / "out",
        Material("Steel", 200000, 0.3, 7850, 250),
        ("support",), ("pressure",), 5.0,
        target_volume_fraction=0.5, evolution_rate=0.25, max_iterations=5,
    )

    assert solved == [
        {1, 2, 3, 4},
        {1, 2, 4},
        {1, 4},
    ]
    assert result.active_elements == frozenset({1, 4})
    assert result.inactive_elements == frozenset({2, 3})
    assert result.final_volume_fraction == pytest.approx(0.5)
    assert result.converged is True
    assert result.final_frd_path.name == "i3.frd"


def test_runner_rejects_target_below_protected_volume(tmp_path, monkeypatch):
    mesh_path, manifest_path = _setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="Protected support/load regions"):
        runner.run_beso_optimization(
            mesh_path, manifest_path, tmp_path / "out",
            Material("Steel", 200000, 0.3, 7850, 250),
            ("support",), ("pressure",), 5.0,
            target_volume_fraction=0.25,
        )


def test_runner_honours_cancellation_before_solver(tmp_path, monkeypatch):
    mesh_path, manifest_path = _setup(tmp_path, monkeypatch)

    def should_not_solve(*args, **kwargs):
        raise AssertionError("solver should not run after cancellation")

    monkeypatch.setattr(runner, "_solve_state", should_not_solve)
    with pytest.raises(InterruptedError, match="cancelled"):
        runner.run_beso_optimization(
            mesh_path, manifest_path, tmp_path / "out",
            Material("Steel", 200000, 0.3, 7850, 250),
            ("support",), ("pressure",), 5.0,
            cancellation_check=lambda: True,
        )


def test_runner_converges_when_element_granularity_prevents_exact_target(
    tmp_path, monkeypatch
):
    mesh_path, manifest_path = _setup(tmp_path, monkeypatch)

    def fake_solve(mesh, mesh_path, material, supports, pressures, pressure,
                   output_dir, active, timeout, iteration):
        energies = {1: 1.0, 2: 100.0, 3: 1.0, 4: 0.5}
        return (
            OptimizationIteration(
                iteration, len(active), len(active) / 4,
                2 * sum(energies[e] for e in active),
                sum(energies[e] for e in active),
            ),
            output_dir / f"i{iteration}.inp",
            output_dir / f"i{iteration}.frd",
            energies,
        )

    monkeypatch.setattr(runner, "_solve_state", fake_solve)
    result = runner.run_beso_optimization(
        mesh_path, manifest_path, tmp_path / "out",
        Material("Steel", 200000, 0.3, 7850, 250),
        ("support",), ("pressure",), 5.0,
        target_volume_fraction=0.6, evolution_rate=0.2, max_iterations=5,
    )

    assert result.active_elements == frozenset({1, 2, 4})
    assert result.final_volume_fraction == pytest.approx(0.75)
    assert result.converged is True

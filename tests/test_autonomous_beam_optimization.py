import pytest

from cadshiv.config import Material
from scripts.run_autonomous_beam_optimization import (
    BeamCandidateResult,
    _force_equilibrium_imbalance,
    run_beam_parameter_search,
    select_best_candidate,
)


def _candidate(width, height, mass, displacement, status="feasible", feasible=True):
    return BeamCandidateResult(
        width_mm=width,
        height_mm=height,
        mass_kg=mass,
        max_displacement_mm=displacement,
        analytical_tip_deflection_mm=displacement,
        feasible=feasible,
        status=status,
        output_dir="unused",
    )


def test_selects_lightest_feasible_candidate_with_deterministic_ties():
    candidates = [
        _candidate(10, 10, 0.08, 0.004),
        _candidate(8, 10, 0.07, 0.005),
        _candidate(10, 8, 0.07, 0.004),
        _candidate(6, 6, 0.03, 0.02, status="constraint_violation", feasible=False),
    ]

    selected = select_best_candidate(candidates)

    assert selected == candidates[2]


def test_returns_none_when_no_candidate_is_feasible():
    assert select_best_candidate([
        _candidate(6, 6, 0.03, 0.02, status="constraint_violation", feasible=False),
        _candidate(8, 8, None, None, status="failed", feasible=False),
    ]) is None


def test_search_evaluates_bounded_grid_and_records_failures(tmp_path):
    calls = []

    def evaluator(width, height, output_dir, material, **kwargs):
        calls.append((width, height))
        if width == 6 and height == 8:
            raise RuntimeError("synthetic solver failure")
        mass = width * height * 100 * material.density_kg_m3 * 1e-9
        displacement = 0.02 / height
        feasible = displacement <= kwargs["displacement_limit_mm"]
        return _candidate(
            width, height, mass, displacement,
            status="feasible" if feasible else "constraint_violation",
            feasible=feasible,
        )

    result = run_beam_parameter_search(
        tmp_path,
        Material("Steel", 200000, 0.3, 7850, 250),
        (6, 8),
        (6, 8),
        displacement_limit_mm=0.003,
        evaluator=evaluator,
    )

    assert calls == [(6.0, 6.0), (6.0, 8.0), (8.0, 6.0), (8.0, 8.0)]
    assert result.evaluation_count == 4
    assert result.candidates[1].status == "failed"
    assert result.selected == result.candidates[3]


@pytest.mark.parametrize("widths", [(), (0,), (-1,), (float("nan"),), (2, 2)])
def test_search_rejects_invalid_width_grid(tmp_path, widths):
    with pytest.raises(ValueError):
        run_beam_parameter_search(
            tmp_path,
            Material("Steel", 200000, 0.3, 7850, 250),
            widths,
            (6, 8),
            evaluator=lambda *args, **kwargs: None,
        )


def test_search_rejects_candidate_grid_over_budget(tmp_path):
    with pytest.raises(ValueError, match="exceeding"):
        run_beam_parameter_search(
            tmp_path,
            Material("Steel", 200000, 0.3, 7850, 250),
            (6, 8, 10),
            (6, 8, 10),
            max_candidates=8,
            evaluator=lambda *args, **kwargs: None,
        )


def test_force_equilibrium_uses_signed_applied_load_vector():
    reaction = [0.0, 0.0, 1.0]
    applied_force = [0.0, 0.0, -1.0]

    assert _force_equilibrium_imbalance(reaction, applied_force) == pytest.approx(
        [0.0, 0.0, 0.0]
    )


def test_force_equilibrium_reports_unbalanced_load():
    assert _force_equilibrium_imbalance(
        [0.0, 0.0, 1.0], [0.0, 0.0, -2.0]
    ) == pytest.approx([0.0, 0.0, -1.0])

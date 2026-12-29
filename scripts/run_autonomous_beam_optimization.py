"""Run a bounded, solver-backed parameter search on a cantilever beam.

Units: geometry mm, force N, stress MPa, density kg/m^3.
This is a diagnostic optimisation demonstrator, not a certified design tool.
"""
from __future__ import annotations

import itertools
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import gmsh
import numpy as np

# Support direct execution with `python scripts/run_autonomous_beam_optimization.py`.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from cadshiv.calculix import run_calculix
from cadshiv.config import Material, load_materials
from cadshiv.inp import export_calculix_inp
from cadshiv.mesh import mesh_step
from cadshiv.results import max_displacement, parse_frd
from cadshiv.validation import cantilever_tip_deflection
from cadshiv.workflow import parse_support_total_force


@dataclass(frozen=True)
class BeamCandidateResult:
    width_mm: float
    height_mm: float
    mass_kg: float | None
    max_displacement_mm: float | None
    analytical_tip_deflection_mm: float | None
    feasible: bool
    status: str
    output_dir: str
    error: str | None = None


@dataclass(frozen=True)
class BeamOptimizationResult:
    candidates: tuple[BeamCandidateResult, ...]
    selected: BeamCandidateResult | None
    max_displacement_mm: float
    evaluation_count: int


def _positive_values(values: Sequence[float], name: str) -> tuple[float, ...]:
    result = tuple(float(value) for value in values)
    if not result or any(not math.isfinite(value) or value <= 0 for value in result):
        raise ValueError(f"{name} must contain finite positive values.")
    if len(set(result)) != len(result):
        raise ValueError(f"{name} must not contain duplicates.")
    return tuple(sorted(result))


def generate_beam_step(
    output_path: str | Path,
    length_mm: float,
    width_mm: float,
    height_mm: float,
) -> Path:
    """Generate a rectangular cantilever beam STEP solid using Gmsh OCC."""
    dimensions = (length_mm, width_mm, height_mm)
    if any(not math.isfinite(value) or value <= 0 for value in dimensions):
        raise ValueError("Beam dimensions must be finite and positive.")
    destination = Path(output_path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("shiv_engine_parameter_search")
        gmsh.model.occ.addBox(0.0, 0.0, 0.0, length_mm, width_mm, height_mm)
        gmsh.model.occ.synchronize()
        gmsh.write(str(destination))
    finally:
        gmsh.finalize()
    return destination


def _force_equilibrium_imbalance(
    support_reaction_n: np.ndarray,
    applied_force_n: np.ndarray,
) -> np.ndarray:
    """Return the residual of the global force-balance equation."""
    reaction = np.asarray(support_reaction_n, dtype=float)
    applied = np.asarray(applied_force_n, dtype=float)
    if reaction.shape != (3,) or applied.shape != (3,):
        raise ValueError("Support reaction and applied force must be XYZ vectors.")
    if not np.isfinite(reaction).all() or not np.isfinite(applied).all():
        raise ValueError("Support reaction and applied force must be finite.")
    return reaction + applied


def _evaluate_candidate(
    width_mm: float,
    height_mm: float,
    output_dir: Path,
    material: Material,
    *,
    length_mm: float,
    load_n: float,
    element_size_mm: float,
    displacement_limit_mm: float,
    timeout_seconds: int,
) -> BeamCandidateResult:
    candidate_dir = output_dir / f"w{width_mm:g}_h{height_mm:g}"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    step_path = generate_beam_step(
        candidate_dir / "component.step", length_mm, width_mm, height_mm
    )
    mesh_path = candidate_dir / "component.msh"
    mesh_step(step_path, mesh_path, element_size_mm)

    deck_path = candidate_dir / "component.inp"
    export_calculix_inp(
        mesh_path, deck_path, material, cantilever_load_n=load_n
    )
    run_calculix(deck_path, timeout_seconds=timeout_seconds)

    fields = parse_frd(candidate_dir / "component.frd")
    displacement = fields.get("DISP")
    if displacement is None:
        raise ValueError("CalculiX output contains no displacement field.")
    if not np.isfinite(displacement.values).all():
        raise ValueError("CalculiX displacement field contains non-finite values.")
    maximum_displacement = max_displacement(displacement.values)

    # The legacy cantilever load is applied on x-max; the fixed support is x-min.
    # These faces do not overlap, so no constrained-node load correction applies.
    reaction = parse_support_total_force(candidate_dir / "component.dat")
    applied_force = np.array([0.0, 0.0, -load_n])
    force_imbalance = _force_equilibrium_imbalance(reaction, applied_force)
    tolerance = max(1e-6, load_n * 1e-5)
    if float(np.linalg.norm(force_imbalance)) > tolerance:
        raise ValueError(
            "Cantilever force equilibrium check failed: "
            f"imbalance={np.linalg.norm(force_imbalance):.6g} N."
        )

    second_moment_mm4 = width_mm * height_mm**3 / 12.0
    analytical_deflection = cantilever_tip_deflection(
        load_n, length_mm, material.youngs_modulus_mpa, second_moment_mm4
    )
    volume_mm3 = length_mm * width_mm * height_mm
    mass_kg = volume_mm3 * material.density_kg_m3 * 1e-9

    return BeamCandidateResult(
        width_mm=width_mm,
        height_mm=height_mm,
        mass_kg=mass_kg,
        max_displacement_mm=maximum_displacement,
        analytical_tip_deflection_mm=analytical_deflection,
        feasible=maximum_displacement <= displacement_limit_mm,
        status="feasible" if maximum_displacement <= displacement_limit_mm else "constraint_violation",
        output_dir=str(candidate_dir),
    )


def select_best_candidate(
    candidates: Sequence[BeamCandidateResult],
) -> BeamCandidateResult | None:
    """Select the lightest feasible candidate, with deterministic tie-breaks."""
    feasible = [
        candidate for candidate in candidates
        if candidate.status == "feasible"
        and candidate.feasible
        and candidate.mass_kg is not None
        and math.isfinite(candidate.mass_kg)
        and candidate.max_displacement_mm is not None
        and math.isfinite(candidate.max_displacement_mm)
    ]
    if not feasible:
        return None
    return min(
        feasible,
        key=lambda candidate: (
            candidate.mass_kg,
            candidate.max_displacement_mm,
            candidate.width_mm,
            candidate.height_mm,
        ),
    )


def run_beam_parameter_search(
    output_dir: str | Path,
    material: Material,
    widths_mm: Sequence[float],
    heights_mm: Sequence[float],
    *,
    length_mm: float = 100.0,
    load_n: float = 1.0,
    element_size_mm: float = 3.0,
    displacement_limit_mm: float = 0.01,
    timeout_seconds: int = 900,
    max_candidates: int = 64,
    evaluator: Callable[..., BeamCandidateResult] | None = None,
) -> BeamOptimizationResult:
    """Evaluate a bounded width/height design grid and select its lightest feasible member."""
    material.validate()
    widths = _positive_values(widths_mm, "Widths")
    heights = _positive_values(heights_mm, "Heights")
    scalar_values = (length_mm, load_n, element_size_mm, displacement_limit_mm)
    if any(not math.isfinite(value) or value <= 0 for value in scalar_values):
        raise ValueError("Length, load, mesh size and displacement limit must be finite and positive.")
    if not isinstance(timeout_seconds, int) or timeout_seconds <= 0:
        raise ValueError("Solver timeout must be a positive integer.")
    if not isinstance(max_candidates, int) or max_candidates < 1:
        raise ValueError("Maximum candidate count must be a positive integer.")

    dimensions = tuple(itertools.product(widths, heights))
    if len(dimensions) > max_candidates:
        raise ValueError(
            f"Candidate grid contains {len(dimensions)} designs, exceeding "
            f"the configured limit of {max_candidates}."
        )

    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    evaluate = evaluator or _evaluate_candidate
    results: list[BeamCandidateResult] = []
    for width, height in dimensions:
        try:
            result = evaluate(
                width, height, destination, material,
                length_mm=length_mm,
                load_n=load_n,
                element_size_mm=element_size_mm,
                displacement_limit_mm=displacement_limit_mm,
                timeout_seconds=timeout_seconds,
            )
        except Exception as exc:
            result = BeamCandidateResult(
                width_mm=width,
                height_mm=height,
                mass_kg=None,
                max_displacement_mm=None,
                analytical_tip_deflection_mm=None,
                feasible=False,
                status="failed",
                output_dir=str(destination / f"w{width:g}_h{height:g}"),
                error=f"{type(exc).__name__}: {exc}",
            )
        if (result.width_mm, result.height_mm) != (width, height):
            raise ValueError("Candidate evaluator returned mismatched design dimensions.")
        results.append(result)

    candidates = tuple(results)
    return BeamOptimizationResult(
        candidates=candidates,
        selected=select_best_candidate(candidates),
        max_displacement_mm=displacement_limit_mm,
        evaluation_count=len(candidates),
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    output = root / "runs" / "shiv_engine_beam_search"
    materials = load_materials(root / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]

    result = run_beam_parameter_search(
        output,
        material,
        widths_mm=(6.0, 8.0, 10.0, 12.0),
        heights_mm=(6.0, 8.0, 10.0, 12.0),
        length_mm=100.0,
        load_n=1.0,
        element_size_mm=3.0,
        displacement_limit_mm=0.01,
    )

    print("SHIV ENGINE — autonomous cantilever parameter search")
    print("Units: mm, N, MPa, kg | Element type: C3D4 | Solver: CalculiX")
    print(f"Evaluated candidates: {result.evaluation_count}")
    print(f"Maximum displacement constraint: {result.max_displacement_mm:.6g} mm")
    print()
    for candidate in result.candidates:
        if candidate.status == "failed":
            print(
                f"FAILED  width={candidate.width_mm:g} mm "
                f"height={candidate.height_mm:g} mm: {candidate.error}"
            )
        else:
            print(
                f"{candidate.status.upper():18} "
                f"width={candidate.width_mm:g} mm "
                f"height={candidate.height_mm:g} mm "
                f"mass={candidate.mass_kg:.6g} kg "
                f"max_U={candidate.max_displacement_mm:.6g} mm "
                f"beam_theory_U={candidate.analytical_tip_deflection_mm:.6g} mm"
            )

    if result.selected is None:
        print("\nNo feasible candidate was found within the configured design grid.")
        raise SystemExit(2)

    best = result.selected
    print("\nSelected lightest feasible candidate:")
    print(f"  Width: {best.width_mm:g} mm")
    print(f"  Height: {best.height_mm:g} mm")
    print(f"  Mass: {best.mass_kg:.6g} kg")
    print(f"  Maximum displacement: {best.max_displacement_mm:.6g} mm")
    print(f"  Artifacts: {best.output_dir}")


if __name__ == "__main__":
    main()

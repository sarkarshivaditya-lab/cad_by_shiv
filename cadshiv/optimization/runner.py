"""Solver-backed BESO topology optimisation using the existing CAD face workflow."""
from __future__ import annotations

import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from cadshiv.calculix import run_calculix
from cadshiv.config import Material
from cadshiv.inp import NamedFixedSupport, NamedSurfacePressure
from cadshiv.optimization.element_energy import element_strain_energies
from cadshiv.optimization.inp_adapter import export_topology_calculix_inp
from cadshiv.optimization.mesh_data import OptimizationMesh, load_optimization_mesh
from cadshiv.optimization.sensitivity import (
    active_volume_fraction,
    choose_active_elements,
    filtered_sensitivities,
    sensitivity_neighborhoods,
)
from cadshiv.results import parse_frd


@dataclass(frozen=True)
class OptimizationIteration:
    """Metrics from one completed CalculiX solve."""

    iteration: int
    active_elements: int
    volume_fraction: float
    compliance: float
    strain_energy: float


@dataclass(frozen=True)
class TopologyOptimizationResult:
    """Final BESO state and the complete sequence of solved states."""

    output_dir: Path
    final_deck_path: Path
    final_frd_path: Path
    active_elements: frozenset[int]
    inactive_elements: frozenset[int]
    final_volume_fraction: float
    final_compliance: float
    converged: bool
    iterations: tuple[OptimizationIteration, ...]


def _displacement_map(field) -> dict[int, tuple[float, float, float]]:
    values = np.asarray(field.values, dtype=float)
    node_ids = np.asarray(field.node_ids, dtype=int)
    if values.ndim != 2 or values.shape[1] < 3:
        raise ValueError("CalculiX DISP field must contain three displacement components.")
    if len(node_ids) != len(values) or len(set(node_ids.tolist())) != len(node_ids):
        raise ValueError("CalculiX DISP field contains invalid or duplicate node IDs.")
    if not np.isfinite(values[:, :3]).all():
        raise ValueError("CalculiX DISP field contains non-finite values.")
    return {
        int(node_id): tuple(float(value) for value in row[:3])
        for node_id, row in zip(node_ids, values)
    }


def _solve_state(
    mesh: OptimizationMesh,
    mesh_path: Path,
    material: Material,
    support_face_ids: tuple[str, ...],
    pressure_face_ids: tuple[str, ...],
    pressure_mpa: float,
    output_dir: Path,
    active: set[int],
    timeout_seconds: int,
    iteration: int,
) -> tuple[OptimizationIteration, Path, Path, dict[int, float]]:
    state_dir = output_dir / f"iteration_{iteration:03d}"
    state_dir.mkdir(parents=True, exist_ok=True)
    deck = state_dir / "component.inp"
    export_topology_calculix_inp(
        mesh_path,
        deck,
        material,
        active_elements=active,
        supports=[NamedFixedSupport(support_face_ids)],
        pressures=[NamedSurfacePressure(pressure_face_ids, pressure_mpa)],
    )
    run_calculix(deck, timeout_seconds=timeout_seconds)
    frd = state_dir / "component.frd"
    fields = parse_frd(frd)
    displacement = fields.get("DISP")
    if displacement is None:
        raise ValueError(f"CalculiX iteration {iteration} produced no DISP field.")

    energies = element_strain_energies(
        mesh, _displacement_map(displacement), material
    )
    # Inactive elements use the soft-void modulus in the FE deck. The energy
    # helper uses the solid material, so exclude void elements from ranking.
    for element in mesh.all_elements.difference(active):
        energies[element] = 0.0
    strain_energy = float(sum(energies[element] for element in active))
    if not math.isfinite(strain_energy) or strain_energy <= 0:
        raise ValueError(
            f"CalculiX iteration {iteration} produced non-positive strain energy; "
            "the model may be unloaded or the result field may be invalid."
        )
    fraction = active_volume_fraction(mesh, active)
    record = OptimizationIteration(
        iteration=iteration,
        active_elements=len(active),
        volume_fraction=fraction,
        compliance=2.0 * strain_energy,
        strain_energy=strain_energy,
    )
    return record, deck, frd, energies


def run_beso_optimization(
    mesh_path: str | Path,
    manifest_path: str | Path,
    output_dir: str | Path,
    material: Material,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
    *,
    target_volume_fraction: float = 0.5,
    max_iterations: int = 20,
    evolution_rate: float = 0.05,
    filter_radius: float | None = None,
    timeout_seconds: int = 900,
    cancellation_check: Callable[[], bool] | None = None,
) -> TopologyOptimizationResult:
    """Run a single-load-case compliance-minimising BESO optimisation.

    The optimiser progressively removes low-sensitivity C3D4 elements. A
    fixed 5-percentage-point evolution rate is the default. Support-adjacent
    and pressure-bearing elements remain protected. Pressure is exported as
    the original named-face CalculiX *DLOAD in every iteration.
    """
    source_mesh = Path(mesh_path).resolve()
    source_manifest = Path(manifest_path).resolve()
    destination = Path(output_dir).resolve()
    supports = tuple(support_face_ids)
    pressures = tuple(pressure_face_ids)
    material.validate()
    if not source_mesh.is_file() or not source_manifest.is_file():
        raise FileNotFoundError("Mesh and CAD-face manifest must both exist.")
    if not supports or not pressures:
        raise ValueError("Topology optimisation requires support and pressure face selections.")
    if len(set(supports)) != len(supports) or len(set(pressures)) != len(pressures):
        raise ValueError("Support and pressure face IDs must each be unique.")
    if not math.isfinite(pressure_mpa) or pressure_mpa <= 0:
        raise ValueError("Pressure must be finite and positive in MPa.")
    if not math.isfinite(target_volume_fraction) or not 0 < target_volume_fraction <= 1:
        raise ValueError("Target volume fraction must be greater than zero and at most one.")
    if not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("Maximum iterations must be a positive integer.")
    if not math.isfinite(evolution_rate) or not 0 < evolution_rate <= 1:
        raise ValueError("Evolution rate must be greater than zero and at most one.")
    if timeout_seconds <= 0:
        raise ValueError("Solver timeout must be positive.")

    destination.mkdir(parents=True, exist_ok=True)
    working_mesh = destination / "component.msh"
    working_manifest = destination / "component.faces.json"
    if source_mesh != working_mesh:
        shutil.copy2(source_mesh, working_mesh)
    if source_manifest != working_manifest:
        shutil.copy2(source_manifest, working_manifest)

    mesh = load_optimization_mesh(working_mesh, supports, pressures)
    protected_fraction = sum(mesh.volumes[e] for e in mesh.protected_elements) / mesh.total_volume
    if protected_fraction > target_volume_fraction + 1e-12:
        raise ValueError(
            f"Protected support/load regions occupy {protected_fraction:.1%} of the mesh, "
            f"which exceeds the {target_volume_fraction:.1%} target."
        )

    neighborhoods = sensitivity_neighborhoods(mesh, filter_radius)
    active = set(mesh.all_elements)
    previous_sensitivity: dict[int, float] | None = None
    history: list[OptimizationIteration] = []
    final_deck = destination / "iteration_000" / "component.inp"
    final_frd = destination / "iteration_000" / "component.frd"
    converged = False

    # Each pass solves the current topology, then computes the next topology.
    for iteration in range(1, max_iterations + 1):
        if cancellation_check is not None and cancellation_check():
            raise InterruptedError("Topology optimisation was cancelled.")
        record, final_deck, final_frd, energies = _solve_state(
            mesh, working_mesh, material, supports, pressures, pressure_mpa,
            destination, active, timeout_seconds, iteration,
        )
        history.append(record)
        sensitivities = filtered_sensitivities(
            mesh, energies, active, previous=previous_sensitivity,
            neighborhoods=neighborhoods,
        )
        previous_sensitivity = sensitivities
        next_fraction = max(
            target_volume_fraction,
            record.volume_fraction - evolution_rate,
        )
        next_active = choose_active_elements(
            mesh, sensitivities, next_fraction,
        )
        if next_active == active:
            # No further topology change is possible at this mesh resolution.
            # The achieved volume fraction is reported independently because
            # discrete element volumes can leave it slightly above the target.
            converged = True
            break
        active = next_active

    # Ensure the returned final topology has a matching solved deck and FRD.
    if not history or history[-1].active_elements != len(active):
        if cancellation_check is not None and cancellation_check():
            raise InterruptedError("Topology optimisation was cancelled.")
        final_iteration = len(history) + 1
        record, final_deck, final_frd, _ = _solve_state(
            mesh, working_mesh, material, supports, pressures, pressure_mpa,
            destination, active, timeout_seconds, final_iteration,
        )
        history.append(record)

    final_record = history[-1]
    return TopologyOptimizationResult(
        output_dir=destination,
        final_deck_path=final_deck,
        final_frd_path=final_frd,
        active_elements=frozenset(active),
        inactive_elements=frozenset(mesh.all_elements.difference(active)),
        final_volume_fraction=final_record.volume_fraction,
        final_compliance=final_record.compliance,
        converged=converged,
        iterations=tuple(history),
    )

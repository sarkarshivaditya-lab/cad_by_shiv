"""Verify surface-pressure load direction, equilibrium and mesh convergence.

The 100 x 10 x 10 mm cantilever is loaded by uniform pressure on either
z-extreme face. Positive pressure acts inward: -Z on z-max and +Z on z-min.
The z-max cases are solved across a mesh series and compared with the
Euler-Bernoulli uniformly distributed-load tip-deflection reference.
A mirrored z-min case checks the opposite pressure direction.

Units: mm, N, MPa. Diagnostic validation only; not certification.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path
import re

import meshio
import numpy as np

from cadshiv.calculix import run_calculix
from cadshiv.config import load_materials
from cadshiv.inp import FixedSupport, SurfacePressure, export_calculix_inp
from cadshiv.mesh import mesh_step
from cadshiv.results import parse_frd, reconcile_support_reaction

ROOT = Path(__file__).resolve().parents[1]
STEP = ROOT / "assets" / "models" / "benchmark_cantilever.step"
RUNS = ROOT / "runs"
MESH_CASES = (
    (3.0, "pressure_conv_3mm"),
    (2.0, "pressure_conv_2mm"),
    (1.0, "pressure_conv_1mm"),
    (0.75, "pressure_conv_075mm"),
    (0.5, "pressure_conv_05mm"),
)
LENGTH_MM = 100.0
WIDTH_MM = 10.0
HEIGHT_MM = 10.0
PRESSURE_MPA = 0.0001
REACTION_TOLERANCE_N = 1e-6
FINE_MESH_ERROR_TOLERANCE_PERCENT = 5.0
FINE_MESH_CHANGE_TOLERANCE_PERCENT = 10.0
AXIS_TOLERANCE_FACTOR = 1e-9


def _surface_load_accounting(
    mesh_path: Path, position: str
) -> tuple[float, np.ndarray, np.ndarray, int]:
    """Return area, total pressure load, constrained load and face count."""
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    tetra_blocks = [
        np.asarray(cell.data, dtype=int)
        for cell in mesh.cells if cell.type == "tetra"
    ]
    if not tetra_blocks:
        raise ValueError("Pressure-convergence mesh contains no linear tetrahedra.")
    tetrahedra = np.vstack(tetra_blocks)

    face_owners: Counter[tuple[int, int, int]] = Counter()
    for tetra in tetrahedra:
        for face in combinations((int(node) for node in tetra), 3):
            face_owners[tuple(sorted(face))] += 1

    z_target = float(points[:, 2].min() if position == "min" else points[:, 2].max())
    z_tolerance = max(float(np.ptp(points[:, 2])) * AXIS_TOLERANCE_FACTOR, 1e-8)
    x_min = float(points[:, 0].min())
    x_tolerance = max(float(np.ptp(points[:, 0])) * AXIS_TOLERANCE_FACTOR, 1e-8)
    support_nodes = set(
        np.flatnonzero(np.abs(points[:, 0] - x_min) <= x_tolerance).tolist()
    )

    direction_z = 1.0 if position == "min" else -1.0
    total_load = np.zeros(3, dtype=float)
    constrained_load = np.zeros(3, dtype=float)
    area = 0.0
    face_count = 0
    for face, owner_count in face_owners.items():
        if owner_count != 1:
            continue
        if not np.all(np.abs(points[list(face), 2] - z_target) <= z_tolerance):
            continue
        a, b, c = points[list(face)]
        face_area = 0.5 * float(np.linalg.norm(np.cross(b - a, c - a)))
        if not np.isfinite(face_area) or face_area <= 0:
            raise ValueError("Selected pressure surface contains a degenerate triangle.")
        nodal_load = np.array([0.0, 0.0, direction_z * PRESSURE_MPA * face_area / 3.0])
        area += face_area
        face_count += 1
        for node in face:
            total_load += nodal_load
            if node in support_nodes:
                constrained_load += nodal_load

    if face_count == 0:
        raise ValueError(f"No exterior triangles found on the z-{position} face.")
    return area, total_load, constrained_load, face_count


def _reported_reaction(dat_path: Path) -> np.ndarray:
    """Read CalculiX's support total-force vector from the DAT file."""
    if not dat_path.is_file():
        raise FileNotFoundError(dat_path)
    text = dat_path.read_text(errors="replace")
    match = re.search(
        r"total force \(fx,fy,fz\).*?\n\s*"
        r"([-+0-9.Ee]+)\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        raise ValueError(f"Could not find support total-force vector in {dat_path}.")
    return np.array([float(value) for value in match.groups()], dtype=float)


def _solve_case(mesh_path: Path, stem: str, material, position: str) -> dict[str, float]:
    input_path = RUNS / f"{stem}.inp"
    exported = export_calculix_inp(
        mesh_path,
        input_path,
        material,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[
            SurfacePressure(axis="z", position=position, pressure_mpa=PRESSURE_MPA)
        ],
    )
    if exported["pressured_faces"] <= 0:
        raise AssertionError(f"{stem}: exporter selected no pressure faces.")

    area, applied_load, constrained_load, face_count = _surface_load_accounting(
        mesh_path, position
    )
    expected_area = LENGTH_MM * WIDTH_MM
    expected_force = PRESSURE_MPA * expected_area
    if not np.isclose(area, expected_area, rtol=1e-9, atol=1e-8):
        raise AssertionError(
            f"{stem}: pressure area {area:.9g} mm^2 differs from {expected_area:.9g} mm^2."
        )
    expected_z = expected_force if position == "min" else -expected_force
    if not np.isclose(applied_load[2], expected_z, rtol=1e-9, atol=1e-10):
        raise AssertionError(f"{stem}: integrated pressure resultant has the wrong magnitude or sign.")

    print(f"  Solving {input_path.name} ({exported['pressured_faces']} pressure faces)...")
    run_calculix(input_path)
    fields = parse_frd(RUNS / f"{stem}.frd")
    displacement = fields.get("DISP")
    if displacement is None or not np.isfinite(displacement.values).all():
        raise ValueError(f"{stem}: missing or non-finite displacement field.")

    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    expected_ids = np.arange(1, len(points) + 1)
    if not np.array_equal(displacement.node_ids, expected_ids):
        raise ValueError(f"{stem}: FRD displacement node IDs do not match mesh numbering.")
    x_max = float(points[:, 0].max())
    x_tolerance = max(float(np.ptp(points[:, 0])) * AXIS_TOLERANCE_FACTOR, 1e-8)
    tip_nodes = np.abs(points[:, 0] - x_max) <= x_tolerance
    if not np.any(tip_nodes):
        raise ValueError(f"{stem}: no free-end nodes available for displacement sampling.")
    mean_tip_uz = float(displacement.values[tip_nodes, 2].mean())
    expected_sign = 1.0 if position == "min" else -1.0
    if expected_sign * mean_tip_uz <= 0:
        raise AssertionError(
            f"{stem}: pressure on z-{position} produced tip Uz={mean_tip_uz:+.9g} mm."
        )

    reported = _reported_reaction(RUNS / f"{stem}.dat")
    complete = reconcile_support_reaction(reported, constrained_load)
    imbalance = complete + applied_load
    imbalance_norm = float(np.linalg.norm(imbalance))
    if imbalance_norm > REACTION_TOLERANCE_N:
        raise AssertionError(
            f"{stem}: force imbalance {imbalance_norm:.3e} N exceeds "
            f"{REACTION_TOLERANCE_N:.3e} N."
        )

    return {
        "area": area,
        "force_z": float(applied_load[2]),
        "tip_uz": mean_tip_uz,
        "reaction_z": float(complete[2]),
        "imbalance": imbalance_norm,
        "faces": float(face_count),
        "nodes": float(len(points)),
    }


def main() -> None:
    if not STEP.is_file():
        raise FileNotFoundError(
            f"Missing {STEP}. Run 'python scripts/create_benchmark_beam.py' first."
        )
    RUNS.mkdir(parents=True, exist_ok=True)
    material = load_materials(ROOT / "config" / "materials.json")[
        "Structural steel (generic illustrative)"
    ]

    second_moment = WIDTH_MM * HEIGHT_MM**3 / 12.0
    line_load = PRESSURE_MPA * WIDTH_MM
    analytical_tip = (
        line_load * LENGTH_MM**4
        / (8.0 * material.youngs_modulus_mpa * second_moment)
    )

    print("Surface-pressure mesh-convergence and direction benchmark")
    print("Geometry: 100 x 10 x 10 mm | C3D4 | Units: mm, N, MPa")
    print(f"Pressure: {PRESSURE_MPA:g} MPa | Analytical |Uz_tip|: {analytical_tip:.9g} mm")
    print()

    results: list[tuple[float, dict[str, float]]] = []
    for size, stem in MESH_CASES:
        print(f"[{size:g} mm] generating mesh...")
        mesh_path = RUNS / f"{stem}.msh"
        counts = mesh_step(STEP, mesh_path, size)
        print(f"  Mesh: {counts['nodes']:,} nodes, {counts['tetrahedra']:,} tetrahedra")
        print(
            f"  Quality: {counts['quality_status']} | "
            f"mean ratio min/mean: {counts['minimum_quality']:.5f} / "
            f"{counts['mean_quality']:.5f} | "
            f"below warning: {counts['below_warning_elements']:,} | "
            f"degenerate/inverted: {counts['degenerate_elements']}/"
            f"{counts['inverted_elements']}"
        )
        result = _solve_case(mesh_path, stem, material, "max")
        error = abs(abs(result["tip_uz"]) - analytical_tip) / analytical_tip * 100.0
        result["displacement_error"] = error
        print(
            f"  Area: {result['area']:.6f} mm^2 | Applied Fz: {result['force_z']:+.9f} N"
        )
        print(
            f"  Mean free-end Uz: {result['tip_uz']:+.9g} mm | "
            f"Analytical error: {error:.3f}%"
        )
        print(
            f"  Reconciled reaction Z: {result['reaction_z']:+.9f} N | "
            f"Force imbalance: {result['imbalance']:.3e} N"
        )
        # Coarse meshes are diagnostic: record their error but continue so
        # the complete convergence trend can be evaluated.
        results.append((size, result))
        print()

    coarse_error = results[0][1]["displacement_error"]
    fine_error = results[-1][1]["displacement_error"]
    if fine_error > FINE_MESH_ERROR_TOLERANCE_PERCENT:
        raise AssertionError(
            f"Finest-mesh displacement error {fine_error:.2f}% exceeds "
            f"{FINE_MESH_ERROR_TOLERANCE_PERCENT:.1f}%."
        )
    fine_change = (
        abs(results[-1][1]["tip_uz"] - results[-2][1]["tip_uz"])
        / abs(results[-1][1]["tip_uz"]) * 100.0
    )
    if fine_change > FINE_MESH_CHANGE_TOLERANCE_PERCENT:
        raise AssertionError(
            f"Finest-mesh displacement change {fine_change:.2f}% exceeds "
            f"{FINE_MESH_CHANGE_TOLERANCE_PERCENT:.1f}%."
        )

    # Mirror the pressure onto the bottom z-min face. Inward pressure there
    # must reverse the free-end displacement direction.
    direction_mesh = RUNS / "pressure_conv_1mm.msh"
    print("[direction check] applying the same pressure to the z-min face...")
    reverse = _solve_case(direction_mesh, "pressure_direction_zmin", material, "min")
    print(
        f"  Applied Fz: {reverse['force_z']:+.9f} N | "
        f"Mean free-end Uz: {reverse['tip_uz']:+.9g} mm | "
        f"Force imbalance: {reverse['imbalance']:.3e} N"
    )

    print()
    print("Pressure mesh-convergence summary")
    print("Mesh (mm) | Nodes | Mean free-end Uz (mm) | Error vs beam theory")
    for size, result in results:
        print(
            f"{size:8.2f} | {int(result['nodes']):5d} | "
            f"{result['tip_uz']:+.9g} | {result['displacement_error']:8.3f}%"
        )
    print(f"Coarsest displacement error:       {coarse_error:.3f}%")
    print(f"Finest displacement error:         {fine_error:.3f}%")
    print(f"Change between two finest meshes:  {fine_change:.3f}%")
    print("\nPASS: pressure resultant, mesh convergence, direction and equilibrium checks passed.")


if __name__ == "__main__":
    main()

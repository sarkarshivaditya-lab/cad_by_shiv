"""Run and verify the uniform top-face pressure benchmark.

Prerequisites:
    python scripts/create_benchmark_beam.py
    python scripts/run_cantilever_benchmark.py

The 0.75 mm cantilever mesh is reused. The pressure resultant is checked by
integrating the selected exterior triangles. CalculiX support RF is reconciled
for pressure loads applied to nodes that are also fully constrained, matching
the explicitly documented behavior observed in this benchmark.

Units: mm, N, MPa. This is a diagnostic benchmark, not certification.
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
from cadshiv.results import parse_frd, reconcile_support_reaction

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
MESH = RUNS / "benchmark_075mm.msh"
STEM = "benchmark_pressure_01"
INPUT = RUNS / f"{STEM}.inp"
PRESSURE_MPA = 0.0001
EXPECTED_RESULTANT_N = 0.1
AXIS_TOLERANCE_FACTOR = 1e-9


def _pressure_surface(mesh_path: Path) -> tuple[float, np.ndarray, float]:
    """Return top-face area, constrained-node pressure load vector, and total load."""
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not blocks:
        raise ValueError("Benchmark mesh contains no linear tetrahedra.")
    tetrahedra = np.vstack(blocks)

    counts: Counter[tuple[int, int, int]] = Counter()
    for tetra in tetrahedra:
        for face in combinations((int(node) for node in tetra), 3):
            counts[tuple(sorted(face))] += 1

    zmax = float(points[:, 2].max())
    ztol = max(float(np.ptp(points[:, 2])) * AXIS_TOLERANCE_FACTOR, 1e-8)
    xmin = float(points[:, 0].min())
    xtol = max(float(np.ptp(points[:, 0])) * AXIS_TOLERANCE_FACTOR, 1e-8)
    support_nodes = set(np.flatnonzero(np.abs(points[:, 0] - xmin) <= xtol).tolist())

    area = 0.0
    constrained_load = np.zeros(3, dtype=float)
    total_load = np.zeros(3, dtype=float)
    selected = 0
    for face, owner_count in counts.items():
        if owner_count != 1 or not np.all(np.abs(points[list(face), 2] - zmax) <= ztol):
            continue
        a, b, c = points[list(face)]
        face_area = 0.5 * float(np.linalg.norm(np.cross(b - a, c - a)))
        if not np.isfinite(face_area) or face_area <= 0:
            raise ValueError("Top boundary contains a degenerate triangle.")
        # Positive pressure acts inward: -Z on the z-max face.
        nodal_load = np.array([0.0, 0.0, -PRESSURE_MPA * face_area / 3.0])
        area += face_area
        selected += 1
        for node in face:
            total_load += nodal_load
            if node in support_nodes:
                constrained_load += nodal_load

    if selected == 0:
        raise ValueError("No exterior triangles were found on the top z-max face.")
    return area, constrained_load, float(total_load[2])


def _reported_reaction(dat_path: Path) -> np.ndarray:
    """Read the support total-force vector printed by CalculiX."""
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


def main() -> None:
    if not MESH.is_file():
        raise FileNotFoundError(
            f"Missing {MESH}. Run the cantilever benchmark first to generate it."
        )

    materials = load_materials(ROOT / "config" / "materials.json")
    steel = materials["Structural steel (generic illustrative)"]
    exported = export_calculix_inp(
        MESH,
        INPUT,
        steel,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[
            SurfacePressure(axis="z", position="max", pressure_mpa=PRESSURE_MPA)
        ],
    )
    print(f"Exported pressure case: {exported}")

    area, constrained_load, integrated_load_z = _pressure_surface(MESH)
    expected_load_z = -PRESSURE_MPA * area
    if not np.isclose(integrated_load_z, expected_load_z, rtol=1e-10, atol=1e-12):
        raise AssertionError("Integrated triangular pressure loads do not match pressure × area.")
    if not np.isclose(abs(expected_load_z), EXPECTED_RESULTANT_N, rtol=1e-8, atol=1e-10):
        raise AssertionError(
            f"Expected {EXPECTED_RESULTANT_N:g} N pressure resultant, "
            f"got {abs(expected_load_z):.12g} N. Check mesh dimensions and pressure."
        )

    print("Running CalculiX...")
    run_calculix(INPUT)
    fields = parse_frd(RUNS / f"{STEM}.frd")
    displacement = fields.get("DISP")
    if displacement is None or not np.isfinite(displacement.values).all():
        raise ValueError("CalculiX FRD output has no finite displacement field.")
    max_displacement = float(np.linalg.norm(displacement.values[:, :3], axis=1).max())
    if max_displacement <= 0:
        raise AssertionError("Pressure case produced zero displacement.")

    reported_reaction = _reported_reaction(RUNS / f"{STEM}.dat")
    complete_reaction = reconcile_support_reaction(reported_reaction, constrained_load)
    imbalance = complete_reaction + np.array([0.0, 0.0, expected_load_z])

    print()
    print("Surface-pressure benchmark (mm, N, MPa)")
    print(f"Selected pressure area:              {area:.9f} mm^2")
    print(f"Applied pressure:                    {PRESSURE_MPA:.9g} MPa")
    print(f"Integrated applied force Z:          {expected_load_z:+.12f} N")
    print(f"Load on constrained support nodes Z: {constrained_load[2]:+.12f} N")
    print(f"Reported support reaction Z:         {reported_reaction[2]:+.12f} N")
    print(f"Reconciled support reaction Z:       {complete_reaction[2]:+.12f} N")
    print(f"Vertical force imbalance:            {imbalance[2]:.3e} N")
    print(f"Maximum nodal displacement:          {max_displacement:.9g} mm")

    if not np.allclose(complete_reaction + np.array([0.0, 0.0, expected_load_z]),
                       np.zeros(3), rtol=1e-7, atol=1e-9):
        raise AssertionError("Reconciled support reaction does not balance the pressure resultant.")
    print("\nPASS: pressure resultant, displacement output, and force equilibrium checks passed.")


if __name__ == "__main__":
    main()

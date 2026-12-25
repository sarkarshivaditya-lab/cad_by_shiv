"""Compare the cantilever benchmark results across mesh sizes.

Run from the repository root after generating each .msh, .frd and .dat file:
    python scripts/benchmark_report.py

Units: coordinates in mm, forces in N, stresses in MPa.
This report uses nodal FRD stresses and is a diagnostic benchmark, not
engineering certification. It assumes the current exporter node numbering.
"""
from __future__ import annotations

import re
from pathlib import Path

import meshio
import numpy as np

from cadshiv.results import parse_frd

RUNS = Path("runs")
MESH_CASES = (
    (3.0, "benchmark_cantilever"),
    (2.0, "benchmark_2mm"),
    (1.0, "benchmark_1mm"),
    (0.75, "benchmark_075mm"),
)
BEAM_LENGTH_MM = 100.0
BEAM_WIDTH_MM = 10.0
BEAM_HEIGHT_MM = 10.0
YOUNGS_MODULUS_MPA = 200_000.0
LOAD_N = 1.0
SECTION_X_MM = (5.0, 10.0, 20.0, 50.0)


def _load_case(stem: str) -> tuple[np.ndarray, dict[str, object]]:
    mesh_path = RUNS / f"{stem}.msh"
    frd_path = RUNS / f"{stem}.frd"
    if not mesh_path.is_file() or not frd_path.is_file():
        raise FileNotFoundError(
            f"Missing {mesh_path} or {frd_path}; generate and solve this mesh first."
        )

    points = np.asarray(meshio.read(mesh_path).points[:, :3], dtype=float)
    fields = parse_frd(frd_path)
    displacement = fields["DISP"]
    stress = fields["STRESS"]

    expected_ids = np.arange(1, len(points) + 1)
    if not np.array_equal(displacement.node_ids, expected_ids):
        raise ValueError(f"{stem}: displacement node IDs do not match exporter numbering.")
    if not np.array_equal(stress.node_ids, expected_ids):
        raise ValueError(f"{stem}: stress node IDs do not match exporter numbering.")
    if len(displacement.values) != len(points) or len(stress.values) != len(points):
        raise ValueError(f"{stem}: result and mesh node counts differ.")

    return points, fields


def _reaction_z(dat_path: Path) -> float | None:
    if not dat_path.is_file():
        return None
    text = dat_path.read_text(errors="replace")
    match = re.search(
        r"total force \(fx,fy,fz\).*?\n\s*"
        r"([-+0-9.Ee]+)\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    return float(match.group(3)) if match else None


def _mean_free_end_uz(points: np.ndarray, displacement: np.ndarray) -> float:
    x = points[:, 0]
    tolerance = max(float(np.ptp(x)) * 1e-9, 1e-8)
    free_end = np.abs(x - x.max()) <= tolerance
    if not np.any(free_end):
        raise ValueError("Could not identify free-end nodes.")
    return float(displacement[free_end, 2].mean())


def _section_stress(
    points: np.ndarray, sxx: np.ndarray, target_x_mm: float, mesh_size_mm: float
) -> tuple[float, float, int]:
    # Use the same selected nodes for FEA and beam-theory comparisons.
    band = max(0.6 * mesh_size_mm, 0.25)
    outer_fibre = np.abs(points[:, 2] - BEAM_HEIGHT_MM / 2) >= 0.4 * BEAM_HEIGHT_MM
    in_section = np.abs(points[:, 0] - target_x_mm) <= band
    selected = outer_fibre & in_section
    if not np.any(selected):
        raise ValueError(
            f"No outer-fibre nodes near x={target_x_mm:g} mm "
            f"for {mesh_size_mm:g} mm mesh."
        )

    fea_max = float(np.abs(sxx[selected]).max())
    expected = (
        LOAD_N
        * (BEAM_LENGTH_MM - points[selected, 0])
        * np.abs(points[selected, 2] - BEAM_HEIGHT_MM / 2)
        / (BEAM_WIDTH_MM * BEAM_HEIGHT_MM**3 / 12)
    )
    theory_max = float(expected.max())
    return fea_max, theory_max, int(selected.sum())


def main() -> None:
    second_moment = BEAM_WIDTH_MM * BEAM_HEIGHT_MM**3 / 12
    theory_deflection = (
        LOAD_N * BEAM_LENGTH_MM**3 / (3 * YOUNGS_MODULUS_MPA * second_moment)
    )
    print("Cantilever benchmark comparison (mm, N, MPa)")
    print(f"Euler-Bernoulli tip-deflection reference: {-theory_deflection:.8f} mm")
    print()
    print("Mesh | Nodes | Mean free-end Uz (mm) | Error vs beam theory")
    print("-----|-------|-----------------------|--------------------")

    loaded: dict[float, tuple[np.ndarray, dict[str, object]]] = {}
    for size, stem in MESH_CASES:
        points, fields = _load_case(stem)
        loaded[size] = (points, fields)
        uz = _mean_free_end_uz(points, fields["DISP"].values)
        error = abs(abs(uz) - theory_deflection) / theory_deflection * 100
        print(f"{size:>4g} | {len(points):>5} | {uz:>21.8f} | {error:>17.2f}%")

    print()
    print("Change in mean free-end displacement between successive refinements")
    ordered_sizes = [size for size, _ in MESH_CASES]
    previous_size = ordered_sizes[-2]
    previous_uz = _mean_free_end_uz(
        loaded[previous_size][0], loaded[previous_size][1]["DISP"].values
    )
    finest_size = ordered_sizes[-1]
    finest_uz = _mean_free_end_uz(
        loaded[finest_size][0], loaded[finest_size][1]["DISP"].values
    )
    change = abs(finest_uz - previous_uz) / abs(finest_uz) * 100
    print(f"{previous_size:g} mm -> {finest_size:g} mm: {change:.2f}%")

    print()
    print("Outer-fibre |SXX| comparison; FEA and theory use the same section-band nodes")
    print("Mesh | x target | FEA max (MPa) | Theory max (MPa) | Error | Nodes")
    print("-----|----------|---------------|-----------------|-------|------")
    for size, _ in MESH_CASES:
        points, fields = loaded[size]
        sxx = fields["STRESS"].values[:, 0]
        for target_x in SECTION_X_MM:
            fea, theory, count = _section_stress(points, sxx, target_x, size)
            error = abs(fea - theory) / theory * 100 if theory else float("nan")
            print(
                f"{size:>4g} | {target_x:>8g} | {fea:>13.5f} | "
                f"{theory:>15.5f} | {error:>5.2f}% | {count:>4}"
            )

    print()
    for size, stem in ((1.0, "benchmark_1mm"), (0.75, "benchmark_075mm")):
        reaction = _reaction_z(RUNS / f"{stem}.dat")
        if reaction is None:
            print(f"{size:g} mm support reaction: not found in {stem}.dat")
        else:
            print(f"{size:g} mm fixed-end reaction Z: {reaction:+.8f} N")
            print(f"Applied load Z: {-LOAD_N:+.8f} N")
            print(f"Vertical force imbalance: {abs(reaction - LOAD_N):.3e} N")

    print()
    print(
        "Limitations: linear C3D4 tetrahedra; nodal extrapolated stress; "
        "axis-aligned cantilever assumptions; no certification."
    )


if __name__ == "__main__":
    main()

"""Run an independent uniaxial-compression validation benchmark.

Geometry: 20 x 20 x 80 mm solid block.
Boundary conditions: bottom z-min face fully fixed; uniform inward pressure
on the top z-max face.
Units: mm, N, MPa. Diagnostic validation only; not engineering certification.
"""
from __future__ import annotations

import re
from pathlib import Path

import gmsh
import meshio
import numpy as np

from cadshiv.calculix import run_calculix
from cadshiv.config import load_materials
from cadshiv.inp import FixedSupport, SurfacePressure, export_calculix_inp
from cadshiv.mesh import mesh_step
from cadshiv.results import parse_frd

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
STEP = ROOT / "assets" / "models" / "benchmark_compression_block.step"
MESH = RUNS / "benchmark_compression_3mm.msh"
STEM = "benchmark_compression_01"
INPUT = RUNS / f"{STEM}.inp"

LENGTH_X_MM = 20.0
LENGTH_Y_MM = 20.0
HEIGHT_MM = 80.0
MESH_SIZE_MM = 3.0
PRESSURE_MPA = 1.0
YOUNGS_MODULUS_MPA = 200_000.0
POISSON_RATIO = 0.30
REACTION_TOLERANCE_N = 1e-6
DISPLACEMENT_TOLERANCE_PERCENT = 15.0
STRESS_TOLERANCE_PERCENT = 15.0


def create_geometry() -> None:
    """Create the benchmark STEP block in millimetres."""
    STEP.parent.mkdir(parents=True, exist_ok=True)
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("uniaxial_compression_benchmark")
        gmsh.model.occ.addBox(
            0.0, 0.0, 0.0, LENGTH_X_MM, LENGTH_Y_MM, HEIGHT_MM
        )
        gmsh.model.occ.synchronize()
        gmsh.write(str(STEP))
    finally:
        gmsh.finalize()


def reported_reaction(dat_path: Path) -> np.ndarray:
    """Read CalculiX's support total-force vector from the DAT file."""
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
    RUNS.mkdir(parents=True, exist_ok=True)
    create_geometry()
    mesh_counts = mesh_step(STEP, MESH, MESH_SIZE_MM)
    print(
        f"Mesh: {mesh_counts['nodes']:,} nodes, "
        f"{mesh_counts['tetrahedra']:,} C3D4 tetrahedra"
    )
    print(
        f"Mesh quality: {mesh_counts['quality_status']} | "
        f"mean ratio min/mean: {mesh_counts['minimum_quality']:.5f} / "
        f"{mesh_counts['mean_quality']:.5f} | "
        f"below warning: {mesh_counts['below_warning_elements']:,} | "
        f"degenerate/inverted: {mesh_counts['degenerate_elements']}/"
        f"{mesh_counts['inverted_elements']}"
    )

    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]
    if not np.isclose(material.youngs_modulus_mpa, YOUNGS_MODULUS_MPA):
        raise ValueError("Benchmark Young's modulus differs from the selected material.")
    if not np.isclose(material.poisson_ratio, POISSON_RATIO):
        raise ValueError("Benchmark Poisson ratio differs from the selected material.")

    expected_area = LENGTH_X_MM * LENGTH_Y_MM
    expected_force_n = PRESSURE_MPA * expected_area
    expected_shortening_mm = PRESSURE_MPA * HEIGHT_MM / YOUNGS_MODULUS_MPA

    exported = export_calculix_inp(
        MESH,
        INPUT,
        material,
        supports=[FixedSupport(axis="z", position="min")],
        pressures=[
            SurfacePressure(axis="z", position="max", pressure_mpa=PRESSURE_MPA)
        ],
    )
    print(f"Exported compression case: {exported}")
    print("Running CalculiX...")
    run_calculix(INPUT)

    mesh = meshio.read(MESH)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    fields = parse_frd(RUNS / f"{STEM}.frd")
    displacement = fields["DISP"]
    stress = fields["STRESS"]
    expected_ids = np.arange(1, len(points) + 1)
    if not np.array_equal(displacement.node_ids, expected_ids):
        raise ValueError("Displacement FRD node IDs do not match mesh numbering.")
    if not np.array_equal(stress.node_ids, expected_ids):
        raise ValueError("Stress FRD node IDs do not match mesh numbering.")
    if not np.isfinite(displacement.values).all() or not np.isfinite(stress.values).all():
        raise ValueError("CalculiX returned non-finite displacement or stress values.")

    z = points[:, 2]
    tolerance = max(HEIGHT_MM * 1e-9, 1e-8)
    top_nodes = np.abs(z - HEIGHT_MM) <= tolerance
    core_nodes = (
        (points[:, 0] >= 5.0) & (points[:, 0] <= 15.0)
        & (points[:, 1] >= 5.0) & (points[:, 1] <= 15.0)
        & (z >= 20.0) & (z <= 60.0)
    )
    if not np.any(top_nodes) or int(core_nodes.sum()) < 10:
        raise ValueError("Mesh does not provide enough top or interior sampling nodes.")

    mean_top_uz = float(displacement.values[top_nodes, 2].mean())
    mean_core_szz = float(stress.values[core_nodes, 2].mean())
    displacement_error = (
        abs(abs(mean_top_uz) - expected_shortening_mm)
        / expected_shortening_mm * 100.0
    )
    stress_error = (
        abs(abs(mean_core_szz) - PRESSURE_MPA) / PRESSURE_MPA * 100.0
    )

    reaction = reported_reaction(RUNS / f"{STEM}.dat")
    applied_load = np.array([0.0, 0.0, -expected_force_n])
    imbalance = reaction + applied_load

    print()
    print("Uniaxial-compression benchmark (mm, N, MPa)")
    print(f"Block dimensions:                    {LENGTH_X_MM:g} x {LENGTH_Y_MM:g} x {HEIGHT_MM:g} mm")
    print(f"Top pressure area:                   {expected_area:.6f} mm^2")
    print(f"Applied pressure:                    {PRESSURE_MPA:.6f} MPa")
    print(f"Applied vertical force:              {applied_load[2]:+.9f} N")
    print(f"Analytical axial shortening:         {-expected_shortening_mm:.9g} mm")
    print(f"Mean top-face FEA Uz:                 {mean_top_uz:.9g} mm")
    print(f"Axial displacement error:            {displacement_error:.3f}%")
    print(f"Analytical axial stress:              {-PRESSURE_MPA:.6f} MPa")
    print(f"Mean interior FEA SZZ:                {mean_core_szz:.9g} MPa")
    print(f"Interior axial-stress error:          {stress_error:.3f}%")
    print(f"Bottom support reaction Z:            {reaction[2]:+.9f} N")
    print(f"Vertical force imbalance:             {imbalance[2]:.3e} N")
    print(f"Interior stress sample nodes:         {int(core_nodes.sum())}")

    if mean_top_uz >= 0:
        raise AssertionError("Compression should produce negative top-face Z displacement.")
    if mean_core_szz >= 0:
        raise AssertionError("Compression should produce negative interior SZZ stress.")
    if displacement_error > DISPLACEMENT_TOLERANCE_PERCENT:
        raise AssertionError(
            f"Axial displacement error {displacement_error:.2f}% exceeds "
            f"{DISPLACEMENT_TOLERANCE_PERCENT:.1f}%."
        )
    if stress_error > STRESS_TOLERANCE_PERCENT:
        raise AssertionError(
            f"Interior axial-stress error {stress_error:.2f}% exceeds "
            f"{STRESS_TOLERANCE_PERCENT:.1f}%."
        )
    if not np.allclose(imbalance, np.zeros(3), rtol=1e-7, atol=REACTION_TOLERANCE_N):
        raise AssertionError("Support reaction does not balance the applied pressure load.")

    print("\nPASS: compression displacement, interior stress, and force equilibrium checks passed.")


if __name__ == "__main__":
    main()

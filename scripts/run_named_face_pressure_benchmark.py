"""Solver-backed validation of pressure selected by persistent CAD face ID.

Creates a 20 x 20 x 80 mm STEP block, meshes it, selects the top CAD face
from the generated face manifest, and applies pressure through
NamedSurfacePressure. CalculiX results are checked against the analytical
uniaxial-compression solution and global force equilibrium.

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
from cadshiv.faces import face_manifest_path, load_face_manifest
from cadshiv.inp import FixedSupport, NamedSurfacePressure, export_calculix_inp
from cadshiv.mesh import mesh_step
from cadshiv.results import parse_frd, reconcile_support_reaction

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
STEP = ROOT / "assets" / "models" / "benchmark_named_pressure_block.step"
MESH = RUNS / "benchmark_named_pressure_3mm.msh"
STEM = "benchmark_named_pressure_01"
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
    """Create the compression-block STEP geometry in millimetres."""
    STEP.parent.mkdir(parents=True, exist_ok=True)
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("named_face_pressure_benchmark")
        gmsh.model.occ.addBox(
            0.0, 0.0, 0.0, LENGTH_X_MM, LENGTH_Y_MM, HEIGHT_MM
        )
        gmsh.model.occ.synchronize()
        gmsh.write(str(STEP))
    finally:
        gmsh.finalize()


def reported_reaction(dat_path: Path) -> np.ndarray:
    """Read CalculiX's support total-force vector from the DAT file."""
    if not dat_path.is_file():
        raise FileNotFoundError(dat_path)
    text = dat_path.read_text(errors="replace")
    match = re.search(
        r"total force \\(fx,fy,fz\\).*?\\n\\s*"
        r"([-+0-9.Ee]+)\\s+([-+0-9.Ee]+)\\s+([-+0-9.Ee]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        raise ValueError(f"Could not find support total-force vector in {dat_path}.")
    return np.array([float(value) for value in match.groups()], dtype=float)


def selected_face_resultant(
    mesh_path: Path, face_tag: int, support_nodes: set[int]
) -> tuple[float, np.ndarray, int]:
    """Integrate pressure over the selected CAD-tagged triangles."""
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    geometrical = mesh.cell_data.get("gmsh:geometrical")
    if geometrical is None or len(geometrical) != len(mesh.cells):
        raise ValueError("Mesh has no Gmsh geometric tags for CAD-face validation.")

    area = 0.0
    constrained_load = np.zeros(3, dtype=float)
    triangle_count = 0
    z_tolerance = max(HEIGHT_MM * 1e-9, 1e-8)

    for cell, tags in zip(mesh.cells, geometrical):
        if cell.type != "triangle":
            continue
        for triangle, tag in zip(cell.data, tags):
            if int(tag) != face_tag:
                continue
            coordinates = points[np.asarray(triangle, dtype=int)]
            if not np.all(np.abs(coordinates[:, 2] - HEIGHT_MM) <= z_tolerance):
                raise AssertionError("Selected CAD face is not the top z-max surface.")
            face_area = 0.5 * float(
                np.linalg.norm(
                    np.cross(
                        coordinates[1] - coordinates[0],
                        coordinates[2] - coordinates[0],
                    )
                )
            )
            if not np.isfinite(face_area) or face_area <= 0:
                raise ValueError("Selected CAD face contains a degenerate triangle.")
            area += face_area
            triangle_count += 1
            nodal_force = np.array(
                [0.0, 0.0, -PRESSURE_MPA * face_area / 3.0], dtype=float
            )
            for node in triangle:
                if int(node) in support_nodes:
                    constrained_load += nodal_force

    if triangle_count == 0:
        raise ValueError("Selected CAD face has no mapped surface triangles.")
    return area, constrained_load, triangle_count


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
        f"minimum/mean: {mesh_counts['minimum_quality']:.5f} / "
        f"{mesh_counts['mean_quality']:.5f}"
    )

    manifest = load_face_manifest(face_manifest_path(MESH))
    top_face = max(
        manifest["faces"], key=lambda face: float(face["centre_of_mass"][2])
    )
    if not np.isclose(
        float(top_face["area"]),
        LENGTH_X_MM * LENGTH_Y_MM,
        rtol=1e-8,
        atol=1e-8,
    ):
        raise AssertionError(
            "The highest CAD face is not the expected top face: "
            f"area={top_face['area']:.9g} mm^2."
        )

    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]
    if not np.isclose(material.youngs_modulus_mpa, YOUNGS_MODULUS_MPA):
        raise ValueError("Benchmark Young's modulus differs from the selected material.")
    if not np.isclose(material.poisson_ratio, POISSON_RATIO):
        raise ValueError("Benchmark Poisson ratio differs from the selected material.")

    exported = export_calculix_inp(
        MESH,
        INPUT,
        material,
        supports=[FixedSupport(axis="z", position="min")],
        pressures=[
            NamedSurfacePressure(
                face_ids=(str(top_face["face_id"]),),
                pressure_mpa=PRESSURE_MPA,
            )
        ],
    )
    print(
        "Selected CAD face: "
        f"{top_face['face_id']} | Gmsh entity {top_face['entity_tag']} | "
        f"manifest area {top_face['area']:.6f} mm^2"
    )
    print(f"Exported named-face pressure case: {exported}")

    mesh = meshio.read(MESH)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    z_tolerance = max(HEIGHT_MM * 1e-9, 1e-8)
    support_nodes = set(
        np.flatnonzero(np.abs(points[:, 2]) <= z_tolerance).tolist()
    )
    area, constrained_load, triangle_count = selected_face_resultant(
        MESH, int(top_face["entity_tag"]), support_nodes
    )
    expected_area = LENGTH_X_MM * LENGTH_Y_MM
    expected_force_z = -PRESSURE_MPA * expected_area
    integrated_force_z = -PRESSURE_MPA * area

    if not np.isclose(area, expected_area, rtol=1e-8, atol=1e-8):
        raise AssertionError(
            f"Mapped CAD-face triangle area {area:.9g} mm^2 "
            f"does not match expected {expected_area:.9g} mm^2."
        )
    if not np.isclose(
        integrated_force_z, expected_force_z, rtol=1e-10, atol=1e-9
    ):
        raise AssertionError("Integrated named-face pressure does not match pressure × area.")
    if exported["pressured_faces"] != triangle_count:
        raise AssertionError(
            "Exporter pressure-facet count does not match the selected CAD-face triangles."
        )

    expected_shortening = PRESSURE_MPA * HEIGHT_MM / YOUNGS_MODULUS_MPA
    expected_force = PRESSURE_MPA * expected_area

    print("Running CalculiX...")
    run_calculix(INPUT)

    fields = parse_frd(RUNS / f"{STEM}.frd")
    displacement = fields.get("DISP")
    stress = fields.get("STRESS")
    if displacement is None or stress is None:
        raise ValueError("CalculiX FRD output must contain DISP and STRESS fields.")
    expected_ids = np.arange(1, len(points) + 1)
    if not np.array_equal(displacement.node_ids, expected_ids):
        raise ValueError("Displacement FRD node IDs do not match mesh numbering.")
    if not np.array_equal(stress.node_ids, expected_ids):
        raise ValueError("Stress FRD node IDs do not match mesh numbering.")
    if not np.isfinite(displacement.values).all() or not np.isfinite(stress.values).all():
        raise ValueError("CalculiX returned non-finite displacement or stress values.")

    z = points[:, 2]
    top_nodes = np.abs(z - HEIGHT_MM) <= z_tolerance
    core_nodes = (
        (points[:, 0] >= 5.0)
        & (points[:, 0] <= 15.0)
        & (points[:, 1] >= 5.0)
        & (points[:, 1] <= 15.0)
        & (z >= 20.0)
        & (z <= 60.0)
    )
    if not np.any(top_nodes) or int(core_nodes.sum()) < 10:
        raise ValueError("Mesh does not provide enough top or interior sampling nodes.")

    mean_top_uz = float(displacement.values[top_nodes, 2].mean())
    mean_core_szz = float(stress.values[core_nodes, 2].mean())
    displacement_error = (
        abs(abs(mean_top_uz) - expected_shortening) / expected_shortening * 100.0
    )
    stress_error = (
        abs(abs(mean_core_szz) - PRESSURE_MPA) / PRESSURE_MPA * 100.0
    )

    reported = reported_reaction(RUNS / f"{STEM}.dat")
    complete_reaction = reconcile_support_reaction(reported, constrained_load)
    applied_load = np.array([0.0, 0.0, expected_force_z], dtype=float)
    imbalance = complete_reaction + applied_load

    print()
    print("Named CAD-face pressure benchmark (mm, N, MPa)")
    print(f"Selected top-face area:               {area:.9f} mm^2")
    print(f"Selected surface triangles:           {triangle_count}")
    print(f"Applied pressure:                     {PRESSURE_MPA:.6f} MPa")
    print(f"Integrated applied force Z:           {integrated_force_z:+.9f} N")
    print(f"Load on constrained support nodes Z:  {constrained_load[2]:+.9f} N")
    print(f"Reported support reaction Z:          {reported[2]:+.9f} N")
    print(f"Reconciled support reaction Z:        {complete_reaction[2]:+.9f} N")
    print(f"Vertical force imbalance:             {imbalance[2]:.3e} N")
    print(f"Analytical axial shortening:           {-expected_shortening:.9g} mm")
    print(f"Mean top-face FEA Uz:                  {mean_top_uz:.9g} mm")
    print(f"Axial displacement error:              {displacement_error:.3f}%")
    print(f"Analytical interior axial stress:      {-PRESSURE_MPA:.6f} MPa")
    print(f"Mean interior FEA SZZ:                 {mean_core_szz:.9g} MPa")
    print(f"Interior axial-stress error:           {stress_error:.3f}%")

    if mean_top_uz >= 0:
        raise AssertionError("Top-face pressure should produce negative Z displacement.")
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
    if not np.allclose(
        imbalance, np.zeros(3), rtol=1e-7, atol=REACTION_TOLERANCE_N
    ):
        raise AssertionError("Reconciled support reaction does not balance named-face pressure.")

    print(
        "\nPASS: CAD face selection, pressure resultant, displacement, "
        "interior stress, and force equilibrium checks passed."
    )


if __name__ == "__main__":
    main()

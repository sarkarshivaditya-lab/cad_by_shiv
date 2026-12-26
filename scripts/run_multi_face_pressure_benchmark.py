"""Solver-backed benchmark for pressure on multiple named CAD faces.

Applies inward pressure to the top and +X faces of a rectangular block.
Checks per-face mapped area, the vector pressure resultant, displacement
directions, and reconciled support-reaction equilibrium.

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
STEP = ROOT / "assets" / "models" / "benchmark_multi_face_pressure_block.step"
MESH = RUNS / "benchmark_multi_face_pressure_3mm.msh"
STEM = "benchmark_multi_face_pressure_01"
INPUT = RUNS / f"{STEM}.inp"

LENGTH_X_MM = 20.0
LENGTH_Y_MM = 20.0
HEIGHT_MM = 80.0
MESH_SIZE_MM = 3.0
PRESSURE_MPA = 1.0
REACTION_TOLERANCE_N = 1e-6


def create_geometry() -> None:
    """Create the rectangular STEP block in millimetres."""
    STEP.parent.mkdir(parents=True, exist_ok=True)
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("multi_face_pressure_benchmark")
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
        r"total force \(fx,fy,fz\).*?\n\s*"
        r"([-+0-9.Ee]+)\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not match:
        raise ValueError(f"Could not find support total-force vector in {dat_path}.")
    return np.array([float(value) for value in match.groups()], dtype=float)


def integrate_named_faces(
    mesh_path: Path,
    face_tags: dict[str, int],
    points: np.ndarray,
    support_nodes: set[int],
) -> tuple[dict[str, float], np.ndarray, np.ndarray, int]:
    """Integrate inward pressure vectors over tagged triangles."""
    mesh = meshio.read(mesh_path)
    geometrical = mesh.cell_data.get("gmsh:geometrical")
    if geometrical is None or len(geometrical) != len(mesh.cells):
        raise ValueError("Mesh has no Gmsh geometric tags for CAD-face validation.")

    tag_to_id = {tag: face_id for face_id, tag in face_tags.items()}
    areas = {face_id: 0.0 for face_id in face_tags}
    resultant = np.zeros(3, dtype=float)
    constrained_load = np.zeros(3, dtype=float)
    model_centre = np.array(
        [LENGTH_X_MM / 2, LENGTH_Y_MM / 2, HEIGHT_MM / 2], dtype=float
    )
    triangle_count = 0

    for cell, tags in zip(mesh.cells, geometrical):
        if cell.type != "triangle":
            continue
        for triangle, raw_tag in zip(cell.data, tags):
            face_id = tag_to_id.get(int(raw_tag))
            if face_id is None:
                continue
            coordinates = points[np.asarray(triangle, dtype=int)]
            cross = np.cross(
                coordinates[1] - coordinates[0],
                coordinates[2] - coordinates[0],
            )
            magnitude = float(np.linalg.norm(cross))
            area = magnitude / 2.0
            if not np.isfinite(area) or area <= 0:
                raise ValueError("Selected CAD face contains a degenerate triangle.")
            outward = cross / magnitude
            triangle_centre = coordinates.mean(axis=0)
            if float(np.dot(outward, triangle_centre - model_centre)) < 0:
                outward = -outward
            inward_force = -PRESSURE_MPA * area * outward
            areas[face_id] += area
            resultant += inward_force
            triangle_count += 1
            for node in triangle:
                if int(node) in support_nodes:
                    constrained_load += inward_force / 3.0

    if triangle_count == 0 or any(area <= 0 for area in areas.values()):
        raise ValueError("One or more selected CAD faces have no mapped surface triangles.")
    return areas, resultant, constrained_load, triangle_count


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
    xmax_face = max(
        manifest["faces"], key=lambda face: float(face["centre_of_mass"][0])
    )
    selected = (str(top_face["face_id"]), str(xmax_face["face_id"]))
    if len(set(selected)) != 2:
        raise AssertionError("Benchmark must select two distinct CAD faces.")

    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]
    face_tags = {
        selected[0]: int(top_face["entity_tag"]),
        selected[1]: int(xmax_face["entity_tag"]),
    }
    exported = export_calculix_inp(
        MESH,
        INPUT,
        material,
        supports=[
            FixedSupport(axis="x", position="min"),
            FixedSupport(axis="z", position="min"),
        ],
        pressures=[NamedSurfacePressure(selected, PRESSURE_MPA)],
    )
    print(f"Selected top CAD face: {selected[0]} (entity {face_tags[selected[0]]})")
    print(f"Selected +X CAD face:  {selected[1]} (entity {face_tags[selected[1]]})")
    print(f"Exported pressure facets: {exported['pressured_faces']}")

    mesh = meshio.read(MESH)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    x_tolerance = max(LENGTH_X_MM * 1e-9, 1e-8)
    z_tolerance = max(HEIGHT_MM * 1e-9, 1e-8)
    support_nodes = set(
        np.flatnonzero(
            (np.abs(points[:, 0]) <= x_tolerance)
            | (np.abs(points[:, 2]) <= z_tolerance)
        ).tolist()
    )
    areas, applied_resultant, constrained_load, triangle_count = integrate_named_faces(
        MESH, face_tags, points, support_nodes
    )
    expected_areas = {
        selected[0]: LENGTH_X_MM * LENGTH_Y_MM,
        selected[1]: LENGTH_Y_MM * HEIGHT_MM,
    }
    for face_id, area in areas.items():
        expected_area = expected_areas[face_id]
        if not np.isclose(area, expected_area, rtol=1e-8, atol=1e-8):
            raise AssertionError(
                f"Selected face {face_id} area {area:.9g} mm^2 "
                f"does not match {expected_area:.9g} mm^2."
            )
    expected_resultant = np.array(
        [
            -PRESSURE_MPA * expected_areas[selected[1]],
            0.0,
            -PRESSURE_MPA * expected_areas[selected[0]],
        ],
        dtype=float,
    )
    if not np.allclose(
        applied_resultant, expected_resultant, rtol=1e-9, atol=1e-8
    ):
        raise AssertionError(
            f"Integrated pressure resultant {applied_resultant} does not match "
            f"expected {expected_resultant} N."
        )
    if exported["pressured_faces"] != triangle_count:
        raise AssertionError("Exporter facet count differs from selected CAD triangles.")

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

    x_tolerance = max(LENGTH_X_MM * 1e-9, 1e-8)
    top_nodes = np.abs(points[:, 2] - HEIGHT_MM) <= z_tolerance
    xmax_nodes = np.abs(points[:, 0] - LENGTH_X_MM) <= x_tolerance
    mean_top_uz = float(displacement.values[top_nodes, 2].mean())
    mean_xmax_ux = float(displacement.values[xmax_nodes, 0].mean())
    if mean_top_uz >= 0 or mean_xmax_ux >= 0:
        raise AssertionError(
            "Inward top and +X pressure must produce negative mean Uz and Ux."
        )

    reported = reported_reaction(RUNS / f"{STEM}.dat")
    complete_reaction = reconcile_support_reaction(reported, constrained_load)
    imbalance = complete_reaction + applied_resultant

    print()
    print("Multi-face named CAD pressure benchmark (mm, N, MPa)")
    print(f"Top-face area:                         {areas[selected[0]]:.9f} mm^2")
    print(f"+X-face area:                          {areas[selected[1]]:.9f} mm^2")
    print(f"Selected surface triangles:            {triangle_count}")
    print(
        "Integrated applied force:             "
        f"({applied_resultant[0]:+.9f}, {applied_resultant[1]:+.9f}, "
        f"{applied_resultant[2]:+.9f}) N"
    )
    print(
        "Constrained-node pressure force:       "
        f"({constrained_load[0]:+.9f}, {constrained_load[1]:+.9f}, "
        f"{constrained_load[2]:+.9f}) N"
    )
    print(
        "Reconciled support reaction:           "
        f"({complete_reaction[0]:+.9f}, {complete_reaction[1]:+.9f}, "
        f"{complete_reaction[2]:+.9f}) N"
    )
    print(
        "Force imbalance:                       "
        f"({imbalance[0]:+.3e}, {imbalance[1]:+.3e}, "
        f"{imbalance[2]:+.3e}) N"
    )
    print(f"Mean top-face FEA Uz:                   {mean_top_uz:.9g} mm")
    print(f"Mean +X-face FEA Ux:                    {mean_xmax_ux:.9g} mm")

    reaction_error = float(np.linalg.norm(imbalance))
    reaction_scale = float(np.linalg.norm(applied_resultant))
    reaction_tolerance = max(REACTION_TOLERANCE_N, 1e-7 * reaction_scale)
    if reaction_error > reaction_tolerance:
        raise AssertionError(
            "Reconciled support reaction does not balance multi-face pressure: "
            f"error {reaction_error:.6g} N exceeds tolerance "
            f"{reaction_tolerance:.6g} N."
        )
    print(
        "\nPASS: multi-face CAD selection, pressure resultants, displacement "
        "directions, and 3D force equilibrium passed."
    )


if __name__ == "__main__":
    main()

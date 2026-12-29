"""Run the controlled SHIV ENGINE axial-bar solver benchmark.

Geometry: 200 x 10 x 10 mm rectangular bar, loaded in axial compression.
Units: mm, N, MPa. Elements: first-order C3D4 tetrahedra.
This is a diagnostic solver-comparison benchmark, not certification.
"""
from __future__ import annotations

import hashlib
import json
import itertools
from collections import Counter
import re
import subprocess
import time
from pathlib import Path

import gmsh
import meshio
import numpy as np

from cadshiv.calculix import find_calculix, run_calculix
from cadshiv.config import load_materials
from cadshiv.inp import FixedSupport, SurfacePressure, export_calculix_inp
from cadshiv.mesh_quality import assess_tetrahedral_mesh
from cadshiv.results import parse_frd

ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "runs" / "shiv_engine_axial_bar"

LENGTH_MM = 200.0
WIDTH_MM = 10.0
HEIGHT_MM = 10.0
YOUNGS_MODULUS_MPA = 200_000.0
POISSON_RATIO = 0.30
PRESSURE_MPA = 10.0
MESH_SIZES_MM = (5.0, 2.5, 1.25)
REACTION_TOLERANCE_N = 0.5
DISPLACEMENT_TOLERANCE_PERCENT = 5.0
STRESS_TOLERANCE_PERCENT = 5.0


def _face_entities(axis: int, coordinate: float) -> list[int]:
    """Find planar OCC faces whose bounding box lies on one coordinate plane."""
    selected = []
    tolerance = 1e-6
    for dim, tag in gmsh.model.getEntities(2):
        bounds = gmsh.model.getBoundingBox(dim, tag)
        if abs(bounds[axis] - coordinate) <= tolerance and abs(
            bounds[axis + 3] - coordinate
        ) <= tolerance:
            selected.append(tag)
    return selected


def create_mesh(element_size_mm: float, mesh_path: Path) -> dict[str, object]:
    """Generate one MSH 2.2 mesh with named volume and end-face physical groups."""
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.option.setNumber("Mesh.MeshSizeMin", element_size_mm)
        gmsh.option.setNumber("Mesh.MeshSizeMax", element_size_mm)
        gmsh.model.add("shiv_engine_axial_bar")
        gmsh.model.occ.addBox(0.0, 0.0, 0.0, LENGTH_MM, WIDTH_MM, HEIGHT_MM)
        gmsh.model.occ.synchronize()

        volumes = [tag for _, tag in gmsh.model.getEntities(3)]
        fixed_faces = _face_entities(0, 0.0)
        loaded_faces = _face_entities(0, LENGTH_MM)
        if len(volumes) != 1 or len(fixed_faces) != 1 or len(loaded_faces) != 1:
            raise RuntimeError(
                "Expected one solid volume and one planar face at each X end."
            )

        for dim, entities, name in (
            (3, volumes, "BAR_VOLUME"),
            (2, fixed_faces, "FIXED_X_MIN"),
            (2, loaded_faces, "LOAD_X_MAX"),
        ):
            group = gmsh.model.addPhysicalGroup(dim, entities)
            gmsh.model.setPhysicalName(dim, group, name)

        gmsh.model.mesh.generate(3)
        gmsh.write(str(mesh_path))
    finally:
        gmsh.finalize()

    mesh = meshio.read(mesh_path)
    tetra_blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not tetra_blocks:
        raise RuntimeError(f"No first-order tetrahedra found in {mesh_path}.")
    tetrahedra = np.vstack(tetra_blocks)
    quality = assess_tetrahedral_mesh(mesh.points[:, :3], tetrahedra)
    if quality["status"] == "fail":
        raise RuntimeError(f"Mesh quality failed: {quality}")
    physical = mesh.cell_data.get("gmsh:physical")
    if physical is None or len(physical) != len(mesh.cells):
        raise RuntimeError("MSH file did not retain Gmsh physical-group tags.")
    expected_groups = {
        "BAR_VOLUME": (3, "tetra"),
        "FIXED_X_MIN": (2, "triangle"),
        "LOAD_X_MAX": (2, "triangle"),
    }
    for name, (dimension, cell_type) in expected_groups.items():
        group = mesh.field_data.get(name)
        if group is None or int(group[1]) != dimension:
            raise RuntimeError(f"Missing or incorrectly dimensioned physical group {name}.")
        tag = int(group[0])
        found = any(
            cell.type == cell_type and np.any(np.asarray(block) == tag)
            for cell, block in zip(mesh.cells, physical)
        )
        if not found:
            raise RuntimeError(f"Physical group {name} has no corresponding {cell_type} elements.")

    return {
        "nodes": int(len(mesh.points)),
        "tetrahedra": int(len(tetrahedra)),
        "quality": quality,
        "physical_groups": sorted(expected_groups),
        "mesh_sha256": hashlib.sha256(mesh_path.read_bytes()).hexdigest(),
    }


def _loaded_face_area(points: np.ndarray, tetrahedra: np.ndarray) -> float:
    """Integrate the triangulated exterior area on the loaded X-max plane."""
    owners: Counter[tuple[int, int, int]] = Counter()
    for tetra in tetrahedra:
        for face in itertools.combinations((int(node) for node in tetra), 3):
            owners[tuple(sorted(face))] += 1
    x_tolerance = max(LENGTH_MM * 1e-9, 1e-8)
    area = 0.0
    for face, count in owners.items():
        if count != 1 or not np.all(np.abs(points[list(face), 0] - LENGTH_MM) <= x_tolerance):
            continue
        a, b, c = points[list(face)]
        area += 0.5 * float(np.linalg.norm(np.cross(b - a, c - a)))
    return area


def _reported_reaction(dat_path: Path) -> np.ndarray:
    """Read CalculiX TOTALS=ONLY support force vector from the DAT file."""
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


def run_case(element_size_mm: float, material, solver_version: str) -> dict[str, object]:
    """Generate, solve and evaluate one mesh-refinement level."""
    stem = f"axial_bar_{element_size_mm:g}mm".replace(".", "p")
    mesh_path = RUN_DIR / f"{stem}.msh"
    input_path = RUN_DIR / f"{stem}.inp"
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    mesh_info = create_mesh(element_size_mm, mesh_path)
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    tetrahedra = np.vstack([
        np.asarray(cell.data, dtype=int)
        for cell in mesh.cells if cell.type == "tetra"
    ])
    loaded_area = _loaded_face_area(points, tetrahedra)
    expected_area = WIDTH_MM * HEIGHT_MM
    if not np.isclose(loaded_area, expected_area, rtol=1e-9, atol=1e-8):
        raise RuntimeError(
            f"Loaded mesh area {loaded_area:.9g} mm^2 differs from "
            f"the analytical {expected_area:.9g} mm^2."
        )
    exported = export_calculix_inp(
        mesh_path,
        input_path,
        material,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[
            SurfacePressure(axis="x", position="max", pressure_mpa=PRESSURE_MPA)
        ],
    )
    if exported["pressured_faces"] <= 0:
        raise RuntimeError("CalculiX exporter selected no loaded-end boundary facets.")

    started = time.perf_counter()
    run_calculix(input_path)
    runtime_seconds = time.perf_counter() - started

    frd_path = RUN_DIR / f"{stem}.frd"
    dat_path = RUN_DIR / f"{stem}.dat"
    fields = parse_frd(frd_path)
    displacement = fields.get("DISP")
    stress = fields.get("STRESS")
    if displacement is None or stress is None:
        raise ValueError("CalculiX output must contain DISP and STRESS fields.")
    expected_ids = np.arange(1, len(points) + 1)
    if not np.array_equal(displacement.node_ids, expected_ids):
        raise ValueError("FRD displacement node IDs do not match mesh numbering.")
    if not np.array_equal(stress.node_ids, expected_ids):
        raise ValueError("FRD stress node IDs do not match mesh numbering.")
    if displacement.values.shape[1] < 3 or stress.values.shape[1] < 1:
        raise ValueError("FRD fields do not contain the required displacement/stress components.")
    if not np.isfinite(displacement.values).all() or not np.isfinite(stress.values).all():
        raise ValueError("CalculiX returned non-finite result values.")

    x = points[:, 0]
    x_tolerance = max(LENGTH_MM * 1e-9, 1e-8)
    loaded_nodes = np.abs(x - LENGTH_MM) <= x_tolerance
    gauge_nodes = (x >= 0.25 * LENGTH_MM) & (x <= 0.75 * LENGTH_MM)
    if not np.any(loaded_nodes) or int(gauge_nodes.sum()) < 10:
        raise ValueError("Mesh does not provide enough loaded-face or gauge nodes.")

    mean_loaded_ux = float(displacement.values[loaded_nodes, 0].mean())
    mean_gauge_sxx = float(stress.values[gauge_nodes, 0].mean())
    expected_force = PRESSURE_MPA * WIDTH_MM * HEIGHT_MM
    expected_shortening = PRESSURE_MPA * LENGTH_MM / YOUNGS_MODULUS_MPA
    displacement_error = (
        abs(abs(mean_loaded_ux) - expected_shortening) / expected_shortening * 100.0
    )
    stress_error = (
        abs(abs(mean_gauge_sxx) - PRESSURE_MPA) / PRESSURE_MPA * 100.0
    )

    reaction = _reported_reaction(dat_path)
    applied_load = np.array([-expected_force, 0.0, 0.0])
    imbalance = reaction + applied_load
    imbalance_norm = float(np.linalg.norm(imbalance))
    if mean_loaded_ux >= 0 or mean_gauge_sxx >= 0:
        raise AssertionError("Compression should produce negative X displacement and SXX.")

    result = {
        "mesh_size_mm": element_size_mm,
        "nodes": mesh_info["nodes"],
        "tetrahedra": mesh_info["tetrahedra"],
        "mesh_sha256": mesh_info["mesh_sha256"],
        "mesh_quality": mesh_info["quality"],
        "physical_groups": mesh_info["physical_groups"],
        "pressure_faces": exported["pressured_faces"],
        "loaded_face_area_mm2": loaded_area,
        "applied_force_n": expected_force,
        "analytical_shortening_mm": -expected_shortening,
        "mean_loaded_face_ux_mm": mean_loaded_ux,
        "displacement_error_percent": displacement_error,
        "analytical_gauge_sxx_mpa": -PRESSURE_MPA,
        "mean_gauge_sxx_mpa": mean_gauge_sxx,
        "stress_error_percent": stress_error,
        "support_reaction_n": reaction.tolist(),
        "force_imbalance_n": imbalance_norm,
        "solver_runtime_seconds": runtime_seconds,
        "solver_version": solver_version,
    }
    print(
        f"{element_size_mm:5.2f} mm | {mesh_info['nodes']:7,d} nodes | "
        f"{mesh_info['tetrahedra']:7,d} C3D4 | "
        f"Ux={mean_loaded_ux:+.8g} mm ({displacement_error:.3f}% err) | "
        f"Sxx={mean_gauge_sxx:+.8g} MPa ({stress_error:.3f}% err) | "
        f"|R+F|={imbalance_norm:.3e} N | {runtime_seconds:.2f} s"
    )
    quality = mesh_info["quality"]
    print(
        f"  mesh quality: {quality['status']} | "
        f"mean ratio min/mean={quality['minimum_quality']:.5f}/"
        f"{quality['mean_quality']:.5f} | "
        f"below warning={quality['below_warning_elements']} | "
        f"degenerate/inverted={quality['degenerate_elements']}/"
        f"{quality['inverted_elements']} | "
        f"loaded area={loaded_area:.6f} mm^2 | "
        f"pressure facets={exported['pressured_faces']}"
    )
    return result


def main() -> None:
    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]
    if not np.isclose(material.youngs_modulus_mpa, YOUNGS_MODULUS_MPA):
        raise ValueError("Selected material Young's modulus does not match benchmark.")
    if not np.isclose(material.poisson_ratio, POISSON_RATIO):
        raise ValueError("Selected material Poisson ratio does not match benchmark.")

    executable = find_calculix()
    if executable is None:
        raise RuntimeError("CalculiX 'ccx' was not found on PATH.")
    version_result = subprocess.run(
        [executable, "-v"], capture_output=True, text=True, check=False
    )
    solver_version = (version_result.stdout + version_result.stderr).strip()
    if not solver_version:
        solver_version = f"version command returned {version_result.returncode}"

    print(f"SHIV ENGINE axial-bar benchmark | mm, N, MPa | C3D4 | {solver_version}")
    print(
        f"Geometry: {LENGTH_MM:g} x {WIDTH_MM:g} x {HEIGHT_MM:g} mm | "
        f"E={YOUNGS_MODULUS_MPA:g} MPa | nu={POISSON_RATIO:g} | "
        f"pressure={PRESSURE_MPA:g} MPa"
    )
    print(
        f"Analytical axial shortening: "
        f"{PRESSURE_MPA * LENGTH_MM / YOUNGS_MODULUS_MPA:.8g} mm | "
        f"Applied force: {PRESSURE_MPA * WIDTH_MM * HEIGHT_MM:.6g} N"
    )
    print("\nMesh | Nodes | Elements | Mean loaded-face Ux | Gauge Sxx | Equilibrium | Time")
    results = [run_case(size, material, solver_version) for size in MESH_SIZES_MM]

    fine = results[-1]
    if fine["displacement_error_percent"] > DISPLACEMENT_TOLERANCE_PERCENT:
        print(
            "WARNING: fine-mesh loaded-face displacement differs from the "
            f"1D reference by more than {DISPLACEMENT_TOLERANCE_PERCENT:.1f}%. "
            "Review end-constraint effects before changing the model."
        )
    if fine["stress_error_percent"] > STRESS_TOLERANCE_PERCENT:
        print(
            "WARNING: fine-mesh central-gauge SXX differs from the nominal "
            f"uniaxial stress by more than {STRESS_TOLERANCE_PERCENT:.1f}%."
        )
    if fine["force_imbalance_n"] > REACTION_TOLERANCE_N:
        raise AssertionError(
            f"Fine-mesh force imbalance {fine['force_imbalance_n']:.6g} N "
            f"exceeds {REACTION_TOLERANCE_N:.6g} N."
        )

    output = {
        "benchmark": "SHIV ENGINE axial compression bar",
        "units": "mm, N, MPa",
        "element_type": "C3D4",
        "material": {
            "name": material.name,
            "youngs_modulus_mpa": material.youngs_modulus_mpa,
            "poisson_ratio": material.poisson_ratio,
        },
        "geometry_mm": {
            "length_x": LENGTH_MM,
            "width_y": WIDTH_MM,
            "height_z": HEIGHT_MM,
        },
        "pressure_mpa": PRESSURE_MPA,
        "results": results,
        "acceptance": {
            "fine_mesh_displacement_reference_percent": DISPLACEMENT_TOLERANCE_PERCENT,
            "fine_mesh_stress_reference_percent": STRESS_TOLERANCE_PERCENT,
            "force_imbalance_n": REACTION_TOLERANCE_N,
            "note": "Displacement/stress thresholds are diagnostic; inspect end effects and mesh trend.",
        },
    }
    result_path = RUN_DIR / "calculix_baseline.json"
    result_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved machine-readable results: {result_path}")
    print(
        "\nInterpretation: compare mesh-refinement trends and equilibrium first. "
        "The 1D displacement reference is idealised; the fully fixed end can "
        "create a 3D end-effect region."
    )


if __name__ == "__main__":
    main()

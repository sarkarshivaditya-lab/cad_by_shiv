"""Solver-backed static analysis workflow for named CAD-face loads."""
from __future__ import annotations

import math
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import meshio
import numpy as np

from cadshiv.calculix import run_calculix
from cadshiv.config import Material
from cadshiv.faces import (
    face_manifest_path,
    load_face_manifest,
    selected_surface_tags,
    sha256_file,
)
from cadshiv.inp import (
    NamedFixedSupport,
    NamedSurfacePressure,
    _cad_face_support_nodes,
    export_calculix_inp,
)
from cadshiv.results import max_displacement, parse_frd, reconcile_support_reaction


@dataclass(frozen=True)
class StaticAnalysisSummary:
    deck_path: Path
    frd_path: Path
    node_count: int
    element_count: int
    support_node_count: int
    pressure_facet_count: int
    pressure_area: float
    applied_force_n: tuple[float, float, float]
    support_reaction_n: tuple[float, float, float]
    force_imbalance_n: tuple[float, float, float]
    force_imbalance_norm_n: float
    max_displacement: float
    max_von_mises_stress_mpa: float | None
    p95_von_mises_stress_mpa: float | None
    p99_von_mises_stress_mpa: float | None
    peak_stress_node_id: int | None
    peak_stress_xyz: tuple[float, float, float] | None
    stress_hotspots: tuple[tuple[int, float, float, float, float], ...]
    max_stress_outside_peak_radius_mpa: float | None
    p99_stress_outside_peak_radius_mpa: float | None


def parse_support_total_force(dat_path: str | Path) -> np.ndarray:
    """Read the support total-force vector printed by CalculiX in its DAT file."""
    source = Path(dat_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    text = source.read_text(errors="replace")
    matches = re.findall(
        r"total force \(fx,fy,fz\).*?\n\s*"
        r"([-+0-9.Ee]+)\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if not matches:
        raise ValueError(f"Could not find support total-force vector in {source}.")
    vector = np.asarray([float(value) for value in matches[-1]], dtype=float)
    if vector.shape != (3,) or not np.isfinite(vector).all():
        raise ValueError(f"Support total-force vector in {source} is not finite.")
    return vector


def _named_pressure_accounting(
    mesh_path: Path,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
) -> tuple[float, np.ndarray, np.ndarray, int]:
    """Integrate named CAD-face pressure and its share on constrained nodes."""
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    tetra_blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not tetra_blocks:
        raise ValueError("Analysis mesh contains no linear tetrahedra.")
    tetrahedra = np.vstack(tetra_blocks)

    manifest = load_face_manifest(face_manifest_path(mesh_path))
    if manifest.get("mesh_sha256") != sha256_file(mesh_path):
        raise ValueError("CAD face manifest is stale: its mesh hash does not match.")
    selected_tags = selected_surface_tags(manifest, tuple(pressure_face_ids))
    geometric_data = mesh.cell_data.get("gmsh:geometrical")
    if geometric_data is None or len(geometric_data) != len(mesh.cells):
        raise ValueError("Mesh has no Gmsh geometric tags for named pressure integration.")

    selected_triangles: set[tuple[int, int, int]] = set()
    for cell, tags in zip(mesh.cells, geometric_data):
        if cell.type == "triangle":
            for triangle, tag in zip(cell.data, tags):
                if int(tag) in selected_tags:
                    selected_triangles.add(tuple(sorted(int(node) for node in triangle)))
    if not selected_triangles:
        raise ValueError("Selected CAD pressure faces contain no surface triangles.")

    local_faces = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))
    owners: dict[tuple[int, int, int], list[tuple[int, int]]] = {}
    for element_index, tetra in enumerate(tetrahedra):
        for face_number, local in enumerate(local_faces):
            key = tuple(sorted(int(tetra[index]) for index in local))
            owners.setdefault(key, []).append((element_index, face_number))

    support_nodes = set(
        _cad_face_support_nodes(mesh_path, mesh, tetrahedra, tuple(support_face_ids)).tolist()
    )
    total_force = np.zeros(3, dtype=float)
    constrained_force = np.zeros(3, dtype=float)
    area_total = 0.0
    for triangle in selected_triangles:
        adjacent = owners.get(triangle, [])
        if len(adjacent) != 1:
            raise ValueError("Selected CAD pressure triangle is not an exterior C3D4 facet.")
        element_index, face_number = adjacent[0]
        face_nodes = tetrahedra[element_index, list(local_faces[face_number])]
        opposite = next(
            int(node) for node in tetrahedra[element_index] if int(node) not in triangle
        )
        a, b, c = points[list(triangle)]
        area_vector = np.cross(b - a, c - a)
        double_area = float(np.linalg.norm(area_vector))
        if not math.isfinite(double_area) or double_area <= 0:
            raise ValueError("Selected CAD pressure surface contains a degenerate triangle.")
        if float(np.dot(area_vector, points[opposite] - a)) > 0:
            area_vector = -area_vector
        face_area = 0.5 * double_area
        inward_force = -pressure_mpa * (area_vector / double_area) * face_area
        nodal_force = inward_force / 3.0
        area_total += face_area
        total_force += inward_force
        for node in face_nodes:
            if int(node) + 1 in support_nodes:
                constrained_force += nodal_force

    return area_total, total_force, constrained_force, len(selected_triangles)


def run_named_face_static_analysis(
    mesh_path: str | Path,
    manifest_path: str | Path,
    output_dir: str | Path,
    material: Material,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
    timeout_seconds: int = 900,
) -> StaticAnalysisSummary:
    """Export, solve, parse and check force equilibrium for a named-face case."""
    mesh = Path(mesh_path).resolve()
    manifest = Path(manifest_path).resolve()
    destination = Path(output_dir).resolve()
    if not mesh.is_file() or not manifest.is_file():
        raise FileNotFoundError("Mesh and CAD-face manifest must both exist.")
    if not support_face_ids or not pressure_face_ids:
        raise ValueError("At least one support face and one pressure face are required.")
    if not math.isfinite(pressure_mpa) or pressure_mpa <= 0:
        raise ValueError("Pressure must be finite and positive in MPa.")
    if len(set(support_face_ids)) != len(support_face_ids):
        raise ValueError("Support face IDs must be unique.")
    if len(set(pressure_face_ids)) != len(pressure_face_ids):
        raise ValueError("Pressure face IDs must be unique.")

    destination.mkdir(parents=True, exist_ok=True)
    working_mesh = destination / "component.msh"
    working_manifest = destination / "component.faces.json"
    deck = destination / "component.inp"
    if mesh != working_mesh.resolve():
        shutil.copy2(mesh, working_mesh)
    if manifest != working_manifest.resolve():
        shutil.copy2(manifest, working_manifest)

    area, applied_force, constrained_load, pressure_facets = _named_pressure_accounting(
        working_mesh, support_face_ids, pressure_face_ids, pressure_mpa
    )
    exported = export_calculix_inp(
        working_mesh,
        deck,
        material,
        supports=[NamedFixedSupport(tuple(support_face_ids))],
        pressures=[NamedSurfacePressure(tuple(pressure_face_ids), pressure_mpa)],
    )
    run_calculix(deck, timeout_seconds=timeout_seconds)
    frd = destination / "component.frd"
    dat = destination / "component.dat"
    fields = parse_frd(frd)
    displacement = fields.get("DISP")
    if displacement is None or not np.isfinite(displacement.values).all():
        raise ValueError("CalculiX FRD output has no finite DISP field.")

    reported_reaction = parse_support_total_force(dat)
    complete_reaction = reconcile_support_reaction(reported_reaction, constrained_load)
    imbalance = complete_reaction + applied_force
    imbalance_norm = float(np.linalg.norm(imbalance))
    equilibrium_tolerance = max(1e-6, float(np.linalg.norm(applied_force)) * 1e-5)
    if imbalance_norm > equilibrium_tolerance:
        raise ValueError(
            f"Force equilibrium failed: imbalance {imbalance_norm:.6g} N exceeds "
            f"the {equilibrium_tolerance:.6g} N tolerance. Check supports, loads, "
            "units and solver output before interpreting this result."
        )

    maximum_stress = None
    p95_stress = None
    p99_stress = None
    peak_stress_node_id = None
    peak_stress_xyz = None
    stress_hotspots: tuple[tuple[int, float, float, float, float], ...] = ()
    max_stress_outside_peak_radius = None
    p99_stress_outside_peak_radius = None
    stress = fields.get("STRESS")
    if stress is not None and stress.values.ndim == 2 and stress.values.shape[1] >= 6:
        sx, sy, sz, txy, tyz, tzx = stress.values[:, :6].T
        von_mises = np.sqrt(
            0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
            + 3.0 * (txy**2 + tyz**2 + tzx**2)
        )
        if not np.isfinite(von_mises).all():
            raise ValueError("CalculiX FRD output contains non-finite von Mises stress.")
        maximum_stress = float(np.max(von_mises))
        p95_stress = float(np.percentile(von_mises, 95))
        p99_stress = float(np.percentile(von_mises, 99))
        peak_index = int(np.argmax(von_mises))
        peak_stress_node_id = int(stress.node_ids[peak_index])
        result_mesh = meshio.read(working_mesh)
        coordinates = np.asarray(result_mesh.points[:, :3], dtype=float)
        if np.any(stress.node_ids < 1) or np.any(stress.node_ids > len(coordinates)):
            raise ValueError("FRD stress node IDs cannot be mapped to mesh coordinates.")
        stress_coordinates = coordinates[stress.node_ids - 1]
        peak_xyz = stress_coordinates[peak_index]
        peak_stress_xyz = tuple(float(value) for value in peak_xyz)
        top_indices = np.argsort(von_mises)[::-1][:min(25, len(von_mises))]
        stress_hotspots = tuple(
            (int(stress.node_ids[i]), float(von_mises[i]),
             float(stress_coordinates[i, 0]), float(stress_coordinates[i, 1]),
             float(stress_coordinates[i, 2]))
            for i in top_indices
        )
        outside_peak = np.linalg.norm(stress_coordinates - peak_xyz, axis=1) > 1.0
        if np.any(outside_peak):
            outside_values = von_mises[outside_peak]
            max_stress_outside_peak_radius = float(np.max(outside_values))
            p99_stress_outside_peak_radius = float(np.percentile(outside_values, 99))

    return StaticAnalysisSummary(
        deck_path=deck,
        frd_path=frd,
        node_count=exported["nodes"],
        element_count=exported["tetrahedra"],
        support_node_count=exported["support_nodes"],
        pressure_facet_count=pressure_facets,
        pressure_area=area,
        applied_force_n=tuple(float(value) for value in applied_force),
        support_reaction_n=tuple(float(value) for value in complete_reaction),
        force_imbalance_n=tuple(float(value) for value in imbalance),
        force_imbalance_norm_n=imbalance_norm,
        max_displacement=max_displacement(displacement.values),
        max_von_mises_stress_mpa=maximum_stress,
        p95_von_mises_stress_mpa=p95_stress,
        p99_von_mises_stress_mpa=p99_stress,
        peak_stress_node_id=peak_stress_node_id,
        peak_stress_xyz=peak_stress_xyz,
        stress_hotspots=stress_hotspots,
        max_stress_outside_peak_radius_mpa=max_stress_outside_peak_radius,
        p99_stress_outside_peak_radius_mpa=p99_stress_outside_peak_radius,
    )



def run_named_face_static_analysis_with_solver(
    solver: str,
    mesh_path: str | Path,
    manifest_path: str | Path,
    output_dir: str | Path,
    material: Material,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
    timeout_seconds: int = 900,
):
    """Dispatch the named-face static workflow to an explicitly selected backend."""
    if solver == "CalculiX":
        return run_named_face_static_analysis(
            mesh_path, manifest_path, output_dir, material,
            support_face_ids, pressure_face_ids, pressure_mpa, timeout_seconds,
        )
    if solver == "Elmer FEM":
        from cadshiv.elmer import run_named_face_static_analysis_elmer

        return run_named_face_static_analysis_elmer(
            mesh_path, manifest_path, output_dir, material,
            support_face_ids, pressure_face_ids, pressure_mpa, timeout_seconds,
        )
    raise ValueError(f"Unsupported static solver: {solver}")

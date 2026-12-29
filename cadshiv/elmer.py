"""Elmer FEM adapter for named-face, linear-static structural analysis.

Units follow the source mesh convention; the current CAD workflow uses mm, N,
and MPa. Only first-order tetrahedra and triangular boundary facets are
supported. The adapter requires physical groups emitted by cadshiv.mesh.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from cadshiv.config import Material
from cadshiv.faces import (
    face_manifest_path,
    load_face_manifest,
    selected_surface_tags,
    sha256_file,
)


@dataclass(frozen=True)
class ElmerStaticAnalysisSummary:
    case_dir: Path
    sif_path: Path
    vtu_path: Path
    node_count: int
    element_count: int
    support_node_count: int
    pressure_facet_count: int
    pressure_area_mm2: float
    applied_force_n: tuple[float, float, float]
    support_reaction_n: tuple[float, float, float] | None
    force_imbalance_n: tuple[float, float, float] | None
    force_imbalance_norm_n: float | None
    max_displacement: float
    max_von_mises_stress_mpa: float
    solver_runtime_seconds: float


def find_elmer_grid() -> str | None:
    return shutil.which("ElmerGrid")


def find_elmer_solver() -> str | None:
    return shutil.which("ElmerSolver")


def _parse_mesh_names(path: Path) -> dict[str, dict[str, int]]:
    if not path.is_file():
        raise FileNotFoundError(path)
    groups: dict[str, dict[str, int]] = {"bodies": {}, "boundaries": {}}
    section: str | None = None
    for line_number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        lowered = line.lower()
        if "names for bodies" in lowered:
            section = "bodies"
            continue
        if "names for boundaries" in lowered:
            section = "boundaries"
            continue
        match = re.match(r"^\$\s*(.*?)\s*=\s*(\d+)\s*$", line)
        if not match or section is None:
            continue
        name, raw_id = match.groups()
        group_id = int(raw_id)
        if not name or group_id <= 0:
            raise ValueError(f"Invalid Elmer mesh name on line {line_number}: {line!r}")
        if name in groups[section]:
            section_name = {"bodies": "body", "boundaries": "boundary"}[section]
            raise ValueError(f"Duplicate Elmer {section_name} name: {name}")
        groups[section][name] = group_id
    return groups


def _parse_mesh_nodes(path: Path) -> dict[int, np.ndarray]:
    nodes: dict[int, np.ndarray] = {}
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.split()
        if len(fields) < 5:
            continue
        try:
            node_id = int(fields[0])
            xyz = np.asarray([float(value) for value in fields[2:5]], dtype=float)
        except ValueError:
            continue
        if node_id <= 0 or not np.isfinite(xyz).all():
            raise ValueError(f"Invalid Elmer node record on line {line_number}.")
        if node_id in nodes:
            raise ValueError(f"Duplicate Elmer node ID {node_id}.")
        nodes[node_id] = xyz
    if not nodes:
        raise ValueError(f"No Elmer nodes found in {path}.")
    return nodes


def _parse_mesh_elements(path: Path, body_ids: set[int]) -> tuple[int, dict[tuple[int, int, int], int]]:
    tetrahedra = 0
    face_opposites: dict[tuple[int, int, int], int] = {}
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.split()
        if len(fields) < 7:
            continue
        try:
            body_id, element_type = int(fields[1]), int(fields[2])
            node_ids = [int(value) for value in fields[3:]]
        except ValueError:
            continue
        if body_id not in body_ids:
            continue
        if element_type != 504 or len(node_ids) != 4:
            raise ValueError(
                f"Unsupported Elmer volume element type {element_type} on line {line_number}; "
                "only four-node tetrahedra (504) are supported."
            )
        tetrahedra += 1
        for opposite_index, opposite_node in enumerate(node_ids):
            face = tuple(sorted(node for index, node in enumerate(node_ids) if index != opposite_index))
            if face in face_opposites:
                face_opposites[face] = 0
            else:
                face_opposites[face] = opposite_node
    if tetrahedra == 0:
        raise ValueError("Elmer mesh contains no supported tetrahedra in the selected bodies.")
    return tetrahedra, face_opposites


def _parse_mesh_boundaries(
    path: Path,
    nodes: dict[int, np.ndarray],
    face_opposites: dict[tuple[int, int, int], int],
    support_ids: set[int],
    pressure_ids: set[int],
    pressure_mpa: float,
) -> dict[str, object]:
    support_nodes: set[int] = set()
    support_counts = {boundary_id: 0 for boundary_id in support_ids}
    pressure_counts = {boundary_id: 0 for boundary_id in pressure_ids}
    pressure_facets = 0
    pressure_area = 0.0
    applied_force = np.zeros(3, dtype=float)
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.split()
        if len(fields) < 8:
            continue
        try:
            boundary_id = int(fields[1])
            element_type = int(fields[4])
            triangle = tuple(int(value) for value in fields[5:8])
        except ValueError:
            continue
        if boundary_id not in support_ids | pressure_ids:
            continue
        if element_type != 303:
            raise ValueError(
                f"Unsupported Elmer boundary element type {element_type} on line {line_number}; "
                "only three-node triangles (303) are supported."
            )
        if any(node_id not in nodes for node_id in triangle):
            raise ValueError(f"Elmer boundary line {line_number} references a missing node.")
        if boundary_id in support_ids:
            support_nodes.update(triangle)
            support_counts[boundary_id] += 1
        if boundary_id in pressure_ids:
            pressure_counts[boundary_id] += 1
            opposite = face_opposites.get(tuple(sorted(triangle)))
            if opposite is None or opposite == 0:
                raise ValueError(
                    "Could not identify one adjacent tetrahedron for a selected pressure facet."
                )
            a, b, c = (nodes[node_id] for node_id in triangle)
            area_vector = np.cross(b - a, c - a)
            double_area = float(np.linalg.norm(area_vector))
            if not math.isfinite(double_area) or double_area <= 0:
                raise ValueError("Selected pressure boundary contains a degenerate triangle.")
            # Orient the facet normal away from its owning tetrahedron.
            if float(np.dot(area_vector, nodes[opposite] - a)) > 0:
                area_vector = -area_vector
            area = 0.5 * double_area
            pressure_area += area
            applied_force += -pressure_mpa * area_vector / double_area * area
            pressure_facets += 1
    missing_support = sorted(boundary_id for boundary_id, count in support_counts.items() if count == 0)
    missing_pressure = sorted(boundary_id for boundary_id, count in pressure_counts.items() if count == 0)
    if missing_support or missing_pressure:
        raise ValueError(
            f"Selected Elmer boundary groups are empty: supports={missing_support}, "
            f"pressure={missing_pressure}."
        )
    if not support_nodes or pressure_facets == 0:
        raise ValueError("Selected Elmer support or pressure boundaries contain no facets.")
    return {
        "support_node_ids": support_nodes,
        "pressure_facets": pressure_facets,
        "pressure_area_mm2": pressure_area,
        "applied_force_n": applied_force,
    }


def _render_sif(
    body_ids: Sequence[int],
    support_ids: Sequence[int],
    pressure_ids: Sequence[int],
    material: Material,
    pressure_mpa: float,
) -> str:
    """Render a linear-elastic static case with named Elmer mesh groups."""
    body_list = ", ".join(str(value) for value in body_ids)
    support_list = ", ".join(str(value) for value in support_ids)
    pressure_list = ", ".join(str(value) for value in pressure_ids)
    return f"""Header
  CHECK KEYWORDS Warn
  Mesh DB "." "mesh"
  Include Path ""
  Results Directory ""
End

Simulation
  Max Output Level = 5
  Coordinate System = Cartesian 3D
  Simulation Type = Steady State
  Steady State Min Iterations = 1
  Steady State Max Iterations = 1
  Output Intervals = 1
  Save Geometry Ids = Logical True
  Post File = "elmer_result.vtu"
  vtu: Save Bulk Only = Logical True
End

Body 1
  Name = "CAD by Shiv structural component"
  Target Bodies({len(body_ids)}) = {{{body_list}}}
  Equation = 1
  Material = 1
End

Equation 1
  Active Solvers(1) = 1
End

Material 1
  Name = "{re.sub(r'[^A-Za-z0-9 _.-]+', '_', material.name)[:80]}"
  Youngs Modulus = Real {material.youngs_modulus_mpa:.12g}
  Poisson Ratio = Real {material.poisson_ratio:.12g}
End

Solver 1
  Equation = "Stress Analysis"
  Procedure = "StressSolve" "StressSolver"
  Variable = -dofs 3 Displacement
  Linear System Solver = Iterative
  Linear System Iterative Method = BiCGStab
  Linear System Preconditioning = ILU1
  Linear System Max Iterations = 10000
  Linear System Convergence Tolerance = 1.0e-8
  Linear System Residual Output = 1000
  Linear System Abort Not Converged = Logical True
  Nonlinear System Max Iterations = 1
  Nonlinear System Convergence Tolerance = 1.0e-8
  Calculate Stresses = Logical True
  Calculate Loads = Logical True
  Displace Mesh = Logical False
End

Boundary Condition 1
  Name = "Fully fixed CAD faces"
  Target Boundaries({len(support_ids)}) = {{{support_list}}}
  Displacement 1 = Real 0.0
  Displacement 2 = Real 0.0
  Displacement 3 = Real 0.0
End

Boundary Condition 2
  Name = "Inward pressure on CAD faces"
  Target Boundaries({len(pressure_ids)}) = {{{pressure_list}}}
  Normal Force = Real {-pressure_mpa:.12g}
End
"""


def _run(command: list[str], cwd: Path, timeout: int, log_path: Path) -> float:
    started = time.perf_counter()
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        log_path.write_text(
            (exc.stdout or "") + "\nElmer process timed out.\n" + (exc.stderr or ""),
            encoding="utf-8",
        )
        raise RuntimeError(
            f"Elmer command exceeded {timeout} seconds. Inspect {log_path}."
        ) from exc
    elapsed = time.perf_counter() - started
    log_path.write_text(
        result.stdout + ("\n--- STDERR ---\n" + result.stderr if result.stderr else ""),
        encoding="utf-8",
    )
    if result.returncode:
        raise RuntimeError(
            f"Elmer command failed ({result.returncode}): {' '.join(command)}. "
            f"Inspect {log_path}.\n{(result.stdout + result.stderr)[-3000:]}"
        )
    return elapsed


def _extract_vtu(vtu_path: Path, mesh_nodes: dict[int, np.ndarray], support_node_ids: set[int]) -> dict[str, object]:
    try:
        import pyvista as pv
    except ImportError as exc:
        raise RuntimeError("PyVista is required to read Elmer VTU output.") from exc
    dataset = pv.read(str(vtu_path))
    if not hasattr(dataset, "point_data") or not hasattr(dataset, "points"):
        raise ValueError(f"Unsupported Elmer VTU dataset type: {type(dataset).__name__}.")
    points = np.asarray(dataset.points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Elmer VTU contains invalid point coordinates.")
    if len(points) != len(mesh_nodes):
        raise ValueError(
            f"Elmer VTU has {len(points)} points but converted mesh has {len(mesh_nodes)} nodes."
        )
    point_data = dataset.point_data
    required = ("displacement", "stress_xx", "stress_yy", "stress_zz",
                "stress_xy", "stress_yz", "stress_xz")
    missing = [name for name in required if name not in point_data]
    if missing:
        raise ValueError(f"Elmer VTU is missing required point fields: {missing}.")
    displacement = np.asarray(point_data["displacement"], dtype=float)
    if displacement.shape != (len(points), 3) or not np.isfinite(displacement).all():
        raise ValueError("Elmer displacement field must be a finite N x 3 array.")
    stress = [np.asarray(point_data[name], dtype=float).reshape(-1) for name in required[1:]]
    if any(values.shape != (len(points),) or not np.isfinite(values).all() for values in stress):
        raise ValueError("Elmer stress components must be finite scalar point fields.")
    sx, sy, sz, txy, tyz, tzx = stress
    von_mises = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    if not np.isfinite(von_mises).all():
        raise ValueError("Elmer von Mises stress contains non-finite values.")
    reaction = None
    if "displacement loads" in point_data:
        load_values = np.asarray(point_data["displacement loads"], dtype=float)
        if load_values.shape != (len(points), 3) or not np.isfinite(load_values).all():
            raise ValueError("Elmer displacement loads must be a finite N x 3 array.")
        # ElmerGrid and VTU point order are not assumed to match. Match by coordinates.
        point_lookup: dict[tuple[float, float, float], int] = {}
        for index, xyz in enumerate(points):
            key = tuple(float(value) for value in np.round(xyz, 10))
            if key in point_lookup:
                raise ValueError("Elmer VTU contains duplicate point coordinates; reaction mapping is ambiguous.")
            point_lookup[key] = index
        support_indices = []
        for node_id in support_node_ids:
            xyz = mesh_nodes[node_id]
            key = tuple(float(value) for value in np.round(xyz, 10))
            if key not in point_lookup:
                raise ValueError(f"Could not map Elmer support node {node_id} into VTU output.")
            support_indices.append(point_lookup[key])
        reaction = np.sum(load_values[support_indices], axis=0)
    return {
        "node_count": int(len(points)),
        "max_displacement": float(np.linalg.norm(displacement, axis=1).max()),
        "max_von_mises_stress_mpa": float(von_mises.max()),
        "support_reaction_n": None if reaction is None else tuple(float(v) for v in reaction),
    }


def run_named_face_static_analysis_elmer(
    mesh_path: str | Path,
    manifest_path: str | Path,
    output_dir: str | Path,
    material: Material,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
    timeout_seconds: int = 900,
) -> ElmerStaticAnalysisSummary:
    """Run a named-CAD-face linear-static analysis with Elmer FEM.

    Supports mm/N/MPa when the imported mesh is in millimetres. Only C3D4-
    equivalent first-order tetrahedra are accepted. All selected support
    faces are fully fixed; positive pressure acts inward on selected faces.
    """
    mesh = Path(mesh_path).resolve()
    manifest_file = Path(manifest_path).resolve()
    destination = Path(output_dir).resolve()
    material.validate()
    if not mesh.is_file() or not manifest_file.is_file():
        raise FileNotFoundError("Mesh and CAD-face manifest must both exist.")
    support_face_ids = tuple(support_face_ids)
    pressure_face_ids = tuple(pressure_face_ids)
    if not support_face_ids or not pressure_face_ids:
        raise ValueError("At least one support face and one pressure face are required.")
    if len(set(support_face_ids)) != len(support_face_ids):
        raise ValueError("Support face IDs must be unique.")
    if len(set(pressure_face_ids)) != len(pressure_face_ids):
        raise ValueError("Pressure face IDs must be unique.")
    if set(support_face_ids) & set(pressure_face_ids):
        raise ValueError("A CAD face cannot be both fully fixed and pressure-loaded.")
    if not math.isfinite(pressure_mpa) or pressure_mpa <= 0:
        raise ValueError("Pressure must be finite and positive in MPa.")
    if timeout_seconds <= 0:
        raise ValueError("Timeout must be positive.")

    elmer_grid = find_elmer_grid()
    elmer_solver = find_elmer_solver()
    if not elmer_grid or not elmer_solver:
        missing = [name for name, path in (("ElmerGrid", elmer_grid), ("ElmerSolver", elmer_solver)) if not path]
        raise RuntimeError(
            "Missing Elmer executable(s): " + ", ".join(missing)
            + ". Install Elmer FEM and ensure both executables are on PATH."
        )
    manifest = load_face_manifest(manifest_file)
    if manifest.get("mesh_sha256") != sha256_file(mesh):
        raise ValueError("CAD face manifest is stale: its mesh hash does not match.")
    support_tags = selected_surface_tags(manifest, tuple(support_face_ids))
    pressure_tags = selected_surface_tags(manifest, tuple(pressure_face_ids))

    destination.mkdir(parents=True, exist_ok=True)
    local_mesh = destination / "component.msh"
    local_manifest = face_manifest_path(local_mesh)
    if mesh != local_mesh:
        shutil.copy2(mesh, local_mesh)
    if manifest_file != local_manifest:
        shutil.copy2(manifest_file, local_manifest)
    mesh_dir = destination / "mesh"
    if mesh_dir.exists():
        shutil.rmtree(mesh_dir)
    for stale_result in destination.rglob("*.vtu"):
        stale_result.unlink()

    _run(
        [elmer_grid, "14", "2", local_mesh.name, "-autoclean", "-names",
         "-decimals", "12", "-out", "mesh"],
        destination, min(timeout_seconds, 300), destination / "elmergrid.log",
    )
    names = _parse_mesh_names(mesh_dir / "mesh.names")
    body_ids = sorted(
        group_id for name, group_id in names["bodies"].items()
        if name.startswith("CAD_VOLUME_")
    )
    if not body_ids:
        raise ValueError(
            "Converted mesh has no CAD_VOLUME_* body groups. Regenerate the mesh "
            "with the current cadshiv.mesh physical-group export."
        )
    boundary_name_by_tag = {tag: f"CAD_FACE_{tag}" for tag in support_tags | pressure_tags}
    missing_names = [name for name in boundary_name_by_tag.values() if name not in names["boundaries"]]
    if missing_names:
        raise ValueError(
            "ElmerGrid did not preserve selected CAD face groups: " + ", ".join(missing_names)
        )
    support_boundary_ids = sorted(names["boundaries"][f"CAD_FACE_{tag}"] for tag in support_tags)
    pressure_boundary_ids = sorted(names["boundaries"][f"CAD_FACE_{tag}"] for tag in pressure_tags)

    nodes = _parse_mesh_nodes(mesh_dir / "mesh.nodes")
    tetrahedra, face_opposites = _parse_mesh_elements(mesh_dir / "mesh.elements", set(body_ids))
    boundary_info = _parse_mesh_boundaries(
        mesh_dir / "mesh.boundary", nodes, face_opposites,
        set(support_boundary_ids), set(pressure_boundary_ids), pressure_mpa,
    )
    sif = _render_sif(body_ids, support_boundary_ids, pressure_boundary_ids, material, pressure_mpa)
    sif_path = destination / "case.sif"
    sif_path.write_text(sif, encoding="utf-8")
    (destination / "ELMERSOLVER_STARTINFO").write_text("case.sif\n", encoding="utf-8")
    solver_runtime = _run(
        [elmer_solver], destination, timeout_seconds, destination / "elmersolver.log"
    )
    vtu_path = destination / "elmer_result.vtu"
    if not vtu_path.is_file():
        candidates = sorted(destination.rglob("*.vtu"))
        if not candidates:
            raise FileNotFoundError(
                f"Elmer completed without a VTU result in {destination}; inspect elmersolver.log."
            )
        vtu_path = candidates[-1]
    output = _extract_vtu(vtu_path, nodes, boundary_info["support_node_ids"])
    applied_force = np.asarray(boundary_info["applied_force_n"], dtype=float)
    reaction = output["support_reaction_n"]
    if reaction is None:
        imbalance = None
        imbalance_norm = None
    else:
        imbalance = np.asarray(reaction, dtype=float) + applied_force
        imbalance_norm = float(np.linalg.norm(imbalance))

    summary = ElmerStaticAnalysisSummary(
        case_dir=destination,
        sif_path=sif_path,
        vtu_path=vtu_path,
        node_count=int(output["node_count"]),
        element_count=tetrahedra,
        support_node_count=len(boundary_info["support_node_ids"]),
        pressure_facet_count=int(boundary_info["pressure_facets"]),
        pressure_area_mm2=float(boundary_info["pressure_area_mm2"]),
        applied_force_n=tuple(float(value) for value in applied_force),
        support_reaction_n=reaction,
        force_imbalance_n=None if imbalance is None else tuple(float(value) for value in imbalance),
        force_imbalance_norm_n=imbalance_norm,
        max_displacement=float(output["max_displacement"]),
        max_von_mises_stress_mpa=float(output["max_von_mises_stress_mpa"]),
        solver_runtime_seconds=solver_runtime,
    )
    (destination / "elmer_summary.json").write_text(
        json.dumps(asdict(summary), indent=2, default=str) + "\n", encoding="utf-8"
    )
    return summary

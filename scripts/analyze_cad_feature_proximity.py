"""Map stress hotspots to nearby CAD topology and local tetrahedra.

Requires the original STEP file and completed mesh/FRD convergence outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from itertools import pairwise
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gmsh
import meshio
import numpy as np

from cadshiv.results import parse_frd


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _closest_entity(dim: int, entities: list[int], xyz: np.ndarray):
    best = (None, float("inf"), None)
    for tag in entities:
        point = (
            gmsh.model.getValue(0, tag, [])
            if dim == 0
            else gmsh.model.getClosestPoint(dim, tag, xyz.tolist())[0]
        )
        point = np.asarray(point[:3], dtype=float)
        distance = float(np.linalg.norm(point - xyz))
        if distance < best[1]:
            best = (int(tag), distance, tuple(float(v) for v in point))
    return best


def _stress_nodes(case_dir: Path):
    mesh = meshio.read(case_dir / "component.msh")
    coordinates = np.asarray(mesh.points[:, :3], dtype=float)
    stress = parse_frd(case_dir / "component.frd").get("STRESS")
    if stress is None or stress.values.ndim != 2 or stress.values.shape[1] < 6:
        raise ValueError(f"No six-component STRESS field found in {case_dir}")
    if np.any(stress.node_ids < 1) or np.any(stress.node_ids > len(coordinates)):
        raise ValueError(f"FRD node IDs cannot be mapped to mesh coordinates in {case_dir}")
    sx, sy, sz, txy, tyz, tzx = stress.values[:, :6].T
    vm = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    if not np.isfinite(vm).all():
        raise ValueError(f"Non-finite stress values in {case_dir}")
    return mesh, coordinates[stress.node_ids - 1], vm, stress.node_ids


def _neighbourhood_rows(xyz: np.ndarray, vm: np.ndarray, peak_xyz: np.ndarray):
    distance = np.linalg.norm(xyz - peak_xyz, axis=1)
    bounds = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, float("inf"))
    rows = []
    for lower, upper in pairwise(bounds):
        values = vm[(distance >= lower) & (distance < upper)]
        rows.append({
            "radius_inner_model_units": lower,
            "radius_outer_model_units": "inf" if np.isinf(upper) else upper,
            "node_count": len(values),
            "max_von_mises_mpa": float(np.max(values)) if len(values) else None,
            "p95_von_mises_mpa": float(np.percentile(values, 95)) if len(values) else None,
            "p99_von_mises_mpa": float(np.percentile(values, 99)) if len(values) else None,
        })
    return rows


def _tetra_neighbourhood(mesh, peak_node_id: int, peak_xyz: np.ndarray, radius: float):
    tetra_blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not tetra_blocks:
        raise ValueError("Mesh contains no tetrahedral cells.")
    tetra = np.vstack(tetra_blocks)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    peak_index = peak_node_id - 1
    containing = np.flatnonzero(np.any(tetra == peak_index, axis=1))
    centroids = points[tetra].mean(axis=1)
    near = np.flatnonzero(np.linalg.norm(centroids - peak_xyz, axis=1) <= radius)
    return tetra, points, containing, near, centroids


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path, help="Exact source STEP used for meshing")
    parser.add_argument("runs", type=Path, help="Directory containing mesh_* or edge_*_local_* analysis folders")
    parser.add_argument("--top", type=int, default=25)
    parser.add_argument("--support-face", action="append", default=[],
                        help="Support face ID; repeat for multiple faces")
    parser.add_argument("--pressure-face", action="append", default=[],
                        help="Pressure face ID; repeat for multiple faces")
    parser.add_argument("--local-radius", type=float, default=2.0,
                        help="Radius around each peak for tetrahedron neighbourhood export")
    args = parser.parse_args()
    if not args.step.is_file():
        parser.error(f"STEP file does not exist: {args.step}")
    if args.top <= 0 or not np.isfinite(args.local_radius) or args.local_radius <= 0:
        parser.error("--top and --local-radius must be positive")
    step_hash = _sha256(args.step)
    cases = sorted(
        (
            p for p in args.runs.iterdir()
            if p.is_dir() and (
                p.name.startswith("mesh_")
                or (p.name.startswith("edge_") and "_local_" in p.name)
            )
            and (p / "component.msh").is_file()
            and (p / "component.frd").is_file()
            and (p / "component.faces.json").is_file()
        ),
        key=lambda p: (
            0 if p.name.startswith("mesh_") else 1,
            -float(p.name.removeprefix("mesh_")) if p.name.startswith("mesh_")
            else -float(p.name.rsplit("_local_", 1)[1]),
        ),
    )
    if not cases:
        parser.error(f"No mesh_* or edge_*_local_* case directories with complete mesh, FRD and face manifest found in {args.runs}")

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cadshiv_hotspot_topology")
        gmsh.model.occ.importShapes(str(args.step), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        surfaces = [tag for _, tag in gmsh.model.getEntities(2)]
        curves = [tag for _, tag in gmsh.model.getEntities(1)]
        vertices = [tag for _, tag in gmsh.model.getEntities(0)]
        proximity_rows, neighbourhood_rows, element_rows = [], [], []

        for case in cases:
            manifest = json.loads((case / "component.faces.json").read_text(encoding="utf-8"))
            if manifest.get("source_step_sha256") != step_hash:
                raise ValueError(f"{case}: face manifest belongs to a different STEP file")
            face_by_tag = {int(face["entity_tag"]): face for face in manifest["faces"]}
            face_by_id = {face["face_id"]: face for face in manifest["faces"]}
            support_tags = {int(face_by_id[x]["entity_tag"]) for x in args.support_face if x in face_by_id}
            pressure_tags = {int(face_by_id[x]["entity_tag"]) for x in args.pressure_face if x in face_by_id}
            missing_ids = (set(args.support_face) | set(args.pressure_face)) - set(face_by_id)
            if missing_ids:
                raise ValueError(f"{case}: unknown face IDs: {sorted(missing_ids)}")

            mesh, xyz, vm, node_ids = _stress_nodes(case)
            peak_index = int(np.argmax(vm))
            peak_xyz = xyz[peak_index]
            peak_node = int(node_ids[peak_index])
            top_indices = np.argsort(vm)[::-1][:min(args.top, len(vm))]

            for rank, index in enumerate(top_indices, start=1):
                point = xyz[index]
                face_tag, face_dist, face_point = _closest_entity(2, surfaces, point)
                edge_tag, edge_dist, edge_point = _closest_entity(1, curves, point)
                vertex_tag, vertex_dist, vertex_point = _closest_entity(0, vertices, point)
                up_faces, _ = gmsh.model.getAdjacencies(1, edge_tag)
                incident_faces = [face_by_tag.get(int(tag), {}) for tag in up_faces]
                incident_ids = [face.get("face_id") for face in incident_faces if face]
                incident_types = [face.get("surface_type") for face in incident_faces if face]
                incident_tags = [int(tag) for tag in up_faces]
                face = face_by_tag.get(face_tag, {})
                proximity_rows.append({
                    "case": case.name, "rank": rank, "node_id": int(node_ids[index]),
                    "von_mises_mpa": float(vm[index]),
                    "x": float(point[0]), "y": float(point[1]), "z": float(point[2]),
                    "nearest_face_id": face.get("face_id"),
                    "nearest_face_tag": face_tag, "nearest_face_type": face.get("surface_type"),
                    "distance_to_face": face_dist,
                    "nearest_edge_tag": edge_tag, "distance_to_edge": edge_dist,
                    "edge_incident_face_tags": ";".join(map(str, incident_tags)),
                    "edge_incident_face_ids": ";".join(incident_ids),
                    "edge_incident_face_types": ";".join(incident_types),
                    "edge_touches_support": any(tag in support_tags for tag in incident_tags),
                    "edge_touches_pressure": any(tag in pressure_tags for tag in incident_tags),
                    "nearest_vertex_tag": vertex_tag, "distance_to_vertex": vertex_dist,
                    "edge_closest_x": edge_point[0], "edge_closest_y": edge_point[1],
                    "edge_closest_z": edge_point[2],
                    "face_closest_x": face_point[0], "face_closest_y": face_point[1],
                    "face_closest_z": face_point[2],
                    "vertex_closest_x": vertex_point[0], "vertex_closest_y": vertex_point[1],
                    "vertex_closest_z": vertex_point[2],
                })

            for row in _neighbourhood_rows(xyz, vm, peak_xyz):
                neighbourhood_rows.append({"case": case.name, **row})

            tetra, _, containing, near, centroids = _tetra_neighbourhood(
                mesh, peak_node, peak_xyz, args.local_radius
            )
            quality_by_block = mesh.cell_data.get("gmsh:geometrical", [])
            tetra_tags = []
            for cell, tags in zip(mesh.cells, quality_by_block):
                if cell.type == "tetra":
                    tetra_tags.extend(np.asarray(tags, dtype=int).tolist())
            for element_index in sorted(set(containing.tolist()) | set(near.tolist())):
                element_rows.append({
                    "case": case.name,
                    "tetra_index_zero_based": int(element_index),
                    "contains_peak_node": bool(element_index in set(containing.tolist())),
                    "centroid_distance_from_peak": float(np.linalg.norm(centroids[element_index] - peak_xyz)),
                    "gmsh_volume_entity_tag": tetra_tags[element_index] if len(tetra_tags) == len(tetra) else None,
                    "node_1": int(tetra[element_index, 0] + 1),
                    "node_2": int(tetra[element_index, 1] + 1),
                    "node_3": int(tetra[element_index, 2] + 1),
                    "node_4": int(tetra[element_index, 3] + 1),
                })

        outputs = [
            ("cad_feature_proximity.csv", proximity_rows),
            ("stress_neighbourhoods.csv", neighbourhood_rows),
            ("hotspot_local_tetrahedra.csv", element_rows),
        ]
        for filename, rows in outputs:
            path = args.runs / filename
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            print(f"Wrote {path}")

        for case in cases:
            peak = next(row for row in proximity_rows if row["case"] == case.name and row["rank"] == 1)
            print(
                f"{case.name}: {peak['von_mises_mpa']:.3f} MPa at "
                f"({peak['x']:.4f}, {peak['y']:.4f}, {peak['z']:.4f}); "
                f"edge={peak['nearest_edge_tag']} incident faces={peak['edge_incident_face_ids']}; "
                f"support edge={peak['edge_touches_support']}, "
                f"pressure edge={peak['edge_touches_pressure']}"
            )
    finally:
        gmsh.finalize()


if __name__ == "__main__":
    main()

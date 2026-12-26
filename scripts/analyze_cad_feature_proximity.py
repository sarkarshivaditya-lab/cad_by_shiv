"""Map stress hotspots to nearby CAD faces, edges and vertices.

Requires the original STEP file and completed mesh/FRD convergence outputs.
The STEP import is performed once and must match the face manifest provenance.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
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


def _closest_entity(dim: int, entities: list[int], xyz: np.ndarray) -> tuple[int | None, float, tuple[float, float, float] | None]:
    best_tag = None
    best_distance = float("inf")
    best_point = None
    for tag in entities:
        if dim == 0:
            closest = gmsh.model.getValue(0, tag, [])
        else:
            closest, _ = gmsh.model.getClosestPoint(dim, tag, xyz.tolist())
        point = np.asarray(closest[:3], dtype=float)
        distance = float(np.linalg.norm(point - xyz))
        if distance < best_distance:
            best_tag = int(tag)
            best_distance = distance
            best_point = tuple(float(value) for value in point)
    return best_tag, best_distance, best_point


def _stress_nodes(case_dir: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mesh_path = case_dir / "component.msh"
    frd_path = case_dir / "component.frd"
    if not mesh_path.is_file() or not frd_path.is_file():
        raise FileNotFoundError(f"Expected component.msh and component.frd in {case_dir}")
    mesh = meshio.read(mesh_path)
    coordinates = np.asarray(mesh.points[:, :3], dtype=float)
    stress = parse_frd(frd_path).get("STRESS")
    if stress is None or stress.values.ndim != 2 or stress.values.shape[1] < 6:
        raise ValueError(f"No six-component STRESS field found in {frd_path}")
    if np.any(stress.node_ids < 1) or np.any(stress.node_ids > len(coordinates)):
        raise ValueError(f"FRD node IDs cannot be mapped to mesh coordinates in {case_dir}")
    sx, sy, sz, txy, tyz, tzx = stress.values[:, :6].T
    vm = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    if not np.isfinite(vm).all():
        raise ValueError(f"Non-finite stress values in {frd_path}")
    return coordinates[stress.node_ids - 1], vm, stress.node_ids


def _neighbourhood_rows(xyz: np.ndarray, vm: np.ndarray, peak_xyz: np.ndarray) -> list[dict]:
    distance = np.linalg.norm(xyz - peak_xyz, axis=1)
    rows = []
    # Concentric shells are useful for seeing whether the peak decays rapidly
    # or remains elevated over a substantial part of the component.
    bounds = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0, float("inf"))
    for lower, upper in zip(bounds, bounds[1:]):
        mask = (distance >= lower) & (distance < upper)
        values = vm[mask]
        rows.append({
            "radius_inner_model_units": lower,
            "radius_outer_model_units": "inf" if np.isinf(upper) else upper,
            "node_count": int(len(values)),
            "max_von_mises_mpa": float(np.max(values)) if len(values) else None,
            "p95_von_mises_mpa": float(np.percentile(values, 95)) if len(values) else None,
            "p99_von_mises_mpa": float(np.percentile(values, 99)) if len(values) else None,
        })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path, help="Original STEP file used for the convergence study")
    parser.add_argument("runs", type=Path, help="Directory containing mesh_* convergence case folders")
    parser.add_argument("--top", type=int, default=25, help="Number of highest-stress nodes to map per mesh")
    args = parser.parse_args()
    if not args.step.is_file():
        parser.error(f"STEP file does not exist: {args.step}")
    if args.top <= 0:
        parser.error("--top must be positive")
    step_hash = _sha256(args.step)
    cases = sorted(
        (p for p in args.runs.glob("mesh_*") if p.is_dir()),
        key=lambda p: float(p.name.removeprefix("mesh_")),
        reverse=True,
    )
    if not cases:
        parser.error(f"No mesh_* case directories found in {args.runs}")

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cadshiv_hotspot_proximity")
        gmsh.model.occ.importShapes(str(args.step), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        surfaces = [tag for _, tag in gmsh.model.getEntities(2)]
        curves = [tag for _, tag in gmsh.model.getEntities(1)]
        vertices = [tag for _, tag in gmsh.model.getEntities(0)]
        if not surfaces or not curves or not vertices:
            raise RuntimeError("STEP import must contain faces, edges and vertices.")

        proximity_rows = []
        neighbourhood_rows = []
        for case in cases:
            manifest_path = case / "component.faces.json"
            if not manifest_path.is_file():
                raise FileNotFoundError(f"Missing CAD face manifest: {manifest_path}")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest.get("source_step_sha256") != step_hash:
                raise ValueError(
                    f"{manifest_path} was generated from a different STEP file. "
                    "Use the exact source STEP used for meshing."
                )
            face_by_tag = {int(face["entity_tag"]): face for face in manifest["faces"]}
            xyz, vm, node_ids = _stress_nodes(case)
            peak_index = int(np.argmax(vm))
            top_indices = np.argsort(vm)[::-1][:min(args.top, len(vm))]
            for rank, index in enumerate(top_indices, start=1):
                point = xyz[index]
                face_tag, face_distance, face_point = _closest_entity(2, surfaces, point)
                edge_tag, edge_distance, edge_point = _closest_entity(1, curves, point)
                vertex_tag, vertex_distance, vertex_point = _closest_entity(0, vertices, point)
                face = face_by_tag.get(face_tag, {})
                proximity_rows.append({
                    "case": case.name,
                    "rank": rank,
                    "node_id": int(node_ids[index]),
                    "von_mises_mpa": float(vm[index]),
                    "x": float(point[0]), "y": float(point[1]), "z": float(point[2]),
                    "nearest_face_id": face.get("face_id"),
                    "nearest_face_tag": face_tag,
                    "nearest_face_type": face.get("surface_type"),
                    "distance_to_face_model_units": face_distance,
                    "nearest_face_point_x": face_point[0] if face_point else None,
                    "nearest_face_point_y": face_point[1] if face_point else None,
                    "nearest_face_point_z": face_point[2] if face_point else None,
                    "nearest_edge_tag": edge_tag,
                    "distance_to_edge_model_units": edge_distance,
                    "nearest_edge_point_x": edge_point[0] if edge_point else None,
                    "nearest_edge_point_y": edge_point[1] if edge_point else None,
                    "nearest_edge_point_z": edge_point[2] if edge_point else None,
                    "nearest_vertex_tag": vertex_tag,
                    "distance_to_vertex_model_units": vertex_distance,
                    "nearest_vertex_point_x": vertex_point[0] if vertex_point else None,
                    "nearest_vertex_point_y": vertex_point[1] if vertex_point else None,
                    "nearest_vertex_point_z": vertex_point[2] if vertex_point else None,
                })
            peak_xyz = xyz[peak_index]
            for row in _neighbourhood_rows(xyz, vm, peak_xyz):
                neighbourhood_rows.append({"case": case.name, **row})

        proximity_path = args.runs / "cad_feature_proximity.csv"
        with proximity_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(proximity_rows[0]))
            writer.writeheader()
            writer.writerows(proximity_rows)
        neighbourhood_path = args.runs / "stress_neighbourhoods.csv"
        with neighbourhood_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(neighbourhood_rows[0]))
            writer.writeheader()
            writer.writerows(neighbourhood_rows)
        print(f"Wrote {proximity_path}")
        print(f"Wrote {neighbourhood_path}")
        for case in cases:
            peak = next(row for row in proximity_rows if row["case"] == case.name and row["rank"] == 1)
            print(
                f"{case.name}: {peak['von_mises_mpa']:.3f} MPa; "
                f"face={peak['nearest_face_id']} ({peak['nearest_face_type']}, "
                f"{peak['distance_to_face_model_units']:.5g} units); "
                f"edge tag={peak['nearest_edge_tag']} "
                f"({peak['distance_to_edge_model_units']:.5g} units); "
                f"vertex tag={peak['nearest_vertex_tag']} "
                f"({peak['distance_to_vertex_model_units']:.5g} units)"
            )
    finally:
        gmsh.finalize()


if __name__ == "__main__":
    main()

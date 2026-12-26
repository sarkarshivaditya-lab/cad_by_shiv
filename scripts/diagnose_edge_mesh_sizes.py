"""Inspect actual C3D4 edge lengths around selected CAD curves in existing runs.

This is a diagnostics-only tool: it does not remesh or invoke CalculiX.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import gmsh
import meshio
import numpy as np


def sampled_curves(step: Path, edge_tags: list[int], samples: int = 300) -> np.ndarray:
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("edge_mesh_size_diagnostic")
        gmsh.model.occ.importShapes(str(step), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        available = {tag for dim, tag in gmsh.model.getEntities(1) if dim == 1}
        missing = set(edge_tags) - available
        if missing:
            raise ValueError(f"CAD edge tags not found: {sorted(missing)}")
        curves = []
        for tag in edge_tags:
            lower, upper = gmsh.model.getParametrizationBounds(1, tag)
            params = np.linspace(float(lower[0]), float(upper[0]), samples)
            curves.append(np.asarray(gmsh.model.getValue(1, tag, params.tolist())).reshape(-1, 3))
        return np.vstack(curves)
    finally:
        gmsh.finalize()


def point_polyline_distance(points: np.ndarray, line: np.ndarray) -> np.ndarray:
    segments = np.diff(line, axis=0)
    starts = line[:-1]
    lengths2 = np.einsum("ij,ij->i", segments, segments)
    result = np.full(len(points), np.inf)
    for offset in range(0, len(points), 1024):
        chunk = points[offset:offset + 1024]
        rel = chunk[:, None, :] - starts[None, :, :]
        t = np.einsum("csi,si->cs", rel, segments) / np.maximum(lengths2, 1e-30)
        t = np.clip(t, 0, 1)
        closest = starts[None, :, :] + t[:, :, None] * segments[None, :, :]
        delta = chunk[:, None, :] - closest
        result[offset:offset + len(chunk)] = np.sqrt(
            np.min(np.einsum("csi,csi->cs", delta, delta), axis=1)
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--edge", type=int, action="append", default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    args.edge = args.edge or [63]
    if not args.step.is_file() or not args.runs.is_dir():
        parser.error("STEP file and runs directory must exist")
    line = sampled_curves(args.step, args.edge)
    rows = []
    for case in sorted(args.runs.glob("edge_*_local_*")):
        mesh_path = case / "component.msh"
        if not mesh_path.is_file():
            continue
        mesh = meshio.read(mesh_path)
        xyz = np.asarray(mesh.points[:, :3], dtype=float)
        blocks = [np.asarray(c.data, dtype=int) for c in mesh.cells if c.type == "tetra"]
        if not blocks:
            continue
        tetra = np.vstack(blocks)
        centroids = xyz[tetra].mean(axis=1)
        distance = point_polyline_distance(centroids, line)
        pairs = np.asarray([[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]])
        element_xyz = xyz[tetra]
        max_edge = np.linalg.norm(
            element_xyz[:, pairs[:, 0]] - element_xyz[:, pairs[:, 1]], axis=2
        ).max(axis=1)
        row = {
            "case": case.name,
            "nodes": len(xyz),
            "tetrahedra": len(tetra),
            "edge_tags": ";".join(map(str, args.edge)),
        }
        for lower, upper, label in ((0, 0.5, "0_0p5"), (0.5, 1, "0p5_1"),
                                    (1, 2, "1_2"), (2, 4, "2_4")):
            values = max_edge[(distance >= lower) & (distance < upper)]
            row[f"band_{label}_tetrahedra"] = len(values)
            row[f"band_{label}_max_edge_p50"] = float(np.percentile(values, 50)) if len(values) else None
            row[f"band_{label}_max_edge_p95"] = float(np.percentile(values, 95)) if len(values) else None
            row[f"band_{label}_max_edge_max"] = float(np.max(values)) if len(values) else None
        rows.append(row)
        print(
            f"{case.name}: nodes={len(xyz):,}, tets={len(tetra):,}, "
            f"max-edge p50/p95 within 0.5={row['band_0_0p5_max_edge_p50']}/"
            f"{row['band_0_0p5_max_edge_p95']}"
        )
    if not rows:
        parser.error("No edge_*_local_*/component.msh meshes found")
    output = args.output or args.runs / "edge_mesh_size_diagnostics.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()

"""Measure geometric continuity along selected STEP CAD edges.

The report compares adjacent-face tangent planes at sampled points on each edge.
It is a geometric diagnostic, not a stress-singularity classifier.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import gmsh
import numpy as np


def _surface_normal_at(dim: int, tag: int, xyz: np.ndarray) -> np.ndarray:
    closest, parameters = gmsh.model.getClosestPoint(dim, tag, xyz.tolist())
    if len(parameters) < 2:
        raise RuntimeError(f"Could not obtain surface parameters for face {tag}.")
    normal = np.asarray(gmsh.model.getNormal(tag, parameters[:2]), dtype=float)
    norm = float(np.linalg.norm(normal))
    if not math.isfinite(norm) or norm <= 0:
        raise RuntimeError(f"Invalid normal on face {tag}.")
    return normal / norm


def edge_continuity(step_path: Path, edge_tags: list[int], samples: int) -> list[dict]:
    rows: list[dict] = []
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cad_edge_continuity")
        gmsh.model.occ.importShapes(str(step_path), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        available = {tag for _, tag in gmsh.model.getEntities(1)}
        missing = set(edge_tags) - available
        if missing:
            raise ValueError(f"CAD edge tags not found: {sorted(missing)}")

        for edge_tag in edge_tags:
            up_faces, _ = gmsh.model.getAdjacencies(1, edge_tag)
            face_tags = [int(tag) for tag in up_faces]
            if len(face_tags) != 2:
                rows.append({
                    "edge_tag": edge_tag, "face_1": face_tags[0] if face_tags else None,
                    "face_2": face_tags[1] if len(face_tags) > 1 else None,
                    "sample_count": 0, "angle_min_deg": None, "angle_median_deg": None,
                    "angle_p95_deg": None, "angle_max_deg": None,
                    "classification": f"non_manifold_or_boundary_edge_{len(face_tags)}_faces",
                })
                continue

            bounds = gmsh.model.getParametrizationBounds(1, edge_tag)
            lower = float(np.asarray(bounds[0]).reshape(-1)[0])
            upper = float(np.asarray(bounds[1]).reshape(-1)[0])
            parameters = np.linspace(lower, upper, samples + 2)[1:-1]
            angles = []
            for parameter in parameters:
                point = np.asarray(gmsh.model.getValue(1, edge_tag, [float(parameter)])[:3])
                n1 = _surface_normal_at(2, face_tags[0], point)
                n2 = _surface_normal_at(2, face_tags[1], point)
                cosine = float(np.clip(abs(np.dot(n1, n2)), 0.0, 1.0))
                angles.append(math.degrees(math.acos(cosine)))

            values = np.asarray(angles, dtype=float)
            median = float(np.median(values))
            p95 = float(np.percentile(values, 95))
            maximum = float(np.max(values))
            if p95 <= 0.5:
                classification = "tangent_within_0.5deg"
            elif median <= 2.0:
                classification = "near_tangent_or_numeric_noise"
            else:
                classification = "tangent_discontinuity_or_sharp_junction"
            rows.append({
                "edge_tag": edge_tag, "face_1": face_tags[0], "face_2": face_tags[1],
                "sample_count": len(values), "angle_min_deg": float(np.min(values)),
                "angle_median_deg": median, "angle_p95_deg": p95,
                "angle_max_deg": maximum, "classification": classification,
            })
    finally:
        gmsh.finalize()
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path, help="Exact STEP file used for the FEA meshes")
    parser.add_argument("--edge", type=int, action="append", required=True,
                        help="CAD edge tag; repeat to inspect multiple edges")
    parser.add_argument("--samples", type=int, default=41,
                        help="Interior samples along each edge (default: 41)")
    parser.add_argument("--output", type=Path, default=Path("cad_edge_continuity.csv"))
    args = parser.parse_args()
    if not args.step.is_file():
        parser.error(f"STEP file does not exist: {args.step}")
    if args.samples < 3:
        parser.error("--samples must be at least 3")
    rows = edge_continuity(args.step, args.edge, args.samples)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {args.output}")
    for row in rows:
        print(
            f"edge {row['edge_tag']}: faces {row['face_1']}/{row['face_2']}; "
            f"median={row['angle_median_deg']} deg; p95={row['angle_p95_deg']} deg; "
            f"max={row['angle_max_deg']} deg; {row['classification']}"
        )


if __name__ == "__main__":
    main()

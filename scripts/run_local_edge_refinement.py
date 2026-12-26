"""Run a targeted edge-distance mesh-refinement study on an existing STEP model.

Example:
  python scripts/run_local_edge_refinement.py part.step \
    --support-face SUPPORT_ID --pressure-face PRESSURE_ID --pressure-mpa 100 \
    --edge 63 --global-size 2 --local-sizes 0.75,0.5,0.35 \
    --radius 4 --output runs/bracket-edge63-refinement

The local size is imposed near the selected CAD edge with a Gmsh Distance /
Threshold background field. The rest of the model retains the global size.
Units must be verified before interpreting the results.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import meshio
import numpy as np

from cadshiv.config import load_materials
from cadshiv.mesh import mesh_step
from cadshiv.workflow import run_named_face_static_analysis


def csv_floats(value: str) -> list[float]:
    try:
        values = [float(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Expected comma-separated numbers.") from exc
    if not values or any(not np.isfinite(x) or x <= 0 for x in values):
        raise argparse.ArgumentTypeError("All sizes must be finite and positive.")
    if len(set(values)) != len(values):
        raise argparse.ArgumentTypeError("Sizes must be unique.")
    return sorted(values, reverse=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("--support-face", action="append", required=True)
    parser.add_argument("--pressure-face", action="append", required=True)
    parser.add_argument("--pressure-mpa", type=float, required=True)
    parser.add_argument("--edge", type=int, action="append", default=None,
                        help="CAD edge tag to refine; repeat for multiple edges (default: 63)")
    parser.add_argument("--global-size", type=float, default=2.0,
                        help="Background element size away from selected edge (default: 2)")
    parser.add_argument("--local-sizes", type=csv_floats, default=[0.75, 0.5, 0.35],
                        help="Local edge sizes, coarse to fine (default: 0.75,0.5,0.35)")
    parser.add_argument("--radius", type=float, default=4.0,
                        help="Distance over which local size transitions to global size")
    parser.add_argument("--solver-timeout", type=int, default=1200)
    parser.add_argument("--material", default="Structural steel (generic illustrative)")
    parser.add_argument("--materials", type=Path, default=ROOT / "config" / "materials.json")
    parser.add_argument("--output", type=Path, default=ROOT / "runs" / "local-edge-refinement")
    args = parser.parse_args()

    if not args.step.is_file():
        parser.error(f"STEP file not found: {args.step}")
    if args.global_size <= 0 or args.radius <= 0 or args.solver_timeout <= 0:
        parser.error("Global size, radius and solver timeout must be positive.")
    if any(size >= args.global_size for size in args.local_sizes):
        parser.error("Every local size must be smaller than --global-size.")
    args.edge = args.edge or [63]
    if len(set(args.edge)) != len(args.edge):
        parser.error("CAD edge tags must be unique.")
    material = load_materials(args.materials)[args.material]
    args.output.mkdir(parents=True, exist_ok=True)
    records = []

    print("Targeted CAD-edge refinement study")
    print(f"Edges: {args.edge}; global size: {args.global_size:g}; radius: {args.radius:g}")
    print("This creates independent meshes with a local Gmsh size field; verify mesh quality and force balance.")

    for index, local_size in enumerate(args.local_sizes, start=1):
        case = args.output / f"edge_{'-'.join(map(str, args.edge))}_local_{local_size:g}"
        case.mkdir(parents=True, exist_ok=True)
        mesh_path = case / "component.msh"
        print(f"\n[{index}/{len(args.local_sizes)}] Local size {local_size:g}: meshing...")
        mesh_info = mesh_step(
            args.step, mesh_path, args.global_size,
            refinement_edges=tuple(args.edge),
            refinement_size=local_size,
            refinement_radius=args.radius,
        )
        summary = run_named_face_static_analysis(
            mesh_path, mesh_path.with_suffix(".faces.json"), case, material,
            args.support_face, args.pressure_face, args.pressure_mpa,
            timeout_seconds=args.solver_timeout,
        )
        mesh = meshio.read(mesh_path)
        points = np.asarray(mesh.points[:, :3], dtype=float)
        record = {
            "edge_tags": ";".join(map(str, args.edge)),
            "global_size": args.global_size,
            "local_size": local_size,
            "refinement_radius": args.radius,
            "nodes": summary.node_count,
            "tetrahedra": summary.element_count,
            "pressure_facets": summary.pressure_facet_count,
            "pressure_area": summary.pressure_area,
            "applied_force_x_n": summary.applied_force_n[0],
            "applied_force_y_n": summary.applied_force_n[1],
            "applied_force_z_n": summary.applied_force_n[2],
            "support_reaction_x_n": summary.support_reaction_n[0],
            "support_reaction_y_n": summary.support_reaction_n[1],
            "support_reaction_z_n": summary.support_reaction_n[2],
            "force_imbalance_n": summary.force_imbalance_norm_n,
            "max_displacement_model_units": summary.max_displacement,
            "max_von_mises_mpa": summary.max_von_mises_stress_mpa,
            "p95_nodal_von_mises_mpa": summary.p95_von_mises_stress_mpa,
            "p99_nodal_von_mises_mpa": summary.p99_von_mises_stress_mpa,
            "peak_stress_node_id": summary.peak_stress_node_id,
            "peak_stress_x": summary.peak_stress_xyz[0] if summary.peak_stress_xyz else None,
            "peak_stress_y": summary.peak_stress_xyz[1] if summary.peak_stress_xyz else None,
            "peak_stress_z": summary.peak_stress_xyz[2] if summary.peak_stress_xyz else None,
            "mesh_quality_status": mesh_info["quality_status"],
            "minimum_mean_ratio": mesh_info["minimum_quality"],
            "mean_mean_ratio": mesh_info["mean_quality"],
            "below_warning_elements": mesh_info["below_warning_elements"],
            "bounding_box_x": float(np.ptp(points[:, 0])),
            "bounding_box_y": float(np.ptp(points[:, 1])),
            "bounding_box_z": float(np.ptp(points[:, 2])),
            "deck": str(summary.deck_path),
            "frd": str(summary.frd_path),
        }
        records.append(record)
        with (case / "stress_hotspots.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["node_id", "von_mises_mpa", "x", "y", "z"])
            writer.writerows(summary.stress_hotspots)
        with (args.output / "local_edge_refinement.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        (args.output / "local_edge_refinement.json").write_text(
            json.dumps({
                "step": str(args.step.resolve()),
                "edge_tags": args.edge,
                "support_face_ids": args.support_face,
                "pressure_face_ids": args.pressure_face,
                "pressure_mpa": args.pressure_mpa,
                "global_size": args.global_size,
                "local_sizes_coarse_to_fine": args.local_sizes,
                "refinement_radius": args.radius,
                "cases": records,
                "limitations": [
                    "C3D4 tetrahedra with nodal FRD stress; p95/p99 are nodal, not integration-point values.",
                    "Gmsh distance field refines around CAD edge curves; confirm local element sizes in the generated mesh.",
                    "A local refinement sequence is not a substitute for checking material, units and boundary-condition validity.",
                ],
            }, indent=2),
            encoding="utf-8",
        )
        print(
            f"  {summary.node_count:,} nodes / {summary.element_count:,} tets | "
            f"Umax={summary.max_displacement:.6g} | "
            f"VMmax={summary.max_von_mises_stress_mpa:.6g} MPa | "
            f"force residual={summary.force_imbalance_norm_n:.3e} N | "
            f"quality={mesh_info['quality_status']}"
        )

    print(f"\nWrote {args.output / 'local_edge_refinement.csv'}")
    print(f"Wrote {args.output / 'local_edge_refinement.json'}")


if __name__ == "__main__":
    main()

"""Run a mesh-refinement study for a named-CAD-face pressure load case.

Example:
  python scripts/run_named_face_convergence.py part.step \
    --support-face FACE_ID --pressure-face FACE_ID --pressure-mpa 0.1 \
    --sizes 3,2,1,0.75,0.5 --output runs/component-convergence

Units: intended N, mm, MPa. Confirm STEP units before use.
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


def _csv_values(value: str, cast):
    values = [cast(item.strip()) for item in value.split(",") if item.strip()]
    if not values:
        raise argparse.ArgumentTypeError("Provide at least one comma-separated value.")
    return values


def _write_reports(output: Path, records: list[dict], args, step: Path, sizes: list[float], report=None):
    """Write current convergence checkpoint and JSON report."""
    csv_path = output / "convergence.csv"
    json_path = output / "convergence.json"
    if records:
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    if report is None:
        comparisons = []
        for coarse, fine in zip(records, records[1:]):
            def change(key):
                a, b = coarse[key], fine[key]
                if a is None or b is None or float(b) == 0:
                    return None
                return abs(float(b) - float(a)) / abs(float(b)) * 100.0
            coords = ("peak_stress_x", "peak_stress_y", "peak_stress_z")
            shift = None
            if all(coarse.get(k) is not None and fine.get(k) is not None for k in coords):
                shift = float(np.linalg.norm(
                    np.array([fine[k] for k in coords], dtype=float)
                    - np.array([coarse[k] for k in coords], dtype=float)
                ))
            comparisons.append({
                "from_size": coarse["target_size"],
                "to_size": fine["target_size"],
                "displacement_change_percent": change("max_displacement_model_units"),
                "max_stress_change_percent": change("max_von_mises_mpa"),
                "p95_stress_change_percent": change("p95_von_mises_mpa"),
                "p99_stress_change_percent": change("p99_von_mises_mpa"),
                "peak_location_shift_model_units": shift,
                "node_count_ratio": fine["nodes"] / coarse["nodes"],
            })
        report = {
            "step": str(step), "material": args.material,
            "pressure_mpa": args.pressure_mpa,
            "solver_timeout_seconds": args.solver_timeout,
            "support_face_ids": args.support_face,
            "pressure_face_ids": args.pressure_face,
            "mesh_sizes_coarse_to_fine": sizes,
            "completed_case_count": len(records), "cases": records,
            "successive_refinement_comparisons": comparisons,
            "interpretation": (
                "Numerical convergence only. Peak stress can be mesh-sensitive at sharp edges, "
                "point constraints and load discontinuities. Stress outside a 1-model-unit "
                "radius around each mesh's own peak is diagnostic, not an acceptance metric. "
                "Confirm units, CAD topology, boundary conditions and material properties."
            ),
        }
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return csv_path, json_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path, help="Input STEP solid")
    parser.add_argument("--support-face", action="append", required=True,
                        help="Persistent support CAD face ID; repeat for multiple faces")
    parser.add_argument("--pressure-face", action="append", required=True,
                        help="Persistent pressure CAD face ID; repeat for multiple faces")
    parser.add_argument("--pressure-mpa", type=float, required=True)
    parser.add_argument("--solver-timeout", type=int, default=900,
                        help="CalculiX timeout in seconds per mesh (default: 900)")
    parser.add_argument("--sizes", default="3,2,1,0.75,0.5",
                        help="Comma-separated target mesh sizes, coarse to fine")
    parser.add_argument("--material", default="Structural steel (generic illustrative)")
    parser.add_argument("--materials", type=Path, default=ROOT / "config" / "materials.json")
    parser.add_argument("--output", type=Path, default=ROOT / "runs" / "named-face-convergence")
    args = parser.parse_args()

    sizes = _csv_values(args.sizes, float)
    if any(not np.isfinite(size) or size <= 0 for size in sizes):
        parser.error("Mesh sizes must be finite and positive.")
    if len(set(sizes)) != len(sizes):
        parser.error("Mesh sizes must be unique.")
    if args.solver_timeout <= 0:
        parser.error("--solver-timeout must be positive.")
    sizes = sorted(sizes, reverse=True)
    step = args.step.resolve()
    if not step.is_file():
        parser.error(f"STEP file not found: {step}")
    material = load_materials(args.materials)[args.material]
    args.output.mkdir(parents=True, exist_ok=True)

    records = []
    print("Named CAD-face pressure mesh-convergence study")
    print("Check STEP units, material data, supports and pressure-face IDs before interpreting results.")
    for index, size in enumerate(sizes, start=1):
        case_dir = args.output / f"mesh_{size:g}"
        case_dir.mkdir(parents=True, exist_ok=True)
        mesh_path = case_dir / "component.msh"
        print(f"\n[{index}/{len(sizes)}] Target size {size:g} model units: meshing...")
        mesh_info = mesh_step(step, mesh_path, size)
        summary = run_named_face_static_analysis(
            mesh_path=mesh_path,
            manifest_path=mesh_path.with_suffix(".faces.json"),
            output_dir=case_dir,
            material=material,
            support_face_ids=args.support_face,
            pressure_face_ids=args.pressure_face,
            pressure_mpa=args.pressure_mpa,
            timeout_seconds=args.solver_timeout,
        )
        mesh = meshio.read(mesh_path)
        points = np.asarray(mesh.points[:, :3], dtype=float)
        record = {
            "target_size": size,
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
            "p95_von_mises_mpa": summary.p95_von_mises_stress_mpa,
            "p99_von_mises_mpa": summary.p99_von_mises_stress_mpa,
            "peak_stress_node_id": summary.peak_stress_node_id,
            "peak_stress_x": summary.peak_stress_xyz[0] if summary.peak_stress_xyz else None,
            "peak_stress_y": summary.peak_stress_xyz[1] if summary.peak_stress_xyz else None,
            "peak_stress_z": summary.peak_stress_xyz[2] if summary.peak_stress_xyz else None,
            "max_stress_outside_1_unit_peak_radius_mpa": summary.max_stress_outside_peak_radius_mpa,
            "p99_stress_outside_1_unit_peak_radius_mpa": summary.p99_stress_outside_peak_radius_mpa,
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
        hotspot_path = case_dir / "stress_hotspots.csv"
        with hotspot_path.open("w", newline="", encoding="utf-8") as hotspot_handle:
            hotspot_writer = csv.writer(hotspot_handle)
            hotspot_writer.writerow(["node_id", "von_mises_mpa", "x", "y", "z"])
            hotspot_writer.writerows(summary.stress_hotspots)
        _write_reports(args.output, records, args, step, sizes)
        print(
            f"  {summary.node_count:,} nodes / {summary.element_count:,} tetrahedra | "
            f"Umax={summary.max_displacement:.7g} | "
            f"VMmax={summary.max_von_mises_stress_mpa if summary.max_von_mises_stress_mpa is not None else float('nan'):.7g} MPa | "
            f"force residual={summary.force_imbalance_norm_n:.3e} N | "
            f"quality={mesh_info['quality_status']}"
        )

    comparisons = []
    for coarse, fine in zip(records, records[1:]):
        def change(key):
            a, b = coarse[key], fine[key]
            if a is None or b is None or float(a) == 0:
                return None
            return abs(float(b) - float(a)) / abs(float(b)) * 100.0
        comparisons.append({
            "from_size": coarse["target_size"],
            "to_size": fine["target_size"],
            "displacement_change_percent": change("max_displacement_model_units"),
            "max_stress_change_percent": change("max_von_mises_mpa"),
            "p95_stress_change_percent": change("p95_von_mises_mpa"),
            "p99_stress_change_percent": change("p99_von_mises_mpa"),
            "node_count_ratio": fine["nodes"] / coarse["nodes"],
        })

    report = {
        "step": str(step),
        "material": args.material,
        "pressure_mpa": args.pressure_mpa,
        "support_face_ids": args.support_face,
        "pressure_face_ids": args.pressure_face,
        "mesh_sizes_coarse_to_fine": sizes,
        "cases": records,
        "successive_refinement_comparisons": comparisons,
        "interpretation": (
            "Numerical convergence only. Peak stress can be mesh-sensitive at sharp edges, "
            "point constraints and load discontinuities. Confirm units, CAD topology, "
            "boundary conditions and material properties independently."
        ),
    }
    csv_path, json_path = _write_reports(args.output, records, args, step, sizes, report)
    print(f"\nWrote {csv_path}")
    print(f"Wrote {json_path}")
    print("Compare the last two or three refinements; do not infer safety from a converged peak alone.")


if __name__ == "__main__":
    main()

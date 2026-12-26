"""Extract and compare nodal stress hotspots from completed CalculiX mesh runs.

This utility reuses existing .msh/.frd files; it does not remesh or rerun CalculiX.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import meshio
import numpy as np

from cadshiv.results import parse_frd


def _von_mises(values: np.ndarray) -> np.ndarray:
    if values.ndim != 2 or values.shape[1] < 6:
        raise ValueError("FRD STRESS field must contain six stress components.")
    sx, sy, sz, txy, tyz, tzx = values[:, :6].T
    result = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    if not np.isfinite(result).all():
        raise ValueError("FRD STRESS field contains non-finite values.")
    return result


def analyze_case(case_dir: Path, exclusion_radius: float, top_n: int) -> dict:
    mesh_path = case_dir / "component.msh"
    frd_path = case_dir / "component.frd"
    if not mesh_path.is_file() or not frd_path.is_file():
        raise FileNotFoundError(f"Expected component.msh and component.frd in {case_dir}")
    mesh = meshio.read(mesh_path)
    coordinates = np.asarray(mesh.points[:, :3], dtype=float)
    stress = parse_frd(frd_path).get("STRESS")
    if stress is None:
        raise ValueError(f"No STRESS block found in {frd_path}")
    if np.any(stress.node_ids < 1) or np.any(stress.node_ids > len(coordinates)):
        raise ValueError(f"FRD node IDs cannot be mapped to mesh coordinates in {case_dir}")
    xyz = coordinates[stress.node_ids - 1]
    vm = _von_mises(stress.values)
    peak_index = int(np.argmax(vm))
    peak_xyz = xyz[peak_index]
    outside = np.linalg.norm(xyz - peak_xyz, axis=1) > exclusion_radius
    outside_vm = vm[outside]
    top = np.argsort(vm)[::-1][:min(top_n, len(vm))]
    hotspot_path = case_dir / "stress_hotspots.csv"
    with hotspot_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["node_id", "von_mises_mpa", "x", "y", "z"])
        writer.writerows(
            (int(stress.node_ids[i]), float(vm[i]), *map(float, xyz[i]))
            for i in top
        )
    return {
        "case": case_dir.name,
        "mesh_nodes": len(coordinates),
        "stress_nodes": len(vm),
        "peak_node_id": int(stress.node_ids[peak_index]),
        "peak_stress_mpa": float(vm[peak_index]),
        "peak_x": float(peak_xyz[0]),
        "peak_y": float(peak_xyz[1]),
        "peak_z": float(peak_xyz[2]),
        "p95_stress_mpa": float(np.percentile(vm, 95)),
        "p99_stress_mpa": float(np.percentile(vm, 99)),
        "max_outside_peak_radius_mpa": float(np.max(outside_vm)) if len(outside_vm) else None,
        "p99_outside_peak_radius_mpa": float(np.percentile(outside_vm, 99)) if len(outside_vm) else None,
        "exclusion_radius_model_units": exclusion_radius,
        "hotspots_csv": str(hotspot_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, help="Convergence output directory containing mesh_* folders")
    parser.add_argument("--exclude-radius", type=float, default=1.0,
                        help="Radius around each case's own peak excluded from regional statistics")
    parser.add_argument("--top", type=int, default=25, help="Number of hotspot nodes to export per mesh")
    args = parser.parse_args()
    if not np.isfinite(args.exclude_radius) or args.exclude_radius < 0:
        parser.error("--exclude-radius must be finite and non-negative")
    if args.top <= 0:
        parser.error("--top must be positive")
    cases = sorted(
        (
            p for p in args.runs.iterdir()
            if p.is_dir() and (
                p.name.startswith("mesh_")
                or (p.name.startswith("edge_") and "_local_" in p.name)
            )
            and (p / "component.msh").is_file()
            and (p / "component.frd").is_file()
        ),
        key=lambda p: (
            0 if p.name.startswith("mesh_") else 1,
            -float(p.name.removeprefix("mesh_")) if p.name.startswith("mesh_")
            else -float(p.name.rsplit("_local_", 1)[1]),
        ),
    )
    if not cases:
        parser.error(f"No mesh_* or edge_*_local_* case directories with component.msh/component.frd found in {args.runs}")
    records = [analyze_case(case, args.exclude_radius, args.top) for case in cases]
    finest_peak = np.array([records[-1][key] for key in ("peak_x", "peak_y", "peak_z")])
    for record in records:
        location = np.array([record[key] for key in ("peak_x", "peak_y", "peak_z")])
        record["peak_shift_from_finest_model_units"] = float(np.linalg.norm(location - finest_peak))
    output = args.runs / "stress_localization.csv"
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f"Wrote {output}")
    for record in records:
        print(
            f"{record['case']}: peak={record['peak_stress_mpa']:.3f} MPa "
            f"at ({record['peak_x']:.4f}, {record['peak_y']:.4f}, {record['peak_z']:.4f}); "
            f"p99={record['p99_stress_mpa']:.3f} MPa; "
            f"p99 outside radius={record['p99_outside_peak_radius_mpa']}"
        )


if __name__ == "__main__":
    main()

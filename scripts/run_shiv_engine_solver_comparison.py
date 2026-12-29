"""Compare the existing CalculiX baseline with Elmer on identical axial-bar meshes.

Units: mm, N, MPa. This is a diagnostic numerical-validation harness,
not a production solver adapter or engineering certification.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "runs" / "shiv_engine_axial_bar"
MESH_SIZES_MM = (5.0, 2.5, 1.25)
LENGTH_MM = 200.0
WIDTH_MM = 10.0
HEIGHT_MM = 10.0
PRESSURE_MPA = 10.0
EXPECTED_FORCE_N = PRESSURE_MPA * WIDTH_MM * HEIGHT_MM
EXPECTED_SHORTENING_MM = PRESSURE_MPA * LENGTH_MM / 200_000.0
COORDINATE_TOLERANCE_MM = 1.0e-7


def _component_mean(
    values: np.ndarray, mask: np.ndarray, component: int, field_name: str
) -> float:
    """Return a finite nodal component mean for a non-empty coordinate mask."""
    array = np.asarray(values, dtype=float)
    if array.ndim == 1:
        if component != 0:
            raise ValueError(f"{field_name} is scalar; component {component} is invalid.")
        selected = array[mask]
    elif array.ndim == 2 and array.shape[1] > component:
        selected = array[mask, component]
    else:
        raise ValueError(
            f"{field_name} has unsupported shape {array.shape}; "
            f"component {component} is unavailable."
        )
    if selected.size == 0 or not np.isfinite(selected).all():
        raise ValueError(f"{field_name} has no finite values in the selected region.")
    return float(selected.mean())


def _sum_vector(
    values: np.ndarray, mask: np.ndarray, field_name: str
) -> list[float]:
    """Sum a three-component nodal vector over the selected boundary nodes."""
    array = np.asarray(values, dtype=float)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError(
            f"{field_name} must be an N x 3 vector field; got {array.shape}."
        )
    selected = array[mask]
    if selected.size == 0 or not np.isfinite(selected).all():
        raise ValueError(f"{field_name} has no finite values on the selected boundary.")
    return np.sum(selected, axis=0).astype(float).tolist()


def _extract_elmer_fields(vtu_path: Path) -> dict[str, object]:
    """Extract benchmark metrics from Elmer's point-associated VTU fields."""
    try:
        import pyvista as pv
    except ImportError as exc:
        raise RuntimeError("PyVista is required to read Elmer VTU output.") from exc

    dataset = pv.read(str(vtu_path))
    if not hasattr(dataset, "point_data") or not hasattr(dataset, "points"):
        raise ValueError(f"Unsupported Elmer VTU dataset type: {type(dataset).__name__}.")
    points = np.asarray(dataset.points, dtype=float)
    if points.ndim != 2 or points.shape[1] < 3 or not np.isfinite(points).all():
        raise ValueError("Elmer VTU contains invalid point coordinates.")

    point_data = dataset.point_data
    required = ("displacement", "stress_xx")
    missing = [name for name in required if name not in point_data]
    if missing:
        raise ValueError(
            f"Elmer VTU is missing required point fields {missing}; "
            f"available fields: {list(point_data.keys())}."
        )

    x = points[:, 0]
    fixed_nodes = np.abs(x) <= COORDINATE_TOLERANCE_MM
    loaded_nodes = np.abs(x - LENGTH_MM) <= COORDINATE_TOLERANCE_MM
    gauge_nodes = (
        (x >= 0.25 * LENGTH_MM - COORDINATE_TOLERANCE_MM)
        & (x <= 0.75 * LENGTH_MM + COORDINATE_TOLERANCE_MM)
    )
    if not fixed_nodes.any() or not loaded_nodes.any() or gauge_nodes.sum() < 10:
        raise ValueError(
            "Elmer VTU does not contain sufficient fixed, loaded and gauge nodes."
        )

    displacement = np.asarray(point_data["displacement"], dtype=float)
    stress_xx = np.asarray(point_data["stress_xx"], dtype=float)
    loaded_ux = _component_mean(displacement, loaded_nodes, 0, "displacement")
    gauge_sxx = _component_mean(stress_xx, gauge_nodes, 0, "stress_xx")

    reaction = None
    reaction_field = "displacement loads"
    if reaction_field in point_data:
        reaction = _sum_vector(
            np.asarray(point_data[reaction_field], dtype=float),
            fixed_nodes,
            reaction_field,
        )

    return {
        "points": int(dataset.n_points),
        "cells": int(dataset.n_cells),
        "fixed_nodes": int(fixed_nodes.sum()),
        "loaded_nodes": int(loaded_nodes.sum()),
        "gauge_nodes": int(gauge_nodes.sum()),
        "mean_loaded_face_ux_mm": loaded_ux,
        "mean_gauge_sxx_mpa": gauge_sxx,
        "support_reaction_n": reaction,
        "reaction_field": reaction_field if reaction is not None else None,
        "point_fields": list(point_data.keys()),
    }


def _relative_difference_percent(first: float, second: float) -> float:
    denominator = max(abs(first), abs(second), np.finfo(float).tiny)
    return abs(first - second) / denominator * 100.0


def _load_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Required benchmark artifact {path} is missing. "
            "Run both solver benchmark runners first."
        )
    return json.loads(path.read_text(encoding="utf-8"))


def compare_case(
    baseline: dict[str, object],
    smoke: dict[str, object],
    element_size_mm: float,
) -> dict[str, object]:
    """Compare one mesh level using matching source-mesh hashes."""
    baseline_cases = {
        round(float(item["mesh_size_mm"]), 8): item for item in baseline["results"]
    }
    smoke_cases = {
        round(float(item["mesh_size_mm"]), 8): item for item in smoke["results"]
    }
    key = round(element_size_mm, 8)
    if key not in baseline_cases or key not in smoke_cases:
        raise ValueError(f"Missing {element_size_mm:g} mm result from one solver.")

    ccx = baseline_cases[key]
    elmer = smoke_cases[key]
    if ccx["mesh_sha256"] != elmer["source_mesh_sha256"]:
        raise ValueError(
            f"{element_size_mm:g} mm CalculiX and Elmer runs do not reference "
            "the same source mesh hash. Regenerate and rerun both benchmarks."
        )

    case_dir = ROOT / str(elmer["case_directory"])
    vtu_files = sorted(case_dir.rglob("*.vtu"))
    if not vtu_files:
        raise FileNotFoundError(f"No Elmer VTU output found in {case_dir}.")
    fields = _extract_elmer_fields(vtu_files[-1])

    elmer_ux = float(fields["mean_loaded_face_ux_mm"])
    elmer_sxx = float(fields["mean_gauge_sxx_mpa"])
    ccx_ux = float(ccx["mean_loaded_face_ux_mm"])
    ccx_sxx = float(ccx["mean_gauge_sxx_mpa"])
    reaction = fields["support_reaction_n"]
    applied_load = [-EXPECTED_FORCE_N, 0.0, 0.0]
    if reaction is not None:
        imbalance = np.asarray(reaction, dtype=float) + np.asarray(applied_load)
        imbalance_norm = float(np.linalg.norm(imbalance))
    else:
        imbalance_norm = None

    return {
        "mesh_size_mm": element_size_mm,
        "source_mesh_sha256": ccx["mesh_sha256"],
        "calculix": {
            "mean_loaded_face_ux_mm": ccx_ux,
            "mean_gauge_sxx_mpa": ccx_sxx,
            "support_reaction_n": ccx["support_reaction_n"],
            "force_imbalance_n": ccx["force_imbalance_n"],
            "solver_runtime_seconds": ccx["solver_runtime_seconds"],
        },
        "elmer": {
            **fields,
            "force_imbalance_n": imbalance_norm,
            "solver_runtime_seconds": elmer["elmersolver_runtime_seconds"],
        },
        "comparison": {
            "loaded_face_ux_difference_percent": _relative_difference_percent(
                ccx_ux, elmer_ux
            ),
            "gauge_sxx_difference_percent": _relative_difference_percent(
                ccx_sxx, elmer_sxx
            ),
            "displacement_analytical_error_percent": (
                abs(abs(elmer_ux) - EXPECTED_SHORTENING_MM)
                / EXPECTED_SHORTENING_MM * 100.0
            ),
            "stress_analytical_error_percent": (
                abs(abs(elmer_sxx) - PRESSURE_MPA) / PRESSURE_MPA * 100.0
            ),
        },
    }


def main() -> None:
    baseline = _load_json(RUN_DIR / "calculix_baseline.json")
    smoke = _load_json(RUN_DIR / "elmer_import_smoke.json")
    results = [compare_case(baseline, smoke, size) for size in MESH_SIZES_MM]
    fine = results[-1]
    output = {
        "benchmark": "SHIV ENGINE axial compression bar — CalculiX vs Elmer",
        "status": "fields_compared_reaction_checked_when_available",
        "units": "mm, N, MPa",
        "element_type": "first-order tetrahedra (CalculiX C3D4 / Elmer type 504)",
        "analytical_reference": {
            "axial_shortening_mm": -EXPECTED_SHORTENING_MM,
            "axial_stress_mpa": -PRESSURE_MPA,
            "applied_force_n": EXPECTED_FORCE_N,
        },
        "results": results,
        "limitations": [
            "Elmer and CalculiX stress_xx values are nodal output fields; "
            "their averaging/extrapolation procedures may differ.",
            "The Elmer 'displacement loads' vector is treated as a support reaction "
            "only if it is present and has three components; this interpretation "
            "must be confirmed against the installed Elmer build and equilibrium result.",
            "This benchmark does not validate other geometries, element types, "
            "materials, load cases or nonlinear physics.",
        ],
        "fine_mesh_summary": {
            "loaded_face_ux_difference_percent": (
                fine["comparison"]["loaded_face_ux_difference_percent"]
            ),
            "gauge_sxx_difference_percent": (
                fine["comparison"]["gauge_sxx_difference_percent"]
            ),
            "elmer_force_imbalance_n": fine["elmer"]["force_imbalance_n"],
        },
    }
    output_path = RUN_DIR / "calculix_elmer_comparison.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")

    print("CalculiX–Elmer numerical comparison completed.")
    print("Mesh | Ux cross-solver diff | Sxx cross-solver diff | Elmer force imbalance")
    for result in results:
        reaction_imbalance = result["elmer"]["force_imbalance_n"]
        imbalance_text = (
            "unavailable" if reaction_imbalance is None
            else f"{reaction_imbalance:.3e} N"
        )
        print(
            f"{result['mesh_size_mm']:5.2f} mm | "
            f"{result['comparison']['loaded_face_ux_difference_percent']:.4f}% | "
            f"{result['comparison']['gauge_sxx_difference_percent']:.4f}% | "
            f"{imbalance_text}"
        )
    print(f"Machine-readable output: {output_path}")


if __name__ == "__main__":
    main()

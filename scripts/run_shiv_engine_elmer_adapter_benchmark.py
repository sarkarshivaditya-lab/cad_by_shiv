"""Exercise the production Elmer adapter on a generated axial-bar STEP model.

This runner uses the same mesh_step and CAD-face manifest path as the app,
then runs Elmer on three mesh sizes. Units: mm, N, MPa; first-order tetrahedra.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import gmsh
import numpy as np
import pyvista as pv

from cadshiv.config import load_materials
from cadshiv.elmer import run_named_face_static_analysis_elmer
from cadshiv.faces import face_manifest_path, load_face_manifest
from cadshiv.mesh import mesh_step

ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "runs" / "shiv_engine_elmer_adapter"
LENGTH_MM = 200.0
WIDTH_MM = 10.0
HEIGHT_MM = 10.0
PRESSURE_MPA = 10.0
MESH_SIZES_MM = (5.0, 2.5, 1.25)
EXPECTED_AREA_MM2 = WIDTH_MM * HEIGHT_MM
EXPECTED_FORCE_N = PRESSURE_MPA * EXPECTED_AREA_MM2
EXPECTED_SHORTENING_MM = PRESSURE_MPA * LENGTH_MM / 200_000.0


def _create_step(path: Path) -> None:
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("shiv_engine_elmer_adapter_bar")
        gmsh.model.occ.addBox(0.0, 0.0, 0.0, LENGTH_MM, WIDTH_MM, HEIGHT_MM)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()


def _end_face_ids(manifest: dict) -> tuple[list[str], list[str]]:
    tolerance = max(LENGTH_MM * 1.0e-8, 1.0e-7)
    fixed: list[str] = []
    loaded: list[str] = []
    for face in manifest["faces"]:
        bounds = face["bounds"]
        if abs(float(bounds[0])) <= tolerance and abs(float(bounds[3])) <= tolerance:
            fixed.append(str(face["face_id"]))
        if (
            abs(float(bounds[0]) - LENGTH_MM) <= tolerance
            and abs(float(bounds[3]) - LENGTH_MM) <= tolerance
        ):
            loaded.append(str(face["face_id"]))
    if len(fixed) != 1 or len(loaded) != 1:
        raise ValueError(
            f"Expected one face at each axial end; found fixed={len(fixed)}, loaded={len(loaded)}."
        )
    return fixed, loaded


def _extract_axial_metrics(vtu_path: Path) -> dict[str, float]:
    dataset = pv.read(str(vtu_path))
    points = np.asarray(dataset.points, dtype=float)
    x = points[:, 0]
    loaded = np.isclose(x, LENGTH_MM, rtol=0.0, atol=1.0e-7)
    gauge = (x >= 0.25 * LENGTH_MM) & (x <= 0.75 * LENGTH_MM)
    if not loaded.any() or gauge.sum() < 10:
        raise ValueError("Elmer VTU does not contain enough loaded-face or gauge points.")
    displacement = np.asarray(dataset.point_data["displacement"], dtype=float)
    stress_xx = np.asarray(dataset.point_data["stress_xx"], dtype=float).reshape(-1)
    if displacement.shape != (len(points), 3):
        raise ValueError("Elmer displacement field has an unsupported shape.")
    loaded_ux = float(displacement[loaded, 0].mean())
    gauge_sxx = float(stress_xx[gauge].mean())
    if not math.isfinite(loaded_ux) or not math.isfinite(gauge_sxx):
        raise ValueError("Elmer axial benchmark metrics are not finite.")
    return {
        "mean_loaded_face_ux_mm": loaded_ux,
        "mean_gauge_sxx_mpa": gauge_sxx,
        "displacement_reference_error_percent": (
            abs(abs(loaded_ux) - EXPECTED_SHORTENING_MM) / EXPECTED_SHORTENING_MM * 100.0
        ),
        "stress_reference_error_percent": (
            abs(abs(gauge_sxx) - PRESSURE_MPA) / PRESSURE_MPA * 100.0
        ),
    }


def main() -> None:
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    step_path = RUN_DIR / "axial_bar.step"
    _create_step(step_path)
    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials["Structural steel (generic illustrative)"]
    results = []
    for size in MESH_SIZES_MM:
        stem = f"axial_bar_{size:g}mm".replace(".", "p")
        mesh_path = RUN_DIR / f"{stem}.msh"
        mesh_info = mesh_step(step_path, mesh_path, size)
        manifest_path = face_manifest_path(mesh_path)
        manifest = load_face_manifest(manifest_path)
        fixed_ids, loaded_ids = _end_face_ids(manifest)
        case_dir = RUN_DIR / f"elmer_{size:g}mm".replace(".", "p")
        started = time.perf_counter()
        summary = run_named_face_static_analysis_elmer(
            mesh_path, manifest_path, case_dir, material,
            fixed_ids, loaded_ids, PRESSURE_MPA,
        )
        runtime = time.perf_counter() - started
        metrics = _extract_axial_metrics(summary.vtu_path)
        if not np.isclose(summary.pressure_area_mm2, EXPECTED_AREA_MM2, rtol=1e-6, atol=1e-6):
            raise AssertionError(
                f"Loaded area {summary.pressure_area_mm2:.9g} mm^2 is not {EXPECTED_AREA_MM2:g} mm^2."
            )
        if not np.allclose(summary.applied_force_n, [-EXPECTED_FORCE_N, 0.0, 0.0], rtol=1e-6, atol=1e-6):
            raise AssertionError(f"Unexpected applied force resultant: {summary.applied_force_n}.")
        if summary.force_imbalance_norm_n is None:
            raise AssertionError("Elmer did not expose a support reaction for equilibrium checking.")
        if summary.force_imbalance_norm_n > 0.5:
            raise AssertionError(
                f"Force imbalance {summary.force_imbalance_norm_n:.6g} N exceeds 0.5 N."
            )
        result = {
            "mesh_size_mm": size,
            "mesh": mesh_info,
            "fixed_face_ids": fixed_ids,
            "loaded_face_ids": loaded_ids,
            "adapter_summary": {
                "node_count": summary.node_count,
                "element_count": summary.element_count,
                "support_node_count": summary.support_node_count,
                "pressure_facet_count": summary.pressure_facet_count,
                "pressure_area_mm2": summary.pressure_area_mm2,
                "applied_force_n": summary.applied_force_n,
                "support_reaction_n": summary.support_reaction_n,
                "force_imbalance_norm_n": summary.force_imbalance_norm_n,
                "max_displacement": summary.max_displacement,
                "max_von_mises_stress_mpa": summary.max_von_mises_stress_mpa,
                "solver_runtime_seconds": summary.solver_runtime_seconds,
            },
            "axial_metrics": metrics,
            "end_to_end_runtime_seconds": runtime,
        }
        results.append(result)
        print(
            f"{size:5.2f} mm | {summary.node_count:7,d} nodes | "
            f"{summary.element_count:7,d} C3D4 | "
            f"Ux={metrics['mean_loaded_face_ux_mm']:+.8g} mm | "
            f"Sxx={metrics['mean_gauge_sxx_mpa']:+.8g} MPa | "
            f"|R+F|={summary.force_imbalance_norm_n:.3e} N"
        )
    output = {
        "benchmark": "SHIV ENGINE production Elmer adapter — axial compression bar",
        "units": "mm, N, MPa",
        "element_type": "first-order tetrahedra (Elmer type 504)",
        "material": {
            "youngs_modulus_mpa": material.youngs_modulus_mpa,
            "poisson_ratio": material.poisson_ratio,
        },
        "pressure_mpa": PRESSURE_MPA,
        "results": results,
        "limitation": (
            "This is an adapter integration benchmark for one prismatic bar, "
            "one fixed-face set and one pressure-face set. It does not validate "
            "arbitrary geometry, multiple load cases, nonlinear physics or certification."
        ),
    }
    output_path = RUN_DIR / "elmer_adapter_benchmark.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"\nElmer named-face adapter benchmark completed. Results: {output_path}")


if __name__ == "__main__":
    main()

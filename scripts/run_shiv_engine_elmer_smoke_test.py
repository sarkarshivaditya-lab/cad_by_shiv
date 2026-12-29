"""Run the Elmer FEM mesh-import and linear-elasticity smoke test.

This is an evaluation harness, not a production solver adapter.
Units: mm, N, MPa. Elements: first-order tetrahedra (Elmer type 504).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / "runs" / "shiv_engine_axial_bar"
MESH_SIZES_MM = (5.0, 2.5, 1.25)
EXPECTED_GROUPS = ("BAR_VOLUME", "FIXED_X_MIN", "LOAD_X_MAX")
YOUNGS_MODULUS_MPA = 200_000.0
POISSON_RATIO = 0.30
PRESSURE_MPA = 10.0


def _parse_mesh_names(path: Path) -> dict[str, dict[str, int]]:
    """Read ElmerGrid's name-to-ID mapping without assuming stable numeric IDs."""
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


def _validate_converted_mesh(mesh_dir: Path, names: dict[str, dict[str, int]]) -> dict[str, int]:
    """Check that the named volume and both triangular boundary groups survived import."""
    required_files = ("mesh.header", "mesh.nodes", "mesh.elements", "mesh.boundary")
    for filename in required_files:
        if not (mesh_dir / filename).is_file():
            raise FileNotFoundError(mesh_dir / filename)

    missing_bodies = set(EXPECTED_GROUPS[:1]) - set(names["bodies"])
    missing_boundaries = set(EXPECTED_GROUPS[1:]) - set(names["boundaries"])
    if missing_bodies or missing_boundaries:
        raise ValueError(
            "ElmerGrid did not preserve required physical-group names. "
            f"Missing bodies={sorted(missing_bodies)}, "
            f"missing boundaries={sorted(missing_boundaries)}. "
            "Inspect mesh.names and ElmerGrid output before proceeding."
        )

    body_id = names["bodies"]["BAR_VOLUME"]
    fixed_id = names["boundaries"]["FIXED_X_MIN"]
    load_id = names["boundaries"]["LOAD_X_MAX"]
    tetrahedra = 0
    body_elements = 0
    for line in (mesh_dir / "mesh.elements").read_text().splitlines():
        fields = line.split()
        if len(fields) < 7:
            continue
        element_body, element_type = int(fields[1]), int(fields[2])
        if element_body == body_id:
            body_elements += 1
            if element_type != 504:
                raise ValueError(
                    f"Expected Elmer linear tetrahedron type 504; found {element_type}."
                )
            tetrahedra += 1

    boundary_counts = {fixed_id: 0, load_id: 0}
    for line in (mesh_dir / "mesh.boundary").read_text().splitlines():
        fields = line.split()
        if len(fields) < 8:
            continue
        boundary_id, element_type = int(fields[1]), int(fields[4])
        if boundary_id in boundary_counts:
            if element_type != 303:
                raise ValueError(
                    f"Expected linear triangular boundary type 303; found {element_type}."
                )
            boundary_counts[boundary_id] += 1

    if body_elements == 0 or tetrahedra == 0:
        raise ValueError("Elmer mesh contains no tetrahedra assigned to BAR_VOLUME.")
    if not boundary_counts[fixed_id] or not boundary_counts[load_id]:
        raise ValueError(
            "Elmer mesh has an empty fixed or loaded boundary group: "
            f"{boundary_counts}."
        )

    return {
        "tetrahedra": tetrahedra,
        "fixed_boundary_triangles": boundary_counts[fixed_id],
        "loaded_boundary_triangles": boundary_counts[load_id],
        "body_id": body_id,
        "fixed_boundary_id": fixed_id,
        "loaded_boundary_id": load_id,
    }


def _render_sif(body_id: int, fixed_boundary_id: int, loaded_boundary_id: int) -> str:
    """Create a one-step StressSolver case using Elmer's documented normal traction."""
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
End

Body 1
  Name = "Axial bar"
  Target Bodies(1) = {body_id}
  Equation = 1
  Material = 1
End

Equation 1
  Active Solvers(1) = 1
End

Material 1
  Name = "Generic illustrative structural steel"
  Youngs Modulus = Real {YOUNGS_MODULUS_MPA:.12g}
  Poisson Ratio = Real {POISSON_RATIO:.12g}
End

Solver 1
  Equation = "Stress Analysis"
  Procedure = "StressSolve" "StressSolver"
  Variable = -dofs 3 Displacement
  Linear System Solver = Iterative
  Linear System Iterative Method = BiCGStab
  Linear System Preconditioning = ILU0
  Linear System Max Iterations = 5000
  Linear System Convergence Tolerance = 1.0e-10
  Linear System Abort Not Converged = Logical True
  Nonlinear System Max Iterations = 1
  Nonlinear System Convergence Tolerance = 1.0e-8
  Calculate Stresses = Logical True
  Calculate Loads = Logical True
  Displace Mesh = Logical False
End

Solver 2
  Exec Solver = After Simulation
  Equation = "ResultOutput"
  Procedure = "ResultOutputSolve" "ResultOutputSolver"
  Output File Name = "elmer_result"
  Vtu Format = Logical True
  Save Bulk Only = Logical True
End

Boundary Condition 1
  Name = "Fully fixed X-min face"
  Target Boundaries(1) = {fixed_boundary_id}
  Displacement 1 = Real 0.0
  Displacement 2 = Real 0.0
  Displacement 3 = Real 0.0
End

Boundary Condition 2
  Name = "Compressive X-max pressure"
  Target Boundaries(1) = {loaded_boundary_id}
  Normal Force = Real {-PRESSURE_MPA:.12g}
End
"""


def _run(command: list[str], cwd: Path, timeout: int, log_path: Path) -> float:
    started = time.perf_counter()
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False
    )
    elapsed = time.perf_counter() - started
    log_path.write_text(
        result.stdout + ("\n--- STDERR ---\n" + result.stderr if result.stderr else ""),
        encoding="utf-8",
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}. "
            f"Inspect {log_path}.\n{(result.stdout + result.stderr)[-3000:]}"
        )
    return elapsed


def run_case(element_size_mm: float, elmer_grid: str, elmer_solver: str) -> dict[str, object]:
    stem = f"axial_bar_{element_size_mm:g}mm".replace(".", "p")
    source_mesh = RUN_DIR / f"{stem}.msh"
    if not source_mesh.is_file():
        raise FileNotFoundError(
            f"{source_mesh} is missing. Run scripts/run_shiv_engine_axial_bar_benchmark.py "
            "first to generate the shared Gmsh meshes."
        )

    case_dir = RUN_DIR / f"elmer_{stem}"
    case_dir.mkdir(parents=True, exist_ok=True)
    local_mesh = case_dir / source_mesh.name
    shutil.copy2(source_mesh, local_mesh)
    mesh_dir = case_dir / "mesh"

    grid_runtime = _run(
        [
            elmer_grid, "14", "2", local_mesh.name,
            "-autoclean", "-names", "-decimals", "12", "-out", "mesh",
        ],
        case_dir,
        300,
        case_dir / "elmergrid.log",
    )
    names = _parse_mesh_names(mesh_dir / "mesh.names")
    mesh_info = _validate_converted_mesh(mesh_dir, names)
    sif = _render_sif(
        mesh_info["body_id"],
        mesh_info["fixed_boundary_id"],
        mesh_info["loaded_boundary_id"],
    )
    (case_dir / "case.sif").write_text(sif, encoding="utf-8")
    (case_dir / "ELMERSOLVER_STARTINFO").write_text("case.sif\n", encoding="utf-8")

    solver_runtime = _run(
        [elmer_solver],
        case_dir,
        1800,
        case_dir / "elmersolver.log",
    )

    try:
        import pyvista as pv

        vtu_files = sorted(case_dir.glob("*.vtu"))
        if not vtu_files:
            raise RuntimeError(
                f"Elmer completed but produced no VTU output in {case_dir}. "
                "Inspect case.sif and elmersolver.log."
            )
        output_mesh = pv.read(str(vtu_files[-1]))
        point_arrays = list(output_mesh.point_data.keys())
        cell_arrays = list(output_mesh.cell_data.keys())
        output_fields = {
            "files": [path.name for path in vtu_files],
            "points": int(output_mesh.n_points),
            "cells": int(output_mesh.n_cells),
            "point_arrays": point_arrays,
            "cell_arrays": cell_arrays,
        }
    except ImportError as exc:
        raise RuntimeError("PyVista is required to inspect Elmer VTU output.") from exc

    return {
        "mesh_size_mm": element_size_mm,
        "source_mesh_sha256": hashlib.sha256(source_mesh.read_bytes()).hexdigest(),
        "elmergrid_runtime_seconds": grid_runtime,
        "elmersolver_runtime_seconds": solver_runtime,
        "elmer_mesh": mesh_info,
        "mesh_names": names,
        "output": output_fields,
        "case_directory": str(case_dir.relative_to(ROOT)),
    }


def main() -> None:
    elmer_grid = shutil.which("ElmerGrid")
    elmer_solver = shutil.which("ElmerSolver")
    if not elmer_grid or not elmer_solver:
        missing = [
            name for name, path in (("ElmerGrid", elmer_grid), ("ElmerSolver", elmer_solver))
            if path is None
        ]
        raise RuntimeError(
            "Missing Elmer executable(s): " + ", ".join(missing)
            + ". Install a compatible Elmer FEM build and ensure both commands are on PATH."
        )

    results = [
        run_case(size, elmer_grid, elmer_solver)
        for size in MESH_SIZES_MM
    ]
    output = {
        "benchmark": "SHIV ENGINE axial compression bar — Elmer import/solve smoke test",
        "status": "solver_completed_fields_inspected",
        "units": "mm, N, MPa",
        "element_type": "linear tetrahedra (Elmer type 504)",
        "elmer_grid_executable": elmer_grid,
        "elmer_solver_executable": elmer_solver,
        "material": {
            "youngs_modulus_mpa": YOUNGS_MODULUS_MPA,
            "poisson_ratio": POISSON_RATIO,
        },
        "pressure_mpa": PRESSURE_MPA,
        "load_sign_convention": (
            "Normal Force = -10 MPa on the outward-facing X-max boundary; "
            "the negative sign produces compression."
        ),
        "results": results,
        "limitation": (
            "This smoke test confirms mesh conversion, named-group mapping, "
            "solver completion and output-field availability. It does not yet "
            "compute cross-solver displacement/stress errors or certify equilibrium."
        ),
    }
    result_path = RUN_DIR / "elmer_import_smoke.json"
    result_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Elmer smoke test completed for {len(results)} mesh levels.")
    for result in results:
        output_fields = result["output"]
        print(
            f"{result['mesh_size_mm']:5.2f} mm | "
            f"{result['elmer_mesh']['tetrahedra']:,} tetrahedra | "
            f"boundaries fixed/load="
            f"{result['elmer_mesh']['fixed_boundary_triangles']}/"
            f"{result['elmer_mesh']['loaded_boundary_triangles']} | "
            f"point fields={output_fields['point_arrays']} | "
            f"cell fields={output_fields['cell_arrays']} | "
            f"ElmerSolver={result['elmersolver_runtime_seconds']:.2f} s"
        )
    print(f"Machine-readable output: {result_path}")


if __name__ == "__main__":
    main()

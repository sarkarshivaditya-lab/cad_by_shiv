"""Generate and solve the cantilever mesh-convergence benchmark.

Run from the repository root:
    python scripts/run_cantilever_benchmark.py

Units: STEP coordinates in mm, force in N, material stress in MPa.
The benchmark uses linear C3D4 tetrahedra and a fully fixed x-min face.
"""
from __future__ import annotations

from pathlib import Path

from cadshiv.calculix import run_calculix
from cadshiv.config import load_materials
from cadshiv.inp import export_calculix_inp
from cadshiv.mesh import mesh_step

ROOT = Path(__file__).resolve().parents[1]
STEP_PATH = ROOT / "assets" / "models" / "benchmark_cantilever.step"
RUNS = ROOT / "runs"
MESH_CASES = (
    (3.0, "benchmark_cantilever"),
    (2.0, "benchmark_2mm"),
    (1.0, "benchmark_1mm"),
    (0.75, "benchmark_075mm"),
    (0.5, "benchmark_05mm"),
)
STEEL_NAME = "Structural steel (generic illustrative)"
LOAD_N = 1.0


def run_case(element_size_mm: float, stem: str, material) -> dict[str, int]:
    """Mesh, export and solve one case, retaining all solver artifacts."""
    mesh_path = RUNS / f"{stem}.msh"
    input_path = RUNS / f"{stem}.inp"

    counts = mesh_step(STEP_PATH, mesh_path, element_size_mm)
    print(
        f"  Mesh: {counts['nodes']:,} nodes, "
        f"{counts['tetrahedra']:,} tetrahedra"
    )
    export_calculix_inp(
        mesh_path,
        input_path,
        material,
        cantilever_load_n=LOAD_N,
    )
    print(f"  Solving {input_path.name} ...")
    run_calculix(input_path)
    print(f"  Solver outputs retained in {RUNS}")
    return counts


def main() -> None:
    if not STEP_PATH.is_file():
        raise FileNotFoundError(
            f"Missing {STEP_PATH}. Run "
            "'python scripts/create_benchmark_beam.py' first."
        )

    materials = load_materials(ROOT / "config" / "materials.json")
    material = materials[STEEL_NAME]
    RUNS.mkdir(parents=True, exist_ok=True)

    print("Cantilever mesh-convergence benchmark")
    print("Geometry: 100 x 10 x 10 mm | Load: 1 N downward | Material: generic steel")
    print("Element type: linear tetrahedral C3D4")
    print()
    for size, stem in MESH_CASES:
        print(f"[{size:g} mm] {stem}")
        counts = run_case(size, stem, material)
        print(f"  Completed: {counts['nodes']:,} nodes")
        print()

    print("All cases solved. Generate the comparison report with:")
    print("  python scripts/benchmark_report.py")


if __name__ == "__main__":
    main()

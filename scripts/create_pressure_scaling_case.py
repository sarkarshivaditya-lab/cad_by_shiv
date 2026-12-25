from pathlib import Path

from cadshiv.config import load_materials
from cadshiv.inp import FixedSupport, SurfacePressure, export_calculix_inp


def main() -> None:
    mesh_path = Path("runs/benchmark_075mm.msh")
    output_path = Path("runs/benchmark_pressure_01.inp")
    materials = load_materials("config/materials.json")
    steel = materials["Structural steel (generic illustrative)"]

    result = export_calculix_inp(
        mesh_path,
        output_path,
        steel,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[
            SurfacePressure(
                axis="z",
                position="max",
                pressure_mpa=0.0001,
            )
        ],
    )
    print(f"Created {output_path}")
    print(result)
    print("Expected pressure resultant: -0.1 N in global Z")
    print("Support RF totals are included in the CalculiX input deck.")


if __name__ == "__main__":
    main()

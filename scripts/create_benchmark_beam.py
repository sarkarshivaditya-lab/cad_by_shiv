"""Create a dimensioned cantilever-beam STEP benchmark in millimetres.

Benchmark geometry: 100 mm long, 10 mm wide, 10 mm high.
The x=0 end is intended to be fixed; a downward load is applied near x=100.
"""
from pathlib import Path

import gmsh


def main() -> None:
    output = Path("assets/models/benchmark_cantilever.step")
    output.parent.mkdir(parents=True, exist_ok=True)

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cantilever_benchmark")
        gmsh.model.occ.addBox(0.0, 0.0, 0.0, 100.0, 10.0, 10.0)
        gmsh.model.occ.synchronize()
        gmsh.write(str(output))
    finally:
        gmsh.finalize()

    print(f"Created {output} (100 x 10 x 10 mm)")


if __name__ == "__main__":
    main()

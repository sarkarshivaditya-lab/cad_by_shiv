"""Generate an exploratory second-order tetrahedral mesh without solving it."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import meshio

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cadshiv.mesh import mesh_step


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--element-size", type=float, default=2.0)
    parser.add_argument("--refine-edge", type=int, action="append", default=[])
    parser.add_argument("--refinement-size", type=float)
    parser.add_argument("--refinement-radius", type=float, default=4.0)
    args = parser.parse_args()

    result = mesh_step(
        args.step,
        args.output,
        args.element_size,
        refinement_edges=tuple(args.refine_edge),
        refinement_size=args.refinement_size,
        refinement_radius=args.refinement_radius,
        element_order=2,
    )
    mesh = meshio.read(args.output)
    type_counts = {
        cell.type: sum(len(block.data) for block in mesh.cells if block.type == cell.type)
        for cell in mesh.cells
    }
    print(f"Wrote exploratory C3D10 mesh: {args.output}")
    print(f"Nodes: {result['nodes']}; C3D10 elements: {result['tetrahedra']}")
    print(f"Cell blocks: {type_counts}")
    print(
        "Corner-node quality: "
        f"{result['quality_status']} "
        f"(minimum mean-ratio={result['minimum_quality']:.5g})"
    )
    print(
        "WARNING: this mesh is not yet supported by the CalculiX deck exporter "
        "or the named-face pressure/reaction accounting workflow. Do not solve "
        "it by manually changing the element keyword."
    )


if __name__ == "__main__":
    main()

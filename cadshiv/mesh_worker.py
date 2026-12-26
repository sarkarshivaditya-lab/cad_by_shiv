"""Subprocess entry point for native Gmsh meshing.

Running this module in a separate interpreter keeps Gmsh's native meshing work
out of Streamlit's script thread.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from cadshiv.mesh import mesh_step


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a CAD tetrahedral mesh.")
    parser.add_argument("step_path", type=Path)
    parser.add_argument("output_path", type=Path)
    parser.add_argument("element_size", type=float)
    args = parser.parse_args()

    result = mesh_step(args.step_path, args.output_path, args.element_size)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

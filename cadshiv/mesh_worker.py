"""Isolated worker for all native Gmsh/OpenCASCADE operations."""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from cadshiv.geometry import inspect_step
from cadshiv.mesh import mesh_step


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect or mesh a STEP CAD model.")
    subparsers = parser.add_subparsers(dest="operation", required=True)
    inspect_parser = subparsers.add_parser("inspect")
    inspect_parser.add_argument("step_path", type=Path)
    mesh_parser = subparsers.add_parser("mesh")
    mesh_parser.add_argument("step_path", type=Path)
    mesh_parser.add_argument("output_path", type=Path)
    mesh_parser.add_argument("element_size", type=float)
    args = parser.parse_args()
    if args.operation == "inspect":
        result = asdict(inspect_step(args.step_path))
    else:
        result = mesh_step(args.step_path, args.output_path, args.element_size)
    print(json.dumps(result))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

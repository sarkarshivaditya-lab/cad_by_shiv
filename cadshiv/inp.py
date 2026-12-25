"""Export linear tetrahedral Gmsh meshes to CalculiX input decks."""
from __future__ import annotations

import re
from pathlib import Path

import meshio
import numpy as np

from cadshiv.config import Material


def _material_name(name: str) -> str:
    """Return a CalculiX-safe material identifier."""
    result = re.sub(r"[^A-Za-z0-9_]", "_", name)
    result = re.sub(r"_+", "_", result).strip("_")
    if not result:
        raise ValueError("Material name must contain letters or numbers.")
    return result[:80]


def export_calculix_inp(
    mesh_path: str | Path,
    output_path: str | Path,
    material: Material,
) -> dict[str, int]:
    """Export a Gmsh mesh with linear tetrahedra as a CalculiX input deck.

    Coordinates are written unchanged. The caller must ensure that the
    geometry length unit is consistent with the material stress unit
    (for example, mm with MPa).
    """
    source = Path(mesh_path)
    destination = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(source)
    if source.resolve() == destination.resolve():
        raise ValueError("Input mesh and output deck must be different files.")

    material.validate()
    mesh = meshio.read(source)

    points = np.asarray(mesh.points, dtype=float)
    if points.ndim != 2 or points.shape[1] < 3:
        raise ValueError("Mesh must contain three-dimensional node coordinates.")
    points = points[:, :3]
    if len(points) == 0 or not np.isfinite(points).all():
        raise ValueError("Mesh contains no nodes or invalid coordinates.")

    tetra_blocks: list[np.ndarray] = []
    unsupported: set[str] = set()
    for block in mesh.cells:
        if block.type == "tetra":
            tetra_blocks.append(np.asarray(block.data, dtype=int))
        elif block.type in {
            "tetra10", "hexahedron", "hexahedron20", "hexahedron27",
            "wedge", "wedge15", "pyramid",
        }:
            unsupported.add(block.type)

    if unsupported:
        raise ValueError(
            "Unsupported 3D element types: "
            + ", ".join(sorted(unsupported))
            + ". Only linear tetrahedra are supported."
        )
    if not tetra_blocks:
        raise ValueError("Mesh contains no linear tetrahedral elements.")

    tetrahedra = np.vstack(tetra_blocks)
    if tetrahedra.ndim != 2 or tetrahedra.shape[1] != 4:
        raise ValueError("Invalid linear tetrahedral connectivity.")
    if np.any(tetrahedra < 0) or np.any(tetrahedra >= len(points)):
        raise ValueError("Mesh contains invalid node references.")

    # Reject degenerate tetrahedra rather than exporting a singular mesh.
    a = points[tetrahedra[:, 1]] - points[tetrahedra[:, 0]]
    b = points[tetrahedra[:, 2]] - points[tetrahedra[:, 0]]
    c = points[tetrahedra[:, 3]] - points[tetrahedra[:, 0]]
    six_volumes = np.einsum("ij,ij->i", a, np.cross(b, c))
    scale = max(float(np.ptp(points, axis=0).max()), 1.0)
    if np.any(np.abs(six_volumes) <= np.finfo(float).eps * scale**3 * 100):
        raise ValueError("Mesh contains degenerate or near-zero-volume tetrahedra.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    mat_name = _material_name(material.name)

    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("*HEADING\n")
        handle.write("CAD by Shiv - linear tetrahedral mesh\n")
        handle.write("*NODE\n")
        for node_id, point in enumerate(points, start=1):
            handle.write(
                f"{node_id}, {point[0]:.16g}, {point[1]:.16g}, {point[2]:.16g}\n"
            )

        handle.write("*ELEMENT, TYPE=C3D4, ELSET=EALL\n")
        for element_id, connectivity in enumerate(tetrahedra, start=1):
            node_ids = connectivity + 1
            handle.write(
                f"{element_id}, "
                + ", ".join(str(int(node)) for node in node_ids)
                + "\n"
            )

        handle.write(f"*MATERIAL, NAME={mat_name}\n")
        handle.write("*ELASTIC\n")
        handle.write(
            f"{material.youngs_modulus_mpa:.16g}, "
            f"{material.poisson_ratio:.16g}\n"
        )
        handle.write(f"*SOLID SECTION, ELSET=EALL, MATERIAL={mat_name}\n")

    return {"nodes": len(points), "tetrahedra": len(tetrahedra)}

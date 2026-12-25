"""Export linear tetrahedral Gmsh meshes to CalculiX input decks."""
from __future__ import annotations

from dataclasses import dataclass
import math
import re
from pathlib import Path
from typing import Sequence

import meshio
import numpy as np

from cadshiv.config import Material


@dataclass(frozen=True)
class FixedSupport:
    """Fully constrain nodes on a coordinate-extreme face."""

    axis: str
    position: str
    tolerance: float | None = None


@dataclass(frozen=True)
class NodalForce:
    """Distribute a total force over nodes on a coordinate-extreme face."""

    axis: str
    position: str
    direction: tuple[float, float, float]
    total_force_n: float
    tolerance: float | None = None


def _material_name(name: str) -> str:
    """Return a CalculiX-safe material identifier."""
    result = re.sub(r"[^A-Za-z0-9_]", "_", name)
    result = re.sub(r"_+", "_", result).strip("_")
    if not result:
        raise ValueError("Material name must contain letters or numbers.")
    return result[:80]


def _face_nodes(
    points: np.ndarray, axis: str, position: str, tolerance: float | None
) -> np.ndarray:
    """Return 1-based node IDs on the min/max coordinate face."""
    axes = {"x": 0, "y": 1, "z": 2}
    if axis not in axes:
        raise ValueError("Face axis must be 'x', 'y', or 'z'.")
    if position not in {"min", "max"}:
        raise ValueError("Face position must be 'min' or 'max'.")

    coordinate = points[:, axes[axis]]
    span = float(np.ptp(coordinate))
    if span <= 0:
        raise ValueError(f"Mesh has no span along the selected {axis.upper()} axis.")

    if tolerance is None:
        tolerance = max(span * 1e-9, 1e-8)
    elif not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Face-selection tolerance must be finite and positive.")

    target = float(coordinate.min() if position == "min" else coordinate.max())
    return np.flatnonzero(np.abs(coordinate - target) <= tolerance) + 1


def export_calculix_inp(
    mesh_path: str | Path,
    output_path: str | Path,
    material: Material,
    cantilever_load_n: float | None = None,
    *,
    supports: Sequence[FixedSupport] | None = None,
    loads: Sequence[NodalForce] | None = None,
) -> dict[str, int]:
    """Export linear tetrahedra and optional static boundary conditions.

    Coordinates are written unchanged. The caller must ensure that geometry
    length units match the material stress unit (for example, mm with MPa).

    Generic supports fully constrain all three translations on selected
    coordinate-extreme faces. Generic forces are total forces in newtons;
    their direction vectors are normalised and the force is shared equally
    among selected nodes. This is a nodal-force prototype, not surface pressure.
    The legacy cantilever_load_n option remains for benchmark compatibility.
    """
    source = Path(mesh_path)
    destination = Path(output_path)

    if not source.is_file():
        raise FileNotFoundError(source)
    if source.resolve() == destination.resolve():
        raise ValueError("Input mesh and output deck must be different files.")

    material.validate()
    if cantilever_load_n is not None and (
        not math.isfinite(cantilever_load_n) or cantilever_load_n <= 0
    ):
        raise ValueError("Cantilever load must be a finite positive force in newtons.")
    if cantilever_load_n is not None and (supports is not None or loads is not None):
        raise ValueError("Use either the legacy cantilever load or generic BCs, not both.")
    if (supports is None) != (loads is None):
        raise ValueError("Generic analysis requires at least one support and one load.")
    if supports is not None and (not supports or not loads):
        raise ValueError("Generic analysis requires at least one support and one load.")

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

    support_sets: list[tuple[str, np.ndarray]] = []
    load_sets: list[tuple[str, np.ndarray, np.ndarray, float]] = []
    if cantilever_load_n is not None:
        support_sets.append(("FIXED", _face_nodes(points, "x", "min", None)))
        direction = np.array([0.0, 0.0, -1.0])
        load_sets.append((
            "LOAD_FACE", _face_nodes(points, "x", "max", None),
            direction, cantilever_load_n,
        ))
    elif supports is not None and loads is not None:
        for index, support in enumerate(supports, start=1):
            nodes = _face_nodes(points, support.axis, support.position, support.tolerance)
            support_sets.append((f"SUPPORT_{index}", nodes))
        for index, load in enumerate(loads, start=1):
            if not math.isfinite(load.total_force_n) or load.total_force_n <= 0:
                raise ValueError("Total force must be finite and positive.")
            direction = np.asarray(load.direction, dtype=float)
            if direction.shape != (3,) or not np.isfinite(direction).all():
                raise ValueError("Force direction must contain three finite components.")
            magnitude = float(np.linalg.norm(direction))
            if magnitude <= 0:
                raise ValueError("Force direction must be nonzero.")
            direction = direction / magnitude
            nodes = _face_nodes(points, load.axis, load.position, load.tolerance)
            load_sets.append((f"LOAD_{index}", nodes, direction, load.total_force_n))

    for support_name, support_nodes in support_sets:
        for load_name, load_nodes, _, _ in load_sets:
            if np.intersect1d(support_nodes, load_nodes).size:
                raise ValueError(
                    f"Support set {support_name} overlaps load set {load_name}."
                )

    destination.parent.mkdir(parents=True, exist_ok=True)
    mat_name = _material_name(material.name)
    has_step = bool(support_sets or load_sets)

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

        for set_name, nodes in support_sets + [
            (name, nodes) for name, nodes, _, _ in load_sets
        ]:
            handle.write(f"*NSET, NSET={set_name}\n")
            for start in range(0, len(nodes), 16):
                handle.write(
                    ", ".join(str(int(value)) for value in nodes[start:start + 16])
                    + "\n"
                )

        if has_step:
            handle.write("*STEP\n")
            handle.write("*STATIC\n")
            # Initial increment, step time, minimum increment, maximum increment.
            handle.write("0.1, 1., 1e-5, 0.1\n")
            handle.write("*BOUNDARY\n")
            for set_name, _ in support_sets:
                handle.write(f"{set_name}, 1, 3, 0.\n")
            handle.write("*CLOAD\n")
            for _, nodes, direction, total_force in load_sets:
                nodal_force = direction * (total_force / len(nodes))
                for node_id in nodes:
                    for dof, component in enumerate(nodal_force, start=1):
                        if component != 0:
                            handle.write(
                                f"{int(node_id)}, {dof}, {component:.16g}\n"
                            )
            handle.write("*NODE FILE\n")
            handle.write("U\n")
            handle.write("*EL FILE\n")
            handle.write("S\n")
            handle.write("*END STEP\n")

    result = {"nodes": len(points), "tetrahedra": len(tetrahedra)}
    if cantilever_load_n is not None:
        result["fixed_face_nodes"] = len(support_sets[0][1])
        result["loaded_face_nodes"] = len(load_sets[0][1])
    elif supports is not None and loads is not None:
        result["support_nodes"] = sum(len(nodes) for _, nodes in support_sets)
        result["loaded_nodes"] = sum(len(nodes) for _, nodes, _, _ in load_sets)
    return result

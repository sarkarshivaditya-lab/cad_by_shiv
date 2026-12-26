"""Export linear tetrahedral Gmsh meshes to CalculiX input decks."""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import meshio
import numpy as np

from cadshiv.config import Material
from cadshiv.faces import (
    face_manifest_path,
    load_face_manifest,
    selected_surface_tags,
    sha256_file,
)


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


@dataclass(frozen=True)
class SurfacePressure:
    """Apply inward pressure to a coordinate-extreme planar boundary patch."""

    axis: str
    position: str
    pressure_mpa: float
    tolerance: float | None = None


@dataclass(frozen=True)
class NamedFixedSupport:
    """Fully constrain translations on one or more persistent CAD face IDs."""

    face_ids: tuple[str, ...]


@dataclass(frozen=True)
class NamedSurfacePressure:
    """Apply inward pressure to one or more persistent CAD face IDs."""

    face_ids: tuple[str, ...]
    pressure_mpa: float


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


def _boundary_pressure_faces(
    points: np.ndarray,
    tetrahedra: np.ndarray,
    axis: str,
    position: str,
    tolerance: float | None,
) -> list[tuple[int, int]]:
    """Return (1-based element ID, CalculiX tetra face number) on an exterior plane."""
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

    # CalculiX C3D4 face numbering: P1=(1,2,3), P2=(1,4,2),
    # P3=(2,4,3), P4=(3,4,1).
    local_faces = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))
    face_owners: dict[tuple[int, int, int], list[tuple[int, int]]] = {}
    for element_index, tetra in enumerate(tetrahedra, start=1):
        for face_number, local in enumerate(local_faces, start=1):
            key = tuple(sorted(int(tetra[index]) for index in local))
            face_owners.setdefault(key, []).append((element_index, face_number))

    selected: list[tuple[int, int]] = []
    for node_key, owners in face_owners.items():
        if len(owners) == 1 and np.all(np.abs(coordinate[list(node_key)] - target) <= tolerance):
            selected.append(owners[0])
    if not selected:
        raise ValueError(
            f"No exterior triangular faces found on the {position} {axis.upper()} plane."
        )
    return selected


def _cad_face_pressure_faces(
    mesh_path: Path,
    mesh: meshio.Mesh,
    tetrahedra: np.ndarray,
    face_ids: tuple[str, ...],
) -> list[tuple[int, int]]:
    """Resolve CAD face IDs through Gmsh geometric tags to exterior C3D4 facets."""
    manifest = load_face_manifest(face_manifest_path(mesh_path))
    if manifest.get("mesh_sha256") != sha256_file(mesh_path):
        raise ValueError("CAD face manifest is stale: its mesh hash does not match.")
    selected_tags = selected_surface_tags(manifest, face_ids)

    geometrical = mesh.cell_data.get("gmsh:geometrical")
    if geometrical is None or len(geometrical) != len(mesh.cells):
        raise ValueError("Mesh has no Gmsh geometric tags; CAD face selection is unavailable.")

    selected_triangles: set[tuple[int, int, int]] = set()
    found_tags: set[int] = set()
    for cell, tags in zip(mesh.cells, geometrical):
        if cell.type != "triangle":
            continue
        for triangle, tag in zip(cell.data, tags):
            tag = int(tag)
            if tag in selected_tags:
                found_tags.add(tag)
                selected_triangles.add(tuple(sorted(int(node) for node in triangle)))
    if found_tags != selected_tags:
        missing = sorted(selected_tags - found_tags)
        raise ValueError(
            "Selected CAD face has no surface triangles for tag(s): "
            + ", ".join(map(str, missing))
        )

    local_faces = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))
    owners: dict[tuple[int, int, int], list[tuple[int, int]]] = {}
    for element_index, tetra in enumerate(tetrahedra, start=1):
        for face_number, local in enumerate(local_faces, start=1):
            key = tuple(sorted(int(tetra[index]) for index in local))
            owners.setdefault(key, []).append((element_index, face_number))

    selected: list[tuple[int, int]] = []
    for triangle in selected_triangles:
        adjacent = owners.get(triangle, [])
        if len(adjacent) != 1:
            raise ValueError(
                "Selected CAD face contains a triangle that is not an exterior C3D4 boundary facet."
            )
        selected.append(adjacent[0])
    if not selected:
        raise ValueError("Selected CAD face contains no exterior C3D4 facets.")
    return sorted(set(selected))


def _cad_face_support_nodes(
    mesh_path: Path,
    mesh: meshio.Mesh,
    tetrahedra: np.ndarray,
    face_ids: tuple[str, ...],
) -> np.ndarray:
    """Resolve CAD face IDs to the unique mesh nodes on their exterior facets."""
    faces = _cad_face_pressure_faces(mesh_path, mesh, tetrahedra, face_ids)
    local_faces = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))
    node_ids = {
        int(node) + 1
        for element, face_number in faces
        for node in tetrahedra[element - 1][list(local_faces[face_number - 1])]
    }
    if not node_ids:
        raise ValueError("Selected CAD support faces contain no mesh nodes.")
    return np.asarray(sorted(node_ids), dtype=int)


def export_calculix_inp(
    mesh_path: str | Path,
    output_path: str | Path,
    material: Material,
    cantilever_load_n: float | None = None,
    *,
    supports: Sequence[FixedSupport | NamedFixedSupport] | None = None,
    loads: Sequence[NodalForce] | None = None,
    pressures: Sequence[SurfacePressure | NamedSurfacePressure] | None = None,
) -> dict[str, int]:
    """Export linear tetrahedra and optional static boundary conditions.

    Coordinates are written unchanged. The caller must ensure geometry length
    units match the material stress unit (for example, mm and MPa). Generic
    supports fully constrain translations. Nodal forces are shared equally
    across selected nodes. Positive C3D4 surface pressure acts inward on the
    selected exterior faces. Coordinate pressures use global XYZ extrema;
    NamedSurfacePressure and NamedFixedSupport resolve CAD face IDs through
    the mesh sidecar manifest. Named supports constrain every node on the
    selected exterior CAD faces.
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
    if cantilever_load_n is not None and (
        supports is not None or loads is not None or pressures is not None
    ):
        raise ValueError("Use either the legacy cantilever load or generic BCs, not both.")
    if supports is None and (loads is not None or pressures is not None):
        raise ValueError("Generic loads require at least one support.")
    if supports is not None and (
        not supports or not (loads or pressures)
    ):
        raise ValueError("Generic analysis requires at least one support and one load.")
    if loads is not None and not loads:
        raise ValueError("Loads must not be an empty sequence.")
    if pressures is not None and not pressures:
        raise ValueError("Pressures must not be an empty sequence.")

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

    a = points[tetrahedra[:, 1]] - points[tetrahedra[:, 0]]
    b = points[tetrahedra[:, 2]] - points[tetrahedra[:, 0]]
    c = points[tetrahedra[:, 3]] - points[tetrahedra[:, 0]]
    six_volumes = np.einsum("ij,ij->i", a, np.cross(b, c))
    # Scale the degeneracy threshold to each element, not the whole model.
    # A global bounding-box scale can incorrectly reject small valid elements
    # in long or strongly graded meshes.
    edge_vectors = (a, b, c, b - a, c - a, c - b)
    local_scales = np.maximum.reduce(
        [np.linalg.norm(edge, axis=1) for edge in edge_vectors]
    )
    volume_tolerances = np.finfo(float).eps * local_scales**3 * 100
    if np.any(np.abs(six_volumes) <= volume_tolerances):
        raise ValueError("Mesh contains degenerate or near-zero-volume tetrahedra.")

    # CalculiX C3D4 connectivity must use a consistent positive orientation.
    # Swapping the first two local nodes preserves the physical tetrahedron
    # while making its signed volume positive. Face numbers are derived only
    # after this normalisation, so pressure assignments follow the final deck.
    inverted = six_volumes < 0
    if np.any(inverted):
        tetrahedra[inverted, 0], tetrahedra[inverted, 1] = (
            tetrahedra[inverted, 1].copy(),
            tetrahedra[inverted, 0].copy(),
        )

    support_sets: list[tuple[str, np.ndarray]] = []
    load_sets: list[tuple[str, np.ndarray, np.ndarray, float]] = []
    pressure_sets: list[tuple[str, list[tuple[int, int]], float]] = []
    if cantilever_load_n is not None:
        support_sets.append(("FIXED", _face_nodes(points, "x", "min", None)))
        load_sets.append((
            "LOAD_FACE", _face_nodes(points, "x", "max", None),
            np.array([0.0, 0.0, -1.0]), cantilever_load_n,
        ))
    elif supports is not None:
        for index, support in enumerate(supports, start=1):
            if isinstance(support, NamedFixedSupport):
                nodes = _cad_face_support_nodes(
                    source, mesh, tetrahedra, support.face_ids
                )
            elif isinstance(support, FixedSupport):
                nodes = _face_nodes(
                    points, support.axis, support.position, support.tolerance
                )
            else:
                raise TypeError(
                    "Support entries must be FixedSupport or NamedFixedSupport."
                )
            support_sets.append((f"SUPPORT_{index}", nodes))
        for index, load in enumerate(loads or (), start=1):
            if not math.isfinite(load.total_force_n) or load.total_force_n <= 0:
                raise ValueError("Total force must be finite and positive.")
            direction = np.asarray(load.direction, dtype=float)
            if direction.shape != (3,) or not np.isfinite(direction).all():
                raise ValueError("Force direction must contain three finite components.")
            magnitude = float(np.linalg.norm(direction))
            if not math.isfinite(magnitude) or magnitude <= 0:
                raise ValueError("Force direction must be finite and nonzero.")
            direction = direction / magnitude
            nodes = _face_nodes(points, load.axis, load.position, load.tolerance)
            load_sets.append((f"LOAD_{index}", nodes, direction, load.total_force_n))
        for index, pressure in enumerate(pressures or (), start=1):
            if not math.isfinite(pressure.pressure_mpa) or pressure.pressure_mpa <= 0:
                raise ValueError("Surface pressure must be finite and positive in MPa.")
            if isinstance(pressure, NamedSurfacePressure):
                faces = _cad_face_pressure_faces(source, mesh, tetrahedra, pressure.face_ids)
            elif isinstance(pressure, SurfacePressure):
                faces = _boundary_pressure_faces(
                    points, tetrahedra, pressure.axis, pressure.position, pressure.tolerance
                )
            else:
                raise TypeError("Pressure entries must be SurfacePressure or NamedSurfacePressure.")
            pressure_sets.append((f"PRESSURE_{index}", faces, pressure.pressure_mpa))

    assigned_pressure_faces: set[tuple[int, int]] = set()
    for pressure_name, faces, _ in pressure_sets:
        overlap = assigned_pressure_faces.intersection(faces)
        if overlap:
            raise ValueError(
                f"Pressure set {pressure_name} duplicates {len(overlap)} "
                "already assigned element face(s)."
            )
        assigned_pressure_faces.update(faces)

    for support_name, support_nodes in support_sets:
        for load_name, load_nodes, _, _ in load_sets:
            if np.intersect1d(support_nodes, load_nodes).size:
                raise ValueError(f"Support set {support_name} overlaps load set {load_name}.")
        for pressure_name, faces, _ in pressure_sets:
            support_node_ids = {int(node) for node in support_nodes}
            for element, face in faces:
                face_nodes = {
                    int(node) + 1
                    for node in tetrahedra[element - 1][
                        list(((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))[face - 1])
                    ]
                }
                if face_nodes.issubset(support_node_ids):
                    raise ValueError(
                        f"Pressure face in {pressure_name} is fully constrained by {support_name}."
                    )

    # A single union support set prevents duplicate reaction totals when
    # coordinate-extreme supports intersect along edges or corners.
    deck_support_sets = support_sets
    if len(support_sets) > 1:
        union_nodes = np.unique(np.concatenate([nodes for _, nodes in support_sets]))
        deck_support_sets = [("SUPPORT_ALL", union_nodes)]

    destination.parent.mkdir(parents=True, exist_ok=True)
    mat_name = _material_name(material.name)
    has_step = bool(support_sets or load_sets or pressure_sets)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("*HEADING\nCAD by Shiv - linear tetrahedral mesh\n*NODE\n")
        for node_id, point in enumerate(points, start=1):
            handle.write(f"{node_id}, {point[0]:.16g}, {point[1]:.16g}, {point[2]:.16g}\n")
        handle.write("*ELEMENT, TYPE=C3D4, ELSET=EALL\n")
        for element_id, connectivity in enumerate(tetrahedra, start=1):
            handle.write(f"{element_id}, " + ", ".join(str(int(node)) for node in connectivity + 1) + "\n")
        handle.write(f"*MATERIAL, NAME={mat_name}\n*ELASTIC\n")
        handle.write(f"{material.youngs_modulus_mpa:.16g}, {material.poisson_ratio:.16g}\n")
        handle.write(f"*SOLID SECTION, ELSET=EALL, MATERIAL={mat_name}\n")

        for set_name, nodes in deck_support_sets + [
            (name, nodes) for name, nodes, _, _ in load_sets
        ]:
            handle.write(f"*NSET, NSET={set_name}\n")
            for start in range(0, len(nodes), 16):
                handle.write(", ".join(str(int(value)) for value in nodes[start:start + 16]) + "\n")
        for set_name, faces, _ in pressure_sets:
            element_ids = sorted({element for element, _ in faces})
            handle.write(f"*ELSET, ELSET={set_name}\n")
            for start in range(0, len(element_ids), 16):
                handle.write(", ".join(str(value) for value in element_ids[start:start + 16]) + "\n")

        if has_step:
            handle.write("*STEP\n*STATIC\n0.1, 1., 1e-5, 0.1\n*BOUNDARY\n")
            for set_name, _ in deck_support_sets:
                handle.write(f"{set_name}, 1, 3, 0.\n")
            for set_name, _ in deck_support_sets:
                handle.write(f"*NODE PRINT, NSET={set_name}, TOTALS=ONLY\nRF\n")
            if load_sets:
                handle.write("*CLOAD\n")
                for _, nodes, direction, total_force in load_sets:
                    nodal_force = direction * (total_force / len(nodes))
                    for node_id in nodes:
                        for dof, component in enumerate(nodal_force, start=1):
                            if component != 0:
                                handle.write(f"{int(node_id)}, {dof}, {component:.16g}\n")
            if pressure_sets:
                handle.write("*DLOAD\n")
                for set_name, faces, pressure in pressure_sets:
                    for element_id, face_number in faces:
                        handle.write(f"{element_id}, P{face_number}, {pressure:.16g}\n")
            handle.write("*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n")

    result = {"nodes": len(points), "tetrahedra": len(tetrahedra)}
    if cantilever_load_n is not None:
        result["fixed_face_nodes"] = len(support_sets[0][1])
        result["loaded_face_nodes"] = len(load_sets[0][1])
    elif supports is not None:
        result["support_nodes"] = len(
            np.unique(np.concatenate([nodes for _, nodes in support_sets]))
        )
        result["loaded_nodes"] = sum(len(nodes) for _, nodes, _, _ in load_sets)
        result["pressured_faces"] = sum(len(faces) for _, faces, _ in pressure_sets)
    return result

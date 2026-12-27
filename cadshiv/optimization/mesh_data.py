"""Mesh representation and protected-domain construction for topology optimisation.

The optimiser consumes the existing Gmsh mesh and CAD-face manifest. It does
not re-import STEP or invent new boundary-condition selections.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import meshio
import numpy as np

from cadshiv.faces import face_manifest_path, load_face_manifest, sha256_file
from cadshiv.inp import _cad_face_pressure_faces, _cad_face_support_nodes


@dataclass(frozen=True)
class OptimizationMesh:
    """Deterministic C3D4 mesh data using CalculiX's 1-based IDs."""

    nodes: dict[int, tuple[float, float, float]]
    tetrahedra: dict[int, tuple[int, int, int, int]]
    volumes: dict[int, float]
    adjacency: dict[int, tuple[int, ...]]
    element_incidence: dict[int, tuple[int, ...]]
    support_nodes: frozenset[int]
    pressure_faces: tuple[tuple[int, int], ...]
    protected_elements: frozenset[int]

    @property
    def all_elements(self) -> frozenset[int]:
        return frozenset(self.tetrahedra)

    @property
    def total_volume(self) -> float:
        return float(sum(self.volumes.values()))


def _adjacency(tetrahedra: dict[int, tuple[int, int, int, int]]) -> dict[int, tuple[int, ...]]:
    owners: dict[tuple[int, int, int], list[int]] = {}
    for element, nodes in tetrahedra.items():
        for local in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
            face = tuple(sorted(nodes[index] for index in local))
            owners.setdefault(face, []).append(element)
    neighbors: dict[int, set[int]] = {element: set() for element in tetrahedra}
    for adjacent in owners.values():
        if len(adjacent) > 2:
            raise ValueError("Mesh contains a non-manifold tetrahedral face.")
        if len(adjacent) == 2:
            left, right = adjacent
            neighbors[left].add(right)
            neighbors[right].add(left)
    return {element: tuple(sorted(values)) for element, values in neighbors.items()}


def _incidence(tetrahedra: dict[int, tuple[int, int, int, int]]) -> dict[int, tuple[int, ...]]:
    result: dict[int, list[int]] = {}
    for element, connectivity in tetrahedra.items():
        for node in connectivity:
            result.setdefault(node, []).append(element)
    return {node: tuple(sorted(elements)) for node, elements in result.items()}


def load_optimization_mesh(
    mesh_path: str | Path,
    support_face_ids: tuple[str, ...],
    pressure_face_ids: tuple[str, ...],
) -> OptimizationMesh:
    """Load an existing mesh and resolve selected CAD faces without remeshing."""
    source = Path(mesh_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    if not support_face_ids or not pressure_face_ids:
        raise ValueError("Topology optimisation requires support and pressure face selections.")

    manifest = load_face_manifest(face_manifest_path(source))
    if manifest.get("mesh_sha256") != sha256_file(source):
        raise ValueError("CAD face manifest is stale: its mesh hash does not match.")

    mesh = meshio.read(source)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    if points.ndim != 2 or len(points) < 4 or not np.isfinite(points).all():
        raise ValueError("Mesh contains invalid or insufficient node coordinates.")

    blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not blocks:
        raise ValueError("Mesh contains no linear C3D4 tetrahedra.")
    unsupported = {
        cell.type for cell in mesh.cells
        if cell.type in {"tetra10", "hexahedron", "hexahedron20", "hexahedron27", "wedge", "wedge15", "pyramid"}
    }
    if unsupported:
        raise ValueError("Unsupported 3D element types: " + ", ".join(sorted(unsupported)) + ".")

    connectivity = np.vstack(blocks)
    if connectivity.ndim != 2 or connectivity.shape[1] != 4:
        raise ValueError("Mesh contains invalid C3D4 connectivity.")
    if np.any(connectivity < 0) or np.any(connectivity >= len(points)):
        raise ValueError("Mesh contains invalid node references.")

    a = points[connectivity[:, 1]] - points[connectivity[:, 0]]
    b = points[connectivity[:, 2]] - points[connectivity[:, 0]]
    c = points[connectivity[:, 3]] - points[connectivity[:, 0]]
    signed_six_volumes = np.einsum("ij,ij->i", a, np.cross(b, c))
    volumes_array = np.abs(signed_six_volumes) / 6.0
    if not np.isfinite(volumes_array).all() or np.any(volumes_array <= 0):
        raise ValueError("Mesh contains degenerate tetrahedral elements.")

    # Match export_calculix_inp exactly: positively orient each C3D4 by
    # swapping local nodes 1 and 2 before resolving persistent CAD facets.
    inverted = signed_six_volumes < 0
    if np.any(inverted):
        connectivity = connectivity.copy()
        connectivity[inverted, 0], connectivity[inverted, 1] = (
            connectivity[inverted, 1].copy(),
            connectivity[inverted, 0].copy(),
        )

    nodes = {index + 1: tuple(float(value) for value in point) for index, point in enumerate(points)}
    tetrahedra = {
        index + 1: tuple(int(node) + 1 for node in row)
        for index, row in enumerate(connectivity)
    }
    volumes = {index + 1: float(value) for index, value in enumerate(volumes_array)}

    # Reuse CAD by Shiv's persistent-face resolver. IDs and face numbers follow
    # the same tetrahedron ordering used by export_calculix_inp.
    pressure_faces = tuple(_cad_face_pressure_faces(source, mesh, connectivity, pressure_face_ids))
    support_nodes = frozenset(
        int(node) for node in _cad_face_support_nodes(source, mesh, connectivity, support_face_ids)
    )
    incidence = _incidence(tetrahedra)
    protected = {element for node in support_nodes for element in incidence.get(node, ())}
    protected.update(element for element, _face in pressure_faces)

    return OptimizationMesh(
        nodes=nodes,
        tetrahedra=tetrahedra,
        volumes=volumes,
        adjacency=_adjacency(tetrahedra),
        element_incidence=incidence,
        support_nodes=support_nodes,
        pressure_faces=pressure_faces,
        protected_elements=frozenset(protected),
    )

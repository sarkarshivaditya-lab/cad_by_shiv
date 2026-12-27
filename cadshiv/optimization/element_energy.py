"""C3D4 element strain-energy calculation for topology optimisation."""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

import numpy as np

from cadshiv.config import Material
from cadshiv.optimization.mesh_data import OptimizationMesh


def _elasticity_matrix(material: Material) -> np.ndarray:
    """Return isotropic 3D elasticity matrix for engineering shear strains."""
    young = float(material.youngs_modulus_mpa)
    poisson = float(material.poisson_ratio)
    factor = young / ((1.0 + poisson) * (1.0 - 2.0 * poisson))
    matrix = np.zeros((6, 6), dtype=float)
    matrix[:3, :3] = factor * poisson
    np.fill_diagonal(matrix[:3, :3], factor * (1.0 - poisson))
    shear = factor * (1.0 - 2.0 * poisson) / 2.0
    matrix[3, 3] = shear
    matrix[4, 4] = shear
    matrix[5, 5] = shear
    return matrix


def element_strain_energies(
    mesh: OptimizationMesh,
    nodal_displacements: Mapping[int, Sequence[float]],
    material: Material,
) -> dict[int, float]:
    """Compute total small-strain elastic energy for every linear C3D4 element.

    Displacements and coordinates must use the same length unit. The returned
    energy uses the material's MPa modulus and the mesh's cubic length unit.
    CalculiX FRD displacement values are mapped by their explicit node IDs.
    """
    material.validate()
    required_nodes = {node for connectivity in mesh.tetrahedra.values() for node in connectivity}
    missing = required_nodes.difference(nodal_displacements)
    if missing:
        raise ValueError(f"Displacement field is missing {len(missing)} mesh node(s).")

    elasticity = _elasticity_matrix(material)
    energies: dict[int, float] = {}
    for element, connectivity in mesh.tetrahedra.items():
        coordinates = np.asarray([mesh.nodes[node] for node in connectivity], dtype=float)
        displacements = np.asarray(
            [nodal_displacements[node] for node in connectivity], dtype=float
        )
        if coordinates.shape != (4, 3) or displacements.shape != (4, 3):
            raise ValueError("C3D4 coordinates and nodal displacements must be XYZ triples.")
        if not np.isfinite(coordinates).all() or not np.isfinite(displacements).all():
            raise ValueError("Coordinates and nodal displacements must be finite.")

        jacobian = np.column_stack(
            (coordinates[1] - coordinates[0],
             coordinates[2] - coordinates[0],
             coordinates[3] - coordinates[0])
        )
        determinant = float(np.linalg.det(jacobian))
        volume = abs(determinant) / 6.0
        if not math.isfinite(volume) or volume <= 0:
            raise ValueError(f"Element {element} has invalid tetrahedral geometry.")

        # Shape-function gradients in physical coordinates. The first node's
        # natural gradient is minus the sum of the remaining three.
        natural_gradients = np.asarray(
            [[-1.0, -1.0, -1.0], [1.0, 0.0, 0.0],
             [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
            dtype=float,
        )
        gradients = natural_gradients @ np.linalg.inv(jacobian)

        strain = np.zeros(6, dtype=float)
        for node_index, (dx, dy, dz) in enumerate(gradients):
            ux, uy, uz = displacements[node_index]
            strain[0] += dx * ux
            strain[1] += dy * uy
            strain[2] += dz * uz
            strain[3] += dy * ux + dx * uy
            strain[4] += dz * uy + dy * uz
            strain[5] += dx * uz + dz * ux

        energy = 0.5 * volume * float(strain @ elasticity @ strain)
        if not math.isfinite(energy) or energy < -1e-12:
            raise ValueError(f"Element {element} produced invalid strain energy.")
        energies[element] = max(0.0, energy)
    return energies

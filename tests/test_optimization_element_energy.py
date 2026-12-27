import math

import pytest

from cadshiv.config import Material
from cadshiv.optimization.element_energy import element_strain_energies
from cadshiv.optimization.mesh_data import OptimizationMesh


def _mesh():
    nodes = {
        1: (0.0, 0.0, 0.0),
        2: (1.0, 0.0, 0.0),
        3: (0.0, 1.0, 0.0),
        4: (0.0, 0.0, 1.0),
    }
    tetrahedra = {1: (1, 2, 3, 4)}
    return OptimizationMesh(
        nodes=nodes,
        tetrahedra=tetrahedra,
        volumes={1: 1.0 / 6.0},
        adjacency={1: ()},
        element_incidence={1: (1,), 2: (1,), 3: (1,), 4: (1,)},
        support_nodes=frozenset(),
        pressure_faces=(),
        protected_elements=frozenset(),
    )


def _material():
    return Material("Test", 210000.0, 0.3, 7800.0, 250.0)


def test_rigid_translation_has_zero_strain_energy():
    displacements = {node: (2.0, -3.0, 4.0) for node in range(1, 5)}
    result = element_strain_energies(_mesh(), displacements, _material())
    assert result == {1: pytest.approx(0.0, abs=1e-12)}


def test_affine_uniaxial_strain_matches_elastic_energy():
    mesh = _mesh()
    strain_xx = 1.0e-3
    displacements = {
        node: (strain_xx * xyz[0], 0.0, 0.0)
        for node, xyz in mesh.nodes.items()
    }
    result = element_strain_energies(mesh, displacements, _material())

    young = 210000.0
    poisson = 0.3
    lame_lambda = young * poisson / ((1.0 + poisson) * (1.0 - 2.0 * poisson))
    shear_modulus = young / (2.0 * (1.0 + poisson))
    expected = 0.5 * (1.0 / 6.0) * (lame_lambda + 2.0 * shear_modulus) * strain_xx**2
    assert result[1] == pytest.approx(expected, rel=1e-12)


def test_missing_nodal_displacement_is_rejected():
    displacements = {node: (0.0, 0.0, 0.0) for node in range(1, 4)}
    with pytest.raises(ValueError, match="missing 1 mesh node"):
        element_strain_energies(_mesh(), displacements, _material())


def test_non_finite_displacement_is_rejected():
    displacements = {node: (0.0, 0.0, 0.0) for node in range(1, 5)}
    displacements[4] = (math.nan, 0.0, 0.0)
    with pytest.raises(ValueError, match="finite"):
        element_strain_energies(_mesh(), displacements, _material())

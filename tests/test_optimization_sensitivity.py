import pytest

from cadshiv.optimization.mesh_data import OptimizationMesh
from cadshiv.optimization.sensitivity import (
    active_volume_fraction,
    choose_active_elements,
    filtered_sensitivities,
    sensitivity_neighborhoods,
)


@pytest.fixture
def mesh():
    nodes = {
        1: (0.0, 0.0, 0.0), 2: (1.0, 0.0, 0.0),
        3: (0.0, 1.0, 0.0), 4: (0.0, 0.0, 1.0),
        5: (0.0, 0.0, -1.0), 6: (0.0, 0.0, -2.0),
    }
    tetrahedra = {1: (1, 2, 3, 4), 2: (1, 3, 2, 5), 3: (1, 3, 5, 6)}
    return OptimizationMesh(
        nodes=nodes,
        tetrahedra=tetrahedra,
        volumes={1: 1 / 6, 2: 1 / 6, 3: 1 / 6},
        adjacency={1: (2,), 2: (1, 3), 3: (2,)},
        element_incidence={1: (1, 2, 3), 2: (1, 2), 3: (1, 2, 3), 4: (1,), 5: (2, 3), 6: (3,)},
        support_nodes=frozenset({1}),
        pressure_faces=((3, 1),),
        protected_elements=frozenset({1, 2, 3}),
    )


def test_adjacency_filter_averages_self_and_neighbors(mesh):
    neighborhoods = sensitivity_neighborhoods(mesh)
    values = filtered_sensitivities(
        mesh, {1: 1.0, 2: 0.5, 3: 0.0}, {1, 2, 3}, neighborhoods=neighborhoods
    )
    assert values[1] == pytest.approx(4.5)
    assert values[2] == pytest.approx(3.0)
    assert values[3] == pytest.approx(1.5)


def test_temporal_filter_uses_equal_weight(mesh):
    values = filtered_sensitivities(
        mesh, {1: 1.0, 2: 0.5, 3: 0.0}, {1, 2, 3},
        previous={1: 2.0, 2: 2.0, 3: 2.0},
    )
    assert values[1] == pytest.approx(3.25)


def test_selection_preserves_protected_elements_and_ranks_sensitivity(mesh):
    mesh = OptimizationMesh(
        **{**mesh.__dict__, "protected_elements": frozenset({1})}
    )
    active = choose_active_elements(mesh, {1: 0.1, 2: 10.0, 3: 1.0}, 2 / 3)
    assert active == {1, 2}
    assert active_volume_fraction(mesh, active) == pytest.approx(2 / 3)


def test_selection_rejects_target_below_protected_volume(mesh):
    with pytest.raises(ValueError, match="Protected regions exceed"):
        choose_active_elements(mesh, {1: 1.0, 2: 1.0, 3: 1.0}, 0.5)

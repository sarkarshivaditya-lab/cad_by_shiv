from pathlib import Path

import meshio
import numpy as np
import pytest

from cadshiv.optimization.view import build_topology_figure, read_topology_sets


def _deck(path: Path) -> Path:
    path.write_text(
        "*ELSET, ELSET=ACTIVE_ELEMENTS\n1, 2\n"
        "*ELSET, ELSET=INACTIVE_ELEMENTS\n3, 4\n"
        "*SOLID SECTION, ELSET=ACTIVE_ELEMENTS, MATERIAL=STEEL\n"
    )
    return path


def test_read_topology_sets_valid_partition(tmp_path):
    active, inactive = read_topology_sets(_deck(tmp_path / "model.inp"), 4)
    assert active == {1, 2}
    assert inactive == {3, 4}


def test_read_topology_sets_rejects_overlap(tmp_path):
    path = tmp_path / "model.inp"
    path.write_text(
        "*ELSET, ELSET=ACTIVE_ELEMENTS\n1, 2\n"
        "*ELSET, ELSET=INACTIVE_ELEMENTS\n2, 3, 4\n"
    )
    with pytest.raises(ValueError, match="overlap"):
        read_topology_sets(path, 4)


def test_read_topology_sets_rejects_missing_elements(tmp_path):
    path = tmp_path / "model.inp"
    path.write_text(
        "*ELSET, ELSET=ACTIVE_ELEMENTS\n1, 2\n"
        "*ELSET, ELSET=INACTIVE_ELEMENTS\n3\n"
    )
    with pytest.raises(ValueError, match="partition"):
        read_topology_sets(path, 4)


def test_build_topology_figure_returns_two_material_traces(tmp_path):
    mesh_path = tmp_path / "component.msh"
    meshio.write(
        mesh_path,
        meshio.Mesh(
            points=np.array([
                [0., 0., 0.], [1., 0., 0.], [0., 1., 0.],
                [0., 0., 1.], [1., 1., 1.],
            ]),
            cells=[("tetra", np.array([[0, 1, 2, 3], [1, 2, 3, 4]]))],
        ),
    )
    deck_path = tmp_path / "component.inp"
    deck_path.write_text(
        "*ELSET, ELSET=ACTIVE_ELEMENTS\n1\n"
        "*ELSET, ELSET=INACTIVE_ELEMENTS\n2\n"
    )
    figure = build_topology_figure(mesh_path, deck_path)
    assert len(figure.data) == 2
    assert figure.data[0].name == "Removed material"
    assert figure.data[1].name == "Retained material"
    assert figure.data[1].color == "#aeb5bc"
    assert figure.layout.paper_bgcolor == "#191d21"
    assert figure.layout.scene.bgcolor == "#191d21"

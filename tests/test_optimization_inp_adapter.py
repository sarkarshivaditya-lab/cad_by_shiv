import meshio
import numpy as np

from cadshiv.config import Material
from cadshiv.inp import FixedSupport, SurfacePressure
from cadshiv.optimization.inp_adapter import export_topology_calculix_inp


def test_topology_deck_preserves_pressure_and_writes_soft_void(tmp_path):
    mesh_path = tmp_path / "two_tetra.msh"
    deck_path = tmp_path / "topology.inp"
    points = np.array([
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0], [0.0, 0.0, -1.0],
    ])
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", np.array([[0, 1, 2, 3], [0, 2, 1, 4]]))]),
        file_format="gmsh",
    )
    material = Material("Steel", 200000, 0.3, 7850, 250)

    result = export_topology_calculix_inp(
        mesh_path,
        deck_path,
        material,
        active_elements={1},
        supports=[FixedSupport(axis="z", position="max")],
        pressures=[SurfacePressure(axis="y", position="min", pressure_mpa=2.5)],
    )

    deck = deck_path.read_text()
    assert result["active_elements"] == 1
    assert result["inactive_elements"] == 1
    assert "*ELSET, ELSET=ACTIVE_ELEMENTS" in deck
    assert "*ELSET, ELSET=INACTIVE_ELEMENTS" in deck
    assert "*SOLID SECTION, ELSET=ACTIVE_ELEMENTS, MATERIAL=Steel" in deck
    assert "*MATERIAL, NAME=TOPOLOGY_VOID" in deck
    assert "0.2, 0.3" in deck
    assert "*DLOAD" in deck
    assert any(", P" in line and line.endswith(", 2.5") for line in deck.splitlines())

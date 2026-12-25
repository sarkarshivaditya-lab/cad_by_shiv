import meshio
import numpy as np
import pytest

from cadshiv.config import Material
from cadshiv.inp import export_calculix_inp


@pytest.fixture
def steel():
    return Material(
        name="Test Steel",
        youngs_modulus_mpa=200000,
        poisson_ratio=0.3,
        density_kg_m3=7850,
        yield_strength_mpa=250,
    )


def tetra_mesh(path, cell_type="tetra", node_count=4):
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ] + [[0.5, 0.5, 0.5] for _ in range(node_count - 4)])
    cells = [(cell_type, np.arange(node_count).reshape(1, node_count))]
    meshio.write(path, meshio.Mesh(points, cells), file_format="gmsh")


def test_export_linear_tetra_mesh(tmp_path, steel):
    mesh_path = tmp_path / "test.msh"
    output_path = tmp_path / "test.inp"
    tetra_mesh(mesh_path)

    result = export_calculix_inp(mesh_path, output_path, steel)

    assert result == {"nodes": 4, "tetrahedra": 1}
    content = output_path.read_text()
    assert "*NODE" in content
    assert "*ELEMENT, TYPE=C3D4, ELSET=EALL" in content
    assert "*MATERIAL, NAME=Test_Steel" in content
    assert "200000, 0.3" in content
    assert "1, 1, 2, 3, 4" in content


def test_export_rejects_quadratic_tetrahedra(tmp_path, steel):
    mesh_path = tmp_path / "quadratic.msh"
    tetra_mesh(mesh_path, "tetra10", 10)

    with pytest.raises(ValueError, match="Unsupported 3D element types"):
        export_calculix_inp(mesh_path, tmp_path / "test.inp", steel)


def test_export_rejects_missing_mesh(tmp_path, steel):
    with pytest.raises(FileNotFoundError):
        export_calculix_inp(tmp_path / "missing.msh", tmp_path / "test.inp", steel)


def test_export_rejects_degenerate_tetrahedron(tmp_path, steel):
    mesh_path = tmp_path / "degenerate.msh"
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [2.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
    ])
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", [[0, 1, 2, 3]])]),
        file_format="gmsh",
    )

    with pytest.raises(ValueError, match="degenerate"):
        export_calculix_inp(mesh_path, tmp_path / "test.inp", steel)


def test_export_rejects_input_output_collision(tmp_path, steel):
    mesh_path = tmp_path / "same.msh"
    tetra_mesh(mesh_path)

    with pytest.raises(ValueError, match="different files"):
        export_calculix_inp(mesh_path, mesh_path, steel)


def test_export_cantilever_load_case(tmp_path, steel):
    mesh_path = tmp_path / "cantilever.msh"
    output_path = tmp_path / "cantilever.inp"
    tetra_mesh(mesh_path)

    result = export_calculix_inp(
        mesh_path, output_path, steel, cantilever_load_n=1.0
    )

    assert result["fixed_face_nodes"] == 3
    assert result["loaded_face_nodes"] == 1
    deck = output_path.read_text()
    assert "*NSET, NSET=FIXED" in deck
    assert "*NSET, NSET=LOAD_FACE" in deck
    assert "*BOUNDARY" in deck
    assert "FIXED, 1, 3, 0." in deck
    assert "*CLOAD" in deck
    assert "2, 3, -1" in deck
    assert "*STATIC" in deck
    assert "0.1, 1., 1e-5, 0.1" in deck
    assert "*NODE FILE" in deck and "U" in deck
    assert "*EL FILE" in deck and "S" in deck


def test_export_rejects_nonpositive_cantilever_load(tmp_path, steel):
    mesh_path = tmp_path / "cantilever.msh"
    tetra_mesh(mesh_path)

    with pytest.raises(ValueError, match="finite positive"):
        export_calculix_inp(
            mesh_path, tmp_path / "cantilever.inp", steel, cantilever_load_n=0
        )

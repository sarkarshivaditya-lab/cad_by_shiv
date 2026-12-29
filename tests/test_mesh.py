import gmsh
import meshio

from cadshiv.mesh import mesh_step


def test_mesh_step_counts_linear_tetrahedra(tmp_path):
    step_path = tmp_path / "cube.step"
    mesh_path = tmp_path / "cube.msh"

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("test_cube")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step_path))
    finally:
        gmsh.finalize()

    result = mesh_step(step_path, mesh_path, 3.0)
    mesh = meshio.read(mesh_path)
    tetra_count = sum(len(cell.data) for cell in mesh.cells if cell.type == "tetra")

    assert result["nodes"] > 0
    assert result["tetrahedra"] > 0
    assert result["tetrahedra"] == tetra_count
    assert result["quality_status"] in {"pass", "warning"}
    assert result["minimum_quality"] > 0.0
    assert result["degenerate_elements"] == 0
    assert result["inverted_elements"] == 0
    physical_groups = mesh.field_data
    volume_groups = [name for name in physical_groups if name.startswith("CAD_VOLUME_")]
    face_groups = [name for name in physical_groups if name.startswith("CAD_FACE_")]
    assert len(volume_groups) == 1
    assert len(face_groups) == result["face_count"]
    assert all(int(physical_groups[name][1]) == 3 for name in volume_groups)
    assert all(int(physical_groups[name][1]) == 2 for name in face_groups)


import pytest


@pytest.mark.parametrize("element_size", [0, -1, float("nan"), float("inf")])
def test_mesh_step_rejects_invalid_element_size(tmp_path, element_size):
    with pytest.raises(ValueError, match="finite and positive"):
        mesh_step(tmp_path / "missing.step", tmp_path / "out.msh", element_size)

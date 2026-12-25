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

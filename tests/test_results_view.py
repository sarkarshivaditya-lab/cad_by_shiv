import numpy as np
import pytest
import meshio

from cadshiv.results import NodalField
from cadshiv.results_view import (
    _exterior_triangles,
    build_result_figure,
    map_nodal_field,
    von_mises_stress,
)


def test_map_nodal_field_uses_node_ids_not_record_order():
    field = NodalField(
        "DISP",
        np.array([30, 10, 20]),
        np.array([[3.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]]),
    )
    mapped = map_nodal_field(field, np.array([10, 20, 30]))
    assert mapped[:, 0].tolist() == [1.0, 2.0, 3.0]


def test_map_nodal_field_rejects_missing_and_duplicate_nodes():
    field = NodalField("DISP", np.array([1, 1]), np.zeros((2, 3)))
    with pytest.raises(ValueError, match="duplicate"):
        map_nodal_field(field, np.array([1, 2]))
    field = NodalField("DISP", np.array([1]), np.zeros((1, 3)))
    with pytest.raises(ValueError, match="missing 1 mesh nodes"):
        map_nodal_field(field, np.array([1, 2]))


def test_von_mises_stress_for_uniaxial_state():
    values = np.array([[100.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
    assert von_mises_stress(values) == pytest.approx([100.0])


def test_exterior_triangles_excludes_shared_internal_face():
    tetrahedra = np.array([[0, 1, 2, 3], [0, 2, 1, 4]])
    faces = _exterior_triangles(tetrahedra)
    assert faces.shape == (6, 3)
    assert tuple(sorted((0, 1, 2))) not in {tuple(sorted(face)) for face in faces}


def _frd_record(node_id, values):
    return f" -1{node_id:10d}" + "".join(f"{value:12.5E}" for value in values)


def test_build_result_figure_creates_stress_and_displacement_contours(tmp_path):
    mesh_path = tmp_path / "tetra.msh"
    frd_path = tmp_path / "tetra.frd"
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ])
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", np.array([[0, 1, 2, 3]]))]),
        file_format="gmsh",
    )
    rows = [
        " -4  DISP        4    1",
        " -5  D1          1    2    1    0",
        " -5  D2          1    2    2    0",
        " -5  D3          1    2    3    0",
        " -5  ALL         1    2    0    0    1ALL",
    ]
    rows.extend(_frd_record(i, [0.0, 0.0, i * 0.001]) for i in range(1, 5))
    rows.extend([
        " -3",
        " -4  STRESS      6    1",
        " -5  SXX         1    4    1    1",
        " -5  SYY         1    4    2    2",
        " -5  SZZ         1    4    3    3",
        " -5  SXY         1    4    1    2",
        " -5  SYZ         1    4    2    3",
        " -5  SZX         1    4    3    1",
    ])
    rows.extend(_frd_record(i, [100.0, 0.0, 0.0, 0.0, 0.0, 0.0]) for i in range(1, 5))
    rows.append(" -3")
    frd_path.write_text("\n".join(rows))

    stress_figure = build_result_figure(mesh_path, frd_path, "STRESS", 10.0)
    displacement_figure = build_result_figure(mesh_path, frd_path, "DISPLACEMENT", 0.0)

    assert len(stress_figure.data) == 1
    assert list(stress_figure.data[0].intensity) == pytest.approx([100.0] * 4)
    assert list(stress_figure.data[0].z) == pytest.approx([0.01, 0.02, 0.03, 1.04])
    assert list(displacement_figure.data[0].intensity) == pytest.approx([0.001, 0.002, 0.003, 0.004])
    assert list(displacement_figure.data[0].z) == pytest.approx([0.0, 0.0, 0.0, 1.0])


def test_build_result_figure_rejects_invalid_deformation_scale(tmp_path):
    with pytest.raises(ValueError, match="finite and non-negative"):
        build_result_figure(tmp_path / "missing.msh", tmp_path / "missing.frd", deformation_scale=-1)

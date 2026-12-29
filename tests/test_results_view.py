import meshio
import numpy as np
import pytest

from cadshiv.results_view import build_result_figure


def _record(node_id, values):
    return f" -1{node_id:10d}" + "".join(f"{value:12.5E}" for value in values)


@pytest.fixture
def solved_mesh_and_frd(tmp_path):
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ])
    mesh = meshio.Mesh(
        points,
        [
            ("triangle", np.array([[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]])),
            ("tetra", np.array([[0, 1, 2, 3]])),
        ],
    )
    frd = tmp_path / "component.frd"
    lines = [
        " -4  DISP        4    1",
        " -5  D1          1    2    1    0",
        " -5  D2          1    2    2    0",
        " -5  D3          1    2    3    0",
        " -5  ALL         1    2    0    0    1ALL",
        _record(1, [0.0, 0.0, 0.0]),
        _record(2, [0.1, 0.0, 0.0]),
        _record(3, [0.0, 0.2, 0.0]),
        _record(4, [0.0, 0.0, 0.3]),
        " -3",
        " -4  STRESS      6    1",
        " -5  SXX         1    4    1    1",
        " -5  SYY         1    4    2    2",
        " -5  SZZ         1    4    3    3",
        " -5  SXY         1    4    1    2",
        " -5  SYZ         1    4    2    3",
        " -5  SZX         1    4    3    1",
        _record(1, [100.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        _record(2, [200.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        _record(3, [300.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        _record(4, [400.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        " -3",
    ]
    frd.write_text("\n".join(lines))
    return mesh, frd


def test_builds_von_mises_contour_on_deformed_surface(solved_mesh_and_frd):
    mesh, frd = solved_mesh_and_frd

    figure = build_result_figure(mesh, frd, "Von Mises stress", 10.0)

    assert len(figure.data) == 1
    assert list(figure.data[0].x) == pytest.approx([0.0, 2.0, 0.0, 0.0])
    assert list(figure.data[0].y) == pytest.approx([0.0, 0.0, 3.0, 0.0])
    assert list(figure.data[0].z) == pytest.approx([0.0, 0.0, 0.0, 4.0])
    # Surface extraction may reorder points; verify stress values by their
    # deformed coordinates rather than relying on VTK's internal point order.
    observed = {
        (round(float(x), 6), round(float(y), 6), round(float(z), 6)): float(value)
        for x, y, z, value in zip(
            figure.data[0].x,
            figure.data[0].y,
            figure.data[0].z,
            figure.data[0].intensity,
        )
    }
    assert observed == pytest.approx({
        (0.0, 0.0, 0.0): 100.0,
        (2.0, 0.0, 0.0): 200.0,
        (0.0, 3.0, 0.0): 300.0,
        (0.0, 0.0, 4.0): 400.0,
    })
    assert figure.layout.paper_bgcolor == "#191d21"
    assert figure.layout.scene.bgcolor == "#191d21"
    assert figure.data[0].colorbar.tickfont.color == "#d5d9dd"


def test_builds_displacement_magnitude_contour(solved_mesh_and_frd):
    mesh, frd = solved_mesh_and_frd

    figure = build_result_figure(mesh, frd, "Displacement magnitude", 0.0)

    assert list(figure.data[0].intensity) == pytest.approx([0.0, 0.1, 0.2, 0.3])
    assert list(figure.data[0].x) == pytest.approx(mesh.points[:, 0])


def test_rejects_negative_deformation_scale(solved_mesh_and_frd):
    mesh, frd = solved_mesh_and_frd

    with pytest.raises(ValueError, match="Deformation scale"):
        build_result_figure(mesh, frd, deformation_scale=-1.0)



def test_builds_elmer_von_mises_contour(tmp_path):
    import pyvista as pv

    points = np.array([
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
    ])
    grid = pv.UnstructuredGrid(
        {pv.CellType.TETRA: np.array([[0, 1, 2, 3]], dtype=np.int64)}, points
    )
    grid.point_data["displacement"] = np.array([
        [0.0, 0.0, 0.0], [0.1, 0.0, 0.0],
        [0.0, 0.2, 0.0], [0.0, 0.0, 0.3],
    ])
    for name, values in {
        "stress_xx": [100.0, 200.0, 300.0, 400.0],
        "stress_yy": [0.0] * 4, "stress_zz": [0.0] * 4,
        "stress_xy": [0.0] * 4, "stress_yz": [0.0] * 4,
        "stress_xz": [0.0] * 4,
    }.items():
        grid.point_data[name] = np.asarray(values)
    path = tmp_path / "elmer_result.vtu"
    grid.save(path)

    from cadshiv.results_view import build_elmer_result_figure

    figure = build_elmer_result_figure(path, "Von Mises stress", 10.0)

    assert len(figure.data) == 1
    observed = {
        (round(float(x), 6), round(float(y), 6), round(float(z), 6)): float(value)
        for x, y, z, value in zip(
            figure.data[0].x, figure.data[0].y, figure.data[0].z,
            figure.data[0].intensity,
        )
    }
    assert observed == {
        (0.0, 0.0, 0.0): 100.0,
        (2.0, 0.0, 0.0): 200.0,
        (0.0, 3.0, 0.0): 400.0,
        (0.0, 0.0, 4.0): 300.0,
    }
    assert figure.layout.paper_bgcolor == "#191d21"


def test_builds_elmer_displacement_contour(tmp_path):
    import pyvista as pv

    grid = pv.UnstructuredGrid(
        {pv.CellType.TETRA: np.array([[0, 1, 2, 3]], dtype=np.int64)},
        np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]),
    )
    grid.point_data["displacement"] = np.array([
        [0.0, 0.0, 0.0], [0.1, 0.0, 0.0],
        [0.0, 0.2, 0.0], [0.0, 0.0, 0.3],
    ])
    for name in ("stress_xx", "stress_yy", "stress_zz", "stress_xy", "stress_yz", "stress_xz"):
        grid.point_data[name] = np.zeros(4)
    path = tmp_path / "elmer_result.vtu"
    grid.save(path)

    from cadshiv.results_view import build_elmer_result_figure

    figure = build_elmer_result_figure(path, "Displacement magnitude", 0.0)

    observed = {
        (round(float(x), 6), round(float(y), 6), round(float(z), 6)): float(value)
        for x, y, z, value in zip(
            figure.data[0].x, figure.data[0].y, figure.data[0].z,
            figure.data[0].intensity,
        )
    }
    assert observed == {
        (0.0, 0.0, 0.0): 0.0,
        (1.0, 0.0, 0.0): 0.1,
        (0.0, 1.0, 0.0): 0.3,
        (0.0, 0.0, 1.0): 0.2,
    }

import numpy as np

from scripts.run_shiv_engine_axial_bar_benchmark import _loaded_face_area


def test_loaded_face_area_integrates_exterior_triangles_on_x_max() -> None:
    points = np.array(
        [
            [199.0, 0.0, 0.0],
            [200.0, 0.0, 0.0],
            [200.0, 1.0, 0.0],
            [200.0, 0.0, 1.0],
            [200.0, 1.0, 1.0],
        ]
    )
    tetrahedra = np.array([[0, 1, 2, 4], [0, 1, 4, 3]])

    assert np.isclose(_loaded_face_area(points, tetrahedra), 1.0)

import numpy as np

from scripts.visualize_local_hotspots import boundary_faces, local_peak


def test_boundary_faces_removes_shared_internal_face():
    tetra = np.array([
        [0, 1, 2, 3],
        [0, 2, 1, 4],
    ])
    faces = boundary_faces(tetra)
    assert faces.shape == (6, 3)
    assert len({tuple(sorted(face)) for face in faces}) == 6


def test_local_peak_selects_maximum_inside_radius():
    xyz = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [5.0, 0.0, 0.0]])
    stress = np.array([10.0, 25.0, 1000.0])
    index, distance = local_peak(xyz, stress, np.zeros(3), 2.0)
    assert index == 1
    assert distance == 1.0

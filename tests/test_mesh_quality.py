import numpy as np
import pytest

from cadshiv.mesh_quality import assess_tetrahedral_mesh


def regular_tetrahedron():
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.5, np.sqrt(3.0) / 2.0, 0.0],
        [0.5, np.sqrt(3.0) / 6.0, np.sqrt(2.0 / 3.0)],
    ])
    return points, np.array([[0, 1, 2, 3]], dtype=int)


def test_regular_tetrahedron_has_unit_mean_ratio_quality():
    points, tetrahedra = regular_tetrahedron()
    result = assess_tetrahedral_mesh(points, tetrahedra)
    assert result["minimum_quality"] == pytest.approx(1.0)
    assert result["mean_quality"] == pytest.approx(1.0)
    assert result["status"] == "pass"


def test_quality_is_scale_independent():
    points, tetrahedra = regular_tetrahedron()
    baseline = assess_tetrahedral_mesh(points, tetrahedra)
    scaled = assess_tetrahedral_mesh(points * 1e4, tetrahedra)
    assert scaled["minimum_quality"] == pytest.approx(baseline["minimum_quality"])


def test_negative_orientation_is_reported_as_inverted():
    points, tetrahedra = regular_tetrahedron()
    tetrahedra[:, [0, 1]] = tetrahedra[:, [1, 0]]
    result = assess_tetrahedral_mesh(points, tetrahedra)
    assert result["inverted_elements"] == 1
    assert result["status"] == "fail"


def test_zero_volume_element_is_reported_as_degenerate():
    points, tetrahedra = regular_tetrahedron()
    points[3] = [0.5, np.sqrt(3.0) / 6.0, 0.0]
    result = assess_tetrahedral_mesh(points, tetrahedra)
    assert result["degenerate_elements"] == 1
    assert result["minimum_quality"] == 0.0
    assert result["status"] == "fail"


def test_severely_distorted_tetrahedron_fails_quality_threshold():
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.5, 1e-4, 0.0],
        [0.5, 0.5, 1e-4],
    ])
    result = assess_tetrahedral_mesh(points, np.array([[0, 1, 2, 3]]))
    assert result["below_failure_elements"] == 1
    assert result["status"] == "fail"


@pytest.mark.parametrize(
    "points,tetrahedra",
    [
        (np.zeros((3, 3)), np.array([[0, 1, 2, 0]])),
        (np.full((4, 3), np.nan), np.array([[0, 1, 2, 3]])),
        (np.zeros((4, 3)), np.array([[0, 1, 2, 8]])),
        (np.zeros((4, 3)), np.empty((0, 4), dtype=int)),
    ],
)
def test_invalid_mesh_inputs_are_rejected(points, tetrahedra):
    with pytest.raises(ValueError):
        assess_tetrahedral_mesh(points, tetrahedra)

import numpy as np
from types import SimpleNamespace

from cadshiv.face_view import extract_face_surfaces, selected_face_ids_from_event


def test_extract_face_surfaces_maps_triangles_to_manifest_ids():
    mesh = SimpleNamespace(
        cell_data={"gmsh:geometrical": [np.array([4, 4, 9])]},
        cells=[SimpleNamespace(
            type="triangle",
            data=np.array([[0, 1, 2], [1, 2, 3], [0, 2, 3]]),
        )],
    )
    manifest = {"faces": [
        {"face_id": "face-a", "entity_tag": 4},
        {"face_id": "face-b", "entity_tag": 9},
    ]}

    result = extract_face_surfaces(mesh, manifest)

    np.testing.assert_array_equal(result["face-a"], [[0, 1, 2], [1, 2, 3]])
    np.testing.assert_array_equal(result["face-b"], [[0, 2, 3]])


def test_extract_face_surfaces_rejects_missing_face_triangles():
    mesh = SimpleNamespace(
        cell_data={"gmsh:geometrical": [np.array([4])]},
        cells=[SimpleNamespace(type="triangle", data=np.array([[0, 1, 2]]))],
    )
    manifest = {"faces": [
        {"face_id": "face-a", "entity_tag": 4},
        {"face_id": "face-b", "entity_tag": 9},
    ]}

    import pytest
    with pytest.raises(ValueError, match="face-b"):
        extract_face_surfaces(mesh, manifest)


def test_selected_face_ids_from_plotly_selection_event_deduplicates():
    event = {
        "selection": {
            "points": [
                {"customdata": "face-a"},
                {"customdata": ["face-b"]},
                {"customdata": "face-a"},
                {"point_index": 3},
            ]
        }
    }

    assert selected_face_ids_from_event(event) == ["face-a", "face-b"]

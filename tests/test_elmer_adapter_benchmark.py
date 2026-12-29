import pytest

from scripts.run_shiv_engine_elmer_adapter_benchmark import _end_face_ids


def test_end_face_ids_selects_min_and_max_x_surfaces() -> None:
    manifest = {
        "faces": [
            {"face_id": "left", "bounds": [0, 0, 0, 0, 10, 10]},
            {"face_id": "right", "bounds": [200, 0, 0, 200, 10, 10]},
            {"face_id": "side", "bounds": [0, 0, 0, 200, 0, 10]},
        ]
    }
    assert _end_face_ids(manifest) == (["left"], ["right"])


def test_end_face_ids_rejects_ambiguous_end_faces() -> None:
    manifest = {
        "faces": [
            {"face_id": "left-a", "bounds": [0, 0, 0, 0, 10, 10]},
            {"face_id": "left-b", "bounds": [0, 0, 0, 0, 5, 5]},
            {"face_id": "right", "bounds": [200, 0, 0, 200, 10, 10]},
        ]
    }
    with pytest.raises(ValueError, match="Expected one face at each axial end"):
        _end_face_ids(manifest)

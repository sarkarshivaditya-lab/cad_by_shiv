import json

import gmsh
import meshio
import numpy as np
import pytest

from cadshiv.faces import (
    face_manifest_path,
    load_face_manifest,
    reconcile_face_manifests,
)
from cadshiv.mesh import mesh_step


def make_step(path):
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("face_identity_fixture")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()


def test_mesh_step_persists_face_ids_and_geometric_tags(tmp_path):
    step = tmp_path / "cube.step"
    mesh_path = tmp_path / "cube.msh"
    make_step(step)

    result = mesh_step(step, mesh_path, 3.0)
    manifest = load_face_manifest(face_manifest_path(mesh_path))
    mesh = meshio.read(mesh_path)

    assert result["face_count"] == 6
    assert len(manifest["faces"]) == 6
    assert len({face["face_id"] for face in manifest["faces"]}) == 6
    assert manifest["source_step_sha256"]
    assert manifest["mesh_sha256"]
    geometric = mesh.cell_data["gmsh:geometrical"]
    mapped_tags = {
        int(tag)
        for cell, tags in zip(mesh.cells, geometric)
        if cell.type == "triangle"
        for tag in tags
    }
    assert mapped_tags == {face["entity_tag"] for face in manifest["faces"]}


def test_face_ids_are_deterministic_for_unchanged_step(tmp_path):
    step = tmp_path / "cube.step"
    make_step(step)
    first, second = tmp_path / "first.msh", tmp_path / "second.msh"

    mesh_step(step, first, 3.0)
    mesh_step(step, second, 3.0)
    first_ids = [face["face_id"] for face in load_face_manifest(face_manifest_path(first))["faces"]]
    second_ids = [face["face_id"] for face in load_face_manifest(face_manifest_path(second))["faces"]]
    assert first_ids == second_ids


def test_reconciliation_preserves_only_unique_geometry_matches():
    previous = {
        "faces": [
            {"face_id": "old-a", "fingerprint": "unique"},
            {"face_id": "old-b", "fingerprint": "duplicate"},
            {"face_id": "old-c", "fingerprint": "duplicate"},
        ]
    }
    current = {
        "faces": [
            {"face_id": "new-a", "fingerprint": "unique"},
            {"face_id": "new-b", "fingerprint": "duplicate"},
            {"face_id": "new-c", "fingerprint": "unseen"},
        ]
    }

    result = reconcile_face_manifests(previous, current)
    by_fingerprint = {face["fingerprint"]: face for face in result["faces"]}
    assert by_fingerprint["unique"]["face_id"] == "old-a"
    assert by_fingerprint["unique"]["identity_status"] == "matched_by_unique_geometry"
    assert by_fingerprint["duplicate"]["identity_status"] == "ambiguous"
    assert result["reconciliation"] == {"matched": 1, "ambiguous": 1, "unmatched": 1}


def test_manifest_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "invalid.faces.json"
    path.write_text(json.dumps({
        "schema_version": 1,
        "faces": [
            {"face_id": "same", "entity_tag": 1},
            {"face_id": "same", "entity_tag": 2},
        ],
    }))
    with pytest.raises(ValueError, match="duplicate face IDs"):
        load_face_manifest(path)

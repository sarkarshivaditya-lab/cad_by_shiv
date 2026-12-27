import json

import meshio
import numpy as np
import pytest

import cadshiv.optimization.mesh_data as mesh_data
from cadshiv.faces import face_manifest_path, sha256_file


def _write_mesh(path):
    points = np.array([
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0], [0.0, 0.0, -1.0],
    ])
    meshio.write(
        path,
        meshio.Mesh(points, [("tetra", np.array([[0, 1, 2, 3], [0, 2, 1, 4]]))]),
        file_format="gmsh",
    )
    face_manifest_path(path).write_text(json.dumps({
        "schema_version": 1,
        "mesh_sha256": sha256_file(path),
        "faces": [{"face_id": "support", "entity_tag": 1},
                  {"face_id": "pressure", "entity_tag": 2}],
    }))


def test_loads_existing_mesh_and_builds_protected_domain(tmp_path, monkeypatch):
    path = tmp_path / "two_tetra.msh"
    _write_mesh(path)
    monkeypatch.setattr(mesh_data, "_cad_face_support_nodes", lambda *_: np.array([1, 2, 3]))
    monkeypatch.setattr(mesh_data, "_cad_face_pressure_faces", lambda *_: [(2, 1)])

    result = mesh_data.load_optimization_mesh(path, ("support",), ("pressure",))

    assert result.all_elements == frozenset({1, 2})
    assert result.total_volume == pytest.approx(1 / 3)
    assert result.adjacency == {1: (2,), 2: (1,)}
    assert result.support_nodes == frozenset({1, 2, 3})
    assert result.pressure_faces == ((2, 1),)
    assert result.protected_elements == frozenset({1, 2})


def test_rejects_stale_face_manifest(tmp_path):
    path = tmp_path / "two_tetra.msh"
    _write_mesh(path)
    manifest_path = face_manifest_path(path)
    manifest = json.loads(manifest_path.read_text())
    manifest["mesh_sha256"] = "stale"
    manifest_path.write_text(json.dumps(manifest))

    with pytest.raises(ValueError, match="manifest is stale"):
        mesh_data.load_optimization_mesh(path, ("support",), ("pressure",))


def test_requires_support_and_pressure_faces(tmp_path):
    path = tmp_path / "two_tetra.msh"
    _write_mesh(path)

    with pytest.raises(ValueError, match="requires support and pressure"):
        mesh_data.load_optimization_mesh(path, (), ("pressure",))


def test_normalizes_negative_tetra_orientation_before_face_resolution(tmp_path, monkeypatch):
    path = tmp_path / "two_tetra.msh"
    _write_mesh(path)
    observed = {}

    def pressure_resolver(_source, _mesh, tetrahedra, _face_ids):
        observed["connectivity"] = tetrahedra.copy()
        return [(1, 1)]

    def support_resolver(_source, _mesh, tetrahedra, _face_ids):
        observed["support_connectivity"] = tetrahedra.copy()
        return np.array([1, 2, 3])

    monkeypatch.setattr(mesh_data, "_cad_face_pressure_faces", pressure_resolver)
    monkeypatch.setattr(mesh_data, "_cad_face_support_nodes", support_resolver)

    result = mesh_data.load_optimization_mesh(path, ("support",), ("pressure",))

    # The first tetra is positively oriented; the second is inverted in the
    # fixture and must be normalized with the same first-two-node swap as INP export.
    assert tuple(observed["connectivity"][0]) == (0, 1, 2, 3)
    assert tuple(observed["connectivity"][1]) == (2, 0, 1, 4)
    assert result.tetrahedra[2] == (3, 1, 2, 5)

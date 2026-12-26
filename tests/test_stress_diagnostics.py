import gmsh
import numpy as np
import pytest

from scripts.analyze_cad_feature_proximity import _closest_entity, _neighbourhood_rows


def test_closest_entity_maps_box_face_edge_and_vertex():
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("closest_entity_test")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()

        face_tags = [tag for _, tag in gmsh.model.getEntities(2)]
        edge_tags = [tag for _, tag in gmsh.model.getEntities(1)]
        vertex_tags = [tag for _, tag in gmsh.model.getEntities(0)]
        point = np.array([0.0, 5.0, 5.0])

        face_tag, face_distance, face_point = _closest_entity(2, face_tags, point)
        edge_tag, edge_distance, edge_point = _closest_entity(1, edge_tags, point)
        vertex_tag, vertex_distance, vertex_point = _closest_entity(0, vertex_tags, point)

        assert face_tag in face_tags
        assert face_distance == pytest.approx(0.0, abs=1e-8)
        assert face_point == pytest.approx((0.0, 5.0, 5.0), abs=1e-8)
        assert edge_tag in edge_tags
        assert edge_distance > 0
        assert edge_point is not None
        assert vertex_tag in vertex_tags
        assert vertex_distance > edge_distance
        assert vertex_point is not None
    finally:
        gmsh.finalize()


def test_neighbourhood_statistics_cover_all_stress_nodes():
    xyz = np.array([[0, 0, 0], [0.25, 0, 0], [1.5, 0, 0], [5, 0, 0]], dtype=float)
    vm = np.array([100.0, 80.0, 50.0, 10.0])
    rows = _neighbourhood_rows(xyz, vm, xyz[0])

    assert [row["node_count"] for row in rows] == [2, 0, 1, 0, 1, 0]
    assert rows[0]["max_von_mises_mpa"] == 100.0
    assert rows[2]["p99_von_mises_mpa"] == 50.0

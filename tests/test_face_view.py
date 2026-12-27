from types import SimpleNamespace

import numpy as np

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
def test_build_face_figure_hides_labels_by_default_and_shows_hover_details():
    from cadshiv.face_view import build_face_figure

    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]])
    surfaces = {"face-a": np.array([[0, 1, 2]])}
    manifest = {"faces": [{
        "face_id": "face-a",
        "centre_of_mass": [1 / 3, 1 / 3, 0],
        "surface_type": "Plane",
        "area": 0.5,
    }]}

    figure = build_face_figure(points, surfaces, manifest)
    marker = figure.data[-1]
    assert marker.mode == "markers"
    assert list(marker.customdata) == ["face-a"]
    assert "Plane" in marker.hovertext[0]

    labelled = build_face_figure(points, surfaces, manifest, show_face_ids=True)
    assert labelled.data[-1].mode == "markers+text"


def test_build_face_figure_highlights_selected_face_and_can_add_mesh_edges():
    from cadshiv.face_view import build_face_figure

    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]])
    surfaces = {"face-a": np.array([[0, 1, 2]])}
    manifest = {"faces": [{
        "face_id": "face-a",
        "centre_of_mass": [1 / 3, 1 / 3, 0],
        "surface_type": "Plane",
        "area": 0.5,
    }]}

    figure = build_face_figure(
        points, surfaces, manifest, ["face-a"],
        show_mesh_edges=True, surface_opacity=0.5,
    )
    assert figure.data[0].color == "#e58a2b"
    assert figure.data[0].opacity == 0.5
    assert figure.data[1].name == "Surface mesh edges"
    assert figure.data[-1].marker.color[0] == "#e58a2b"
    assert figure.layout.paper_bgcolor == "#171b1f"
    assert figure.layout.scene.bgcolor == "#171b1f"
    assert figure.layout.scene.xaxis.backgroundcolor == "#20252a"
    assert figure.layout.scene.xaxis.gridcolor == "#303840"

def test_selected_face_ids_from_event_uses_point_index_when_customdata_missing():
    event = {
        "selection": {
            "points": [
                {"point_index": 2},
                {"point_index": 0},
                {"point_index": 2},
            ]
        }
    }

    assert selected_face_ids_from_event(event, ["face-a", "face-b", "face-c"]) == [
        "face-c", "face-a"
    ]


def test_selected_face_ids_from_event_ignores_out_of_range_point_indices():
    event = {"selection": {"points": [{"point_index": 9}, {"point_index": -1}]}}
    assert selected_face_ids_from_event(event, ["face-a"]) == []

def test_build_face_figure_adds_visible_inward_pressure_arrowheads():
    from cadshiv.face_view import build_face_figure

    points = np.array([
        [0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1],
    ], dtype=float)
    surfaces = {"face-a": np.array([[0, 1, 2]])}
    manifest = {"faces": [{
        "face_id": "face-a",
        "centre_of_mass": [1 / 3, 1 / 3, 0],
        "surface_type": "Plane",
        "area": 0.5,
    }]}

    figure = build_face_figure(
        points, surfaces, manifest, ["face-a"], pressure_mpa=12.5
    )
    heads = [
        trace for trace in figure.data
        if trace.type == "mesh3d" and trace.name == "Pressure arrowheads"
    ]
    assert len(heads) == 1
    assert len(heads[0].x) == 5
    assert len(heads[0].i) == 4
    assert heads[0].color == "#d62728"
    assert any(
        trace.type == "scatter3d"
        and trace.name == "Inward pressure · 12.5 MPa"
        for trace in figure.data
    )
    # The lower-Z face's outward normal is -Z. The arrow tip sits on
    # the face and its base extends outward, so the visible arrow points +Z.
    assert heads[0].z[0] == 0
    assert heads[0].z[1] < 0


def test_build_face_figure_does_not_add_pressure_cones_without_selection():
    from cadshiv.face_view import build_face_figure

    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
    surfaces = {"face-a": np.array([[0, 1, 2]])}
    manifest = {"faces": [{
        "face_id": "face-a",
        "centre_of_mass": [1 / 3, 1 / 3, 0],
        "surface_type": "Plane",
        "area": 0.5,
    }]}

    figure = build_face_figure(points, surfaces, manifest, pressure_mpa=12.5)
    assert not any(trace.type == "cone" for trace in figure.data)

def test_pressure_arrow_geometry_scales_with_pressure_magnitude():
    from cadshiv.face_view import build_face_figure

    points = np.array([
        [0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1],
    ], dtype=float)
    surfaces = {"face-a": np.array([[0, 1, 2]])}
    manifest = {"faces": [{
        "face_id": "face-a",
        "centre_of_mass": [1 / 3, 1 / 3, 0],
        "surface_type": "Plane",
        "area": 0.5,
    }]}

    low = build_face_figure(
        points, surfaces, manifest, ["face-a"], pressure_mpa=0.1
    )
    high = build_face_figure(
        points, surfaces, manifest, ["face-a"], pressure_mpa=100.0
    )
    low_head = next(trace for trace in low.data if trace.name == "Pressure arrowheads")
    high_head = next(trace for trace in high.data if trace.name == "Pressure arrowheads")

    low_length = abs(float(low_head.z[1] - low_head.z[0]))
    high_length = abs(float(high_head.z[1] - high_head.z[0]))
    assert low_length < high_length
    assert np.isclose(low_length / high_length, 0.08)

    medium = build_face_figure(
        points, surfaces, manifest, ["face-a"], pressure_mpa=1000.0
    )
    extreme = build_face_figure(
        points, surfaces, manifest, ["face-a"], pressure_mpa=10000.0
    )
    medium_head = next(trace for trace in medium.data if trace.name == "Pressure arrowheads")
    extreme_head = next(trace for trace in extreme.data if trace.name == "Pressure arrowheads")
    medium_length = abs(float(medium_head.z[1] - medium_head.z[0]))
    extreme_length = abs(float(extreme_head.z[1] - extreme_head.z[0]))

    assert medium_length > high_length
    assert extreme_length > medium_length



def test_build_face_figure_distinguishes_pressure_support_and_unassigned_faces():
    from cadshiv.face_view import build_face_figure

    points = np.array([
        [0, 0, 0], [1, 0, 0], [0, 1, 0],
        [0, 0, 1], [1, 0, 1], [0, 1, 1],
        [0, 0, 2], [1, 0, 2], [0, 1, 2],
    ], dtype=float)
    surfaces = {
        "pressure-face": np.array([[0, 1, 2]]),
        "support-face": np.array([[3, 4, 5]]),
        "free-face": np.array([[6, 7, 8]]),
    }
    manifest = {"faces": [
        {"face_id": "pressure-face", "centre_of_mass": [1 / 3, 1 / 3, 0],
         "surface_type": "Plane", "area": 0.5},
        {"face_id": "support-face", "centre_of_mass": [1 / 3, 1 / 3, 1],
         "surface_type": "Plane", "area": 0.5},
        {"face_id": "free-face", "centre_of_mass": [1 / 3, 1 / 3, 2],
         "surface_type": "Plane", "area": 0.5},
    ]}

    figure = build_face_figure(
        points,
        surfaces,
        manifest,
        ["pressure-face"],
        support_face_ids=["support-face"],
    )

    surfaces_by_name = {trace.name: trace for trace in figure.data if trace.type == "mesh3d"}
    assert surfaces_by_name["Face pressure"].color == "#e58a2b"
    assert surfaces_by_name["Face support-"].color == "#2a9d78"
    assert surfaces_by_name["Face free-fac"].color == "#929ba4"
    marker = figure.data[-1]
    assert list(marker.marker.color) == ["#e58a2b", "#2a9d78", "#929ba4"]
    legend_names = {trace.name for trace in figure.data if trace.showlegend}
    assert {"Pressure faces", "Fixed supports", "Unassigned faces"} <= legend_names

    mesh_view = build_face_figure(
        points,
        surfaces,
        manifest,
        show_assignment_legend=False,
    )
    mesh_legend_names = {trace.name for trace in mesh_view.data if trace.showlegend}
    assert not {"Pressure faces", "Fixed supports", "Unassigned faces"} & mesh_legend_names

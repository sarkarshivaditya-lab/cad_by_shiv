"""Interactive CAD-face surface data and Plotly view helpers."""
from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go


def extract_face_surfaces(mesh: Any, manifest: dict[str, Any]) -> dict[str, np.ndarray]:
    """Map triangulated mesh boundary cells to manifest face IDs."""
    geometrical = mesh.cell_data.get("gmsh:geometrical")
    if geometrical is None or len(geometrical) != len(mesh.cells):
        raise ValueError("Mesh has no Gmsh geometric tags for CAD-face selection.")

    tag_to_id = {
        int(face["entity_tag"]): str(face["face_id"])
        for face in manifest["faces"]
    }
    collected: dict[str, list[np.ndarray]] = {face_id: [] for face_id in tag_to_id.values()}
    for block, tags in zip(mesh.cells, geometrical):
        if block.type != "triangle":
            continue
        if len(block.data) != len(tags):
            raise ValueError("Triangle connectivity and geometric tags have different lengths.")
        for triangle, raw_tag in zip(block.data, tags):
            face_id = tag_to_id.get(int(raw_tag))
            if face_id is not None:
                collected[face_id].append(np.asarray(triangle, dtype=int))

    missing = sorted(face_id for face_id, triangles in collected.items() if not triangles)
    if missing:
        raise ValueError("CAD face(s) have no mapped surface triangles: " + ", ".join(missing))
    return {
        face_id: np.vstack(triangles)
        for face_id, triangles in collected.items()
    }


def selected_face_ids_from_event(
    event: Any,
    face_ids: list[str] | tuple[str, ...] = (),
) -> list[str]:
    """Resolve Plotly selection points to CAD face IDs.

    Streamlit/Plotly versions differ in whether selection points include
    customdata. Fall back to the point index from the selectable marker trace.
    """
    selection = getattr(event, "selection", None)
    points = getattr(selection, "points", None)
    if points is None and isinstance(event, dict):
        selection = event.get("selection", {})
        points = selection.get("points", []) if isinstance(selection, dict) else []

    result: list[str] = []
    for point in points or []:
        if not isinstance(point, dict):
            continue
        customdata = point.get("customdata")
        if isinstance(customdata, (list, tuple)):
            customdata = customdata[0] if customdata else None
        face_id = customdata if isinstance(customdata, str) else None
        if face_id is None:
            index = point.get("point_index", point.get("pointNumber"))
            if index is not None:
                try:
                    index = int(index)
                    if 0 <= index < len(face_ids):
                        face_id = str(face_ids[index])
                except (TypeError, ValueError):
                    pass
        if face_id and face_id not in result:
            result.append(face_id)
    return result


def build_face_figure(
    points: np.ndarray,
    surfaces: dict[str, np.ndarray],
    manifest: dict[str, Any],
    selected_face_ids: list[str] | tuple[str, ...] = (),
    *,
    support_face_ids: list[str] | tuple[str, ...] = (),
    show_face_ids: bool = False,
    show_mesh_edges: bool = False,
    surface_opacity: float = 0.82,
    camera_revision: int = 0,
    pressure_mpa: float | None = None,
    show_pressure_arrows: bool = True,
    show_assignment_legend: bool = True,
) -> go.Figure:
    """Build a selectable CAD-face view with optional pressure-direction arrows."""
    face_by_id = {str(face["face_id"]): face for face in manifest["faces"]}
    selected = set(selected_face_ids)
    supported = set(support_face_ids)
    xyz = np.asarray(points, dtype=float)[:, :3]
    figure = go.Figure()
    all_triangles: list[np.ndarray] = []

    for face_id, triangles in surfaces.items():
        if face_id not in face_by_id:
            continue
        face_triangles = np.asarray(triangles, dtype=int)
        all_triangles.append(face_triangles)
        if face_id in selected:
            colour = "#e58a2b"
        elif face_id in supported:
            colour = "#2a9d78"
        else:
            colour = "#929ba4"
        figure.add_trace(go.Mesh3d(
            x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2],
            i=face_triangles[:, 0], j=face_triangles[:, 1], k=face_triangles[:, 2],
            color=colour, opacity=float(surface_opacity), flatshading=True,
            lighting={"ambient": 0.58, "diffuse": 0.72, "specular": 0.12, "roughness": 0.82, "fresnel": 0.04},
            lightposition={"x": 1200, "y": 900, "z": 1800},
            name=f"Face {face_id[:8]}", hoverinfo="skip", showscale=False, showlegend=False,
        ))

    if selected and pressure_mpa is not None and pressure_mpa > 0 and show_pressure_arrows:
        model_centre = np.mean(xyz, axis=0)
        arrow_origins: list[np.ndarray] = []
        arrow_directions: list[np.ndarray] = []
        for face_id in selected:
            triangles = surfaces.get(face_id)
            if triangles is None:
                continue
            face_triangles = np.asarray(triangles, dtype=int)
            # Distribute enough arrows across each selected face to make the
            # pressure direction legible without covering the surface.
            sample_indices = np.unique(np.linspace(
                0, len(face_triangles) - 1, min(10, len(face_triangles)), dtype=int
            ))
            for triangle in face_triangles[sample_indices]:
                p0, p1, p2 = xyz[triangle]
                normal = np.cross(p1 - p0, p2 - p0)
                magnitude = float(np.linalg.norm(normal))
                if magnitude <= 1e-12:
                    continue
                normal /= magnitude
                origin = (p0 + p1 + p2) / 3.0
                # Orient the display normal away from the model centre, then
                # reverse it because positive pressure acts inward.
                if float(np.dot(normal, origin - model_centre)) < 0:
                    normal = -normal
                arrow_origins.append(origin)
                arrow_directions.append(normal)
        if arrow_origins:
            surface_points = np.asarray(arrow_origins)
            outward = np.asarray(arrow_directions)
            model_span = float(np.linalg.norm(np.ptp(xyz, axis=0)))
            # Scale display geometry against a 100 MPa reference using a
            # square-root response. This keeps low pressures visible while
            # allowing high pressures to produce longer arrows. The upper
            # bound prevents arrows from overwhelming the CAD model. This is
            # visualization-only; the solver receives pressure_mpa unchanged.
            pressure_scale = float(np.clip(np.sqrt(float(pressure_mpa) / 100.0), 0.08, 4.0))
            shaft_length = max(model_span * 0.05 * pressure_scale, 1e-6)
            # Keep the indicator outside the solid: the arrowhead terminates
            # at the selected surface and the shaft extends outward. This
            # avoids depth-occlusion when an inward arrow is drawn inside mesh.
            shaft_starts = surface_points + outward * shaft_length
            figure.add_trace(go.Scatter3d(
                x=np.column_stack((shaft_starts[:, 0], surface_points[:, 0], np.full(len(surface_points), np.nan))).ravel(),
                y=np.column_stack((shaft_starts[:, 1], surface_points[:, 1], np.full(len(surface_points), np.nan))).ravel(),
                z=np.column_stack((shaft_starts[:, 2], surface_points[:, 2], np.full(len(surface_points), np.nan))).ravel(),
                mode="lines", line={"color": "#d62728", "width": 5},
                name=f"Inward pressure · {pressure_mpa:g} MPa",
                hoverinfo="skip",
            ))
            # Explicit triangular arrowheads are more reliable than Plotly Cone
            # at CAD viewport scale and remain visible just outside the surface.
            head_length = max(model_span * 0.028 * pressure_scale, 1e-5)
            head_radius = head_length * 0.5
            head_vertices: list[np.ndarray] = []
            head_i: list[int] = []
            head_j: list[int] = []
            head_k: list[int] = []
            for tip, normal in zip(surface_points, outward):
                reference = np.array([1.0, 0.0, 0.0])
                if abs(float(np.dot(normal, reference))) > 0.88:
                    reference = np.array([0.0, 1.0, 0.0])
                side_a = np.cross(normal, reference)
                side_a /= max(float(np.linalg.norm(side_a)), 1e-12)
                side_b = np.cross(normal, side_a)
                base_centre = tip + normal * head_length
                start = len(head_vertices)
                head_vertices.extend((
                    tip,
                    base_centre + side_a * head_radius,
                    base_centre + side_b * head_radius,
                    base_centre - side_a * head_radius,
                    base_centre - side_b * head_radius,
                ))
                for index in range(4):
                    head_i.append(start)
                    head_j.append(start + 1 + index)
                    head_k.append(start + 1 + ((index + 1) % 4))
            head_xyz = np.asarray(head_vertices)
            figure.add_trace(go.Mesh3d(
                x=head_xyz[:, 0], y=head_xyz[:, 1], z=head_xyz[:, 2],
                i=head_i, j=head_j, k=head_k,
                color="#d62728", opacity=1.0,
                name="Pressure arrowheads", hoverinfo="skip",
                showscale=False,
            ))

    if show_mesh_edges and all_triangles:
        triangles = np.vstack(all_triangles)
        edges = np.vstack((triangles[:, [0, 1]], triangles[:, [1, 2]], triangles[:, [2, 0]]))
        edges = np.unique(np.sort(edges, axis=1), axis=0)
        line_x: list[float | None] = []
        line_y: list[float | None] = []
        line_z: list[float | None] = []
        for first, second in edges:
            line_x.extend((float(xyz[first, 0]), float(xyz[second, 0]), None))
            line_y.extend((float(xyz[first, 1]), float(xyz[second, 1]), None))
            line_z.extend((float(xyz[first, 2]), float(xyz[second, 2]), None))
        figure.add_trace(go.Scatter3d(
            x=line_x, y=line_y, z=line_z, mode="lines",
            line={"color": "rgba(112, 123, 134, 0.48)", "width": 1},
            name="Surface mesh edges", hoverinfo="skip", showlegend=True,
        ))

    face_ids = [face_id for face_id in surfaces if face_id in face_by_id]
    centres = [face_by_id[face_id]["centre_of_mass"] for face_id in face_ids]
    labels = [
        f"{face_by_id[face_id]['surface_type']} · {face_by_id[face_id]['area']:.4g} area"
        for face_id in face_ids
    ]
    if show_assignment_legend:
        for label, colour in (
            ("Pressure faces", "#e58a2b"),
            ("Fixed supports", "#2a9d78"),
            ("Unassigned faces", "#929ba4"),
        ):
            figure.add_trace(go.Scatter3d(
                x=[None], y=[None], z=[None], mode="markers",
                marker={"size": 9, "color": colour},
                name=label, hoverinfo="skip", showlegend=True,
            ))
    
    figure.add_trace(go.Scatter3d(
        x=[centre[0] for centre in centres],
        y=[centre[1] for centre in centres],
        z=[centre[2] for centre in centres],
        mode="markers+text" if show_face_ids else "markers",
        text=[face_id[:8] for face_id in face_ids] if show_face_ids else None,
        textposition="top center", name="Selectable CAD faces",
        marker={
            "size": [11 if face_id in selected else 8 for face_id in face_ids],
            "color": [
                "#e58a2b" if face_id in selected
                else "#2a9d78" if face_id in supported
                else "#929ba4"
                for face_id in face_ids
            ],
            "line": {"width": 1, "color": "#ffffff"},
        },
        customdata=face_ids,
        hovertext=[
            f"{labels[index]}<br>ID: {face_id}"
            for index, face_id in enumerate(face_ids)
        ],
        hovertemplate="%{hovertext}<extra></extra>",
        showlegend=False,
    ))
    axis_style = {
        "showbackground": True,
        "backgroundcolor": "#20252a",
        "gridcolor": "#303840",
        "zerolinecolor": "#46515b",
        "color": "#929ba4",
    }
    figure.update_layout(
        paper_bgcolor="#171b1f",
        plot_bgcolor="#171b1f",
        font={"color": "#d5d9dd"},
        scene={
            "aspectmode": "data",
            "bgcolor": "#171b1f",
            "xaxis": {**axis_style, "title": "X"},
            "yaxis": {**axis_style, "title": "Y"},
            "zaxis": {**axis_style, "title": "Z"},
        },
        height=680,
        margin={"l": 0, "r": 0, "t": 25, "b": 0},
        legend={
            "orientation": "h",
            "bgcolor": "rgba(25, 29, 33, 0.88)",
            "bordercolor": "#3c444c",
            "borderwidth": 1,
            "font": {"color": "#d5d9dd"},
        },
        hoverlabel={
            "bgcolor": "#252a2f",
            "bordercolor": "#59616a",
            "font": {"color": "#f1f3f5"},
        },
        uirevision=f"cad-face-view-{camera_revision}",
        clickmode="event+select",
        dragmode="lasso",
    )
    return figure

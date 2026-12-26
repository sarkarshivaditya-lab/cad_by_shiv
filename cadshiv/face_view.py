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


def selected_face_ids_from_event(event: Any) -> list[str]:
    """Read unique CAD face IDs from Streamlit's Plotly selection event."""
    selection = getattr(event, "selection", None)
    points = getattr(selection, "points", None)
    if points is None and isinstance(event, dict):
        selection = event.get("selection", {})
        points = selection.get("points", []) if isinstance(selection, dict) else []
    result: list[str] = []
    for point in points or []:
        customdata = point.get("customdata") if isinstance(point, dict) else None
        if isinstance(customdata, (list, tuple)):
            customdata = customdata[0] if customdata else None
        if isinstance(customdata, str) and customdata and customdata not in result:
            result.append(customdata)
    return result


def build_face_figure(
    points: np.ndarray,
    surfaces: dict[str, np.ndarray],
    manifest: dict[str, Any],
    selected_face_ids: list[str] | tuple[str, ...] = (),
) -> go.Figure:
    """Build a 3D surface view with selectable face-centre markers."""
    face_by_id = {str(face["face_id"]): face for face in manifest["faces"]}
    selected = set(selected_face_ids)
    figure = go.Figure()

    for face_id, triangles in surfaces.items():
        if face_id not in face_by_id:
            continue
        xyz = np.asarray(points, dtype=float)[:, :3]
        face_triangles = np.asarray(triangles, dtype=int)
        colour = "#f28e2b" if face_id in selected else "#8aa6c1"
        figure.add_trace(go.Mesh3d(
            x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2],
            i=face_triangles[:, 0], j=face_triangles[:, 1], k=face_triangles[:, 2],
            color=colour, opacity=0.78, flatshading=True,
            name=f"Face {face_id[:8]}", hoverinfo="skip", showscale=False,
        ))

    face_ids = [face_id for face_id in surfaces if face_id in face_by_id]
    centres = [face_by_id[face_id]["centre_of_mass"] for face_id in face_ids]
    labels = [
        f"{face_by_id[face_id]['surface_type']} · {face_by_id[face_id]['area']:.4g} area"
        for face_id in face_ids
    ]
    figure.add_trace(go.Scatter3d(
        x=[centre[0] for centre in centres],
        y=[centre[1] for centre in centres],
        z=[centre[2] for centre in centres],
        mode="markers+text", text=[face_id[:8] for face_id in face_ids],
        textposition="top center", name="Selectable CAD faces",
        marker={
            "size": [11 if face_id in selected else 8 for face_id in face_ids],
            "color": ["#e4572e" if face_id in selected else "#1f77b4" for face_id in face_ids],
            "line": {"width": 1, "color": "#ffffff"},
        },
        customdata=face_ids,
        hovertext=[
            f"{labels[index]}<br>ID: {face_id}"
            for index, face_id in enumerate(face_ids)
        ],
        hovertemplate="%{hovertext}<extra></extra>",
    ))
    figure.update_layout(
        scene={
            "aspectmode": "data",
            "xaxis_title": "X",
            "yaxis_title": "Y",
            "zaxis_title": "Z",
        },
        height=620,
        margin={"l": 0, "r": 0, "t": 25, "b": 0},
        legend={"orientation": "h"},
        uirevision="cad-face-view",
        clickmode="event+select",
        dragmode="lasso",
    )
    return figure

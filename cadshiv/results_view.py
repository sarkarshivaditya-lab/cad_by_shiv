"""Plotly post-processing views for CalculiX nodal results."""
from __future__ import annotations

from pathlib import Path

import meshio
import numpy as np
import plotly.graph_objects as go

from cadshiv.results import parse_frd


def _nodal_values(node_ids: np.ndarray, values: np.ndarray, node_count: int) -> np.ndarray:
    """Map CalculiX one-based node IDs onto meshio's zero-based point array."""
    ids = np.asarray(node_ids, dtype=int)
    data = np.asarray(values, dtype=float)
    if ids.ndim != 1 or data.ndim != 2 or len(ids) != len(data):
        raise ValueError("FRD node IDs and nodal values have incompatible shapes.")
    if np.any(ids < 1) or np.any(ids > node_count):
        raise ValueError("FRD node IDs cannot be mapped to the imported mesh.")
    if not np.isfinite(data).all():
        raise ValueError("FRD nodal results contain non-finite values.")
    result = np.full((node_count, data.shape[1]), np.nan, dtype=float)
    result[ids - 1] = data
    if not np.isfinite(result).all():
        raise ValueError("FRD results do not contain values for every mesh node.")
    return result


def build_result_figure(
    mesh: meshio.Mesh,
    frd_path: str | Path,
    result_field: str = "Von Mises stress",
    deformation_scale: float = 1.0,
) -> go.Figure:
    """Build a boundary-surface contour from CalculiX nodal FRD results.

    Deformation scale is a display-only multiplier; it does not modify solver
    output or any engineering calculation.
    """
    if not np.isfinite(deformation_scale) or deformation_scale < 0:
        raise ValueError("Deformation scale must be finite and non-negative.")
    points = np.asarray(mesh.points[:, :3], dtype=float)
    if not np.isfinite(points).all():
        raise ValueError("Mesh coordinates contain non-finite values.")

    fields = parse_frd(frd_path)
    triangles = [
        np.asarray(cell.data, dtype=int)
        for cell in mesh.cells
        if cell.type == "triangle"
    ]
    if not triangles:
        raise ValueError("Mesh contains no triangular boundary surface cells.")
    surface_triangles = np.vstack(triangles)
    if np.any(surface_triangles < 0) or np.any(surface_triangles >= len(points)):
        raise ValueError("Surface triangle connectivity references an invalid node.")

    displacement = fields.get("DISP")
    if displacement is None or displacement.values.shape[1] < 3:
        raise ValueError("FRD results do not contain a three-component DISP field.")
    displacement_values = _nodal_values(
        displacement.node_ids, displacement.values[:, :3], len(points)
    )
    deformed_points = points + displacement_values * float(deformation_scale)

    if result_field == "Von Mises stress":
        stress = fields.get("STRESS")
        if stress is None or stress.values.shape[1] < 6:
            raise ValueError("FRD results do not contain a six-component STRESS field.")
        components = _nodal_values(stress.node_ids, stress.values[:, :6], len(points))
        sx, sy, sz, txy, tyz, tzx = components.T
        scalar = np.sqrt(
            0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
            + 3.0 * (txy**2 + tyz**2 + tzx**2)
        )
        colourbar_title = "Von Mises stress (MPa)"
    elif result_field == "Displacement magnitude":
        scalar = np.linalg.norm(displacement_values, axis=1)
        colourbar_title = "Displacement magnitude (model units)"
    else:
        raise ValueError(f"Unsupported result field: {result_field}")

    figure = go.Figure(
        data=[
            go.Mesh3d(
                x=deformed_points[:, 0],
                y=deformed_points[:, 1],
                z=deformed_points[:, 2],
                i=surface_triangles[:, 0],
                j=surface_triangles[:, 1],
                k=surface_triangles[:, 2],
                intensity=scalar,
                intensitymode="vertex",
                colorscale="Turbo",
                cmin=float(np.min(scalar)),
                cmax=float(np.max(scalar)) if float(np.max(scalar)) > float(np.min(scalar)) else float(np.min(scalar)) + 1e-12,
                colorbar={
                    "title": {"text": colourbar_title, "font": {"color": "#d5d9dd"}},
                    "tickfont": {"color": "#d5d9dd"},
                    "outlinecolor": "#59616a",
                    "thickness": 18,
                },
                flatshading=False,
                name=result_field,
                hovertemplate=(
                    "Result: %{intensity:.6g}<br>"
                    "X: %{x:.5g}<br>Y: %{y:.5g}<br>Z: %{z:.5g}<extra></extra>"
                ),
                showscale=True,
            )
        ]
    )
    axis_style = {
        "showbackground": True,
        "backgroundcolor": "#20252a",
        "gridcolor": "#3c444c",
        "zerolinecolor": "#59616a",
        "color": "#aeb5bc",
    }
    figure.update_layout(
        paper_bgcolor="#191d21",
        plot_bgcolor="#191d21",
        font={"color": "#d5d9dd"},
        scene={
            "aspectmode": "data",
            "bgcolor": "#191d21",
            "xaxis": {**axis_style, "title": "X"},
            "yaxis": {**axis_style, "title": "Y"},
            "zaxis": {**axis_style, "title": "Z"},
        },
        height=680,
        margin={"l": 0, "r": 0, "t": 35, "b": 0},
        title={
            "text": f"{result_field} · deformed shape ×{deformation_scale:g}",
            "font": {"color": "#e7e9eb", "size": 16},
        },
        hoverlabel={
            "bgcolor": "#252a2f",
            "bordercolor": "#59616a",
            "font": {"color": "#f1f3f5"},
        },
    )
    return figure



def build_elmer_result_figure(
    vtu_path: str | Path,
    result_field: str = "Von Mises stress",
    deformation_scale: float = 1.0,
) -> go.Figure:
    """Build a surface contour from the named-face Elmer VTU result."""
    import pyvista as pv

    if not np.isfinite(deformation_scale) or deformation_scale < 0:
        raise ValueError("Deformation scale must be finite and non-negative.")
    dataset = pv.read(str(vtu_path))
    required = (
        "displacement", "stress_xx", "stress_yy", "stress_zz",
        "stress_xy", "stress_yz", "stress_xz",
    )
    missing = [name for name in required if name not in dataset.point_data]
    if missing:
        raise ValueError(f"Elmer VTU is missing required point fields: {missing}.")
    points = np.asarray(dataset.points, dtype=float)
    displacement = np.asarray(dataset.point_data["displacement"], dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("Elmer VTU contains invalid point coordinates.")
    if displacement.shape != points.shape or not np.isfinite(displacement).all():
        raise ValueError("Elmer displacement field must be a finite N x 3 array.")
    surface = dataset.extract_surface().triangulate()
    faces = np.asarray(surface.faces, dtype=int)
    if faces.size == 0 or faces.size % 4 or np.any(faces[::4] != 3):
        raise ValueError("Elmer VTU does not contain a triangular boundary surface.")
    triangles = faces.reshape(-1, 4)[:, 1:]
    if np.any(triangles < 0) or np.any(triangles >= len(surface.points)):
        raise ValueError("Elmer surface connectivity references an invalid point.")
    surface_points = np.asarray(surface.points, dtype=float)
    surface_displacement = np.asarray(surface.point_data["displacement"], dtype=float)
    if surface_displacement.shape != surface_points.shape:
        raise ValueError("Elmer surface displacement mapping is invalid.")
    deformed_points = surface_points + surface_displacement * float(deformation_scale)
    if result_field == "Von Mises stress":
        components = [
            np.asarray(surface.point_data[name], dtype=float).reshape(-1)
            for name in required[1:]
        ]
        if any(values.shape != (len(surface_points),) or not np.isfinite(values).all() for values in components):
            raise ValueError("Elmer stress fields must be finite scalar point arrays.")
        sx, sy, sz, txy, tyz, tzx = components
        scalar = np.sqrt(
            0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
            + 3.0 * (txy**2 + tyz**2 + tzx**2)
        )
        colourbar_title = "Von Mises stress (MPa)"
    elif result_field == "Displacement magnitude":
        scalar = np.linalg.norm(surface_displacement, axis=1)
        colourbar_title = "Displacement magnitude (model units)"
    else:
        raise ValueError(f"Unsupported result field: {result_field}")
    if not np.isfinite(scalar).all():
        raise ValueError("Elmer result contour contains non-finite values.")
    minimum, maximum = float(np.min(scalar)), float(np.max(scalar))
    figure = go.Figure(
        data=[go.Mesh3d(
            x=deformed_points[:, 0], y=deformed_points[:, 1], z=deformed_points[:, 2],
            i=triangles[:, 0], j=triangles[:, 1], k=triangles[:, 2],
            intensity=scalar, intensitymode="vertex", colorscale="Turbo",
            cmin=minimum, cmax=maximum if maximum > minimum else minimum + 1e-12,
            colorbar={
                "title": {"text": colourbar_title, "font": {"color": "#d5d9dd"}},
                "tickfont": {"color": "#d5d9dd"},
                "outlinecolor": "#59616a", "thickness": 18,
            },
            flatshading=False, name=result_field,
            hovertemplate="Result: %{intensity:.6g}<br>X: %{x:.5g}<br>Y: %{y:.5g}<br>Z: %{z:.5g}<extra></extra>",
            showscale=True,
        )]
    )
    axis_style = {
        "showbackground": True, "backgroundcolor": "#20252a",
        "gridcolor": "#3c444c", "zerolinecolor": "#59616a", "color": "#aeb5bc",
    }
    figure.update_layout(
        paper_bgcolor="#191d21", plot_bgcolor="#191d21",
        font={"color": "#d5d9dd"},
        scene={
            "aspectmode": "data", "bgcolor": "#191d21",
            "xaxis": {**axis_style, "title": "X"},
            "yaxis": {**axis_style, "title": "Y"},
            "zaxis": {**axis_style, "title": "Z"},
        },
        height=680, margin={"l": 0, "r": 0, "t": 35, "b": 0},
        title={
            "text": f"{result_field} · deformed shape ×{deformation_scale:g}",
            "font": {"color": "#e7e9eb", "size": 16},
        },
        hoverlabel={
            "bgcolor": "#252a2f", "bordercolor": "#59616a",
            "font": {"color": "#f1f3f5"},
        },
    )
    return figure

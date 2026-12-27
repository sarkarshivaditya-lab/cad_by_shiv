"""Interactive Plotly view of retained and removed BESO material."""
from __future__ import annotations

import re
from pathlib import Path

import meshio
import numpy as np
import plotly.graph_objects as go
import pyvista as pv


def read_topology_sets(deck_path: str | Path, element_count: int) -> tuple[set[int], set[int]]:
    """Read explicit ACTIVE_ELEMENTS and INACTIVE_ELEMENTS sets from a CalculiX deck."""
    text = Path(deck_path).read_text(encoding="utf-8", errors="replace")

    def extract(name: str) -> set[int]:
        match = re.search(
            rf"^\*ELSET,\s*ELSET={re.escape(name)}\s*\n([\s\S]*?)(?=^\*|\Z)",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
        if match is None:
            raise ValueError(f"CalculiX deck is missing the {name} element set.")
        values: set[int] = set()
        for line in match.group(1).splitlines():
            for token in line.split(","):
                token = token.strip()
                if token:
                    try:
                        values.add(int(token))
                    except ValueError as exc:
                        raise ValueError(f"Invalid element ID in {name}: {token!r}") from exc
        return values

    active = extract("ACTIVE_ELEMENTS")
    inactive = extract("INACTIVE_ELEMENTS")
    if active & inactive:
        raise ValueError("Active and inactive topology element sets overlap.")
    if active | inactive != set(range(1, element_count + 1)):
        raise ValueError("Topology element sets do not partition the complete tetrahedral mesh.")
    return active, inactive


def _surface_trace(grid: pv.UnstructuredGrid, element_ids: set[int], name: str,
                   color: str, opacity: float) -> go.Mesh3d:
    indices = np.fromiter((value - 1 for value in sorted(element_ids)), dtype=np.int64)
    surface = grid.extract_cells(indices).extract_surface()
    faces = np.asarray(surface.faces, dtype=np.int64).reshape(-1, 4)
    points = np.asarray(surface.points, dtype=float)
    return go.Mesh3d(
        x=points[:, 0], y=points[:, 1], z=points[:, 2],
        i=faces[:, 1], j=faces[:, 2], k=faces[:, 3],
        color=color, opacity=opacity, name=name,
        flatshading=False, showscale=False,
        hoverinfo="skip",
    )


def build_topology_figure(
    mesh_path: str | Path,
    deck_path: str | Path,
    *,
    show_removed: bool = True,
    removed_opacity: float = 0.22,
) -> go.Figure:
    """Build a retained/removed material surface view from an existing BESO result."""
    if not 0.05 <= removed_opacity <= 1.0:
        raise ValueError("Removed-material opacity must be between 0.05 and 1.")
    mesh = meshio.read(mesh_path)
    tetra_blocks = [np.asarray(cell.data, dtype=np.int64) for cell in mesh.cells if cell.type == "tetra"]
    if len(tetra_blocks) != 1:
        raise ValueError("Topology viewer requires one C3D4 tetrahedral cell block.")
    tetra = tetra_blocks[0]
    if tetra.ndim != 2 or tetra.shape[1] != 4 or len(tetra) == 0:
        raise ValueError("Topology mesh contains invalid tetrahedral connectivity.")
    active, inactive = read_topology_sets(deck_path, len(tetra))
    cells = np.column_stack((np.full(len(tetra), 4, dtype=np.int64), tetra)).ravel()
    grid = pv.UnstructuredGrid(
        cells,
        np.full(len(tetra), pv.CellType.TETRA, dtype=np.uint8),
        np.asarray(mesh.points[:, :3], dtype=float),
    )

    figure = go.Figure()
    if show_removed and inactive:
        figure.add_trace(_surface_trace(
            grid, inactive, "Removed material", "#D97745", removed_opacity
        ))
    figure.add_trace(_surface_trace(
        grid, active, "Retained material", "#aeb5bc", 1.0
    ))
    axis_style = {
        "showbackground": True,
        "backgroundcolor": "#20252a",
        "gridcolor": "#3c444c",
        "zerolinecolor": "#59616a",
        "color": "#aeb5bc",
    }
    figure.update_layout(
        title={
            "text": "Topology optimisation · retained and removed material",
            "font": {"color": "#e7e9eb", "size": 16},
        },
        height=700,
        margin={"l": 0, "r": 0, "t": 48, "b": 0},
        paper_bgcolor="#191d21",
        plot_bgcolor="#191d21",
        font={"color": "#d5d9dd"},
        scene={
            "aspectmode": "data",
            "xaxis": {**axis_style, "title": "X (model units)"},
            "yaxis": {**axis_style, "title": "Y (model units)"},
            "zaxis": {**axis_style, "title": "Z (model units)"},
            "bgcolor": "#191d21",
        },
        legend={
            "orientation": "h",
            "y": 1.02,
            "x": 0.02,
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
    )
    return figure

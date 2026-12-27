"""PyVista mesh inspection helper."""
from __future__ import annotations

from pathlib import Path

import pyvista as pv


def load_mesh(path: str | Path) -> pv.DataSet:
    mesh = pv.read(str(path))
    if mesh.n_points == 0:
        raise ValueError("Mesh contains no points.")
    return mesh

def show_mesh(path: str | Path) -> None:
    plotter = pv.Plotter()
    plotter.add_mesh(load_mesh(path), show_edges=True)
    plotter.add_axes(); plotter.show_grid(); plotter.show()

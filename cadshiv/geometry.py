"""STEP geometry inspection using Gmsh/OpenCASCADE."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import gmsh


@dataclass(frozen=True)
class GeometryInfo:
    bounds: tuple[float, float, float, float, float, float]
    volume: float
    surface_count: int
    solid_count: int

def inspect_step(path: str | Path) -> GeometryInfo:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    # Streamlit runs this function in its script thread. Disable Gmsh's
    # SIGINT handler integration, which Python only permits on the main thread.
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cadshiv_geometry")
        gmsh.model.occ.importShapes(str(source), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        solids = gmsh.model.getEntities(3)
        if not solids:
            raise ValueError("STEP file contains no solid volumes.")
        bounds = gmsh.model.getBoundingBox(-1, -1)
        volume = sum(gmsh.model.occ.getMass(dim, tag) for dim, tag in solids)
        return GeometryInfo(tuple(map(float, bounds)), float(volume), len(gmsh.model.getEntities(2)), len(solids))
    finally:
        gmsh.finalize()

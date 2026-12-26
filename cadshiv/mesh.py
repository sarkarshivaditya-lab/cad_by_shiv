"""Tetrahedral meshing for imported STEP solids."""
from __future__ import annotations

from pathlib import Path
import math
import warnings

import gmsh
import meshio
import numpy as np

from cadshiv.mesh_quality import assess_tetrahedral_mesh


def mesh_step(
    step_path: str | Path, output_path: str | Path, element_size: float
) -> dict[str, int | float | str]:
    if not math.isfinite(element_size) or element_size <= 0:
        raise ValueError("Element size must be finite and positive.")

    source, destination = Path(step_path), Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("Mesh.MeshSizeMin", element_size)
        gmsh.option.setNumber("Mesh.MeshSizeMax", element_size)
        # Gmsh 2.2 is reliably supported by the meshio reader used by the exporter.
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.model.add("cadshiv_mesh")
        gmsh.model.occ.importShapes(str(source), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        if not gmsh.model.getEntities(3):
            raise ValueError("A closed solid STEP model is required.")
        gmsh.model.mesh.generate(3)
        gmsh.write(str(destination))
        node_tags, _, _ = gmsh.model.mesh.getNodes()
        element_types, element_tags, _ = gmsh.model.mesh.getElements(3)
        tetrahedra = 0
        for element_type, tags in zip(element_types, element_tags):
            _, dim, _, node_count, _, _ = gmsh.model.mesh.getElementProperties(element_type)
            if dim == 3 and node_count == 4:
                tetrahedra += len(tags)

        mesh = meshio.read(destination)
        tetra_blocks = [cell.data for cell in mesh.cells if cell.type == "tetra"]
        if not tetra_blocks:
            raise ValueError("Generated mesh contains no linear C3D4 tetrahedra.")
        quality = assess_tetrahedral_mesh(
            mesh.points[:, :3], np.vstack(tetra_blocks)
        )
        if quality["status"] == "fail":
            raise ValueError(
                "Generated tetrahedral mesh failed quality checks: "
                f"{quality['degenerate_elements']} degenerate, "
                f"{quality['inverted_elements']} inverted, "
                f"{quality['below_failure_elements']} below mean-ratio "
                f"quality {quality['failure_quality']:.3f}; "
                f"minimum quality={quality['minimum_quality']:.5g}."
            )
        if quality["status"] == "warning":
            warnings.warn(
                f"Generated mesh has {quality['below_warning_elements']} "
                f"tetrahedra below mean-ratio quality "
                f"{quality['warning_quality']:.3f}; minimum quality is "
                f"{quality['minimum_quality']:.5g}.",
                RuntimeWarning,
                stacklevel=2,
            )
        return {
            "nodes": len(node_tags),
            "tetrahedra": tetrahedra,
            "minimum_quality": quality["minimum_quality"],
            "mean_quality": quality["mean_quality"],
            "below_warning_elements": quality["below_warning_elements"],
            "degenerate_elements": quality["degenerate_elements"],
            "inverted_elements": quality["inverted_elements"],
            "quality_status": quality["status"],
        }
    finally:
        gmsh.finalize()

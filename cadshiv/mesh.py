"""Tetrahedral meshing for imported STEP solids."""
from __future__ import annotations

from pathlib import Path
import math
import warnings

import gmsh
import meshio
import numpy as np

from cadshiv.faces import collect_face_manifest, face_manifest_path
from cadshiv.mesh_quality import assess_tetrahedral_mesh


def mesh_step(
    step_path: str | Path,
    output_path: str | Path,
    element_size: float,
    refinement_edges: tuple[int, ...] = (),
    refinement_size: float | None = None,
    refinement_radius: float = 4.0,
    element_order: int = 1,
) -> dict[str, int | float | str]:
    if not math.isfinite(element_size) or element_size <= 0:
        raise ValueError("Element size must be finite and positive.")
    if element_order not in {1, 2}:
        raise ValueError("element_order must be 1 (linear) or 2 (quadratic).")
    if refinement_edges:
        if refinement_size is None or not math.isfinite(refinement_size) or refinement_size <= 0:
            raise ValueError("A finite positive refinement_size is required with refinement_edges.")
        if refinement_size >= element_size:
            raise ValueError("refinement_size must be smaller than the global element_size.")
        if not math.isfinite(refinement_radius) or refinement_radius <= 0:
            raise ValueError("refinement_radius must be finite and positive.")

    source, destination = Path(step_path), Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Streamlit executes this in a script thread; Gmsh must not install SIGINT handlers.
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        # Allow a background refinement field to request elements smaller
        # than the global target. Without a field, retain a uniform target size.
        gmsh.option.setNumber(
            "Mesh.MeshSizeMin",
            refinement_size if refinement_edges and refinement_size is not None else element_size,
        )
        gmsh.option.setNumber("Mesh.MeshSizeMax", element_size)
        # MSH 2.2 is supported by the meshio reader and retains geometric tags.
        gmsh.option.setNumber("Mesh.MshFileVersion", 2.2)
        gmsh.model.add("cadshiv_mesh")
        gmsh.model.occ.importShapes(str(source), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        if refinement_edges:
            available_edges = {tag for dim, tag in gmsh.model.getEntities(1) if dim == 1}
            missing_edges = set(refinement_edges) - available_edges
            if missing_edges:
                raise ValueError(
                    "Local refinement CAD edge tags not found: "
                    + ", ".join(map(str, sorted(missing_edges)))
                )
            distance_field = gmsh.model.mesh.field.add("Distance")
            gmsh.model.mesh.field.setNumbers(distance_field, "CurvesList", list(refinement_edges))
            gmsh.model.mesh.field.setNumber(distance_field, "Sampling", 100)
            threshold_field = gmsh.model.mesh.field.add("Threshold")
            gmsh.model.mesh.field.setNumber(threshold_field, "InField", distance_field)
            gmsh.model.mesh.field.setNumber(threshold_field, "SizeMin", refinement_size)
            gmsh.model.mesh.field.setNumber(threshold_field, "SizeMax", element_size)
            gmsh.model.mesh.field.setNumber(threshold_field, "DistMin", 0.0)
            gmsh.model.mesh.field.setNumber(threshold_field, "DistMax", refinement_radius)
            gmsh.model.mesh.field.setAsBackgroundMesh(threshold_field)
            gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
            gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
            gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
        if not gmsh.model.getEntities(3):
            raise ValueError("A closed solid STEP model is required.")
        gmsh.model.mesh.generate(3)
        if element_order == 2:
            gmsh.model.mesh.setOrder(2)
        gmsh.write(str(destination))
        node_tags, _, _ = gmsh.model.mesh.getNodes()
        element_types, element_tags, _ = gmsh.model.mesh.getElements(3)
        tetrahedra = 0
        for element_type, tags in zip(element_types, element_tags):
            _, dim, _, node_count, _, _ = gmsh.model.mesh.getElementProperties(element_type)
            expected_nodes = 4 if element_order == 1 else 10
            if dim == 3 and node_count == expected_nodes:
                tetrahedra += len(tags)

        mesh = meshio.read(destination)
        tetra_type = "tetra" if element_order == 1 else "tetra10"
        tetra_blocks = [cell.data for cell in mesh.cells if cell.type == tetra_type]
        if not tetra_blocks:
            raise ValueError(f"Generated mesh contains no {tetra_type} tetrahedra.")
        # The existing quality metric is a corner-node geometric check. It
        # does not certify curved midside-node Jacobians of C3D10 elements.
        corner_tetrahedra = np.vstack(tetra_blocks)[:, :4]
        quality = assess_tetrahedral_mesh(
            mesh.points[:, :3], corner_tetrahedra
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

        # A CAD face can only be selected later if its Gmsh geometric tag
        # survives the MSH -> meshio round trip on the surface triangles.
        geometrical = mesh.cell_data.get("gmsh:geometrical")
        if geometrical is None or len(geometrical) != len(mesh.cells):
            raise RuntimeError("Gmsh geometric entity tags were not preserved in the mesh.")
        triangle_tags = set()
        for cell, tags in zip(mesh.cells, geometrical):
            if cell.type in {"triangle", "triangle6"}:
                triangle_tags.update(int(tag) for tag in tags)
        manifest = collect_face_manifest(source, destination)
        missing_tags = {
            int(face["entity_tag"]) for face in manifest["faces"]
        } - triangle_tags
        if missing_tags:
            raise RuntimeError(
                "Some CAD faces have no mapped surface triangles: "
                + ", ".join(map(str, sorted(missing_tags)))
            )

        return {
            "nodes": len(node_tags),
            "tetrahedra": tetrahedra,
            "element_order": element_order,
            "minimum_quality": quality["minimum_quality"],
            "mean_quality": quality["mean_quality"],
            "below_warning_elements": quality["below_warning_elements"],
            "degenerate_elements": quality["degenerate_elements"],
            "inverted_elements": quality["inverted_elements"],
            "quality_status": quality["status"],
            "face_count": len(manifest["faces"]),
            "face_manifest": str(face_manifest_path(destination)),
        }
    finally:
        gmsh.finalize()

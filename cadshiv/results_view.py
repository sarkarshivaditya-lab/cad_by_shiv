"""Build interactive Plotly contours from CalculiX nodal FRD results."""
from __future__ import annotations

from pathlib import Path

import meshio
import numpy as np
import plotly.graph_objects as go

from cadshiv.results import NodalField, parse_frd


def map_nodal_field(
    field: NodalField,
    mesh_node_ids: np.ndarray,
) -> np.ndarray:
    """Map FRD values onto mesh-node order using explicit node identifiers."""
    target_ids = np.asarray(mesh_node_ids, dtype=int)
    source_ids = np.asarray(field.node_ids, dtype=int)
    values = np.asarray(field.values, dtype=float)
    if target_ids.ndim != 1 or source_ids.ndim != 1:
        raise ValueError("Mesh and FRD node identifiers must be one-dimensional.")
    if len(np.unique(target_ids)) != len(target_ids):
        raise ValueError("Mesh node identifiers must be unique.")
    if len(np.unique(source_ids)) != len(source_ids):
        raise ValueError(f"FRD field {field.name} contains duplicate node identifiers.")
    if values.ndim != 2 or len(source_ids) != len(values):
        raise ValueError(f"FRD field {field.name} has inconsistent node/value counts.")
    lookup = {int(node_id): index for index, node_id in enumerate(source_ids)}
    missing = [int(node_id) for node_id in target_ids if int(node_id) not in lookup]
    if missing:
        raise ValueError(
            f"FRD field {field.name} is missing {len(missing)} mesh nodes; "
            f"first missing IDs: {missing[:5]}."
        )
    return values[[lookup[int(node_id)] for node_id in target_ids]]


def von_mises_stress(stress_values: np.ndarray) -> np.ndarray:
    """Calculate von Mises stress from [SXX,SYY,SZZ,SXY,SYZ,SZX] nodal values."""
    stress = np.asarray(stress_values, dtype=float)
    if stress.ndim != 2 or stress.shape[1] < 6:
        raise ValueError("Stress field must contain six tensor components.")
    if not np.isfinite(stress[:, :6]).all():
        raise ValueError("Stress field contains non-finite tensor values.")
    sx, sy, sz, txy, tyz, tzx = stress[:, :6].T
    result = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    return result


def _exterior_triangles(tetrahedra: np.ndarray) -> np.ndarray:
    """Return exterior tetrahedral facets, retaining a deterministic winding."""
    local_faces = ((0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0))
    owners: dict[tuple[int, int, int], list[tuple[int, int, int]]] = {}
    for tetra in tetrahedra:
        for local in local_faces:
            face = tuple(int(tetra[index]) for index in local)
            owners.setdefault(tuple(sorted(face)), []).append(face)
    exterior = [faces[0] for faces in owners.values() if len(faces) == 1]
    if not exterior:
        raise ValueError("Mesh contains no exterior tetrahedral surface facets.")
    return np.asarray(exterior, dtype=int)


def build_result_figure(
    mesh_path: str | Path,
    frd_path: str | Path,
    field_name: str = "STRESS",
    deformation_scale: float = 1.0,
) -> go.Figure:
    """Create an interactive surface contour for nodal stress or displacement."""
    if not np.isfinite(deformation_scale) or deformation_scale < 0:
        raise ValueError("Deformation scale must be finite and non-negative.")
    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or not len(points):
        raise ValueError("Mesh must contain finite three-dimensional points.")
    if not np.isfinite(points).all():
        raise ValueError("Mesh contains non-finite coordinates.")
    tetra_blocks = [np.asarray(cell.data, dtype=int) for cell in mesh.cells if cell.type == "tetra"]
    if not tetra_blocks:
        raise ValueError("Result visualization currently supports linear tetrahedral meshes only.")
    tetrahedra = np.vstack(tetra_blocks)
    if np.any(tetrahedra < 0) or np.any(tetrahedra >= len(points)):
        raise ValueError("Mesh contains invalid tetrahedral node references.")

    fields = parse_frd(frd_path)
    mesh_node_ids = np.arange(1, len(points) + 1, dtype=int)
    displacement_field = fields.get("DISP")
    if displacement_field is None:
        raise ValueError("FRD results do not contain a displacement (DISP) field.")
    displacement = map_nodal_field(displacement_field, mesh_node_ids)
    if displacement.shape[1] < 3 or not np.isfinite(displacement[:, :3]).all():
        raise ValueError("Displacement field must contain three finite components.")

    if field_name == "STRESS":
        stress_field = fields.get("STRESS")
        if stress_field is None:
            raise ValueError("FRD results do not contain a stress (STRESS) field.")
        stress = map_nodal_field(stress_field, mesh_node_ids)
        intensity = von_mises_stress(stress)
        colorbar_title = "Von Mises stress (MPa)"
        title = "Von Mises stress"
    elif field_name == "DISPLACEMENT":
        intensity = np.linalg.norm(displacement[:, :3], axis=1)
        colorbar_title = "Displacement (model units)"
        title = "Displacement magnitude"
    else:
        raise ValueError("Field must be STRESS or DISPLACEMENT.")

    deformed = points + displacement[:, :3] * float(deformation_scale)
    triangles = _exterior_triangles(tetrahedra)
    figure = go.Figure(
        data=[
            go.Mesh3d(
                x=deformed[:, 0],
                y=deformed[:, 1],
                z=deformed[:, 2],
                i=triangles[:, 0],
                j=triangles[:, 1],
                k=triangles[:, 2],
                intensity=intensity,
                intensitymode="vertex",
                colorscale="Turbo",
                colorbar={"title": colorbar_title},
                showscale=True,
                flatshading=False,
                lighting={"ambient": 0.45, "diffuse": 0.75, "specular": 0.25, "roughness": 0.65},
                lightposition={"x": 100, "y": 200, "z": 300},
                hovertemplate=(
                    "X: %{x:.5g}<br>Y: %{y:.5g}<br>Z: %{z:.5g}"
                    "<br>Value: %{intensity:.5g}<extra></extra>"
                ),
            )
        ]
    )
    figure.update_layout(
        title=title,
        scene={
            "xaxis_title": "X (model units)",
            "yaxis_title": "Y (model units)",
            "zaxis_title": "Z (model units)",
            "aspectmode": "data",
        },
        margin={"l": 0, "r": 0, "t": 45, "b": 0},
        height=650,
    )
    return figure

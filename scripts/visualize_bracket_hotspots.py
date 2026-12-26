"""Create an interactive HTML inspection view of bracket stress hotspots."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import gmsh
import meshio
import numpy as np
import plotly.graph_objects as go


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _surface_triangles(mesh: meshio.Mesh):
    tags_by_face: dict[int, list[np.ndarray]] = {}
    geometrical = mesh.cell_data.get("gmsh:geometrical", [])
    for block, tags in zip(mesh.cells, geometrical):
        if block.type != "triangle":
            continue
        for tag in np.unique(tags):
            triangles = np.asarray(block.data)[np.asarray(tags) == tag]
            tags_by_face.setdefault(int(tag), []).append(triangles)
    return {tag: np.vstack(blocks) for tag, blocks in tags_by_face.items()}


def _read_peaks(path: Path):
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    peaks = [row for row in rows if row.get("rank") == "1"]
    if not peaks:
        raise ValueError(f"No rank-1 hotspot rows found in {path}")
    return peaks


def _edge_points(edge_tag: int, samples: int = 80):
    lower, upper = gmsh.model.getParametrizationBounds(1, edge_tag)
    start, end = float(lower[0]), float(upper[0])
    parameters = np.linspace(start, end, samples)
    coordinates = np.asarray(gmsh.model.getValue(1, edge_tag, parameters.tolist()))
    return coordinates.reshape(-1, 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--case", default="mesh_0.75",
                        help="Mesh case whose surface mesh is used as the CAD shell")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--support-face", action="append", default=[])
    parser.add_argument("--pressure-face", action="append", default=[])
    parser.add_argument("--edge", type=int, action="append", default=[12, 55, 63],
                        help="CAD edge tag to draw; repeat to add more")
    args = parser.parse_args()

    case_dir = args.runs / args.case
    mesh_path = case_dir / "component.msh"
    manifest_path = case_dir / "component.faces.json"
    proximity_path = args.runs / "cad_feature_proximity.csv"
    for path in (args.step, mesh_path, manifest_path, proximity_path):
        if not path.is_file():
            parser.error(f"Required input does not exist: {path}")

    if _sha256(args.step) != json.loads(manifest_path.read_text())["source_step_sha256"]:
        parser.error("STEP file does not match the selected mesh face manifest.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    face_by_tag = {int(face["entity_tag"]): face for face in manifest["faces"]}
    face_by_id = {face["face_id"]: face for face in manifest["faces"]}
    for face_id in args.support_face + args.pressure_face:
        if face_id not in face_by_id:
            parser.error(f"Unknown CAD face ID: {face_id}")
    support_tags = {int(face_by_id[x]["entity_tag"]) for x in args.support_face}
    pressure_tags = {int(face_by_id[x]["entity_tag"]) for x in args.pressure_face}
    peaks = _read_peaks(proximity_path)
    hotspot_face_ids = {
        face_id
        for row in peaks
        for face_id in row.get("edge_incident_face_ids", "").split(";")
        if face_id
    }
    hotspot_tags = {
        int(face["entity_tag"]) for face in manifest["faces"]
        if face["face_id"] in hotspot_face_ids
    }

    mesh = meshio.read(mesh_path)
    points = np.asarray(mesh.points[:, :3], dtype=float)
    triangles_by_face = _surface_triangles(mesh)
    if not triangles_by_face:
        parser.error("Selected mesh contains no CAD surface triangles.")

    fig = go.Figure()
    shown_groups = set()
    for tag, triangles in sorted(triangles_by_face.items()):
        face = face_by_tag.get(tag, {})
        face_id = face.get("face_id", f"tag-{tag}")
        if tag in pressure_tags:
            group, color = "Pressure face", "#d62728"
        elif tag in support_tags:
            group, color = "Fixed-support face", "#1f77b4"
        elif tag in hotspot_tags:
            group, color = "Hotspot-adjacent faces", "#ff9f1c"
        else:
            group, color = "Other CAD faces", "#b8c2cc"
        fig.add_trace(go.Mesh3d(
            x=points[:, 0], y=points[:, 1], z=points[:, 2],
            i=triangles[:, 0], j=triangles[:, 1], k=triangles[:, 2],
            color=color, opacity=0.72, name=group,
            legendgroup=group, showlegend=group not in shown_groups,
            hovertemplate=(
                f"{group}<br>Face ID: {face_id}<br>Surface: "
                f"{face.get('surface_type', 'unknown')}<br>Area: "
                f"{face.get('area', float('nan')):.3f}<extra></extra>"
            ),
            flatshading=True,
        ))
        shown_groups.add(group)

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("bracket_hotspot_visualization")
        gmsh.model.occ.importShapes(str(args.step), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        available_edges = {tag for _, tag in gmsh.model.getEntities(1)}
        for edge_tag in args.edge:
            if edge_tag not in available_edges:
                continue
            xyz = _edge_points(edge_tag)
            fig.add_trace(go.Scatter3d(
                x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2],
                mode="lines", name=f"CAD edge {edge_tag}",
                line={"color": "#7b2cbf", "width": 7},
                hovertemplate=f"CAD edge {edge_tag}<extra></extra>",
            ))
    finally:
        gmsh.finalize()

    palette = ["#2ca02c", "#9467bd", "#17becf", "#e377c2", "#8c564b"]
    for index, row in enumerate(peaks):
        label = row["case"]
        xyz = [float(row[axis]) for axis in ("x", "y", "z")]
        stress = float(row["von_mises_mpa"])
        fig.add_trace(go.Scatter3d(
            x=[xyz[0]], y=[xyz[1]], z=[xyz[2]],
            mode="markers+text",
            text=[f"{label}: {stress:,.0f} MPa"],
            textposition="top center",
            name=f"{label} peak",
            marker={"size": 7, "color": palette[index % len(palette)],
                    "symbol": "diamond", "line": {"color": "black", "width": 1}},
            hovertemplate=(
                f"{label}<br>Von Mises: {stress:,.2f} MPa<br>"
                f"({xyz[0]:.3f}, {xyz[1]:.3f}, {xyz[2]:.3f})<extra></extra>"
            ),
        ))

    fig.update_layout(
        title=f"Bracket CAD hotspot inspection — {args.case} surface mesh",
        scene={
            "xaxis_title": "X (model units)",
            "yaxis_title": "Y (model units)",
            "zaxis_title": "Z (model units)",
            "aspectmode": "data",
        },
        legend={"itemsizing": "constant"},
        margin={"l": 0, "r": 0, "t": 55, "b": 0},
    )
    output = args.output or args.runs / "bracket_hotspot_inspection.html"
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(output, include_plotlyjs=True, full_html=True)
    print(f"Wrote interactive CAD inspection: {output}")
    print("Peak markers:")
    for row in peaks:
        print(
            f"  {row['case']}: {float(row['von_mises_mpa']):.2f} MPa at "
            f"({float(row['x']):.3f}, {float(row['y']):.3f}, {float(row['z']):.3f})"
        )


if __name__ == "__main__":
    main()

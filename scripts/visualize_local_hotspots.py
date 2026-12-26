"""Create local, stress-coloured C3D4 hotspot views for selected CAD edges.

The default inspection regions are centred on the two bracket transitions
identified during the mesh-convergence study. Each HTML file contains the
boundary skin of nearby tetrahedra, nodal von Mises stress, local peak nodes
from every completed mesh, and the corresponding CAD edge.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import gmsh
import meshio
import numpy as np
import plotly.graph_objects as go

from cadshiv.results import parse_frd


DEFAULT_REGIONS = {
    "edge12_pressure_transition": {"edge": 12, "center": (-10.0, 17.0, 22.0)},
    "edge63_lower_cylindrical_transition": {"edge": 63, "center": (-10.0, 17.0, 9.0)},
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def nodal_von_mises(case: Path, mesh: meshio.Mesh):
    field = parse_frd(case / "component.frd").get("STRESS")
    if field is None or field.values.ndim != 2 or field.values.shape[1] < 6:
        raise ValueError(f"{case}: FRD has no six-component STRESS field")
    ids = np.asarray(field.node_ids, dtype=int)
    if np.any(ids < 1) or np.any(ids > len(mesh.points)):
        raise ValueError(f"{case}: FRD node IDs cannot be mapped to mesh nodes")
    sx, sy, sz, txy, tyz, tzx = field.values[:, :6].T
    vm = np.sqrt(
        0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
        + 3.0 * (txy**2 + tyz**2 + tzx**2)
    )
    if not np.isfinite(vm).all():
        raise ValueError(f"{case}: non-finite von Mises stress")
    values = np.full(len(mesh.points), np.nan, dtype=float)
    values[ids - 1] = vm
    if np.isnan(values).any():
        raise ValueError(f"{case}: stress field does not cover every mesh node")
    return values


def tetra_data(mesh: meshio.Mesh):
    blocks = [np.asarray(block.data, dtype=int) for block in mesh.cells if block.type == "tetra"]
    if not blocks:
        raise ValueError("Mesh has no C3D4 tetrahedra")
    return np.vstack(blocks)


def weighted_percentile(values: np.ndarray, weights: np.ndarray, percentile: float) -> float:
    """Return a volume-weighted percentile using tetrahedron volumes as weights."""
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not np.any(valid):
        raise ValueError("No valid positive-volume elements for weighted percentile")
    values, weights = values[valid], weights[valid]
    order = np.argsort(values)
    values, weights = values[order], weights[order]
    cumulative = np.cumsum(weights)
    target = np.clip(percentile, 0.0, 100.0) / 100.0 * cumulative[-1]
    return float(values[min(int(np.searchsorted(cumulative, target, side="left")), len(values) - 1)])


def tetra_volumes(xyz: np.ndarray, tetra: np.ndarray) -> np.ndarray:
    points = xyz[tetra]
    return np.abs(np.linalg.det(points[:, 1:] - points[:, :1])) / 6.0


def boundary_faces(tetra: np.ndarray):
    faces = np.vstack((
        tetra[:, [0, 1, 2]], tetra[:, [0, 1, 3]],
        tetra[:, [0, 2, 3]], tetra[:, [1, 2, 3]],
    ))
    canonical = np.sort(faces, axis=1)
    _, inverse, counts = np.unique(canonical, axis=0, return_inverse=True, return_counts=True)
    return faces[counts[inverse] == 1]


def edge_curve(edge_tag: int, samples: int = 120):
    lower, upper = gmsh.model.getParametrizationBounds(1, edge_tag)
    params = np.linspace(float(lower[0]), float(upper[0]), samples)
    coords = np.asarray(gmsh.model.getValue(1, edge_tag, params.tolist()), dtype=float)
    return coords.reshape(-1, 3)


def local_peak(xyz: np.ndarray, stress: np.ndarray, center: np.ndarray, radius: float):
    distance = np.linalg.norm(xyz - center, axis=1)
    eligible = np.flatnonzero(distance <= radius)
    if not len(eligible):
        raise ValueError(f"No stress nodes within {radius:g} units of {center.tolist()}")
    index = int(eligible[np.argmax(stress[eligible])])
    return index, float(distance[index])


def nearest_polyline_distance(points: np.ndarray, polyline: np.ndarray) -> np.ndarray:
    """Approximate point-to-CAD-edge distance using sampled edge segments."""
    points = np.asarray(points, dtype=float)
    segments = np.diff(np.asarray(polyline, dtype=float), axis=0)
    starts = polyline[:-1]
    lengths2 = np.einsum("ij,ij->i", segments, segments)
    result = np.full(len(points), np.inf, dtype=float)
    for start in range(0, len(points), 2048):
        chunk = points[start:start + 2048]
        rel = chunk[:, None, :] - starts[None, :, :]
        t = np.einsum("csi,si->cs", rel, segments) / np.maximum(lengths2, 1e-30)
        t = np.clip(t, 0.0, 1.0)
        closest = starts[None, :, :] + t[:, :, None] * segments[None, :, :]
        delta = chunk[:, None, :] - closest
        result[start:start + len(chunk)] = np.sqrt(
            np.min(np.einsum("csi,csi->cs", delta, delta), axis=1)
        )
    return result


def edge_shell_statistics(case: Path, xyz: np.ndarray, tetra: np.ndarray,
                           stress: np.ndarray, center: np.ndarray,
                           radius: float, edge_xyz: np.ndarray) -> list[dict]:
    """Volume-weighted stress distribution in fixed distance bands from a CAD edge."""
    centroids = xyz[tetra].mean(axis=1)
    in_roi = np.linalg.norm(centroids - center, axis=1) <= radius
    indices = np.flatnonzero(in_roi)
    if not len(indices):
        return []
    distances = nearest_polyline_distance(centroids[indices], edge_xyz)
    element_stress = stress[tetra[indices]].mean(axis=1)
    volumes = tetra_volumes(xyz, tetra[indices])
    bands = [(0.0, 0.25), (0.25, 0.5), (0.5, 1.0), (1.0, 2.0), (2.0, 4.0)]
    rows = []
    for lower, upper in bands:
        mask = (distances >= lower) & (distances < upper)
        if not np.any(mask):
            continue
        vals, weights = element_stress[mask], volumes[mask]
        rows.append({
            "case": case.name, "distance_from_edge_min": lower,
            "distance_from_edge_max": upper, "tetrahedra": int(mask.sum()),
            "volume": float(weights.sum()),
            "weighted_p50_mpa": weighted_percentile(vals, weights, 50),
            "weighted_p95_mpa": weighted_percentile(vals, weights, 95),
            "weighted_p99_mpa": weighted_percentile(vals, weights, 99),
            "maximum_element_proxy_mpa": float(np.max(vals)),
        })
    return rows


def make_region_plot(region_name: str, edge_tag: int, center: np.ndarray,
                     cases: list[Path], runs: Path, radius: float,
                     edge_xyz: np.ndarray, output: Path):
    fig = go.Figure()
    palette = ["#2ca02c", "#9467bd", "#17becf", "#e377c2", "#8c564b"]
    summaries = []
    shell_rows = []

    # Render only the finest completed mesh as the stress surface. Overlaying
    # four independently triangulated skins obscures the geometry and makes
    # the plot look artificially dense.
    display_case = cases[-1]
    mesh = meshio.read(display_case / "component.msh")
    xyz = np.asarray(mesh.points[:, :3], dtype=float)
    stress = nodal_von_mises(display_case, mesh)
    tetra = tetra_data(mesh)
    centroids = xyz[tetra].mean(axis=1)
    selected = np.flatnonzero(np.linalg.norm(centroids - center, axis=1) <= radius)
    if not len(selected):
        raise ValueError(f"{display_case.name}: no tetrahedra in local region {region_name}")
    local_tetra = tetra[selected]
    used_nodes = np.unique(local_tetra)
    local_xyz = xyz[used_nodes]
    remap = np.full(len(xyz), -1, dtype=int)
    remap[used_nodes] = np.arange(len(used_nodes))
    skin = boundary_faces(remap[local_tetra])
    stress_limit = max(float(np.percentile(stress[used_nodes], 99)), 1.0)
    fig.add_trace(go.Mesh3d(
        x=local_xyz[:, 0], y=local_xyz[:, 1], z=local_xyz[:, 2],
        i=skin[:, 0], j=skin[:, 1], k=skin[:, 2],
        intensity=stress[used_nodes], intensitymode="vertex",
        colorscale="Turbo", cmin=0, cmax=stress_limit,
        opacity=0.95, flatshading=False, showscale=True,
        colorbar={"title": "von Mises<br>MPa", "x": 1.02, "len": 0.72},
        name=f"{display_case.name} local C3D4 skin",
        hovertemplate="x=%{x:.3f}<br>y=%{y:.3f}<br>z=%{z:.3f}<br>stress=%{intensity:.1f} MPa<extra></extra>",
    ))

    # Keep the convergence evidence visible as markers, without text labels
    # competing for the same small region of the 3-D view.
    for case_index, case in enumerate(cases):
        case_mesh = mesh if case == display_case else meshio.read(case / "component.msh")
        case_xyz = np.asarray(case_mesh.points[:, :3], dtype=float)
        case_stress = stress if case == display_case else nodal_von_mises(case, case_mesh)
        peak_index, peak_distance = local_peak(case_xyz, case_stress, center, radius)
        peak_xyz = case_xyz[peak_index]
        peak_stress = float(case_stress[peak_index])
        case_tetra = tetra_data(case_mesh)
        case_centroids = case_xyz[case_tetra].mean(axis=1)
        case_selected = np.flatnonzero(
            np.linalg.norm(case_centroids - center, axis=1) <= radius
        )
        case_nodes = np.unique(case_tetra[case_selected]) if len(case_selected) else np.array([], dtype=int)
        # Element-centroid proxy: average the four extrapolated nodal von Mises
        # values, then weight each tetrahedron by its physical volume. This
        # reduces mesh-density bias in the local distribution statistics.
        element_stress = case_stress[case_tetra].mean(axis=1)
        element_volumes = tetra_volumes(case_xyz, case_tetra)
        local_element_stress = element_stress[case_selected]
        local_element_volumes = element_volumes[case_selected]
        local_p95 = weighted_percentile(local_element_stress, local_element_volumes, 95)
        local_p99 = weighted_percentile(local_element_stress, local_element_volumes, 99)
        local_volume = float(local_element_volumes.sum())
        shell_rows.extend(edge_shell_statistics(
            case, case_xyz, case_tetra, case_stress, center, radius, edge_xyz
        ))
        fig.add_trace(go.Scatter3d(
            x=[peak_xyz[0]], y=[peak_xyz[1]], z=[peak_xyz[2]],
            mode="markers", name=f"{case.name} local peak",
            marker={"size": 7, "symbol": "diamond", "color": palette[case_index % len(palette)],
                    "line": {"color": "black", "width": 1}},
            hovertemplate=(f"{case.name}<br>{peak_stress:.2f} MPa"
                           f"<br>distance from region centre={peak_distance:.3f}<extra></extra>"),
        ))
        summaries.append((case.name, peak_stress, peak_xyz, len(case_selected),
                          len(case_nodes), local_p95, local_p99, local_volume))

    edge_distance = np.linalg.norm(edge_xyz - center, axis=1)
    visible_edge = edge_xyz[edge_distance <= radius * 1.5]
    if len(visible_edge) >= 2:
        fig.add_trace(go.Scatter3d(
            x=visible_edge[:, 0], y=visible_edge[:, 1], z=visible_edge[:, 2],
            mode="lines", name=f"CAD edge {edge_tag}",
            line={"color": "#111111", "width": 8},
            hovertemplate=f"CAD edge {edge_tag}<extra></extra>",
        ))
    fig.add_trace(go.Scatter3d(
        x=[center[0]], y=[center[1]], z=[center[2]], mode="markers",
        name="Region centre", marker={"size": 4, "color": "black", "symbol": "cross"},
    ))
    fig.update_layout(
        title=f"{region_name} — stress-coloured local C3D4 mesh (radius {radius:g})",
        scene={"xaxis_title": "X (model units)", "yaxis_title": "Y (model units)",
               "zaxis_title": "Z (model units)", "aspectmode": "data"},
        legend={"itemsizing": "constant", "x": 0.01, "y": 0.99, "bgcolor": "rgba(255,255,255,0.75)"},
        margin={"l": 0, "r": 130, "t": 65, "b": 0},
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(output, include_plotlyjs=True, full_html=True)
    shell_path = output.with_name(f"{region_name}_edge_distance.csv")
    if shell_rows:
        with shell_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(shell_rows[0]))
            writer.writeheader()
            writer.writerows(shell_rows)
        print(f"Wrote {shell_path}")
    print(f"Wrote {output}")
    for name, value, point, element_count, node_count, p95, p99, volume in summaries:
        print(f"  {name}: local nodal peak={value:.3f} MPa at "
              f"({point[0]:.4f}, {point[1]:.4f}, {point[2]:.4f}); "
              f"volume-weighted element-proxy p95={p95:.3f} MPa, "
              f"p99={p99:.3f} MPa; local tets={element_count}, "
              f"local nodes={node_count}, ROI volume={volume:.3f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--radius", type=float, default=4.0,
                        help="Local region radius in model units (default: 4)")
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()
    if not args.step.is_file() or not args.runs.is_dir():
        parser.error("STEP file and convergence directory must exist")
    if not np.isfinite(args.radius) or args.radius <= 0:
        parser.error("--radius must be positive")
    cases = sorted((p for p in args.runs.glob("mesh_*") if p.is_dir()),
                   key=lambda p: float(p.name.removeprefix("mesh_")), reverse=True)
    if not cases:
        parser.error(f"No mesh_* cases found in {args.runs}")
    for case in cases:
        manifest_path = case / "component.faces.json"
        if not manifest_path.is_file():
            parser.error(f"Missing face manifest: {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("source_step_sha256") != sha256(args.step):
            parser.error(f"{case}: STEP hash does not match mesh manifest")

    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("cadshiv_local_hotspot_views")
        gmsh.model.occ.importShapes(str(args.step), highestDimOnly=True)
        gmsh.model.occ.synchronize()
        available = {tag for _, tag in gmsh.model.getEntities(1)}
        output_dir = args.output_dir or args.runs
        for name, config in DEFAULT_REGIONS.items():
            edge = config["edge"]
            if edge not in available:
                raise ValueError(f"CAD edge {edge} not found in source STEP")
            center = np.asarray(config["center"], dtype=float)
            points = edge_curve(edge)
            out = output_dir / f"{name}.html"
            make_region_plot(name, edge, center, cases, args.runs,
                             args.radius, points, out)
    finally:
        gmsh.finalize()


if __name__ == "__main__":
    main()

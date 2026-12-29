"""Streamlit interface for CAD inspection, meshing and named-face loading."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import meshio
import numpy as np
import streamlit as st

from cadshiv.config import load_materials
from cadshiv.face_view import (
    build_face_figure,
    extract_face_surfaces,
    selected_face_ids_from_event,
)
from cadshiv.faces import face_manifest_path, load_face_manifest
from cadshiv.inp import NamedFixedSupport, NamedSurfacePressure
from cadshiv.optimization.runner import run_beso_optimization
from cadshiv.optimization.view import build_topology_figure
from cadshiv.results_view import build_elmer_result_figure, build_result_figure
from cadshiv.workflow import run_named_face_static_analysis_with_solver

ROOT = Path(__file__).parent



def _zip_solver_workspace(folder: Path) -> bytes:
    """Package an Elmer case directory for reproducible inspection."""
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(folder))
    return buffer.getvalue()


def run_gmsh_worker(*args: str) -> dict:
    """Run every native Gmsh operation outside the Streamlit process."""
    command = [
        sys.executable,
        "-X", "faulthandler",
        "-m", "cadshiv.mesh_worker",
        *args,
    ]
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("CAD processing exceeded the 300-second time limit.") from exc

    if result.returncode != 0:
        details = result.stderr.strip() or result.stdout.strip() or "No diagnostic output."
        raise RuntimeError(
            f"Isolated Gmsh worker exited with code {result.returncode}:\\n{details}"
        )
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError) as exc:
        raise RuntimeError(
            "Gmsh worker returned an invalid result.\\n"
            f"stdout: {result.stdout}\\nstderr: {result.stderr}"
        ) from exc


def inspect_step_isolated(step_path: Path) -> dict:
    return run_gmsh_worker("inspect", str(step_path))


def generate_mesh_isolated(step_path: Path, mesh_path: Path, element_size: float) -> dict:
    return run_gmsh_worker("mesh", str(step_path), str(mesh_path), str(element_size))


def render_geometry_summary(info: dict) -> None:
    bounds = info["bounds"]
    x, y, z = st.columns(3)
    x.metric("X extent", f"{bounds[3] - bounds[0]:,.4g}")
    y.metric("Y extent", f"{bounds[4] - bounds[1]:,.4g}")
    z.metric("Z extent", f"{bounds[5] - bounds[2]:,.4g}")
    st.caption(
        "Bounding box (model units): "
        f"X [{bounds[0]:.4g}, {bounds[3]:.4g}] · "
        f"Y [{bounds[1]:.4g}, {bounds[4]:.4g}] · "
        f"Z [{bounds[2]:.4g}, {bounds[5]:.4g}]. "
        "STEP units are not inferred; verify them before analysis."
    )


def render_results_workspace() -> None:
    last_summary = st.session_state.get("cad_last_summary")
    last_solver_dir = st.session_state.get("cad_last_solver_dir")
    topology_result = st.session_state.get("cad_topology_result")
    last_solver = st.session_state.get("cad_last_solver", "CalculiX")
    if topology_result is not None:
        with st.container(key="topology-results-panel"):
            st.divider()
            st.subheader("Topology optimisation")
            st.caption("Element-level BESO result. Removed material is shown translucent; retained material is opaque.")
            result = topology_result
            metric_cols = st.columns(4)
            metric_cols[0].metric("Retained volume", f"{result.final_volume_fraction:.1%}")
            metric_cols[1].metric("Material reduction", f"{1.0 - result.final_volume_fraction:.1%}")
            metric_cols[2].metric("Retained elements", f"{len(result.active_elements):,}")
            metric_cols[3].metric("Iterations solved", len(result.iterations))
            view_col, options_col = st.columns([2.4, 1])
            with options_col:
                show_removed = st.checkbox("Show removed material", value=True, key="cad_topology_show_removed")
                removed_opacity = st.slider(
                    "Removed material opacity", 0.05, 0.8, 0.22, 0.05,
                    key="cad_topology_removed_opacity",
                )
                st.metric("Final compliance", f"{result.final_compliance:.6g}")
                st.metric("Converged", "Yes" if result.converged else "No")
                st.caption("Topology output is a faceted element distribution, not a reconstructed parametric CAD model.")
                st.download_button(
                    "Download final CalculiX deck",
                    result.final_deck_path.read_bytes(),
                    "topology_final.inp",
                    mime="text/plain",
                    key="download_topology_deck",
                    use_container_width=True,
                )
            with view_col:
                try:
                    topology_figure = build_topology_figure(
                        result.output_dir / "component.msh",
                        result.final_deck_path,
                        show_removed=show_removed,
                        removed_opacity=removed_opacity,
                    )
                    st.plotly_chart(
                        topology_figure,
                        use_container_width=True,
                        config={"displaylogo": False, "scrollZoom": True},
                        key="cad_topology_result_view",
                    )
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Could not render topology result: {exc}")
            history = [
                {
                    "Iteration": item.iteration,
                    "Active elements": item.active_elements,
                    "Volume fraction": item.volume_fraction,
                    "Compliance": item.compliance,
                }
                for item in result.iterations
            ]
            st.markdown("#### Optimisation history")
            if history:
                history_columns = st.columns(2)
                volume_figure = {
                    "data": [{
                        "type": "scatter",
                        "mode": "lines+markers",
                        "x": [item["Iteration"] for item in history],
                        "y": [item["Volume fraction"] * 100.0 for item in history],
                        "name": "Retained volume",
                        "line": {"color": "#aeb5bc", "width": 3},
                        "marker": {"size": 7},
                    }],
                    "layout": {
                        "title": "Material volume retained",
                        "xaxis": {"title": "Iteration", "dtick": 1},
                        "yaxis": {"title": "Volume retained (%)", "rangemode": "tozero"},
                        "height": 320,
                        "margin": {"l": 48, "r": 16, "t": 48, "b": 42},
                    },
                }
                compliance_figure = {
                    "data": [{
                        "type": "scatter",
                        "mode": "lines+markers",
                        "x": [item["Iteration"] for item in history],
                        "y": [item["Compliance"] for item in history],
                        "name": "Compliance",
                        "line": {"color": "#D97745", "width": 3},
                        "marker": {"size": 7},
                    }],
                    "layout": {
                        "title": "Structural compliance",
                        "xaxis": {"title": "Iteration", "dtick": 1},
                        "yaxis": {"title": "Compliance"},
                        "height": 320,
                        "margin": {"l": 58, "r": 16, "t": 48, "b": 42},
                    },
                }
                history_columns[0].plotly_chart(
                    volume_figure, use_container_width=True, config={"displaylogo": False},
                    key="cad_topology_volume_history",
                )
                history_columns[1].plotly_chart(
                    compliance_figure, use_container_width=True, config={"displaylogo": False},
                    key="cad_topology_compliance_history",
                )
            st.dataframe(history, use_container_width=True, hide_index=True)
            st.warning(
                "Topology optimisation is an exploratory design aid. This result has not been "
                "validated for strength, fatigue, buckling, manufacturability or certification."
            )
    if last_summary is None or not last_solver_dir:
        if topology_result is None:
            st.info("No completed analysis is available. Complete a static solve or topology optimisation first.")
            return
    if last_summary is not None and last_solver_dir:
        solver_folder = Path(last_solver_dir)
        st.divider()
        st.subheader("Structural results")
        st.caption(
            f"Solver: {last_solver}. Deformation amplification is visual only; "
            "it does not change the computed displacement or stress."
        )
        with st.container(key="results-controls-panel"):
            result_field_col, scale_col = st.columns([1.4, 1])
            result_field = result_field_col.selectbox(
                "Result field",
                ["Von Mises stress", "Displacement magnitude"],
                key="cad_result_field",
            )
            deformation_scale = scale_col.slider(
                "Deformation display scale",
                min_value=0.0,
                max_value=1000.0,
                value=100.0,
                step=10.0,
                key="cad_deformation_scale",
                help="Amplifies displayed displacement only; solver results remain unchanged.",
            )
        try:
            with st.container(key="results-viewer-panel"):
                if last_solver == "Elmer FEM":
                    vtu_path = solver_folder / "elmer_result.vtu"
                    if not vtu_path.is_file():
                        raise FileNotFoundError("Elmer VTU result is missing from the solver workspace.")
                    result_figure = build_elmer_result_figure(
                        vtu_path, result_field, deformation_scale
                    )
                    metrics = st.columns(4)
                    metrics[0].metric("Maximum displacement", f"{last_summary.max_displacement:.6g} model units")
                    metrics[1].metric("Peak von Mises stress", f"{last_summary.max_von_mises_stress_mpa:.6g} MPa")
                    metrics[2].metric("Nodes", f"{last_summary.node_count:,}")
                    metrics[3].metric("Tetrahedra", f"{last_summary.element_count:,}")
                    forces = st.columns(3)
                    forces[0].metric("Applied resultant", f"{np.linalg.norm(last_summary.applied_force_n):.6g} N")
                    if last_summary.support_reaction_n is None:
                        forces[1].metric("Support reaction", "Unavailable")
                        forces[2].metric("Equilibrium residual", "Unavailable")
                    else:
                        forces[1].metric("Support reaction", f"{np.linalg.norm(last_summary.support_reaction_n):.6g} N")
                        forces[2].metric(
                            "Equilibrium residual",
                            f"{last_summary.force_imbalance_norm_n:.3e} N",
                        )
                    st.caption(
                        "Elmer results are limited to the validated adapter scope: first-order tetrahedra, "
                        "isotropic linear elasticity, fully fixed supports and inward normal pressure."
                    )
                    st.download_button(
                        "Download Elmer case (ZIP)",
                        _zip_solver_workspace(solver_folder),
                        "elmer_analysis.zip",
                        mime="application/zip",
                        key="download_elmer_case",
                    )
                else:
                    result_mesh_path = solver_folder / "component.msh"
                    result_frd_path = solver_folder / "component.frd"
                    if not result_mesh_path.is_file() or not result_frd_path.is_file():
                        raise FileNotFoundError("CalculiX mesh or FRD result is missing from the solver workspace.")
                    result_mesh = meshio.read(result_mesh_path)
                    result_figure = build_result_figure(
                        result_mesh, result_frd_path, result_field, deformation_scale
                    )
                    if last_summary.peak_stress_node_id is not None:
                        peak = st.columns(3)
                        peak[0].metric(
                            "Peak von Mises stress",
                            f"{last_summary.max_von_mises_stress_mpa:.6g} MPa",
                        )
                        peak[1].metric("Peak stress node", last_summary.peak_stress_node_id)
                        peak[2].markdown(
                            "**Peak location (model units)**\n\n"
                            f"({last_summary.peak_stress_xyz[0]:.6g}, "
                            f"{last_summary.peak_stress_xyz[1]:.6g}, "
                            f"{last_summary.peak_stress_xyz[2]:.6g})"
                        )
                    if last_summary.p99_von_mises_stress_mpa is not None:
                        st.caption(
                            f"95th percentile stress: {last_summary.p95_von_mises_stress_mpa:.6g} MPa · "
                            f"99th percentile stress: {last_summary.p99_von_mises_stress_mpa:.6g} MPa"
                        )
                st.plotly_chart(
                    result_figure,
                    use_container_width=True,
                    config={"displaylogo": False, "scrollZoom": True},
                    key="cad_structural_results",
                )
        except Exception as exc:  # noqa: BLE001
            st.error(f"Could not render structural results: {exc}")


st.set_page_config(
    page_title="CAD by Shiv | Structural FEA",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Keep presentation styling separate from workflow, widget state, and solver code.
_UI_STYLE = (ROOT / "assets" / "ui" / "presentation.css").read_text(encoding="utf-8")
st.html(f"<style>\n{_UI_STYLE}\n</style>")

materials = load_materials(ROOT / "config" / "materials.json")

# Durable project values must not share keys with widgets that disappear when
# the user changes workspace. Streamlit cleans up state for unrendered widgets.
if "cad_pressure_face_ids" not in st.session_state:
    st.session_state["cad_pressure_face_ids"] = list(st.session_state.get("cad_selected_face_ids", []))
if "cad_fixed_face_ids" not in st.session_state:
    st.session_state["cad_fixed_face_ids"] = list(st.session_state.get("cad_support_face_ids", []))
if "cad_material_value" not in st.session_state:
    st.session_state["cad_material_value"] = st.session_state.get("cad_material", list(materials)[0])
if "cad_pressure_value" not in st.session_state:
    st.session_state["cad_pressure_value"] = float(st.session_state.get("cad_pressure_mpa", 0.1))

def _save_pressure_faces() -> None:
    st.session_state["cad_pressure_face_ids"] = list(
        st.session_state.get("cad_pressure_face_widget", [])
    )

def _save_fixed_faces() -> None:
    st.session_state["cad_fixed_face_ids"] = list(
        st.session_state.get("cad_fixed_face_widget", [])
    )

def _save_material() -> None:
    st.session_state["cad_material_value"] = st.session_state["cad_material_widget"]

def _save_pressure() -> None:
    st.session_state["cad_pressure_value"] = float(st.session_state["cad_pressure_widget"])

def workflow_state() -> tuple[str, list[tuple[str, str]]]:
    """Return a user-facing workflow stage and compact stage statuses."""
    has_model = bool(st.session_state.get("cad_upload_hash"))
    has_mesh = "cad_manifest" in st.session_state
    pressure_ids = st.session_state.get("cad_pressure_face_ids", [])
    has_load = bool(pressure_ids)
    support_ids = st.session_state.get("cad_fixed_face_ids", [])
    has_support = bool(support_ids)
    has_results = st.session_state.get("cad_last_summary") is not None
    assignments_overlap = bool(set(pressure_ids) & set(support_ids))
    setup_ready = has_load and has_support and not assignments_overlap
    stages = [
        ("Geometry", "Imported" if has_model else "Awaiting STEP"),
        ("Mesh", "Ready" if has_mesh else ("Pending" if has_model else "Blocked")),
        (
            "Setup",
            "Ready" if setup_ready else (
                "Review overlap" if assignments_overlap else ("In progress" if has_mesh else "Blocked")
            ),
        ),
        ("Solve", "Completed" if has_results else ("Ready" if setup_ready else "Blocked")),
        ("Results", "Available" if has_results else "Pending"),
    ]
    if has_results:
        current = "Results"
    elif has_load or has_support:
        current = "Setup"
    elif has_mesh:
        current = "Mesh"
    elif has_model:
        current = "Geometry"
    else:
        current = "Geometry"
    return current, stages


detected_stage, stage_status = workflow_state()
stage_names = ["Geometry", "Mesh", "Setup", "Solve", "Results"]
current_stage = st.session_state.get("cad_workflow_stage", detected_stage)
if current_stage not in stage_names:
    current_stage = detected_stage

brand_col, nav_col, settings_col, status_col = st.columns([1.45, 2.25, 1.0, 1.0])
with brand_col:
    st.markdown("### CAD BY SHIV")
    st.caption("STRUCTURAL ANALYSIS")
with nav_col:
    workflow_stage = st.selectbox(
        "WORKSPACE",
        stage_names,
        index=stage_names.index(current_stage),
        key="cad_workflow_stage",
    )
with settings_col, st.popover("Project settings"):
    st.caption("PROJECT SETTINGS")
    if workflow_stage == "Geometry":
        element_size = st.number_input(
            "Target element size",
            min_value=0.1,
            max_value=100.0,
            value=5.0,
            step=0.5,
            key="cad_element_size",
            help="Specified in the imported STEP model's units.",
        )
    else:
        element_size = float(st.session_state.get("cad_element_size", 5.0))
        st.caption(f"Target element size · {element_size:g} model units")

    if workflow_stage == "Setup":
        st.session_state["cad_material_widget"] = st.session_state["cad_material_value"]
        material = st.selectbox(
            "Material", list(materials), key="cad_material_widget",
            on_change=_save_material,
        )
        st.session_state["cad_material_value"] = material
    else:
        material = st.session_state["cad_material_value"]
        st.caption(f"Material · {material}")
    st.caption(materials[material].description)
    st.caption("Confirm STEP model units before assigning loads or interpreting results.")
with status_col, st.popover("Stage status"):
    st.caption("STAGE STATUS")
    completed_statuses = {"Ready", "Completed", "Available", "Imported"}
    for stage_name, status in stage_status:
        marker = "●" if status in completed_statuses else "○"
        if stage_name == workflow_stage:
            st.markdown(f"**{marker} {stage_name}**")
            st.caption(status)
        else:
            st.caption(f"{marker} {stage_name} · {status}")

st.title("Structural analysis")
model_name = st.session_state.get("cad_upload_name")
if model_name:
    st.caption(f"ACTIVE MODEL  /  {model_name}")
else:
    st.caption("ENGINEERING WORKSPACE  /  STATIC FEA")
st.divider()
st.warning(
    "Engineering prototype. Confirm units, material data, loads, supports and mesh adequacy. "
    "Results are not an engineering safety certification."
)

with st.container(key="geometry-import-panel"):
    upload = st.file_uploader(
        "Import CAD geometry",
        type=["step", "stp"],
        disabled=workflow_stage != "Geometry",
        help="Model replacement is available in the Geometry workspace.",
    )
    if upload is not None:
        st.caption(f"Active STEP model: {upload.name}")
    elif st.session_state.get("cad_upload_hash"):
        st.caption("A STEP model is already loaded in this project.")

    elif workflow_stage == "Geometry":
        st.info("Import a STEP model to begin. Geometry inspection will appear here.")

if workflow_stage in ("Mesh", "Setup", "Solve") and not st.session_state.get("cad_upload_bytes"):
    st.info("No STEP model is loaded. Open the Geometry workspace to import a CAD model.")

if workflow_stage == "Results":
    render_results_workspace()

if upload is not None and workflow_stage == "Geometry":
    incoming_bytes = upload.getvalue()
    incoming_hash = hashlib.sha256(incoming_bytes).hexdigest()
    if st.session_state.get("cad_upload_hash") != incoming_hash:
        for key in (
            "cad_points",
            "cad_surfaces",
            "cad_manifest",
            "cad_mesh_counts",
            "cad_selected_face_ids",
            "cad_support_face_ids",
            "cad_pressure_face_ids",
            "cad_fixed_face_ids",
            "cad_camera_revision",
            "cad_mesh_bytes",
            "cad_manifest_bytes",
            "cad_last_solver_dir",
            "cad_last_summary",
            "cad_last_solver",
            "cad_topology_result",
        ):
            st.session_state.pop(key, None)
        st.session_state["cad_upload_hash"] = incoming_hash
    st.session_state["cad_upload_bytes"] = incoming_bytes
    st.session_state["cad_upload_name"] = upload.name

if workflow_stage != "Results" and st.session_state.get("cad_upload_bytes"):
    upload_bytes = st.session_state["cad_upload_bytes"]
    upload_hash = st.session_state["cad_upload_hash"]
    upload_name = st.session_state["cad_upload_name"]

    if workflow_stage == "Geometry":
        with tempfile.TemporaryDirectory(prefix="cadshiv-") as folder:
            step = Path(folder) / Path(upload_name).name
            step.write_bytes(upload_bytes)
            try:
                with st.container(key="geometry-overview-panel"):
                    info = inspect_step_isolated(step)
                    st.subheader("Geometry overview")
                    metrics = st.columns(3)
                    metrics[0].metric("Solid bodies", info["solid_count"])
                    metrics[1].metric("CAD surfaces", info["surface_count"])
                    metrics[2].metric("Volume", f"{info['volume']:,.4g} model units³")
                    render_geometry_summary(info)

                    if st.button(
                        "Generate tetrahedral mesh",
                        type="primary",
                        key="generate_cad_mesh",
                    ):
                        mesh_path = Path(folder) / "component.msh"
                        counts = generate_mesh_isolated(step, mesh_path, float(element_size))
                        manifest = load_face_manifest(face_manifest_path(mesh_path))
                        mesh = meshio.read(mesh_path)
                        st.session_state["cad_points"] = np.asarray(mesh.points[:, :3], dtype=float)
                        st.session_state["cad_surfaces"] = extract_face_surfaces(mesh, manifest)
                        st.session_state["cad_manifest"] = manifest
                        st.session_state["cad_mesh_counts"] = counts
                        st.session_state["cad_mesh_bytes"] = mesh_path.read_bytes()
                        st.session_state["cad_manifest_bytes"] = face_manifest_path(mesh_path).read_bytes()
                        st.session_state["cad_selected_face_ids"] = []
                        st.session_state["cad_support_face_ids"] = []
                        st.session_state["cad_pressure_face_ids"] = []
                        st.session_state["cad_fixed_face_ids"] = []
                        st.session_state["cad_pressure_value"] = 0.1
                        # A newly generated mesh invalidates any result from the prior mesh.
                        st.session_state.pop("cad_last_summary", None)
                        st.session_state.pop("cad_last_solver_dir", None)
                        st.session_state.pop("cad_last_solver", None)
            except Exception as exc:  # noqa: BLE001
                st.error(f"CAD processing failed: {exc}")

    if workflow_stage in ("Mesh", "Setup", "Solve") and "cad_manifest" not in st.session_state:
        st.info(
            "This workspace needs a generated mesh. Open Geometry to inspect the STEP model "
            "and generate its tetrahedral mesh."
        )

    if workflow_stage in ("Mesh", "Setup", "Solve", "Results"):
        if st.session_state.get("cad_upload_hash") == upload_hash and "cad_manifest" in st.session_state:
            counts = st.session_state["cad_mesh_counts"]
            manifest = st.session_state["cad_manifest"]
            faces = manifest["faces"]
            face_by_id = {str(face["face_id"]): face for face in faces}
            selected_ids = list(st.session_state.get("cad_pressure_face_ids", []))
            support_ids = list(st.session_state.get("cad_fixed_face_ids", []))
            if workflow_stage == "Mesh":
                selected_ids = []
            pressure_mpa = float(st.session_state.get("cad_pressure_value", 0.1))
            # Pressure direction is part of the load definition and remains visible
            # in both Setup and the read-only Solve review.
            show_pressure_arrows = bool(selected_ids) and workflow_stage in ("Setup", "Solve")

            st.divider()
            workspace_titles = {
                "Mesh": "Mesh inspection",
                "Setup": "Simulation setup",
                "Solve": "Analysis review",
            }
            workspace_guidance = {
                "Mesh": "Inspect mesh density and surface discretisation. Load and support assignments are hidden in this stage.",
                "Setup": "Assign pressure loads and fixed supports to CAD faces. Amber indicates pressure; green indicates fixed support.",
                "Solve": "Review the configured analysis and execute the solver. Face assignments are read-only in this stage.",
            }
            st.subheader(workspace_titles.get(workflow_stage, "Model workspace"))
            st.caption(workspace_guidance.get(workflow_stage, ""))
            if workflow_stage == "Mesh":
                with st.container(key="mesh-summary-panel"):
                    mesh_metrics = st.columns(4)
                    mesh_metrics[0].metric("Nodes", f"{counts['nodes']:,}")
                    mesh_metrics[1].metric("Tetrahedra", f"{counts['tetrahedra']:,}")
                    mesh_metrics[2].metric("CAD faces", f"{len(faces):,}")
                    mesh_metrics[3].metric(
                        "Minimum quality",
                        f"{float(counts.get('minimum_quality', 0.0)):.3f}",
                    )
                    quality_status = counts.get("quality_status", "unknown")
                    mean_quality = float(counts.get("mean_quality", 0.0))
                    below_warning = int(counts.get("below_warning_elements", 0))
                    if quality_status == "pass":
                        st.success("Mesh quality checks passed.")
                    elif quality_status == "warning":
                        st.warning(
                            f"Mesh quality warning · {below_warning:,} elements are below the warning threshold."
                        )
                    else:
                        st.info(f"Mesh quality status · {quality_status}")
                    st.caption(
                        f"Mean-ratio quality: {mean_quality:.3f} · "
                        f"Elements below warning threshold: {below_warning:,}."
                    )

            else:
                st.caption(
                    f"Mesh ready · {counts['nodes']:,} nodes · "
                    f"{counts['tetrahedra']:,} tetrahedral elements · {len(faces)} CAD faces"
                )
            viewport, controls = st.columns([2.35, 1])

            with controls:
                with st.container(key="viewport-display-panel"):
                    st.markdown("#### Display")
                    view_a, view_b = st.columns(2)
                    show_face_ids = view_a.checkbox("Face IDs", value=False, key="show_face_ids")
                    show_mesh_edges = view_b.checkbox("Mesh edges", value=False, key="show_mesh_edges")
                    surface_opacity = st.slider(
                        "Surface opacity", 0.2, 1.0, 0.82, 0.05, key="surface_opacity"
                    )
                    if st.button("Reset view", key="reset_cad_camera", use_container_width=True):
                        st.session_state["cad_camera_revision"] = (
                            st.session_state.get("cad_camera_revision", 0) + 1
                        )
                        st.rerun()

                if workflow_stage == "Setup":
                    with st.container(key="setup-pressure-panel"):
                        st.markdown("#### Pressure load")
                        st.session_state["cad_pressure_widget"] = pressure_mpa
                        pressure_mpa = st.number_input(
                            "Pressure (MPa)",
                            min_value=0.000001,
                            format="%.6g",
                            key="cad_pressure_widget",
                            on_change=_save_pressure,
                            help="Positive pressure acts inward on the selected exterior CAD faces.",
                        )
                        st.session_state["cad_pressure_value"] = float(pressure_mpa)
                        show_pressure_arrows = st.checkbox(
                            "Show pressure direction",
                            value=True,
                            disabled=not bool(selected_ids),
                            key="show_pressure_arrows",
                        )

            with viewport:
                figure = build_face_figure(
                    st.session_state["cad_points"],
                    st.session_state["cad_surfaces"],
                    manifest,
                    selected_ids if workflow_stage in ("Setup", "Solve") else [],
                    support_face_ids=support_ids if workflow_stage in ("Setup", "Solve") else [],
                    show_face_ids=show_face_ids,
                    show_mesh_edges=show_mesh_edges,
                    surface_opacity=surface_opacity,
                    camera_revision=st.session_state.get("cad_camera_revision", 0),
                    pressure_mpa=float(pressure_mpa),
                    show_pressure_arrows=show_pressure_arrows,
                    show_assignment_legend=workflow_stage in ("Setup", "Solve"),
                )
                event = st.plotly_chart(
                    figure,
                    use_container_width=True,
                    key="cad_face_picker",
                    on_select="rerun",
                    selection_mode=("points",),
                    config={"displaylogo": False, "scrollZoom": True},
                )
                marker_face_ids = list(st.session_state["cad_surfaces"])
                picked = selected_face_ids_from_event(event, marker_face_ids)
                if workflow_stage == "Setup" and picked:
                    valid_picked = [face_id for face_id in picked if face_id in face_by_id]
                    st.session_state["cad_pressure_face_ids"] = list(dict.fromkeys(valid_picked))
                    selected_ids = list(st.session_state["cad_pressure_face_ids"])
                    st.session_state["cad_pressure_face_widget"] = selected_ids
                st.caption(
                    "Drag to orbit · Scroll to zoom · Right-drag to pan · "
                    "Lasso or box-select face markers"
                )

            with controls:
                if workflow_stage == "Setup":
                    with st.container(key="setup-face-selection-panel"):
                        st.markdown("#### Face selection")
                        options = [str(face["face_id"]) for face in faces]
                        labels = {
                            str(face["face_id"]): (
                                f"{face['surface_type']} · {face['area']:.4g} area · "
                                f"{str(face['face_id'])[:8]}"
                            )
                            for face in faces
                        }
                        st.session_state["cad_pressure_face_widget"] = list(selected_ids)
                        selected_ids = st.multiselect(
                            "Selected faces",
                            options=options,
                            format_func=lambda face_id: labels[face_id],
                            key="cad_pressure_face_widget",
                            on_change=_save_pressure_faces,
                            help="Select markers in the viewport or choose faces from this list.",
                        )
                        st.session_state["cad_pressure_face_ids"] = list(selected_ids)
                        selected_area = sum(float(face_by_id[face_id]["area"]) for face_id in selected_ids)
                        selection_metrics = st.columns(2)
                        selection_metrics[0].metric("Selected faces", len(selected_ids))
                        selection_metrics[1].metric("Selected area", f"{selected_area:,.4g} model units²")
                        if st.button("Clear selection", key="clear_cad_face_selection"):
                            st.session_state["cad_pressure_face_ids"] = []
                            st.session_state["cad_pressure_face_widget"] = []
                            st.rerun()

                        if selected_ids:
                            NamedSurfacePressure(tuple(selected_ids), float(pressure_mpa))
                            st.caption(
                                "Pressure acts inward, normal to the selected exterior faces. "
                                "Arrow length is illustrative, not a force scale."
                            )
                        else:
                            st.info("Select CAD faces to define the pressure load.")

                    with st.container(key="setup-support-panel"):
                        st.markdown("#### Fixed supports")
                        st.caption("Fully constrains UX, UY and UZ on the selected faces.")
                        st.session_state["cad_fixed_face_widget"] = list(support_ids)
                        support_ids = st.multiselect(
                            "Supported faces",
                            options=options,
                            format_func=lambda face_id: labels[face_id],
                            key="cad_fixed_face_widget",
                            on_change=_save_fixed_faces,
                        )
                        st.session_state["cad_fixed_face_ids"] = list(support_ids)
                        if support_ids:
                            NamedFixedSupport(tuple(support_ids))
                        else:
                            st.info("Select faces to define fixed supports.")

                    with st.container(key="setup-assignment-review-panel"):
                        st.markdown("#### Assignment review")
                        overlap_ids = sorted(set(selected_ids) & set(support_ids))
                        review_cols = st.columns(3)
                        review_cols[0].metric("Pressure faces", len(selected_ids))
                        review_cols[1].metric("Support faces", len(support_ids))
                        review_cols[2].metric("Overlapping faces", len(overlap_ids))
                        if overlap_ids:
                            st.error("Pressure and fixed supports cannot be assigned to the same face. Remove the overlap before solving.")
                        elif not selected_ids or not support_ids:
                            st.warning("Assign at least one pressure face and one fixed-support face to continue.")
                        else:
                            st.success("Face assignments are complete and do not overlap.")
                        if selected_ids:
                            st.caption(
                                "Pressure assignment: " + ", ".join(
                                    f"{face_by_id[face_id]['surface_type']} {face_id[:8]}"
                                    for face_id in selected_ids
                                )
                            )
                        if support_ids:
                            st.caption(
                                "Fixed support assignment: " + ", ".join(
                                    f"{face_by_id[face_id]['surface_type']} {face_id[:8]}"
                                    for face_id in support_ids
                                )
                            )

            st.divider()
            if workflow_stage == "Solve":
                st.subheader("Topology optimisation")
                st.caption(
                    "BESO currently runs through CalculiX regardless of the static-analysis solver selected below."
                )
                topology_controls = st.columns(3)
                target_fraction = topology_controls[0].number_input(
                    "Target retained volume",
                    min_value=0.10, max_value=1.00, value=0.70, step=0.05,
                    format="%.2f", key="cad_topology_target_fraction",
                )
                topology_iterations = topology_controls[1].number_input(
                    "Maximum iterations", min_value=1, max_value=30, value=10,
                    step=1, key="cad_topology_iterations",
                )
                evolution_rate = topology_controls[2].number_input(
                    "Removal per iteration", min_value=0.01, max_value=0.20,
                    value=0.05, step=0.01, format="%.2f",
                    key="cad_topology_evolution_rate",
                )
                topology_ready = bool(selected_ids and support_ids) and not bool(
                    set(selected_ids) & set(support_ids)
                )
                if st.button(
                    "Run topology optimisation",
                    type="primary",
                    disabled=not topology_ready,
                    key="run_beso_topology_optimisation",
                    use_container_width=True,
                ):
                    topology_folder = Path(tempfile.mkdtemp(prefix="cadshiv-topology-"))
                    mesh_file = topology_folder / "component.msh"
                    manifest_file = face_manifest_path(mesh_file)
                    mesh_file.write_bytes(st.session_state["cad_mesh_bytes"])
                    manifest_file.write_bytes(st.session_state["cad_manifest_bytes"])
                    st.session_state.pop("cad_topology_result", None)
                    try:
                        with st.spinner(
                            "Running BESO iterations in CalculiX. Large meshes may take several minutes per iteration…"
                        ):
                            topology_result = run_beso_optimization(
                                mesh_path=mesh_file,
                                manifest_path=manifest_file,
                                output_dir=topology_folder / "optimisation",
                                material=materials[material],
                                support_face_ids=support_ids,
                                pressure_face_ids=selected_ids,
                                pressure_mpa=float(pressure_mpa),
                                target_volume_fraction=float(target_fraction),
                                max_iterations=int(topology_iterations),
                                evolution_rate=float(evolution_rate),
                                timeout_seconds=1800,
                            )
                        st.session_state["cad_topology_result"] = topology_result
                        st.success("Topology optimisation completed. Open Results to inspect the material distribution.")
                        st.rerun()
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"Topology optimisation failed: {exc}")
                        st.caption(f"Diagnostic files retained in: {topology_folder / 'optimisation'}")

                st.divider()
                with st.container(key="solve-readiness-panel"):
                    st.subheader("Static analysis")
                    solver_backend = st.selectbox(
                        "Solver",
                        ["CalculiX", "Elmer FEM"],
                        key="cad_solver_backend",
                        help=(
                            "Elmer is currently limited to small-displacement linear static analysis "
                            "with first-order tetrahedra, isotropic elasticity, fully fixed supports "
                            "and inward normal pressure."
                        ),
                    )
                    if solver_backend == "Elmer FEM":
                        st.info(
                            "Elmer FEM supports this linear-static workflow only. Confirm the imported "
                            "geometry uses millimetres before interpreting MPa, N and displacement values."
                        )
                    ready = bool(selected_ids and support_ids)
                    st.markdown("#### Analysis definition")
                    review = st.columns(4)
                    review[0].metric("Material", material)
                    review[1].metric("Pressure", f"{pressure_mpa:g} MPa")
                    review[2].metric("Loaded faces", len(selected_ids))
                    review[3].metric("Supported faces", len(support_ids))
                    st.caption("Setup is read-only in this stage. Return to Setup to change loads, supports, or material.")
                    if not selected_ids:
                        st.info("Assign a pressure load by selecting at least one CAD face.")
                    elif not support_ids:
                        st.info("Assign fixed supports by selecting at least one supported face.")
                    elif set(selected_ids) & set(support_ids):
                        st.warning("Pressure and fixed support faces overlap. Review the face assignments.")
                    else:
                        st.caption(
                            f"Ready to solve · Material: {material} · "
                            f"Pressure: {pressure_mpa:g} MPa · "
                            f"Loaded faces: {len(selected_ids)} · Supported faces: {len(support_ids)}"
                        )

                    run_clicked = st.button(
                        "Run static analysis",
                        type="primary",
                        disabled=not ready or bool(set(selected_ids) & set(support_ids)),
                        key="run_named_face_static_analysis",
                    )
                if run_clicked:
                    solve_folder = tempfile.mkdtemp(prefix="cadshiv-static-")
                    work = Path(solve_folder)
                    st.session_state.pop("cad_last_summary", None)
                    st.session_state.pop("cad_last_solver", None)
                    st.session_state["cad_last_solver_dir"] = str(work)
                    try:
                        mesh_file = work / "component.msh"
                        mesh_file.write_bytes(st.session_state["cad_mesh_bytes"])
                        manifest_file = face_manifest_path(mesh_file)
                        manifest_file.write_bytes(st.session_state["cad_manifest_bytes"])
                        with st.spinner(f"Running {solver_backend} static analysis…"):
                            summary = run_named_face_static_analysis_with_solver(
                                solver_backend, mesh_file, manifest_file, work,
                                materials[material], support_ids, selected_ids,
                                float(pressure_mpa),
                            )
                        st.session_state["cad_last_summary"] = summary
                        st.session_state["cad_last_solver"] = solver_backend
                        with st.container(key="solve-completion-panel"):
                            st.success(f"{solver_backend} solve completed.")
                            results = st.columns(3)
                            results[0].metric(
                                "Maximum displacement", f"{summary.max_displacement:.6g} model units"
                            )
                            results[1].metric("Mesh nodes", f"{summary.node_count:,}")
                            results[2].metric("Tetrahedra", f"{summary.element_count:,}")
                            forces = st.columns(3)
                            forces[0].metric(
                                "Applied resultant",
                                f"{np.linalg.norm(summary.applied_force_n):.6g} N",
                            )
                            if summary.support_reaction_n is None:
                                forces[1].metric("Support reaction", "Unavailable")
                                forces[2].metric("Equilibrium residual", "Unavailable")
                            else:
                                forces[1].metric(
                                    "Support reaction",
                                    f"{np.linalg.norm(summary.support_reaction_n):.6g} N",
                                )
                                forces[2].metric(
                                    "Equilibrium residual",
                                    f"{summary.force_imbalance_norm_n:.3e} N",
                                )
                            if summary.max_von_mises_stress_mpa is not None:
                                st.metric(
                                    "Maximum von Mises stress",
                                    f"{summary.max_von_mises_stress_mpa:.6g} MPa",
                                )
                            st.markdown("#### Download analysis files")
                            if solver_backend == "Elmer FEM":
                                st.download_button(
                                    "Download Elmer case (ZIP)",
                                    _zip_solver_workspace(work),
                                    "elmer_analysis.zip",
                                    mime="application/zip",
                                    key="download_elmer_case_completion",
                                )
                            else:
                                download_columns = st.columns(4)
                                download_columns[0].download_button(
                                    "Input deck (.inp)", summary.deck_path.read_bytes(),
                                    "component.inp", mime="text/plain",
                                    key="download_success_inp", use_container_width=True,
                                )
                                download_columns[1].download_button(
                                    "Results (.frd)", summary.frd_path.read_bytes(),
                                    "component.frd", mime="application/octet-stream",
                                    key="download_success_frd", use_container_width=True,
                                )
                                dat_path = work / "component.dat"
                                if dat_path.is_file():
                                    download_columns[2].download_button(
                                        "Diagnostics (.dat)", dat_path.read_bytes(),
                                        "component.dat", mime="text/plain",
                                        key="download_success_dat", use_container_width=True,
                                    )
                                sta_path = work / "component.sta"
                                if sta_path.is_file():
                                    download_columns[3].download_button(
                                        "Solver status (.sta)", sta_path.read_bytes(),
                                        "component.sta", mime="text/plain",
                                        key="download_success_sta", use_container_width=True,
                                    )
                            st.warning(
                                "A successful solve and force-equilibrium check do not establish design safety. "
                                "Review mesh convergence, stress concentrations, material limits and boundary conditions."
                            )
                    except Exception as exc:  # noqa: BLE001
                        with st.container(key="solve-failure-panel"):
                            st.error(f"Static analysis failed: {exc}")
                            st.caption(f"Diagnostic files retained in: {work}")
                            if solver_backend == "Elmer FEM":
                                st.download_button(
                                    "Download Elmer diagnostics (ZIP)",
                                    _zip_solver_workspace(work),
                                    "elmer_failed_run.zip",
                                    mime="application/zip",
                                    key="failed_elmer_run_zip",
                                )
                            else:
                                for filename, label, mime in (
                                    ("component.inp", "Download failed-run input deck", "text/plain"),
                                    ("component.dat", "Download DAT diagnostics", "text/plain"),
                                    ("component.frd", "Download FRD results", "application/octet-stream"),
                                    ("component.sta", "Download solver status", "text/plain"),
                                ):
                                    artifact = work / filename
                                    if artifact.is_file():
                                        st.download_button(
                                            label,
                                            artifact.read_bytes(),
                                            filename,
                                            mime=mime,
                                            key=f"failed_run_{filename}",
                                        )



elif workflow_stage != "Results":
    if workflow_stage == "Geometry":
        st.info("Import a STEP model to begin. Geometry inspection will appear here.")
    elif workflow_stage == "Mesh":
        st.info("Import a STEP model, then generate a tetrahedral mesh in the Geometry workspace.")
    elif workflow_stage == "Setup":
        st.info("Complete geometry import and mesh generation before assigning pressure and fixed supports.")
    elif workflow_stage == "Solve":
        st.info("Complete simulation setup before running the static analysis.")
    else:
        st.info("Run a successful static analysis to inspect stress and displacement results.")


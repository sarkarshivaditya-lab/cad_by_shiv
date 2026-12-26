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
from cadshiv.workflow import run_named_face_static_analysis
from cadshiv.results_view import build_result_figure
from cadshiv.report import create_report

ROOT = Path(__file__).parent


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

st.set_page_config(page_title="CAD by Shiv | Structural FEA", layout="wide")
st.title("CAD by Shiv")
st.caption("Structural simulation prototype · STEP → mesh → FEA")
st.warning("Prototype only. Confirm units, material data, loads, supports and mesh convergence. Not a safety certification tool.")

materials = load_materials(ROOT / "config" / "materials.json")
with st.sidebar:
    st.header("Setup")
    element_size = st.number_input("Target element size (STEP units)", 0.1, 100.0, 5.0, 0.5)
    material = st.selectbox("Material reference", list(materials))
    st.caption(materials[material].description)

upload = st.file_uploader("Upload a STEP file", type=["step", "stp"])
if upload:
    upload_bytes = upload.getvalue()
    upload_hash = hashlib.sha256(upload_bytes).hexdigest()
    if st.session_state.get("cad_upload_hash") != upload_hash:
        for key in ("cad_points", "cad_surfaces", "cad_manifest", "cad_mesh_counts", "cad_selected_face_ids", "cad_camera_revision"):
            st.session_state.pop(key, None)
        st.session_state["cad_upload_hash"] = upload_hash

    with tempfile.TemporaryDirectory(prefix="cadshiv-") as folder:
        step = Path(folder) / Path(upload.name).name
        step.write_bytes(upload_bytes)
        try:
            info = inspect_step_isolated(step)
            a, b, c = st.columns(3)
            a.metric("Solid volumes", info["solid_count"])
            b.metric("Surfaces", info["surface_count"])
            c.metric("CAD volume (model units³)", f"{info['volume']:,.2f}")
            st.json({
                "bounding_box": info["bounds"],
                "volume": info["volume"],
                "note": "Units follow the imported STEP file; verify before analysis.",
            })

            if st.button("Generate 3D tetrahedral mesh", type="primary"):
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

        except Exception as exc:  # noqa: BLE001
            st.error(f"CAD processing failed: {exc}")

    if st.session_state.get("cad_upload_hash") == upload_hash and "cad_manifest" in st.session_state:
        counts = st.session_state["cad_mesh_counts"]
        manifest = st.session_state["cad_manifest"]
        faces = manifest["faces"]
        face_by_id = {face["face_id"]: face for face in faces}
        st.success(
            f"Mesh generated: {counts['nodes']:,} nodes, "
            f"{counts['tetrahedra']:,} tetrahedra and {len(faces)} identified CAD faces."
        )
        st.subheader("Interactive CAD-face selection")
        st.caption(
            "Drag a lasso around face-centre markers in the 3D view to select faces. "
            "Use the list below to refine the selection. Selected faces are highlighted."
        )

        st.markdown("**View controls**")
        view_a, view_b, view_c, view_d = st.columns([1, 1, 1, 1])
        show_face_ids = view_a.checkbox("Show face IDs", value=False)
        show_mesh_edges = view_b.checkbox("Show mesh edges", value=False)
        surface_opacity = view_c.slider("Surface opacity", 0.2, 1.0, 0.82, 0.05)
        if view_d.button("Reset camera"):
            st.session_state["cad_camera_revision"] = st.session_state.get("cad_camera_revision", 0) + 1
            st.rerun()

        selected_ids = st.session_state.get("cad_selected_face_ids", [])
        pressure_mpa = st.number_input(
            "Inward pressure (MPa)",
            min_value=0.000001,
            value=0.1,
            format="%.6g",
            help="Positive pressure acts inward on the selected exterior CAD faces. Arrows show direction, not force magnitude.",
        )
        show_pressure_arrows = st.checkbox(
            "Show inward pressure arrows", value=True, disabled=not bool(selected_ids)
        )
        figure = build_face_figure(
            st.session_state["cad_points"],
            st.session_state["cad_surfaces"],
            manifest,
            selected_ids,
            show_face_ids=show_face_ids,
            show_mesh_edges=show_mesh_edges,
            surface_opacity=surface_opacity,
            camera_revision=st.session_state.get("cad_camera_revision", 0),
            pressure_mpa=float(pressure_mpa),
            show_pressure_arrows=show_pressure_arrows,
        )
        event = st.plotly_chart(
            figure,
            use_container_width=True,
            key="cad_face_picker",
            on_select="rerun",
            selection_mode=("points",),
        )
        marker_face_ids = list(st.session_state["cad_surfaces"])
        picked = selected_face_ids_from_event(event, marker_face_ids)
        if picked:
            valid_picked = [face_id for face_id in picked if face_id in face_by_id]
            st.session_state["cad_selected_face_ids"] = list(dict.fromkeys(valid_picked))

        options = [str(face["face_id"]) for face in faces]
        labels = {
            str(face["face_id"]): (
                f"{face['surface_type']} · {face['area']:.4g} area · "
                f"{str(face['face_id'])[:8]}"
            )
            for face in faces
        }
        if st.button("Clear face selection"):
            st.session_state["cad_selected_face_ids"] = []
            st.rerun()

        selected_ids = st.multiselect(
            "Selected CAD faces",
            options=options,
            format_func=lambda face_id: labels[face_id],
            key="cad_selected_face_ids",
        )
        col_a, col_b = st.columns(2)
        col_a.metric("Selected faces", len(selected_ids))
        col_a.metric(
            "Selected CAD area",
            f"{sum(float(face_by_id[face_id]['area']) for face_id in selected_ids):,.4g}",
        )

        st.subheader("Named pressure assignment")
        if selected_ids:
            pressure = NamedSurfacePressure(tuple(selected_ids), float(pressure_mpa))
            st.code(
                "NamedSurfacePressure(\n"
                f"    face_ids={pressure.face_ids!r},\n"
                f"    pressure_mpa={pressure.pressure_mpa!r},\n"
                ")",
                language="python",
            )
            st.caption(
                "Red arrows indicate the inward pressure direction on selected faces. "
                "Arrow size is a visualization aid and does not encode pressure magnitude. "
                "This remains a load preview; no solver has been run."
            )
        else:
            st.info("Select one or more CAD faces to configure a named pressure load.")

        st.subheader("Named fixed supports")
        st.caption(
            "Select exterior CAD faces to fully constrain translations (UX, UY and UZ). "
            "Avoid fixing the same face that carries a pressure or nodal load."
        )
        support_ids = st.multiselect(
            "Supported CAD faces",
            options=options,
            format_func=lambda face_id: labels[face_id],
            key="cad_support_face_ids",
        )
        if support_ids:
            support = NamedFixedSupport(tuple(support_ids))
            st.code(
                "NamedFixedSupport(\\n"
                f"    face_ids={support.face_ids!r},\\n"
                ")",
                language="python",
            )
            st.caption(
                f"{len(support_ids)} CAD face(s) selected. The CalculiX exporter "
                "will constrain every mesh node on these faces and combine "
                "intersecting supports into one reaction-output set."
            )
        else:
            st.info("Select one or more CAD faces to define fixed supports.")

        st.divider()
        st.subheader("Solver-backed static analysis")
        st.caption("Exports the selected named-face pressure and fixed supports to CalculiX. Verify STEP units, material properties and mesh convergence before interpreting results.")
        if st.button("Run CalculiX static analysis", type="primary", disabled=not bool(selected_ids and support_ids), key="run_named_face_static_analysis"):
            solve_folder = tempfile.mkdtemp(prefix="cadshiv-static-")
            work = Path(solve_folder)
            st.session_state["cad_last_solver_dir"] = str(work)
            try:
                mesh_file = work / "component.msh"
                mesh_file.write_bytes(st.session_state["cad_mesh_bytes"])
                manifest_file = face_manifest_path(mesh_file)
                manifest_file.write_bytes(st.session_state["cad_manifest_bytes"])
                summary = run_named_face_static_analysis(
                    mesh_file,
                    manifest_file,
                    work,
                    materials[material],
                    support_ids,
                    selected_ids,
                    float(pressure_mpa),
                )
                report_path = work / "analysis_report.pdf"
                report_rows = [
                    ("Material", materials[material].name),
                    ("Young's modulus", f"{materials[material].youngs_modulus_mpa:.6g} MPa"),
                    ("Poisson's ratio", f"{materials[material].poisson_ratio:.6g}"),
                    ("Target element size", f"{float(element_size):.6g} model units"),
                    ("Mesh nodes", f"{summary.node_count:,}"),
                    ("C3D4 elements", f"{summary.element_count:,}"),
                    ("Support nodes", f"{summary.support_node_count:,}"),
                    ("Pressure facets", f"{summary.pressure_facet_count:,}"),
                    ("Pressure area", f"{summary.pressure_area:.6g} model units²"),
                    ("Pressure", f"{float(pressure_mpa):.6g} MPa"),
                    ("Applied force resultant", str(summary.applied_force_n)),
                    ("Support reaction", str(summary.support_reaction_n)),
                    ("Force-equilibrium residual", f"{summary.force_imbalance_norm_n:.6e} N"),
                    ("Maximum displacement", f"{summary.max_displacement:.6g} model units"),
                    ("Maximum von Mises stress", "Not available" if summary.max_von_mises_stress_mpa is None else f"{summary.max_von_mises_stress_mpa:.6g} MPa"),
                    ("95th percentile von Mises stress", "Not available" if summary.p95_von_mises_stress_mpa is None else f"{summary.p95_von_mises_stress_mpa:.6g} MPa"),
                    ("99th percentile von Mises stress", "Not available" if summary.p99_von_mises_stress_mpa is None else f"{summary.p99_von_mises_stress_mpa:.6g} MPa"),
                ]
                create_report(
                    report_path,
                    "CAD by Shiv — Static Structural Analysis",
                    report_rows,
                    limitations=[
                        "Prototype output only. Verify geometry units, material data, boundary conditions and mesh convergence independently.",
                        "Nodal stress is extrapolated/averaged solver output and may be mesh-sensitive near sharp corners, idealized supports and load discontinuities.",
                        "Force equilibrium is a necessary numerical check, not proof of model correctness or design safety.",
                        "This report is not engineering certification or approval for manufacture or service.",
                    ],
                )
                st.session_state["cad_last_analysis"] = {
                    "summary": summary,
                    "work_dir": str(work),
                    "report_path": str(report_path),
                    "upload_hash": upload_hash,
                    "material_name": materials[material].name,
                    "youngs_modulus_mpa": materials[material].youngs_modulus_mpa,
                    "poisson_ratio": materials[material].poisson_ratio,
                    "element_size": float(element_size),
                    "pressure_mpa": float(pressure_mpa),
                    "support_face_ids": list(support_ids),
                    "pressure_face_ids": list(selected_ids),
                }
                st.success("CalculiX static solve completed.")
            except Exception as exc:  # noqa: BLE001
                st.error(f"Static analysis failed: {exc}")
                st.caption(f"Diagnostic files retained in: {work}")
                for filename, label, mime in (
                    ("component.inp", "Download failed-run CalculiX input deck", "text/plain"),
                    ("component.dat", "Download CalculiX DAT diagnostics", "text/plain"),
                    ("component.frd", "Download CalculiX FRD results", "application/octet-stream"),
                    ("component.sta", "Download CalculiX status file", "text/plain"),
                ):
                    artifact = work / filename
                    if artifact.is_file():
                        st.download_button(label, artifact.read_bytes(), filename, mime=mime, key=f"failed_run_{filename}")

        # Keep completed results outside the Run button block. Streamlit reruns
        # the script when the contour selector or deformation slider changes.
        last_analysis = st.session_state.get("cad_last_analysis")
        if last_analysis and last_analysis.get("upload_hash") == upload_hash:
            summary = last_analysis["summary"]
            work = Path(last_analysis["work_dir"])
            st.success("Showing the most recently completed static analysis.")
            st.caption(
                f"Material: {last_analysis['material_name']} · "
                f"Pressure: {last_analysis['pressure_mpa']:.6g} MPa · "
                f"Supports: {len(last_analysis['support_face_ids'])} face(s) · "
                f"Loaded faces: {len(last_analysis['pressure_face_ids'])}"
            )
            metric_a, metric_b, metric_c = st.columns(3)
            metric_a.metric("Maximum displacement", f"{summary.max_displacement:.6g} model units")
            metric_b.metric("Mesh nodes", f"{summary.node_count:,}")
            metric_c.metric("Tetrahedra", f"{summary.element_count:,}")
            st.write(
                f"Support nodes: {summary.support_node_count:,} · "
                f"Pressure facets: {summary.pressure_facet_count:,} · "
                f"Pressure area: {summary.pressure_area:.6g} model units²"
            )
            st.write(
                f"Applied resultant: ({summary.applied_force_n[0]:+.6g}, "
                f"{summary.applied_force_n[1]:+.6g}, {summary.applied_force_n[2]:+.6g}) N"
            )
            st.write(
                f"Reconciled support reaction: ({summary.support_reaction_n[0]:+.6g}, "
                f"{summary.support_reaction_n[1]:+.6g}, {summary.support_reaction_n[2]:+.6g}) N"
            )
            st.metric("Force-equilibrium residual", f"{summary.force_imbalance_norm_n:.3e} N")
            if summary.max_von_mises_stress_mpa is not None:
                st.metric("Maximum parsed von Mises stress", f"{summary.max_von_mises_stress_mpa:.6g} MPa")

            st.subheader("3D analysis results")
            st.caption(
                "Contours use nodal values written by CalculiX and mapped by the "
                "node identifiers exported in the input deck. Displacement is "
                "magnified for visibility; the scale factor is shown below."
            )
            result_kind = st.selectbox(
                "Result contour",
                options=["Von Mises stress (MPa)", "Displacement magnitude (model units)"],
                key="cad_result_kind",
            )
            result_mesh = meshio.read(work / "component.msh")
            model_points = np.asarray(result_mesh.points[:, :3], dtype=float)
            model_diagonal = float(np.linalg.norm(np.ptp(model_points, axis=0)))
            recommended_scale = 1.0
            if summary.max_displacement > 0:
                recommended_scale = min(
                    1000.0,
                    max(1.0, 0.1 * model_diagonal / summary.max_displacement),
                )
            if "cad_deformation_scale" not in st.session_state:
                st.session_state["cad_deformation_scale"] = float(round(recommended_scale, 1))
            deformation_scale = st.slider(
                "Deformed-shape scale",
                min_value=0.0,
                max_value=1000.0,
                step=0.5,
                help="Set to zero for the undeformed shape. This is a visual scale, not a physical result.",
                key="cad_deformation_scale",
            )
            try:
                result_field = "STRESS" if result_kind.startswith("Von Mises") else "DISPLACEMENT"
                result_figure = build_result_figure(
                    work / "component.msh",
                    summary.frd_path,
                    result_field,
                    deformation_scale,
                )
                st.plotly_chart(result_figure, use_container_width=True, key="cad_analysis_results")
            except Exception as result_exc:  # noqa: BLE001
                st.error(f"Could not render the result contour: {result_exc}")

            deck_path = summary.deck_path
            if deck_path.is_file():
                st.download_button(
                    "Download CalculiX input deck",
                    deck_path.read_bytes(),
                    "component.inp",
                    mime="text/plain",
                    key="download_calculix_deck",
                )
            report_path = Path(last_analysis["report_path"])
            if report_path.is_file():
                st.download_button(
                    "Download analysis report (PDF)",
                    report_path.read_bytes(),
                    "cad_by_shiv_analysis_report.pdf",
                    mime="application/pdf",
                    key="download_analysis_report",
                )
            st.warning(
                "Force equilibrium passed the numerical acceptance check for this load case. "
                "Inspect contours and mesh convergence before interpreting stress or making design decisions."
            )

else:
    st.info("Upload a STEP model to inspect geometry and generate its mesh.")

st.subheader("Implementation status")
st.markdown("""
- Implemented: STEP inspection, tetrahedral meshing, interactive named CAD-face pressure and fixed-support selection.
- Solver API: named CAD-face pressure and fixed-support export to CalculiX, with support/load overlap checks and unique reaction accounting.
- Implemented: named-face pressure/support selection, CalculiX deck export, static solver execution and displacement/stress summaries.
- Implemented: integrated named-face pressure resultant, constrained-node load accounting and solver-reaction equilibrium acceptance.\n- Pending: spatial stress contours, multi-loadcase management and automated mesh-convergence studies.
- Future: topology optimization, fatigue, nonlinear analysis and manufacturing constraints.
""")

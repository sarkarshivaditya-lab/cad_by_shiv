"""Streamlit starter UI for CAD inspection and tetrahedral meshing."""
from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st

from cadshiv.config import load_materials
from cadshiv.faces import face_manifest_path, load_face_manifest
from cadshiv.geometry import inspect_step
from cadshiv.mesh import mesh_step

ROOT = Path(__file__).parent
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
    with tempfile.TemporaryDirectory(prefix="cadshiv-") as folder:
        step = Path(folder) / upload.name
        step.write_bytes(upload.getvalue())
        try:
            info = inspect_step(step)
            a, b, c = st.columns(3)
            a.metric("Solid volumes", info.solid_count)
            b.metric("Surfaces", info.surface_count)
            c.metric("CAD volume (model units³)", f"{info.volume:,.2f}")
            st.json({"bounding_box": info.bounds, "volume": info.volume,
                     "note": "Units follow the imported STEP file; verify before analysis."})
            if st.button("Generate 3D tetrahedral mesh", type="primary"):
                mesh_path = Path(folder) / "component.msh"
                counts = mesh_step(step, mesh_path, float(element_size))
                st.success(
                    f"Mesh generated: {counts['nodes']:,} nodes, "
                    f"{counts['tetrahedra']:,} tetrahedra and {counts['face_count']} identified CAD faces."
                )
                manifest = load_face_manifest(face_manifest_path(mesh_path))
                st.subheader("Identified CAD faces")
                st.caption(
                    "Use these stable IDs with NamedSurfacePressure in the Python API. "
                    "IDs are tied to this STEP geometry and mesh manifest."
                )
                st.dataframe(
                    [
                        {
                            "face_id": face["face_id"],
                            "surface": face["surface_type"],
                            "area": face["area"],
                            "centre_of_mass": tuple(round(value, 5) for value in face["centre_of_mass"]),
                            "adjacent_solids": len(face["adjacent_volume_tags"]),
                        }
                        for face in manifest["faces"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
                st.info(
                    "Programmatic named-face pressure export is available through "
                    "NamedSurfacePressure. Interactive face picking is not yet implemented."
                )
        # This is the UI boundary for third-party CAD/mesh libraries. Their
        # native bindings can raise library-specific exceptions; show the error
        # in the app instead of terminating the Streamlit session.
        except Exception as exc:  # noqa: BLE001
            st.error(f"CAD processing failed: {exc}")
else:
    st.info("Upload a STEP model to inspect geometry and generate its mesh.")

st.subheader("Implementation status")
st.markdown("""
- Implemented: STEP inspection, tetrahedral mesh generation, material validation, solver launcher, analytical checks, PDF helper.
- Not yet validated end-to-end: Gmsh-to-CalculiX element/set export and FRD-to-mesh result mapping.
- Future: topology optimization, fatigue, nonlinear analysis and manufacturing constraints.
""")

# CAD by Shiv

Python-first structural simulation proof of concept: STEP geometry, Gmsh tetrahedral meshing, CalculiX static FEA, result visualization and reporting.

This is an engineering prototype, not certified CAE software. Results depend on correct units, material data, loads, constraints and mesh quality. Independent engineering validation is required.

## Initial scope
- STEP import/inspection with Gmsh/OpenCASCADE
- Tetrahedral mesh generation
- Material data validation
- CalculiX executable integration
- Analytical cantilever benchmark functions
- PyVista visualization helper
- Streamlit starter interface
- PDF report helper

## Known gaps
End-to-end Gmsh-to-CalculiX export, named physical groups/node sets, FRD result mapping, mesh convergence and equilibrium verification must be completed before results are treated as validated. Topology optimization and fatigue are future milestones, not current capabilities.

## Setup
Python 3.11 recommended. CalculiX is a separate executable and `ccx` must be available on PATH.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e "[dev]"
python -m cadshiv.cli
pytest
streamlit run app.py
```

On Apple Silicon, verify the CalculiX binary or container is ARM64-compatible. Do not assume x86 images run natively.

## Units and materials
Intended convention: N, mm, MPa. STEP unit metadata must be checked; this starter does not automatically normalize all CAD units. Values in `config/materials.json` are illustrative references, not certified allowables.

## CAD model licensing
No third-party model is included. Record title, source, author, license/version, retrieval date and attribution requirements in `assets/SOURCES.md`. Public availability does not imply public-domain rights.

## Limitations
Initial target is linear static, small-displacement, isotropic elasticity. No contact, bolt preload, plasticity, fatigue, fracture, crash, thermal or vibration analysis. Fixed constraints and sharp corners can create stress singularities. A yield-strength/peak-stress ratio is not design approval. Never use this prototype to certify safety-critical automotive components.

Source code MIT licensed; third-party assets and dependencies retain their own licenses.

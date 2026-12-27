# CAD by Shiv

A desktop-oriented structural analysis application that connects STEP CAD geometry, tetrahedral meshing, named CAD-face boundary conditions, CalculiX static FEA, result visualization, reporting, and exploratory BESO topology optimization.

The application is implemented independently in Python around Gmsh/OpenCASCADE, meshio, CalculiX, Streamlit, Plotly, and PyVista/VTK. It is not a wrapper around FreeCAD or another commercial CAD/CAE product.

> **Engineering status:** CAD by Shiv is an engineering prototype. A successful solve, mesh-quality pass, or force-balance check is not design certification. Verify units, material data, loads, supports, mesh adequacy, and results independently. Do not use it as the sole basis for safety-critical decisions.

## Current capabilities

- Import and inspect STEP solid geometry.
- Generate and assess first-order C3D4 tetrahedral meshes with Gmsh.
- Retain CAD face metadata and mesh provenance in a `.faces.json` sidecar.
- Select named CAD faces for fixed supports and inward surface pressure.
- Export CalculiX input decks and execute linear static analyses.
- Parse solver displacement and stress output and visualize stress/displacement fields.
- Export analysis reports and solver input decks.
- Run an exploratory element-based BESO topology optimization workflow with protected support/load regions and a retained-volume target.

## Technical scope and limitations

The current structural workflow is based on small-displacement, linear-elastic, isotropic material behavior and C3D4 tetrahedra. The current BESO workflow is a constrained prototype: one pressure load case, C3D4 elements, element-level material removal, and a faceted topology result. It does not reconstruct a clean parametric CAD solid.

Not currently supported as a general engineering capability: contact, plasticity, nonlinear material behavior, large deformation, dynamics, thermal analysis, buckling, fatigue, fracture, history-aware CAD topological naming, manufacturing-aware optimization, or certification. Material properties in `config/materials.json` are illustrative references and must be replaced or verified for a real application.

## Requirements

- Python 3.11 or later.
- A compatible Gmsh installation (the Python package is installed through project dependencies).
- CalculiX `ccx` executable available on `PATH` for solver-backed workflows.
- macOS, Linux, or Windows environment capable of running the listed Python dependencies. On Apple Silicon, use a native compatible CalculiX build.

## Setup

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Verify the solver separately:

```bash
ccx -v
```

Launch the application:

```bash
streamlit run app.py
```

Run the regression suite:

```bash
python -m pytest
```

## Typical workflow

1. Import a STEP model and inspect its solid geometry and extents.
2. Confirm the model's unit convention. The application does not reliably infer or normalize STEP units.
3. Generate a C3D4 tetrahedral mesh and review its quality summary.
4. Select CAD faces for fixed supports and pressure loads.
5. Choose material data and configure the pressure magnitude.
6. Run the CalculiX static analysis.
7. Inspect displacement and von Mises stress contours, then export the report or solver deck.
8. If appropriate, run the exploratory topology optimization workflow and inspect the retained/removed element distribution. Re-analysis and engineering review of any candidate design are still required.

## Benchmarks and diagnostics

The repository includes reproducible scripts for:
- Cantilever displacement and bending-stress comparison against beam theory.
- Uniaxial compression.
- Surface-pressure load/resultant and reaction checks.
- Pressure direction reversal.
- Mesh refinement and named-face convergence.
- Stress-hotspot and CAD-feature proximity diagnostics.

These scripts validate specific benchmark configurations only. They do not establish general accuracy for arbitrary parts, meshes, materials, or boundary conditions. Solver-backed scripts require a compatible local CalculiX executable.

## Project structure

```text
app.py                  Streamlit application
cadshiv/                Geometry, meshing, FEA, results, reports, optimization
config/materials.json   Illustrative material reference data
scripts/                Benchmarks and engineering diagnostics
tests/                  Python regression tests
docs/                   Supporting progress and roadmap records
GOALS.md                Current product goals and scope
progress.md             Current implementation and verification record
```

## Development

The project follows a small-change policy: preserve existing engineering behavior, add focused regression tests for non-trivial changes, and state what was not verified. See `AGENTS.md` and `SKILL.md` for repository-specific development and UI rules.

## Licensing

Original CAD by Shiv source code is licensed under the MIT License in `LICENSE`. Third-party dependencies and external tools (including Gmsh, CalculiX, Python packages, and their transitive dependencies) remain subject to their respective upstream licenses. The repository does not grant rights to third-party CAD models or other user-supplied assets.

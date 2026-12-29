# SHIV ENGINE — Elmer linear-static adapter

**Status:** Initial backend implementation; local end-to-end validation pending  
**Branch:** `feat/elmer-linear-static-adapter`  
**Reference benchmark:** `SOLVER_BENCHMARK.md`

## Scope

The first adapter supports a deliberately narrow structural-analysis case:

- 3D, small-displacement, static linear elasticity;
- isotropic material with Young's modulus and Poisson ratio;
- first-order tetrahedral volume elements (Elmer type 504);
- first-order triangular boundary facets (Elmer type 303);
- fully fixed translations on selected CAD faces;
- positive inward normal pressure on selected CAD faces;
- a single material assignment for all selected solid bodies.

The current CAD application uses mm, N and MPa in its structural workflow. The adapter does not infer or convert STEP units. Geometry length units and material/load units must be consistent. For example, a mesh in mm requires elastic modulus and pressure in MPa.

Unsupported element types, missing physical groups, stale face manifests, missing result fields, failed solver processes and non-finite values are rejected. This is not a nonlinear, contact, thermal, dynamic, fatigue, buckling or certification solver path.

## CAD-face mapping

The normal CAD meshing path now exports named Gmsh physical groups in addition to the existing geometric tags:

- `CAD_VOLUME_<entity-tag>` for each solid volume;
- `CAD_FACE_<entity-tag>` for each CAD surface.

The existing `.faces.json` manifest remains the source of persistent user-facing face IDs and their Gmsh entity tags. The adapter verifies the mesh hash, resolves selected face IDs through the manifest, converts the mesh with ElmerGrid, and then resolves the physical-group names from Elmer's `mesh.names`. It does not assume Elmer boundary IDs match Gmsh IDs.

The additional physical groups are intended to preserve the existing CalculiX path: its exporter continues to use the tetrahedral cells and geometric tags. This compatibility must be confirmed by the full regression suite.

## Execution

The backend entry point is:

```python
from cadshiv.elmer import run_named_face_static_analysis_elmer

summary = run_named_face_static_analysis_elmer(
    mesh_path,
    manifest_path,
    output_dir,
    material,
    support_face_ids,
    pressure_face_ids,
    pressure_mpa,
)
```

ElmerGrid and ElmerSolver must both be available on `PATH`. The adapter creates an isolated output directory containing the converted Elmer mesh, `case.sif`, solver logs, `elmer_result.vtu` and `elmer_summary.json`.

To exercise the production mesh and named-face path against the axial-bar reference case:

```bash
PYTHONPATH=. python -m pytest tests/test_elmer.py tests/test_elmer_adapter_benchmark.py tests/test_mesh.py -v
PYTHONPATH=. python scripts/run_shiv_engine_elmer_adapter_benchmark.py
```

Then run the full regression suite:

```bash
python -m pytest
```

The benchmark runner creates a STEP bar, uses `cadshiv.mesh.mesh_step` to generate three meshes and manifests, identifies the two end faces from the manifest, and runs the adapter. It checks the loaded area, pressure resultant and force-equilibrium residual. The user must inspect the generated `case.sif`, Elmer logs and JSON output after the first local run.

## Result and reaction conventions

The adapter reads nodal displacement and the six Cartesian stress components from Elmer VTU output. It computes nodal von Mises stress from those components. These are Elmer nodal output values; they must not be presented as integration-point maxima.

The applied pressure resultant is independently integrated over the selected triangular facets. Facet normals are oriented outward using the adjacent tetrahedron, and positive user pressure is converted to inward traction.

When Elmer provides the point field `displacement loads`, the adapter maps the selected support nodes into VTU point order by coordinates and sums that field as a candidate support reaction. The axial-bar comparison supports this interpretation for the tested Elmer build, but this extraction remains solver/build-specific. If the field is absent, reaction and equilibrium are reported as unavailable. The adapter does not invent a reaction value.

## Integration boundary

This commit adds the backend module and a validation runner. It does **not** yet add a solver selector to the Streamlit UI or change the existing CalculiX workflow. The application integration step is conditional on a successful local end-to-end adapter run and regression suite.

CalculiX remains the default and reference backend. The existing BESO workflow remains CalculiX-only and is not modified by this adapter.

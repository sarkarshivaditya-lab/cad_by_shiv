# SHIV ENGINE — Elmer linear-static adapter

**Status:** Initial named-face backend passed local three-resolution axial-bar benchmark  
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

The additional physical groups are intended to preserve the existing CalculiX path: its exporter continues to use the tetrahedral cells and geometric tags. The user reran the full Python regression suite after the final SIF target-list syntax fix and reported 152 passed, 0 failed, with one non-blocking PyVista future warning. GitHub Actions run #540 passed.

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

The benchmark runner creates a STEP bar, uses `cadshiv.mesh.mesh_step` to generate three meshes and manifests, identifies the two end faces from the manifest, and runs the adapter. It checks the loaded area, pressure resultant and force-equilibrium residual.

### Local benchmark result — 2026-12-29

The user ran the focused adapter/mesh tests and benchmark locally with Elmer 26.2. The focused suite passed **13/13 tests in 0.34 seconds**. The end-to-end benchmark completed:

| Mesh | Nodes | C3D4 elements | Mean loaded-face Ux (mm) | Mean gauge Sxx (MPa) | Force imbalance (N) |
|---:|---:|---:|---:|---:|---:|
| 5.00 mm | 350 | 797 | -0.0099689293 | -10.0000000 | 9.566e-06 |
| 2.50 mm | 2,097 | 7,036 | -0.0099757875 | -9.9999999 | 3.312e-05 |
| 1.25 mm | 10,558 | 45,118 | -0.0099812602 | -10.0000000 | 7.453e-05 |

The displacement approaches the analytical 0.01 mm shortening with refinement. Gauge Sxx matches the nominal -10 MPa compression to the displayed precision. The force-imbalance residuals are negligible relative to the 1,000 N applied resultant and remain well below the benchmark's 0.5 N diagnostic threshold.

The local machine-readable output is `runs/shiv_engine_elmer_adapter/elmer_adapter_benchmark.json`; it has not been committed. This run demonstrates that the named-face adapter can execute the production STEP → Gmsh mesh → face manifest → ElmerGrid → ElmerSolver → VTU result path for this one axial-bar model. It does not validate arbitrary CAD geometry, multiple bodies/materials, arbitrary load/support combinations, higher-order elements or nonlinear/multiphysics analysis.

## Result and reaction conventions

The adapter reads nodal displacement and the six Cartesian stress components from Elmer VTU output. It computes nodal von Mises stress from those components. These are Elmer nodal output values; they must not be presented as integration-point maxima.

The applied pressure resultant is independently integrated over the selected triangular facets. Facet normals are oriented outward using the adjacent tetrahedron, and positive user pressure is converted to inward traction.

When Elmer provides the point field `displacement loads`, the adapter maps the selected support nodes into VTU point order by coordinates and sums that field as a candidate support reaction. The axial-bar comparison supports this interpretation for the tested Elmer build, but this extraction remains solver/build-specific. If the field is absent, reaction and equilibrium are reported as unavailable. The adapter does not invent a reaction value.

## Application integration

The Streamlit Solve workspace now offers an explicit solver selector:

- **CalculiX** remains the default and retains its existing FRD result path and downloads.
- **Elmer FEM** routes through the named-face linear-static adapter and reads its VTU output for von Mises stress and displacement contours.
- Elmer case files, converted mesh, SIF, logs and result data are packaged for download as a ZIP. Failed Elmer runs also retain a downloadable diagnostic ZIP.
- The workflow dispatcher rejects unknown solver names rather than silently selecting a backend.
- BESO remains explicitly CalculiX-only and is not routed through the selected static-analysis backend.

The Elmer UI path preserves the same selected CAD support and pressure face assignments. The supported unit convention is mm/N/MPa when the imported STEP geometry is in millimetres. The Elmer adapter still accepts only first-order tetrahedra, triangular boundary facets, one isotropic linear-elastic material assignment, fully fixed supports and positive inward normal pressure.

The result contour uses Elmer's nodal displacement and stress fields. It does not claim integration-point stress maxima. A candidate support reaction is shown only when the adapter can extract the Elmer displacement-load field; otherwise reaction and equilibrium are explicitly unavailable.

The UI and result-view changes have been committed on this branch. Automated CI and local application execution remain to be checked after these commits. Manual browser verification of the Solve selector, both solver paths, result contours, download ZIP and narrow viewport is still required.

CalculiX remains the default and reference backend. The existing BESO implementation is unchanged and remains CalculiX-only.

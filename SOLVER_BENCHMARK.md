# SHIV ENGINE — Controlled Solver Comparison Benchmark

**Status:** CalculiX–Elmer axial-bar comparison executed locally on 2026-12-29  
**Branch:** `feat/elmer-linear-static-adapter`  
**Date:** 2026-12-29

## 1. Purpose

Define one small, reproducible 3D linear-elastic benchmark that can be run first with the existing CalculiX workflow and then independently with Elmer FEM. The benchmark is intended to test mesh transfer, boundary-condition mapping, solver execution, result extraction and numerical agreement. It is not a product acceptance test or engineering certification.

## 2. Benchmark: axially compressed prismatic bar

Use a straight rectangular solid bar. This is deliberately simpler than the current cantilever optimisation demonstrator and has a direct analytical reference for axial shortening.

| Parameter | Value |
|---|---:|
| Geometry | Rectangular prism |
| Length, X | 200 mm |
| Width, Y | 10 mm |
| Height, Z | 10 mm |
| Material | Generic illustrative structural steel |
| Young's modulus, E | 200,000 MPa |
| Poisson's ratio, nu | 0.30 |
| Applied pressure | 10 MPa, compressive |
| Loaded face | X = 200 mm |
| Fixed face | X = 0 mm |
| Other faces | Traction-free |
| Physics | 3D, small-displacement, linear-elastic, static |
| Element target | First-order 4-node tetrahedra |
| Units | mm, N, MPa |

The nominal loaded area is 100 mm², giving a total applied force of 1,000 N. The one-dimensional analytical axial shortening is:

`delta = p L / E = (10 MPa)(200 mm)/(200000 MPa) = 0.01 mm`

The nominal axial stress away from the end effects is 10 MPa in compression. The expected fixed-face reaction resultant is 1,000 N in the positive X direction.

## 3. Boundary conditions

- Fully fix all three translations on the complete X-min face.
- Apply a uniform compressive normal traction of 10 MPa on the complete X-max face.
- Leave the four longitudinal side faces traction-free.
- Do not apply additional symmetry constraints.
- Do not apply point loads or distribute a resultant equally over mesh nodes; use a surface traction so both solvers represent the same physical loading.

For CalculiX, use the existing generic support and surface-pressure export path where possible: `FixedSupport(axis="x", position="min")` and `SurfacePressure(axis="x", position="max", pressure_mpa=10.0)`.

For Elmer, use the imported boundary groups for X-min and X-max. The documented `StressSolver` linear-elastic model and boundary displacement/force syntax are the starting point. Confirm the sign and dimensional interpretation of the boundary traction in a minimal solver smoke test before comparing results.

## 4. Mesh plan

Generate one Gmsh mesh per refinement level and feed the same mesh to both solvers wherever their importers support it. Use Gmsh MSH 2.2 initially because the existing CAD-by-Shiv mesh path already writes MSH 2.2 and ElmerGrid documents Gmsh mesh import.

Target characteristic sizes:

- 5.0 mm — coarse diagnostic mesh;
- 2.5 mm — intermediate mesh;
- 1.25 mm — fine comparison mesh.

Assign explicit Gmsh physical groups for the volume, fixed end and loaded end, with stable names such as `BAR_VOLUME`, `FIXED_X_MIN` and `LOAD_X_MAX`. Confirm that ElmerGrid retains these groups in `mesh.names` and `mesh.boundary`; do not assume numeric boundary IDs remain unchanged after conversion. Preserve a mesh hash and record node/element counts and element quality for each level.

The existing `mesh_step` path imports STEP and records CAD face metadata, but does not currently create the physical groups required by a clean Elmer boundary mapping. The benchmark mesh generator should therefore be isolated from the production CAD workflow unless a later requirement justifies changing that workflow.

## 5. Comparison metrics

Record for every solver and mesh level:

1. Solver identity, exact version, input files and execution status.
2. Mesh hash, node count, tetrahedron count and element-quality summary.
3. Mean axial displacement on the loaded end face.
4. Relative error of that displacement against the 0.01 mm analytical value.
5. Axial stress in a central gauge region, away from both end effects, with the stress extraction location and averaging convention recorded.
6. Fixed-face reaction resultant and global force-balance residual, if the solver exposes a defensible reaction result.
7. Solver wall time and relevant convergence/residual information.
8. Warnings, unsupported mappings and any manual intervention.

Do not compare raw maximum stress values at the fixed or loaded edges. Those locations can contain boundary-condition-induced stress concentrations and are not the benchmark acceptance metric.

## 5.1 CalculiX runner implementation

The dedicated runner is `scripts/run_shiv_engine_axial_bar_benchmark.py`. It is separate from the production STEP meshing path and:

- creates the rectangular solid directly with Gmsh OCC;
- writes MSH 2.2 and named physical groups `BAR_VOLUME`, `FIXED_X_MIN` and `LOAD_X_MAX`;
- checks that meshio retains the named physical groups and that the integrated X-max surface area is 100 mm²;
- assesses C3D4 mesh quality and records a SHA-256 mesh hash;
- runs the existing CalculiX input exporter and solver for all three mesh sizes;
- extracts mean loaded-face nodal Ux, central-length nodal Sxx, support reaction and force imbalance;
- records solver version, mesh counts, quality, result metrics and wall time in `runs/shiv_engine_axial_bar/calculix_baseline.json`.

Run from the repository root in the project's virtual environment:

```bash
PYTHONPATH=. python scripts/run_shiv_engine_axial_bar_benchmark.py
```

The runner reports displacement/stress deviations as warnings rather than silently changing the benchmark if the first run exposes three-dimensional end effects. It fails on invalid physical groups, incorrect loaded area, invalid/non-finite result fields, wrong compression signs or a fine-mesh force imbalance above 0.5 N. The displacement and stress extraction values are nodal FRD values averaged over the selected node sets; they are not integration-point maxima.

A focused unit test covers the loaded-face area integration. GitHub Actions tests do not run CalculiX, so a green CI result is not evidence that this solver benchmark has executed.


## 5.2 CalculiX baseline — local execution on 2026-12-29

The user executed the dedicated runner locally with CalculiX 2.23. All three refinement cases completed and produced finite result fields. The recorded terminal output was:

| Mesh size | Nodes | C3D4 elements | Mean loaded-face Ux (mm) | Displacement error | Gauge Sxx (MPa) | Stress error | Force imbalance (N) | Runtime |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5.00 mm | 349 | 790 | -0.0099688275 | 0.312% | -10.000000 | 0.000% | 1.640e-11 | 0.04 s |
| 2.50 mm | 2,088 | 6,988 | -0.0099757790 | 0.242% | -10.000000 | 0.000% | 2.131e-12 | 0.10 s |
| 1.25 mm | 10,547 | 45,082 | -0.0099810762 | 0.189% | -10.000000 | 0.000% | 5.626e-11 | 0.62 s |

The analytical axial shortening is 0.01 mm in compression, the nominal axial stress is -10 MPa, and the applied resultant is 1,000 N. The displacement error decreases monotonically across the three mesh levels. The gauge stress matches the nominal value at the reported precision, and the force residual is negligible relative to the applied load.

**Assessment:** the CalculiX axial-bar baseline meets the diagnostic displacement, stress and equilibrium criteria. This supports the existing Gmsh → meshio → CalculiX workflow for this specific 3D, small-displacement, isotropic linear-elastic C3D4 case. It does not validate other geometries, load types, element formulations, nonlinear physics or engineering safety.

The terminal summary supplied for this run did not include the JSON's mesh-quality statistics, physical-group details or SHA-256 hashes. The runner records these in `runs/shiv_engine_axial_bar/calculix_baseline.json`; a subsequent runner revision also prints concise quality and loaded-area diagnostics for each level. Do not infer unreported quality values from the displacement/stress results.

GitHub Actions run 484 for commit `ea773d10752034446c401f7c3dbe09ecb59fd4fa` completed successfully. CI runs the Python regression suite; it does not execute CalculiX. The numerical results above are from the user's local solver execution, not CI.


## 6. Initial acceptance criteria

These are diagnostic thresholds to be reviewed after the first CalculiX baseline; they are not certification limits.

- The solver must complete successfully and produce a readable displacement field.
- The loaded-face mean axial displacement must be within 5% of the analytical 0.01 mm value on the fine mesh.
- The displacement error should decrease or stabilise under refinement; unexpected non-monotonic behaviour must be investigated rather than hidden.
- The central-gauge mean axial stress should be within 5% of 10 MPa on the fine mesh, with the exact stress measure and extraction convention stated.
- Where reactions can be extracted reliably, the global X-force imbalance should be below 0.5 N (0.05% of the 1,000 N applied resultant).
- Cross-solver differences must be assessed against the analytical reference and mesh convergence, not just against each other.

If the fine-mesh thresholds are not met, investigate boundary mapping, load sign/units, element formulation, solver settings and mesh convergence before relaxing the thresholds.

## 7. Elmer-specific integration questions to resolve

- Confirm the pinned Elmer revision builds or is available as a compatible executable on the target development platform; do not begin a full native build before checking documented prerequisites and practical installation options.
- Confirm ElmerGrid imports the generated MSH 2.2 mesh and preserves the two named boundary groups.
- Confirm the correct `StressSolver` settings for first-order tetrahedral displacement interpolation.
- Confirm the SIF syntax and sign for a compressive X-directed boundary traction.
- Confirm how to extract displacement and stress fields in a machine-readable format.
- Establish a reliable fixed-boundary reaction or equivalent equilibrium calculation. If this cannot be obtained without an unvalidated post-processing approximation, report it as unavailable rather than inventing it.
- Record all unit conventions explicitly. Elmer does not infer that coordinates are millimetres or that material modulus is MPa.


## 7.1 Elmer smoke-test implementation

The pinned Elmer source revision is `a1dc880ef32f6a293327db13fab547c525e6e876`. Source inspection of that revision confirms the `StressSolve/StressSolver` linear-elastic procedure, the isotropic `Youngs Modulus` and `Poisson Ratio` material keywords, and the `Normal Force` traction keyword. The upstream `StressBoundaryNoParent` test uses a negative normal force for compression. For this benchmark, the outward normal on X-max points in +X, so `Normal Force = -10 MPa` is the intended compressive traction. Elmer uses consistent units; the smoke test retains mm, N and MPa.

ElmerGrid converts Gmsh format 14 to Elmer format 2. The smoke test uses `-autoclean -names -decimals 12`, then reads the generated `mesh.names` file rather than assuming physical-group IDs remain unchanged. It validates the BAR_VOLUME body mapping and both triangular end-boundary mappings against `mesh.elements` and `mesh.boundary`.

The runner is `scripts/run_shiv_engine_elmer_smoke_test.py`. It:
- requires the existing three Gmsh meshes produced by the CalculiX benchmark runner;
- converts each mesh using ElmerGrid;
- validates the named volume and fixed/load boundary groups and first-order tetrahedral/triangular element types;
- writes a minimal steady-state `StressSolver` case with full X-min displacement constraints and compressive X-max normal traction;
- requests stress and boundary-load calculations and VTU output;
- runs ElmerSolver and records output field names, converted mesh counts, mesh-group IDs, runtimes and source mesh hashes.

Run from the repository root after activating the project environment and ensuring `ElmerGrid` and `ElmerSolver` are on `PATH`:

```bash
PYTHONPATH=. python scripts/run_shiv_engine_axial_bar_benchmark.py
PYTHONPATH=. python scripts/run_shiv_engine_elmer_smoke_test.py
```

The first command regenerates the common Gmsh meshes. The second command performs mesh import and solver smoke tests at all three mesh levels and writes `runs/shiv_engine_axial_bar/elmer_import_smoke.json`.

**Scope boundary:** this first Elmer runner establishes conversion, physical-group mapping, solver completion and available output fields. It does not yet calculate displacement/stress comparison metrics or claim force equilibrium. Those require inspecting the actual VTU fields and confirming how the pinned Elmer build reports reactions. Do not treat successful process exit alone as numerical validation.


## 7.2 Elmer smoke-test execution — local result on 2026-12-29

The user executed `scripts/run_shiv_engine_elmer_smoke_test.py` locally with Elmer 26.2. The runner completed all three mesh levels:

| Mesh size | Tetrahedra | Fixed boundary triangles | Loaded boundary triangles | ElmerSolver runtime |
|---:|---:|---:|---:|---:|
| 5.00 mm | 790 | 14 | 14 | 0.10 s |
| 2.50 mm | 6,988 | 42 | 42 | 0.47 s |
| 1.25 mm | 45,082 | 162 | 160 | 2.62 s |

Each VTU contained point fields `stress_xx`, `stress_yy`, `stress_zz`, `stress_xy`, `stress_yz`, `stress_xz`, `vonmises`, `displacement` and `displacement loads`, plus cell field `GeometryIds`. The focused Elmer tests passed (3/3).

This confirms successful import, boundary-name mapping, solver completion and output-field availability on the installed local Elmer build. The 162-versus-160 fine-mesh boundary triangle count is not itself evidence of a defect; surface triangulations can differ. The subsequent comparison runner integrated both end-boundary areas and completed the numerical comparison; see Section 7.4.

## 7.3 CalculiX–Elmer comparison harness

The comparison runner is `scripts/run_shiv_engine_solver_comparison.py`. It consumes the two local JSON artifacts and the Elmer VTU/converted-mesh files created by the preceding runners. It refuses to compare a mesh level unless the CalculiX and Elmer source-mesh SHA-256 hashes match.

The runner extracts Elmer's mean X displacement on the X-max face and mean nodal Sxx in the central gauge region (X = 50–150 mm), then compares both values with the matching CalculiX results and the analytical references. It also integrates the fixed and loaded triangular boundary areas from Elmer's converted `mesh.nodes` and `mesh.boundary` files; both should equal 100 mm² even if the two ends have different triangle counts. The output is written to `runs/shiv_engine_axial_bar/calculix_elmer_comparison.json`.

Run after both solver runners have completed:

```bash
PYTHONPATH=. python -m pytest tests/test_shiv_engine_solver_comparison.py -v
PYTHONPATH=. python scripts/run_shiv_engine_solver_comparison.py
```

The runner also sums the Elmer point field named `displacement loads` over the X-min nodes and compares the resulting vector with the expected +X support reaction. This is explicitly a candidate reaction extraction: confirm the field's semantics and sign against the installed Elmer build and equilibrium result before treating it as validated. If the field is absent, equilibrium is reported as unavailable. The script does not substitute a guessed reaction value.

The harness has unit tests for component extraction, vector summation, relative differences and boundary-area integration. These tests do not execute Elmer or CalculiX. The user subsequently ran the comparison script locally; the measured output is recorded in Section 7.4.

## 7.4 CalculiX–Elmer numerical comparison — local execution on 2026-12-29

The user ran:

```bash
PYTHONPATH=. python scripts/run_shiv_engine_solver_comparison.py
```

The runner completed and wrote `runs/shiv_engine_axial_bar/calculix_elmer_comparison.json`. Its terminal summary was:

| Mesh size | Ux cross-solver difference | Sxx cross-solver difference | Elmer force imbalance |
|---:|---:|---:|---:|
| 5.00 mm | 0.0000% | 0.0000% | 2.976e-06 N |
| 2.50 mm | 0.0000% | 0.0000% | 4.423e-05 N |
| 1.25 mm | 0.0000% | 0.0000% | 8.596e-05 N |

The comparison uses matching source-mesh hashes, compares mean loaded-face X displacement and mean central-gauge Sxx, and checks the converted fixed/load boundary areas. The reported cross-solver differences are rounded to four decimal places; interpret them as agreement at the runner's displayed precision, not as proof of exact mathematical identity.

The reported Elmer force-imbalance residuals are all below the benchmark's 0.5 N diagnostic threshold and are negligible relative to the 1,000 N applied resultant. This is evidence of numerical agreement and equilibrium for the tested axial-bar model and the current extraction path. The reaction calculation uses Elmer's `displacement loads` field as implemented by the comparison runner; retain the solver/build-specific qualification and inspect the local JSON/logs if the field's detailed semantics or sign convention is being audited.

The focused comparison regression suite was then run locally on macOS (Python 3.11.18, pytest 9.2.0): **6 passed in 0.03 seconds**. This validates the six covered comparison-helper tests, not the external solver executables themselves.

**Assessment:** the controlled CalculiX–Elmer comparison passed its reported diagnostic checks on all three mesh levels. This is a meaningful cross-solver verification result for the specific 3D, small-displacement, isotropic linear-elastic C3D4 axial-compression benchmark. It does not validate arbitrary geometry, other element types, general boundary-condition mappings, other material models, nonlinear behaviour, multiphysics, or production readiness of an Elmer adapter. The local JSON result is not committed by this documentation update.


## 7.5 Production named-face Elmer adapter benchmark — local execution on 2026-12-29

The user ran the production-path benchmark:

```bash
PYTHONPATH=. python scripts/run_shiv_engine_elmer_adapter_benchmark.py
```

The benchmark uses the application's `mesh_step` and CAD-face manifest pipeline, converts the generated MSH mesh with ElmerGrid, resolves named physical groups, runs ElmerSolver 26.2 and reads the resulting VTU fields. The focused suite immediately preceding the benchmark passed **13/13 tests in 0.34 seconds**.

| Mesh size | Nodes | C3D4 elements | Mean loaded-face Ux (mm) | Mean gauge Sxx (MPa) | Force imbalance (N) |
|---:|---:|---:|---:|---:|---:|
| 5.00 mm | 350 | 797 | -0.0099689293 | -10.0000000 | 9.566e-06 |
| 2.50 mm | 2,097 | 7,036 | -0.0099757875 | -9.9999999 | 3.312e-05 |
| 1.25 mm | 10,558 | 45,118 | -0.0099812602 | -10.0000000 | 7.453e-05 |

The loaded-face displacement approaches the analytical 0.01 mm axial shortening under refinement. The central-gauge Sxx matches the nominal -10 MPa compressive stress to the displayed precision. All reported force-imbalance residuals are below 0.5 N and negligible relative to the 1,000 N applied resultant.

The benchmark wrote `runs/shiv_engine_elmer_adapter/elmer_adapter_benchmark.json` locally. That machine-readable artifact and solver logs remain local and are not included in this documentation commit.

**Assessment:** the named-face Elmer adapter has completed its first end-to-end production-mesh-path benchmark on all three mesh levels. This establishes the STEP → Gmsh mesh/manifest → ElmerGrid named-group conversion → ElmerSolver → VTU extraction path for this specific single-body axial-bar model. It does not establish general CAD or physics support, nor application-level integration. The full Python suite (152 passed, one PyVista future warning) was run before the final SIF target-list syntax correction; after that correction, the focused 13-test suite and the end-to-end benchmark passed. A post-correction full-suite run remains required.

## 8. Current decision

Use this axial-bar benchmark as the first cross-solver case. Keep the existing cantilever beam-search script as the autonomous optimisation demonstrator; do not silently repurpose its nodal end-load case as the cross-solver benchmark.

CalculiX remains the reference backend. Elmer is the first additional backend under evaluation because its official documentation describes a linear-elastic StressSolver and an ElmerGrid path for importing Gmsh meshes. Code_Aster remains a later candidate; MFEM remains deferred.

The user subsequently authorised a narrowly scoped Elmer adapter. Its implementation is isolated on `feat/elmer-linear-static-adapter`; see `ELMER_ADAPTER.md`. The user has now run its production named-face benchmark locally at three mesh resolutions; all cases completed with displacement/stress results and force imbalance below 0.5 N. This validates the adapter path for the documented axial-bar case only. It is not yet integrated into the Streamlit application. CalculiX remains the default/reference backend, and the existing BESO workflow remains unchanged.

## 9. Reference documentation

- Elmer official repository: https://github.com/ElmerCSC/elmerfem
- Elmer Solver Manual: https://ftp.csc.fi/index/elmer/doc/ElmerSolverManual.pdf
- Elmer Models Manual, linear elasticity: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerModelsManual.pdf
- ElmerGrid Manual: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerGridManual.pdf
- Elmer official Gmsh-to-Elmer tutorial: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerTutorials.pdf
- Code_Aster official product capability overview: https://code-aster.org/en/product/main

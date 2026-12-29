# SHIV ENGINE — Controlled Solver Comparison Benchmark

**Status:** Specification and CalculiX runner implemented; local solver execution pending  
**Branch:** `feat/shiv-engine-autonomous-optimisation`  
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

## 6. Initial acceptance criteria

These are diagnostic thresholds to be reviewed after the first CalculiX baseline; they are not certification limits.

- The solver must complete successfully and produce a readable displacement field.
- The loaded-face mean axial displacement must be within 5% of the analytical 0.01 mm value on the fine mesh.
- The displacement error should decrease or stabilise under refinement; unexpected non-monotonic behaviour must be investigated rather than hidden.
- The central-gauge mean axial stress should be within 5% of 10 MPa on the fine mesh, with the exact stress measure and extraction convention stated.
- Where reactions can be extracted reliably, the global X-force imbalance should be below 0.5% of the 1,000 N applied resultant.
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

## 8. Current decision

Use this axial-bar benchmark as the first cross-solver case. Keep the existing cantilever beam-search script as the autonomous optimisation demonstrator; do not silently repurpose its nodal end-load case as the cross-solver benchmark.

CalculiX remains the reference backend. Elmer is the first additional backend under evaluation because its official documentation describes a linear-elastic StressSolver and an ElmerGrid path for importing Gmsh meshes. Code_Aster remains a later candidate; MFEM remains deferred.

No production solver adapter, generic solver abstraction, or change to BESO is authorised by this benchmark specification alone.

## 9. Reference documentation

- Elmer official repository: https://github.com/ElmerCSC/elmerfem
- Elmer Solver Manual: https://ftp.csc.fi/index/elmer/doc/ElmerSolverManual.pdf
- Elmer Models Manual, linear elasticity: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerModelsManual.pdf
- ElmerGrid Manual: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerGridManual.pdf
- Elmer official Gmsh-to-Elmer tutorial: https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerTutorials.pdf
- Code_Aster official product capability overview: https://code-aster.org/en/product/main

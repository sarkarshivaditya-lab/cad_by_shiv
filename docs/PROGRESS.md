# Project Progress Log

Last updated: 2026-12-26
Branch: `main`
Merged implementation: [PR #3](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/3)

## Current state

The automated cantilever mesh-convergence benchmark has completed successfully on the development machine using CalculiX 2.23.

Benchmark setup:
- Geometry: 100 × 10 × 10 mm rectangular cantilever.
- Material: generic illustrative structural steel; Young's modulus 200,000 MPa and Poisson's ratio 0.30.
- Load: 1 N downward.
- Element formulation: linear tetrahedral C3D4.
- Units used in the report: mm, N, MPa.

## Latest benchmark results

Euler–Bernoulli analytical tip-displacement reference: **−0.00200000 mm**.

| Target mesh size (mm) | Nodes | Tetrahedra | Mean free-end Uz (mm) | Error vs. beam theory |
|---:|---:|---:|---:|---:|
| 3.0 | 695 | 2,106 | −0.00156113 | 21.94% |
| 2.0 | 1,688 | 6,070 | −0.00175596 | 12.20% |
| 1.0 | 9,570 | 43,398 | −0.00192954 | 3.52% |
| 0.75 | 20,605 | 99,889 | −0.00195917 | 2.04% |
| 0.5 | 61,832 | 325,099 | −0.00198192 | 0.90% |

The change in mean free-end displacement between the 0.75 mm and 0.5 mm cases is 1.15%.

### Outer-fibre bending stress comparison

FEA and beam-theory values were compared using the same section-band nodes. Relative errors for the 0.5 mm mesh:

| Section x (mm) | Relative error |
|---:|---:|
| 5 | 0.62% |
| 10 | 0.68% |
| 20 | 0.42% |
| 50 | 0.13% |

### Force equilibrium

All five mesh cases reported:
- Applied vertical load: −1.0 N.
- Fixed-end vertical reaction: +1.0 N.
- Vertical force imbalance: 0 N at the report's displayed precision.

## Interpretation and limitations

These results are encouraging evidence that this specific cantilever model converges toward its analytical displacement and bending-stress references as the mesh is refined. They are not evidence of general accuracy for arbitrary parts.

Current benchmark limitations:
- Linear elastic analysis only.
- First-order C3D4 tetrahedral elements.
- Nodal-extrapolated stress output.
- Axis-aligned cantilever geometry and loading assumptions.
- No validation of contact, plasticity, buckling, fatigue, or complex boundary conditions.
- This prototype is not certified engineering software and must not be used as the sole basis for safety-critical design decisions.

## Application/UI status

The recent work has focused on the solver pipeline, benchmark automation, and numerical checks. The new benchmark workflow is currently driven through scripts; it has **not yet been integrated into the application UI**. Do not expect new visible UI screens from this milestone.

## Next work session

1. Run the mesh-quality unit tests and regenerate the benchmark meshes through the new quality gate; investigate any warnings or failures before accepting the thresholds.
2. Make the package importable in the active virtual environment so plain `pytest -q` works without a temporary `PYTHONPATH` override.
3. Add mesh-quality and element-distortion checks with explicit thresholds and tests.
4. Review benchmark assumptions and validation evidence before broadening accuracy claims.
5. After solver and mesh validation, plan application integration: STEP import, material selection, loads and constraints, mesh inspection, solver execution, displacement and von Mises stress visualisation, reaction reporting, and an analysis report.

## Reproduction commands

Run from the repository root with the project virtual environment active:

```bash
python scripts/create_benchmark_beam.py
python scripts/run_cantilever_benchmark.py
python scripts/benchmark_report.py
```

The geometry-generation command is included for reproducibility; it need not be rerun if the benchmark STEP file already exists and is correct.


## Surface-pressure benchmark runner added

A reproducible solver-backed benchmark runner is now available at
`scripts/run_pressure_benchmark.py`. It reuses the 0.75 mm cantilever mesh,
applies 0.0001 MPa inward pressure to the top z-max exterior facets, and checks:

- The selected triangular surface area and integrated pressure resultant.
- The expected 0.1 N downward global-Z load for the 100 × 10 × 10 mm beam.
- Presence of finite, nonzero CalculiX nodal displacement results.
- The reported support reaction after accounting for the independently
  reconstructed pressure load on constrained support nodes.
- Global force equilibrium within the script's numerical tolerance.

The script has now been executed locally against CalculiX. The selected
pressure area was 1,000 mm², the integrated load was −0.1 N, and the
reconciled support reaction was +0.099999999369 N. The vertical force
imbalance was −6.306 × 10⁻¹⁰ N; maximum displacement was
7.37125644 × 10⁻⁵ mm. The solver-backed pressure benchmark passed.


## Uniaxial-compression benchmark runner added

A second solver-backed validation case is available at
`scripts/run_compression_benchmark.py`. It generates a 20 × 20 × 80 mm
solid block, meshes it with 3 mm target C3D4 elements, fixes the bottom face,
and applies 1 MPa inward pressure to the top face. The analytical references
are 0.0004 mm axial shortening and −1 MPa axial stress in the interior. The
local CalculiX run passed: 0.989% axial-displacement error, 0.084% interior
axial-stress error, and zero displayed vertical reaction imbalance.


## P2: pressure mesh convergence and direction validation

Added `scripts/run_pressure_convergence.py` to extend the pressure checks
beyond the single 0.75 mm case. It runs the 100 x 10 x 10 mm cantilever
under 0.0001 MPa pressure on the z-max face at 3, 2, 1, 0.75 and 0.5 mm
target mesh sizes. Each case checks:

- The selected exterior surface area and integrated pressure resultant.
- The sign and magnitude of mean free-end displacement against the
  Euler-Bernoulli uniformly distributed-load reference.
- The support reaction after accounting for pressure loads on constrained
  support nodes, with a 1e-6 N force-imbalance limit.
- The displacement change between the two finest meshes, with a provisional
  10% acceptance threshold.

A mirrored 1 mm case applies the same positive pressure to the z-min face
and verifies that inward pressure reverses the free-end displacement sign.
The runner was executed locally against CalculiX and **P2 passed**. Results:

| Target mesh (mm) | Nodes | Tetrahedra | Mean free-end Uz (mm) | Error vs. beam theory |
|---:|---:|---:|---:|---:|
| 3.00 | 695 | 2,106 | −5.90042742e−05 | 21.328% |
| 2.00 | 1,688 | 6,070 | −6.59318795e−05 | 12.091% |
| 1.00 | 9,570 | 43,398 | −7.24265434e−05 | 3.431% |
| 0.75 | 20,605 | 99,889 | −7.35486136e−05 | 1.935% |
| 0.50 | 61,832 | 325,099 | −7.44119035e−05 | 0.784% |

The analytical displacement magnitude is 7.5e−05 mm. Error decreases monotonically
with refinement; the change between the two finest meshes is 1.160%, below the
10% threshold. All five meshes selected exactly 1,000 mm² and integrated to
−0.1 N. Reconciled force-imbalance magnitudes were between 2.10e−10 N and
2.28e−09 N (all below the 1e−6 N limit).

The mirrored 1 mm z-min case produced +0.1 N applied Fz and +7.2426549e−05 mm
mean free-end Uz, confirming the expected direction reversal; force imbalance
was 5.182e−10 N. The finest-mesh analytical error was 0.784%, below the
provisional 5% limit. **P2 passed all scripted checks.** These results validate
this benchmark setup only, not arbitrary geometry or loading.

Reproduction:

```bash
PYTHONPATH=. python scripts/run_pressure_convergence.py
```



## Mesh-quality validation gate — locally verified

Added `cadshiv/mesh_quality.py` and integrated the assessment into
`mesh_step`. Generated C3D4 meshes are checked before being accepted by the
meshing pipeline.

The assessment reports:
- Near-zero-volume (degenerate) tetrahedra, using a scale-relative volume
  tolerance of 1e-14 times the mesh bounding-box diagonal cubed.
- Negative signed-volume tetrahedra, interpreted as inverted connectivity
  under the Gmsh/meshio C3D4 node-order convention.
- Per-element mean-ratio quality, where 1 is an ideal regular tetrahedron
  and values approach 0 for degenerate or highly distorted elements.
- Minimum and mean quality, plus counts below warning and failure thresholds.

Current policy:
- Mean-ratio quality below 0.05: warning.
- Mean-ratio quality below 0.01: fail.
- Any degenerate or inverted element: fail.
- Invalid coordinates or connectivity: fail immediately.

### Local verification

The pressure-convergence and compression benchmarks were rerun locally
through the updated mesh pipeline and CalculiX. All six generated meshes
reported `pass`, with no element below the warning threshold and no
degenerate or inverted tetrahedra.

| Benchmark mesh | Nodes | Tetrahedra | Minimum quality | Mean quality | Below 0.05 | Degenerate / inverted |
|---|---:|---:|---:|---:|---:|---:|
| Pressure 3.00 mm | 695 | 2,106 | 0.39841 | 0.79951 | 0 | 0 / 0 |
| Pressure 2.00 mm | 1,688 | 6,070 | 0.38797 | 0.80819 | 0 | 0 / 0 |
| Pressure 1.00 mm | 9,570 | 43,398 | 0.32243 | 0.80605 | 0 | 0 / 0 |
| Pressure 0.75 mm | 20,605 | 99,889 | 0.38086 | 0.80910 | 0 | 0 / 0 |
| Pressure 0.50 mm | 61,832 | 325,099 | 0.36324 | 0.81069 | 0 | 0 / 0 |
| Compression 3.00 mm | 1,429 | 5,477 | 0.39188 | 0.80638 | 0 | 0 / 0 |

The lowest observed element quality was 0.32243, comfortably above the
0.05 warning threshold. The mean quality across these meshes was consistently
around 0.80. This provides empirical support for retaining the current
0.05 warning and 0.01 failure thresholds for this Gmsh-generated C3D4
benchmark family; it does not establish universal thresholds for arbitrary
meshes or geometries.

The regression suite also passed **60/60 tests** after the gate was integrated.
The pressure-convergence and compression solver benchmarks passed all their
existing displacement, stress, load-direction, and equilibrium checks.

The gate supports first-order C3D4 tetrahedra only. It does not assess
curvature approximation, mesh density, element-size transitions, or solution
accuracy. These quality checks are diagnostic safeguards, not engineering
certification.

Reproduction:

```bash
PYTHONPATH=. pytest -q
PYTHONPATH=. python scripts/run_pressure_convergence.py
PYTHONPATH=. python scripts/run_compression_benchmark.py
```


## CAD face identity and selection — implementation branch

The CAD-face identity milestone is implemented on `feat/cad-face-identity`.
The implementation uses Gmsh/OpenCASCADE surface entities already present in
the STEP import pipeline; it does not transplant FreeCAD's application-level
C++ topological naming subsystem.

The mesher now records, for every dimension-2 CAD entity:
- Gmsh entity tag and surface type.
- Surface area, centre of mass, bounding box and adjacent volume tags.
- A geometry fingerprint and deterministic face ID for the unchanged STEP
  file/import.
- SHA-256 hashes for the source STEP and generated mesh.

A `.faces.json` sidecar is written next to each generated mesh. The mesher
checks that every imported CAD face has surface triangles and that the
Gmsh geometric entity tags survive the MSH 2.2 to meshio round trip.
The exporter adds `NamedSurfacePressure`, which resolves face IDs through
the sidecar and maps the tagged surface triangles to exterior C3D4 facets.
Existing coordinate-extreme `SurfacePressure` calls remain supported.

A reconciliation helper carries IDs across re-import only when the geometry
fingerprint has exactly one match in both manifests. Duplicate or missing
fingerprints remain explicitly ambiguous/unmatched. This is geometric
matching, not guaranteed persistent topology: arbitrary CAD edits, splits,
merges, or changed parameterization may invalidate correspondence. Full
history-aware topological naming would require CAD modeling operations to
provide evolution information, such as through an OCAF-based modeling
workflow.

Tests have been added for face metadata, geometric-tag preservation,
deterministic IDs on unchanged STEP input, unique/ambiguous reconciliation,
and pressure export by CAD face ID. The GitHub Actions run is the required
execution gate for these new tests; local Gmsh/CalculiX execution was not
available in this remote editing session. Do not mark solver-backed validation
as passed until the workflow or a local run confirms it.


## CAD face identity milestone merged

The CAD face identity implementation and the preceding structural FEA
milestones have been merged into `main` through PR #3. The merged code adds
STEP face metadata, deterministic IDs for unchanged input, geometry
fingerprints, mesh-hash provenance, unique-match reconciliation, named
CAD-face pressure export and a Streamlit face inventory.

The implementation deliberately does not claim full persistent topological
naming after arbitrary CAD edits. Fingerprint reconciliation is only accepted
when the match is unique; split/merge/history changes require a future
history-aware CAD modeling layer.

The repository includes a GitHub Actions Python regression workflow. The
first CI attempt exposed a missing system GLU library in the runner; the
workflow was updated to install `libglu1-mesa`. The next run exposed a
reconciliation implementation bug, which was corrected by applying matched
IDs to the returned manifest copies rather than the input dictionary. The
latest run completed successfully: all 66 regression tests passed, including
the Gmsh/meshio geometric-tag round trip and named CAD-face pressure deck
export.

The CI suite does not run CalculiX solver benchmarks. The previously recorded
coordinate-pressure, compression and mesh-convergence solver results remain
valid for their original cases, but the new named-face pressure path has only
been verified through mesh mapping and input-deck generation so far. Run a
solver-backed named-face case locally before relying on that load path for
engineering work.



## Multi-face named CAD pressure assignment — implementation in progress

The exporter already accepted multiple face IDs in a single `NamedSurfacePressure`;
this milestone hardens that path and adds explicit coverage rather than introducing
a second overlapping API.

Changes on `feat/multi-face-pressure-validation`:
- Validate that face selections are non-empty tuples of non-empty string IDs.
- Reject duplicate IDs within one selection.
- Reject repeated element-face assignments across separate pressure definitions,
  preventing ambiguous or accidental duplicate `*DLOAD` cards.
- Add regression tests for selecting two distinct CAD faces, duplicate IDs,
  and overlapping pressure assignments.
- Add `scripts/run_multi_face_pressure_benchmark.py`, which applies 1 MPa
  inward pressure to the top and +X faces of a 20 × 20 × 80 mm block. The
  benchmark integrates each face's area and vector pressure resultant, checks
  displacement directions, and reconciles the 3D support reaction including
  pressure loads on constrained support nodes.

At the time this implementation was first recorded, the multi-face solver
benchmark had not yet been run locally. The validation result is now recorded
below. GitHub Actions covers the Python regression suite, but does not install
or execute CalculiX.

Reproduction:

```bash
PYTHONPATH=. python scripts/run_multi_face_pressure_benchmark.py
```


### Multi-face benchmark correction

The first local execution exposed an incorrect benchmark expectation: the +X face
is 20 × 80 = 1,600 mm², not 400 mm². The expected pressure resultant is therefore
(-1,600, 0, -400) N at 1 MPa. The benchmark now checks each face against its own
analytical area and adds an X-min restraint alongside the Z-min restraint.

Because coordinate-extreme support faces can intersect, the exporter now builds
one unique union support set for the CalculiX boundary and reaction-total output.
This avoids double-counting shared edge/corner nodes in reaction totals. The
reported support-node count is also unique. A regression test covers intersecting
support faces.

### Multi-face solver validation — locally passed

The corrected multi-face benchmark was executed locally with CalculiX 2.23
after the merged-support reaction-output fix and load-scaled equilibrium
tolerance update. The intersecting-support regression test also passed.

Benchmark setup and results:
- Geometry: 20 × 20 × 80 mm rectangular block.
- Mesh: 1,429 nodes and 5,477 C3D4 tetrahedra at 3 mm target size.
- Mesh quality: pass; minimum mean-ratio quality 0.39188 and mean 0.80638.
- Selected CAD faces: top (400 mm²) and +X (1,600 mm²).
- Applied pressure: 1 MPa inward on both selected faces.
- Exported surface facets: 558.
- Integrated pressure resultant: (−1,600, 0, −400) N.
- Constrained-node pressure contribution: (−23.015101986, 0,
  −24.013525861) N.
- Reconciled support reaction: (+1,600.000101986, 0,
  +400.000025861) N.
- Force residual: (+1.020e−04, +2.483e−13, +2.586e−05) N.
- Mean top-face displacement Uz: −6.66866081e−05 mm.
- Mean +X-face displacement Ux: −7.43067125e−05 mm.

The residual-force norm is approximately 1.05e−04 N and is within the
benchmark's load-scaled equilibrium tolerance. The runner passed its CAD-face
selection, per-face area, pressure-resultant, displacement-direction, and
3D force-equilibrium checks.

Reproduction:

```bash
python -m pytest -q tests/test_inp.py::test_intersecting_support_faces_use_one_unique_reaction_set
PYTHONPATH=. python scripts/run_multi_face_pressure_benchmark.py
```

This is diagnostic validation of this benchmark configuration only; it is
not engineering certification or evidence of general accuracy for arbitrary
geometry, meshes, materials, or boundary conditions.


## Interactive CAD-face selection — implementation on `feat/interactive-cad-face-selection`

The Streamlit workflow now includes an interactive 3D face-selection view built
from the mesh's Gmsh geometric surface tags and the existing face manifest.

- Surface triangles are grouped by persistent manifest face ID.
- Face-centre markers support Plotly lasso/box point selection; a multi-select
  list provides precise selection and refinement.
- Selected faces are highlighted and their IDs and combined CAD area are shown.
- A pressure input previews the existing `NamedSurfacePressure` API call.
- Mesh points, face triangles and manifest data are retained in Streamlit session
  state so selection reruns do not depend on a temporary mesh directory.
- Added unit tests for tag-to-face mapping, missing surface triangles and
  selection-event parsing.

This milestone is a selection and load-definition UI only. It does not yet
provide interactive support selection, full load-case validation, solver
execution or result visualization. Plotly selection is performed on face-centre
markers, not direct triangle-surface picking. The workflow remains diagnostic
and is not engineering certification.

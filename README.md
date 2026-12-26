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
General result-to-mesh mapping by explicit solver node/element IDs, interactive CAD-face picking, moment-equilibrium reporting, richer load/support coordinate systems, and broader independent validation remain incomplete. Current C3D4 mesh generation, CalculiX deck export, coordinate-selected supports/loads, coordinate-plane pressure, named CAD-face pressure and the documented benchmark cases are implemented. They remain diagnostic capabilities, not general engineering validation. Topology optimization and fatigue are future milestones, not current capabilities.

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

## Cantilever mesh-convergence benchmark

From the repository root, generate the reference STEP beam and run the full
mesh/export/solve sequence:

```bash
python scripts/create_benchmark_beam.py
python scripts/run_cantilever_benchmark.py
python scripts/benchmark_report.py
```

The runner uses 3, 2, 1, 0.75 and 0.5 mm target mesh sizes, a 1 N downward
free-end nodal load, a fully fixed x-min face, and the illustrative generic
structural-steel material in `config/materials.json`. Meshes, input decks and
CalculiX outputs are retained under `runs/`. The 0.5 mm case may require
substantially more memory and solver time than the coarser cases.

The report compares mean free-end displacement and sampled outer-fibre stress
against Euler-Bernoulli beam theory and prints the support-force balance. This
is a diagnostic benchmark for this geometry and loading only; it does not
validate arbitrary parts, boundary conditions or material models.

## Units and materials
Intended convention: N, mm, MPa. STEP unit metadata must be checked; this starter does not automatically normalize all CAD units. Values in `config/materials.json` are illustrative references, not certified allowables.

## Reaction-force accounting
A pressure or nodal load can include nodes that also belong to a fully constrained support. In the pressure benchmark on `feat/surface-pressure-loads`, CalculiX's `*NODE PRINT, TOTALS=ONLY` support total did not include the applied-load contribution at the shared constrained edge nodes. The measured difference matched that edge's equivalent nodal load (0.000302569369 N in the 0.1 N benchmark).

The helper `cadshiv.results.reconcile_support_reaction` performs the corresponding vector accounting: complete support reaction = reported support RF minus applied load on constrained nodes. Supply the constrained-node load vector independently; the helper does not infer it from a pressure definition or FRD file, and it does not validate equilibrium or the FE solution. Do not apply this adjustment blindly to other CalculiX versions, output modes, element types or load cases. Verify the reaction balance for each benchmark.

## CAD model licensing
No third-party model is included. Record title, source, author, license/version, retrieval date and attribution requirements in `assets/SOURCES.md`. Public availability does not imply public-domain rights.

## Limitations
Initial target is linear static, small-displacement, isotropic elasticity. No contact, bolt preload, plasticity, fatigue, fracture, crash, thermal or vibration analysis. Fixed constraints and sharp corners can create stress singularities. A yield-strength/peak-stress ratio is not design approval. Never use this prototype to certify safety-critical automotive components.

Source code MIT licensed; third-party assets and dependencies retain their own licenses.


## Surface-pressure solver benchmark

After the cantilever mesh has been generated, run the pressure-load benchmark:

```bash
python scripts/run_pressure_benchmark.py
```

This reuses `runs/benchmark_075mm.msh`, applies 0.0001 MPa inward pressure
to the top z-max surface, and checks the integrated 0.1 N resultant, finite
nonzero displacement output, constrained-node reaction accounting, and
reconciled force equilibrium. The runner retains its CalculiX input and output
files under `runs/`. It is a diagnostic check for this specific model and
must be executed locally with a compatible `ccx` binary before its results
are treated as verified.


## Uniaxial-compression benchmark

Run the independent compression validation case with:

```bash
python scripts/run_compression_benchmark.py
```

The runner creates a 20 × 20 × 80 mm block, generates a 3 mm target C3D4
mesh, fixes the bottom face and applies 1 MPa inward pressure to the top.
It compares the mean top-face axial displacement with the 0.0004 mm
uniaxial-elastic reference, samples interior SZZ against −1 MPa, and checks
the bottom reaction against the 400 N applied resultant. The first local CalculiX run passed: 0.989% axial-displacement error,
0.084% interior axial-stress error, and zero displayed vertical reaction
imbalance. This is a diagnostic benchmark, not engineering certification.


## Surface-pressure mesh-convergence and direction benchmark

After generating the cantilever STEP model, run:

```bash
PYTHONPATH=. python scripts/run_pressure_convergence.py
```

The runner solves the 100 x 10 x 10 mm cantilever with the same uniform
pressure across 3, 2, 1, 0.75 and 0.5 mm target C3D4 meshes. It checks the
triangulated pressure area and integrated resultant, free-end displacement
against the Euler-Bernoulli uniformly distributed-load reference, and
reconciled support-force equilibrium. It then applies pressure to the
opposite z-min face on the 1 mm mesh and verifies that the free-end
displacement reverses sign. The runner retains each mesh, CalculiX deck and
solver output under `runs/`. The local CalculiX run passed: displacement error
reduced from 21.328% at 3 mm to 0.784% at 0.5 mm, with 1.160% change between
the two finest meshes. All cases integrated to −0.1 N over 1,000 mm² and
passed the 1e−6 N force-equilibrium limit. The mirrored z-min case reversed
the displacement sign as expected and also passed equilibrium. This remains
a diagnostic benchmark, not engineering certification.


## Tetrahedral mesh-quality checks

The meshing pipeline now assesses generated linear C3D4 tetrahedra before
accepting them. It detects near-zero-volume and negative-orientation elements
and reports the scale-independent mean-ratio shape quality (1 is a regular
tetrahedron). The initial policy warns below 0.05 and rejects below 0.01;
any degenerate or inverted element is rejected. These are explicit initial
guardrails, not universal engineering acceptance limits. Run the regression
suite and regenerate benchmark meshes to verify the gate on the target
Gmsh/meshio versions. This check does not replace mesh-convergence or
engineering validation.


## CAD face identity and named pressure loads

Each STEP-to-mesh run writes a `.faces.json` sidecar next to the generated
`.msh` file. It records the source STEP hash, mesh hash, Gmsh surface entity
tags, surface type, area, centre of mass, bounds, adjacent volumes, geometry
fingerprint and deterministic face ID. The mesher verifies that surface
triangles retain their Gmsh geometric entity tags through the MSH 2.2 and
meshio pipeline.

The exporter accepts either the existing coordinate-based pressure definition
or a CAD-face reference:

```python
from cadshiv.inp import NamedSurfacePressure

pressures = [
    NamedSurfacePressure(
        face_ids=("paste-face-id-from-the-manifest",),
        pressure_mpa=0.1,
    )
]
```

Use `cadshiv.faces.load_face_manifest(mesh_path.with_suffix(".faces.json"))`
to inspect available faces. A named pressure is rejected if the manifest is
missing, its mesh hash is stale, the face ID is unknown, or its triangles do
not map to exterior C3D4 facets.

IDs are deterministic for an unchanged STEP file and Gmsh import. The
reconciliation helper can carry IDs across re-import only for unique geometry
fingerprints. It deliberately marks duplicate matches ambiguous. This does
not guarantee identity after arbitrary CAD edits, topology splits/merges or
feature-history changes. STEP files do not generally provide the operation
history needed for FreeCAD/OCAF-style topological evolution tracking. The
current implementation uses Gmsh/OpenCASCADE metadata and does not embed
FreeCAD or copy its application-level implementation.

The Streamlit workflow now displays the triangulated CAD surface by named face.
Select face-centre markers with a lasso or box in the 3D Plotly view, or refine
the selection with the face list. The selected IDs can be previewed as an
existing `NamedSurfacePressure` definition. The view uses the Gmsh geometric
tags retained in the mesh and the face manifest; it does not infer topology
from display geometry. Interactive support selection, complete load-case setup,
solver execution and result visualization in this workflow remain future work.
History-aware topological naming also remains future work.

## Named CAD-face fixed supports

The CalculiX exporter accepts `NamedFixedSupport` alongside the existing
coordinate-extreme `FixedSupport`. It resolves persistent CAD face IDs through
the mesh `.faces.json` sidecar and constrains every node belonging to the
selected exterior C3D4 surface facets:

```python
from cadshiv.inp import NamedFixedSupport, NamedSurfacePressure, export_calculix_inp

supports = [NamedFixedSupport(face_ids=("paste-support-face-id",))]
pressures = [NamedSurfacePressure(face_ids=("paste-pressure-face-id",), pressure_mpa=0.1)]
export_calculix_inp(
    "component.msh",
    "component.inp",
    material,
    supports=supports,
    pressures=pressures,
)
```

Named supports reject missing, stale, unknown, duplicate or non-exterior face
references. Existing checks reject support/load node overlap and pressure faces
that are fully constrained by a support. Multiple intersecting supports are
combined into one union node set for unambiguous total reaction output. The
Streamlit face workflow exposes a separate CAD-face selector for fixed
supports. The interface currently previews the support definition; solver
deck generation and result visualization remain separate workflow steps.

## Named CAD-face mesh-convergence study

Run a repeatable mesh-refinement study on a user-supplied STEP component and
the same named support/pressure CAD faces at every resolution:

```bash
python scripts/run_named_face_convergence.py path/to/component.step \
  --support-face SUPPORT_FACE_ID \
  --pressure-face PRESSURE_FACE_ID \
  --pressure-mpa 0.1 \
  --sizes 3,2,1,0.75,0.5 \
  --output runs/component-convergence
```

Repeat `--support-face` or `--pressure-face` for multiple faces. The IDs
must be taken from the face manifest generated for the same STEP geometry.
The runner remeshes and solves each case, retaining each mesh, face manifest,
CalculiX deck and solver outputs. It writes `convergence.csv` and
`convergence.json` with mesh counts and quality, pressure area/resultant,
reaction balance, maximum displacement, maximum von Mises stress and the
95th/99th percentile of the parsed nodal von Mises field, plus successive
refinement changes.

Compare the final two or three refinements. Peak stress can increase without
bound near sharp corners, idealized fixed edges and load discontinuities;
percentile stress is a complementary distribution summary, not a replacement
for mesh-aware stress linearization or singularity assessment. The runner
does not infer units from STEP metadata. Confirm the model uses the intended
N, mm, MPa convention, verify material properties and boundary conditions,
and inspect the deformed shape and stress field before drawing conclusions.
Force equilibrium is necessary but does not prove that the model is correct.
This study is numerical verification only, not design certification.


### Stress localization and resumable convergence output

The convergence runner accepts `--solver-timeout SECONDS` (default 900) and
checkpoints `convergence.csv` and `convergence.json` after every completed
mesh. If a later solve times out, completed cases remain recorded. Each case
also exports `stress_hotspots.csv` with the highest-stress nodal coordinates,
the peak location and stress outside a 1-model-unit neighbourhood around that
case's peak.

To localize stress using already-completed meshes without rerunning CalculiX:

```bash
python scripts/analyze_stress_hotspots.py runs/component-convergence
```

This writes `stress_localization.csv` and one `stress_hotspots.csv` per mesh,
including peak coordinates, p95/p99 stress, stress outside the selected peak
neighbourhood and peak-location shifts relative to the finest completed mesh.
The default exclusion radius is 1 model unit and can be changed with
`--exclude-radius`. These are nodal-field diagnostics; the exclusion radius
is a user-selected comparison aid, not a standardized stress acceptance
criterion.


### CAD-feature proximity and local stress neighbourhood

Map the highest-stress nodes from completed convergence cases back to the
original STEP topology:

```bash
python scripts/analyze_cad_feature_proximity.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-convergence-075
```

The STEP file must be the exact source used to create the meshes; the tool
checks its SHA-256 against each face manifest and stops on a mismatch. It
writes `cad_feature_proximity.csv` with each hotspot's nearest CAD face
(identity, surface type and distance), edge and vertex, and
`stress_neighbourhoods.csv` with stress statistics in concentric distance
shells around each mesh's own peak. CAD edge and vertex tags are meaningful
within this exact STEP import; they are not persistent identifiers across
arbitrary CAD edits. The stress values remain nodal FRD values, and the
distance shells use model units.


The same diagnostic can identify whether the peak edge is incident to the
named support or pressure faces and export nearby C3D4 connectivity:

```bash
python scripts/analyze_cad_feature_proximity.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-convergence-075 \
  --support-face ae5fc9a1bcb565a627b6bc484dc82c4b \
  --pressure-face 90c141ee94932b0c4e77c80f8d2ec680
```

This additionally writes `hotspot_local_tetrahedra.csv`. The file includes
all tetrahedra containing the peak node plus tetrahedra whose centroids fall
within the configured local radius. The proximity report lists all CAD faces
incident to the nearest edge and flags intersections with the selected
support and pressure faces. Edge/vertex tags are specific to the unchanged
STEP import.


### Interactive bracket hotspot inspection

After running the CAD feature proximity diagnostic, generate a self-contained
interactive HTML view of the bracket surface, named pressure/support faces,
hotspot-adjacent faces, CAD edges 12/55/63, and peak-stress markers from each
convergence mesh:

```bash
python scripts/visualize_bracket_hotspots.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-convergence-075 \
  --support-face ae5fc9a1bcb565a627b6bc484dc82c4b \
  --pressure-face 90c141ee94932b0c4e77c80f8d2ec680
```

Open `runs/bracket-convergence-075/bracket_hotspot_inspection.html` in a
browser. The view uses the selected case's surface mesh; peak markers are read
from all cases in `cad_feature_proximity.csv`. CAD edge tags are specific to
the unchanged source STEP import.



### Local stress-coloured hotspot inspection

After completing the convergence and CAD-feature proximity analyses, generate
two local volumetric inspection views around the pressure-edge and lower
cylindrical-transition hotspots:

```bash
python scripts/visualize_local_hotspots.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-convergence-075
```

This writes `edge12_pressure_transition.html` and
`edge63_lower_cylindrical_transition.html`. Each view clips the C3D4 mesh
to a configurable radius around the corresponding CAD edge, displays the
boundary skin of the selected tetrahedra coloured by nodal von Mises stress,
overlays the CAD edge, and marks the highest-stress node in that local region
for each completed mesh. Use `--radius` to change the local region size.

These are visualization diagnostics. The displayed stress is extrapolated
nodal FRD stress, the selected tetrahedra are chosen by centroid distance,
and overlapping mesh resolutions are not a substitute for element-level
stress recovery, a convergence study, or engineering interpretation.


### Targeted CAD-edge refinement

For a local convergence study around the lower cylindrical transition (CAD edge 63),
use a Gmsh Distance/Threshold background field rather than refining the entire
bracket uniformly:

```bash
python scripts/run_local_edge_refinement.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  --support-face ae5fc9a1bcb565a627b6bc484dc82c4b \
  --pressure-face 90c141ee94932b0c4e77c80f8d2ec680 \
  --pressure-mpa 100 \
  --edge 63 \
  --global-size 2 \
  --local-sizes 0.75,0.5,0.35 \
  --radius 4 \
  --output runs/bracket-edge63-refinement
```

The script keeps a 2-unit background mesh away from the selected edge and
progressively reduces the target size near edge 63. It writes a CSV and JSON
checkpoint after each successful solve. The 0.75-unit local case provides a
useful baseline against the previous uniform 0.75-unit mesh, but the meshes
are not identical, so compare global displacement, load/reaction balance,
quality and local stress distributions rather than treating this as a
one-variable exact comparison.

The edge tag is tied to the unchanged STEP import topology. The current command
assumes edge 63 is the lower cylindrical transition in the bracket STEP.


### CAD edge tangent-continuity diagnostic

Before interpreting a localized stress peak as a geometric singularity, inspect the
tangent-plane relationship of the two CAD faces meeting at the edge. For the
bracket model:

```bash
python scripts/analyze_cad_edge_continuity.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  --edge 63 --edge 12 --edge 55 \
  --samples 41 \
  --output runs/bracket-edge63-refinement-v3/cad_edge_continuity.csv
```

The report samples the edge interior and measures the angle between adjacent
surface normals. It uses the absolute normal dot product, so the result measures
the angle between tangent planes and is independent of face-normal orientation.
A near-zero angle indicates tangent planes that agree within the stated
tolerance; a larger angle indicates a tangent discontinuity or sharp junction.
This does not assess curvature continuity (G1/G2), edge blending radius,
manufacturing intent, or whether a stress field is mathematically singular.
Inspect the actual CAD geometry and section views before drawing those conclusions.

The current production solver/export path is C3D4-only. Second-order C3D10
support is an investigation item and must not be assumed from a successful
second-order Gmsh mesh alone. It requires verified node ordering, quadratic
surface-pressure facet mapping, support-node mapping, solver compatibility,
and a solver-backed benchmark before it can be used for bracket comparisons.


### Exploratory quadratic tetrahedral mesh (C3D10)

The mesh generator can now create a second-order tetrahedral mesh for inspection.
This is deliberately separate from the production solver workflow: the CalculiX
deck exporter, named-face pressure mapping, and force-equilibrium accounting
remain C3D4-only until quadratic face ordering and reaction accounting are
validated against a solver-backed benchmark.

Generate a locally refined C3D10 mesh around bracket edge 63:

```bash
python scripts/generate_quadratic_mesh.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-edge63-c3d10/component.msh \
  --element-size 2.0 \
  --refine-edge 63 \
  --refinement-size 0.35 \
  --refinement-radius 4.0
```

The command writes a Gmsh MSH file and CAD-face manifest and reports element
block counts. Its current quality gate evaluates the four corner nodes of each
C3D10 tetrahedron using the linear mean-ratio metric. It does **not** check
curved-element Jacobians at integration points, and the resulting mesh must
not be passed to `export_calculix_inp` or the existing static-analysis workflow.

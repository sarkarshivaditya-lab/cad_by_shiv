# Development roadmap

## Milestone 1 — Static structural FEA

- [x] Project scaffold and material validation
- [x] Gmsh STEP inspection and linear tetrahedral meshing
- [x] CalculiX executable discovery and runner
- [x] Analytical cantilever deflection and bending-stress references
- [x] Linear tetrahedral Gmsh-to-CalculiX C3D4 export
- [x] Cantilever benchmark boundary-condition and load-set generation
- [x] FRD fixed-width displacement and stress parser
- [~] Result-to-mesh mapping: verified for the current exporter's sequential node numbering; general ID-based mapping still needed
- [x] Cantilever displacement comparison at four mesh sizes
- [x] Cantilever support reaction balance at 1 mm and 0.75 mm
- [~] Stress comparison at four mesh sizes using extrapolated nodal SXX; integration-point stress convergence still needed
- [x] End-to-end run verified on Apple Silicon with CalculiX 2.23
- [x] Cantilever and pressure mesh-convergence assessments with documented benchmark-specific stopping checks
- [~] Independent compression benchmark and force equilibrium checks completed; broader cases and moment equilibrium remain

**Current cantilever benchmark (100 × 10 × 10 mm, generic steel, 1 N downward end-face load):**

| Mesh size | Nodes | Mean free-end Uz (mm) | Error vs Euler–Bernoulli |
|---:|---:|---:|---:|
| 3 mm | 695 | -0.00156113 | 21.94% |
| 2 mm | 1,688 | -0.00175596 | 12.20% |
| 1 mm | 9,570 | -0.00192954 | 3.52% |
| 0.75 mm | 20,605 | -0.00195917 | 2.04% |

- Euler–Bernoulli tip-deflection reference: -0.00200000 mm.
- Mean free-end displacement changed by approximately 1.51% between the 1 mm and 0.75 mm meshes. This meets the project's provisional 2% displacement-change target for this benchmark only; it is not a general convergence standard.
- At 0.75 mm, outer-fibre longitudinal stress sample errors at x = 5, 10, 20 and 50 mm are approximately 0.29%, 0.60%, 0.12% and 1.59%, respectively. These are extrapolated nodal SXX values, not raw integration-point stresses.
- Fixed-end reaction at 1 mm and 0.75 mm is approximately (0, 0, +1) N, balancing the applied -1 N Z load to displayed precision.
- These are prototype benchmark observations, not proof of general solver accuracy or engineering validation.

## Milestone 2 — Results and reproducibility

- [ ] Robust result-to-mesh mapping using explicit node IDs and supported result locations
- [ ] Stress and displacement contour mapping with documented extrapolation/averaging
- [ ] Persist units, model hash, material, loads, mesh settings, solver version and run metadata
- [ ] Streamlit results panel and reproducible PDF report
- [ ] Unit and input validation across the full STEP-to-results workflow

## Milestone 3 — General boundary conditions and loads

- [x] Coordinate-extreme face selection on X, Y and Z axes
- [x] Fully fixed support definitions
- [x] Total nodal force definitions with arbitrary 3D direction vectors
- [x] Validate invalid axes, positions, tolerances, zero directions and support/load overlap
- [ ] Add moment equilibrium verification and load-resultant reporting
- [x] Normalize negative signed-volume C3D4 connectivity before deck and pressure-face generation
- [x] Coordinate-plane pressure loads exported as CalculiX C3D4 face pressures and checked against solver force equilibrium
- [x] Enumerate STEP CAD faces and persist geometry fingerprints/face IDs alongside generated meshes
- [x] Preserve Gmsh geometric surface tags through MSH 2.2 and meshio for boundary-triangle mapping
- [x] Export uniform pressure to selected CAD face IDs using named C3D4 exterior facets
- [x] Apply one pressure definition to multiple named CAD faces and reject overlapping facet assignments
- [x] Reconcile unchanged face geometry across re-import only when fingerprint matching is unique; flag ambiguous matches
- [ ] Add interactive CAD-face picking and named face selection to the Streamlit workflow
- [ ] Add history-aware persistent topological naming through an OCAF-enabled modeling workflow
- [ ] Add an independent benchmark with different support/load conditions

Exporter validation now rejects non-finite material properties and non-finite mesh target sizes, normalizes inverted C3D4 connectivity before face numbering, and scales the degenerate-element threshold to each tetrahedron rather than the global model bounds. These checks do not replace a CalculiX mesh-quality check. Current generic BC support is deliberately limited: supports fully constrain all three translations; nodal forces are distributed equally across selected nodes; pressure is applied to exterior C3D4 facets whose three nodes lie on a coordinate-extreme plane. Pressure uses the material stress unit (MPa for mm geometry) and positive values act inward. Partial constraints, arbitrary CAD face identity, curved/non-planar pressure patches, and non-global coordinate systems are not supported.

## Milestone 4 — Topology optimization

- [ ] Validated compliance-minimization formulation
- [ ] Design domain, passive regions and volume constraint
- [ ] Minimum feature size and manufacturing constraints
- [ ] Re-mesh and re-run FEA on optimized geometry
- [ ] Independent engineering review

## Milestone 5 — Fatigue

- [ ] Traceable S-N or strain-life material data
- [ ] Realistic load spectra and mean-stress correction
- [ ] Solver integration and physical test correlation

No production approval, OEM certification, fatigue prediction or design release is currently supported.

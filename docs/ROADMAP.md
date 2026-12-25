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
- [~] Cantilever verification: displacement compared at four mesh sizes; reaction balance checked at 1 mm; longitudinal stress sampled at 3, 2 and 1 mm
- [x] End-to-end run verified on Apple Silicon with CalculiX 2.23
- [x] Three-mesh benchmark report executed locally; 18 automated tests passed before the latest report-script extension
- [x] Benchmark report extended to include 0.75 mm and the original 3 mm filename; local execution pending
- [ ] Check 0.75 mm reaction-force balance and longitudinal stress against beam theory
- [ ] Formal mesh-convergence assessment, including stress convergence and a documented stopping criterion
- [ ] Independent benchmark cases and additional equilibrium checks

**Current cantilever benchmark (100 × 10 × 10 mm, generic steel, 1 N downward end-face load):**

| Mesh size | Nodes | Mean free-end Uz (mm) | Error vs Euler–Bernoulli |
|---:|---:|---:|---:|
| 3 mm | 695 | -0.00156113 | 21.94% |
| 2 mm | 1,688 | -0.00175596 | 12.20% |
| 1 mm | 9,570 | -0.00192954 | 3.52% |
| 0.75 mm | 20,605 | -0.00195917 | 2.04% |

- Euler–Bernoulli tip-deflection reference: -0.00200000 mm.
- Mean free-end displacement changed by approximately 1.51% between the 1 mm and 0.75 mm meshes. This meets the project's provisional 2% displacement-change target for this benchmark only; it is not a general convergence standard.
- The 3, 2 and 1 mm outer-fibre longitudinal stress samples at x = 5, 10, 20 and 50 mm show improving agreement with beam theory; the 1 mm sample errors are approximately 2.1–3.7%.
- Fixed-end reaction at 1 mm: approximately (0, 0, +1) N, balancing the applied -1 N Z load. The 0.75 mm reaction has not yet been checked.
- Stress values are extrapolated nodal output, not raw integration-point values. Stress convergence at 0.75 mm remains unverified.
- These are prototype benchmark observations, not proof of general solver accuracy or engineering validation.

## Milestone 2 — Results and reproducibility

- [ ] Robust result-to-mesh mapping using explicit node IDs and supported result locations
- [ ] Stress and displacement contour mapping with documented extrapolation/averaging
- [ ] Persist units, model hash, material, loads, mesh settings, solver version and run metadata
- [ ] Streamlit results panel and reproducible PDF report
- [ ] Unit and input validation across the full STEP-to-results workflow

## Milestone 3 — General boundary conditions and loads

- [ ] Replace axis-aligned cantilever assumptions with reusable geometric selection for supports and loads
- [ ] Define and validate coordinate systems and load directions
- [ ] Support clear load semantics (total force versus pressure/traction) and verify resultant forces and moments
- [ ] Add independent benchmark geometries before broadening supported workflows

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

# Development roadmap

## Milestone 1 — Static structural FEA

- [x] Project scaffold and material validation
- [x] Gmsh STEP inspection and linear tetrahedral meshing
- [x] CalculiX executable discovery and runner
- [x] Analytical cantilever deflection and bending-stress references
- [x] Linear tetrahedral Gmsh-to-CalculiX C3D4 export
- [x] Cantilever benchmark boundary-condition and load-set generation
- [x] FRD fixed-width displacement and stress parser
- [~] Result-to-mesh mapping: verified for the current exporter’s sequential node numbering; general ID-based mapping still needed
- [~] Cantilever verification: 1 N reaction balance verified; three displacement mesh levels compared; 1 mm longitudinal stress samples within 3% of beam-theory values
- [x] End-to-end run verified on Apple Silicon with CalculiX 2.23
- [~] Three-mesh benchmark report script added; local execution and regression tests pending
- [ ] Formal mesh-convergence assessment (including stress convergence and a defensible stopping criterion)
- [ ] Independent benchmark cases and additional equilibrium checks

**Current cantilever benchmark (100 × 10 × 10 mm, generic steel, 1 N downward end-face load):**
- Mean free-end vertical displacement: 3 mm = -0.00156113 mm; 2 mm = -0.00175596 mm; 1 mm = -0.00192954 mm.
- Euler–Bernoulli displacement reference: -0.00200000 mm; 1 mm difference = 3.52%.
- Fixed-end reaction: approximately (0, 0, +1) N, balancing the applied -1 N Z load.
- At the 1 mm mesh, sampled outer-fibre longitudinal stress magnitudes at x = 2, 5, 10, 20 and 50 mm were within 3% of the corresponding beam-theory values.
- These are prototype benchmark observations, not proof of general solver accuracy or engineering validation. Stress values are extrapolated nodal output and must be interpreted accordingly.

## Milestone 2 — Results and reproducibility

- [ ] Robust result-to-mesh mapping using explicit node IDs and supported result locations
- [ ] Stress and displacement contour mapping with documented extrapolation/averaging
- [ ] Persist units, model hash, material, loads, mesh settings, solver version and run metadata
- [~] Automated benchmark report script added; pending local execution and regression tests
- [ ] Streamlit results panel and reproducible PDF report
- [ ] Unit and input validation across the full STEP-to-results workflow

## Milestone 3 — Topology optimization

- [ ] Validated compliance-minimization formulation
- [ ] Design domain, passive regions and volume constraint
- [ ] Minimum feature size and manufacturing constraints
- [ ] Re-mesh and re-run FEA on optimized geometry
- [ ] Independent engineering review

## Milestone 4 — Fatigue

- [ ] Traceable S-N or strain-life material data
- [ ] Realistic load spectra and mean-stress correction
- [ ] Solver integration and physical test correlation

No production approval, OEM certification, fatigue prediction or design release is currently supported.

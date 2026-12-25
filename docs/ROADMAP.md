# Development roadmap

## Milestone 1 — Static structural FEA
- [x] Project scaffold and material validation
- [x] Gmsh STEP inspection and tetrahedral meshing starter
- [x] CalculiX executable discovery/runner
- [x] Analytical cantilever equations and tests
- [ ] Correct tetrahedral INP export and named node/element sets
- [ ] Verify CalculiX deck against known benchmark
- [ ] Validate FRD parser and map results to matching mesh
- [ ] Mesh convergence and reaction-force equilibrium
- [ ] End-to-end Apple Silicon test

## Milestone 2 — Results/reporting
- [x] PyVista mesh helper and PDF helper
- [ ] Stress/displacement contour mapping
- [ ] Persist units, model hash, material, loads, mesh and solver metadata
- [ ] Streamlit results panel and reproducible PDF report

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

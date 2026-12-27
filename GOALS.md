# CAD by Shiv — Product Goals

Last updated: 2026-12-27  
Baseline: `main` at `b6f5996a50c95ebf4bc24090189ebc50cb424232`  
Working branch for this audit: `chore/v1-audit-and-baseline-cleanup`

## Product objective

Deliver a coherent, professional, demonstrable structural CAD/FEA application. The immediate product priority is usability and reliability of the complete workflow—not adding research features or expanding the solver's theoretical scope.

## Current V1 capability

The baseline includes:
- STEP geometry import and inspection.
- Gmsh tetrahedral meshing and C3D4 quality checks.
- CAD face manifests and named face selection.
- Named fixed supports and surface-pressure loads.
- CalculiX linear static solve integration.
- Displacement and von Mises stress visualization.
- PDF report and CalculiX deck export.
- An exploratory BESO topology optimization module and visualization.

The topology module is a prototype, not a validated weight-optimization product. Its current limits include C3D4 elements, a single pressure load case, element-level removal, protected load/support regions, and faceted output rather than reconstructed parametric CAD.

## Priority 1 — Product quality and usability

- [ ] Make the application workflow self-explanatory from STEP import through report export.
- [ ] Establish consistent layout, typography, spacing, visual hierarchy, and engineering terminology.
- [ ] Make units explicit and surface assumptions at the point of use.
- [ ] Improve input validation, prerequisite messaging, progress feedback, and recoverable error handling.
- [ ] Make mesh, load, support, solver, and result states easy to understand.
- [ ] Keep the 3D viewport central and preserve camera, selection, and face identity behavior.
- [ ] Verify the app at desktop and narrow viewport sizes using actual browser interaction.
- [ ] Verify one clean end-to-end demonstration using a representative STEP model.

## Priority 2 — Reliability and release hygiene

- [ ] Keep the main branch as a known recoverable V1 baseline.
- [ ] Run the Python regression suite after changes.
- [ ] Run a local CalculiX-backed smoke test after changes to solver-facing code.
- [ ] Ensure reports and exported decks carry enough model/run context to be interpretable.
- [ ] Keep third-party provenance and license obligations accurate.
- [ ] Maintain a manual, explicitly confirmed panic rollback target and preserve the pre-rollback branch head.

## Priority 3 — Material reduction / optimization product

Research and product design must precede further algorithm expansion.

- [ ] Define whether the user goal is weight minimization, topology optimization, sizing, shape optimization, or a staged workflow.
- [ ] Define design and non-design regions, load cases, supports, material, target mass/volume, displacement/stress limits, and manufacturing constraints.
- [ ] Establish how candidate designs are re-solved and compared against the original design.
- [ ] Evaluate manufacturable geometry reconstruction and export.
- [ ] Document algorithm limits, mesh dependence, and acceptance criteria.
- [ ] Only then decide whether to extend the current BESO prototype or adopt another approach.

## Explicitly out of scope for current V1

- Engineering certification or safety approval.
- General nonlinear, contact, dynamic, thermal, fatigue, fracture, or buckling analysis.
- Full CAD history-aware topological naming.
- General-purpose optimization across arbitrary load cases and element types.
- Automatic conversion of topology output into production-ready parametric CAD.
- Claims of universal mesh-quality thresholds or solver accuracy.

## Definition of a demonstrable V1

A new user can import a valid STEP model, understand the workflow, generate a mesh, assign named supports and pressure loads, run a static analysis, inspect clearly labelled stress/displacement results, and export a report without developer intervention. The application communicates assumptions and limitations rather than implying certification.

A passing test suite is necessary but not sufficient. The release gate also requires a real local application walkthrough and a solver-backed smoke test.

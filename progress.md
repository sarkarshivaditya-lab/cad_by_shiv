# Project Progress — 2026-12-26

## Immediate objective

Prepare a convincing, working V1 demonstration for 29 December. The goal is to demonstrate competent software engineering: a coherent application that integrates CAD input, meshing, a solver, result extraction, interactive visualization, and report export.

This is **not** a deadline to prove that the solver is suitable for certified engineering design. Avoid expanding the scientific-validation scope unless a concrete software defect requires it.

## Current implementation

The active results-visualization work is on:

- Branch: `feat/v1-results-visualization`
- PR: [#11 — Add interactive FEA result contours and PDF report](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/11)
- Latest known branch commit: `e4ab592139bb8e4505c26ca57053f9d030a7f0d5`
- PR #11 was left as a draft and has **not** been merged.
- PR #10 remains separate and untouched.

The branch includes the interactive Plotly stress/displacement result contours, deformed-shape scale control, PDF report export, and a Streamlit session-state fix so completed analysis results remain visible across UI reruns.

## Local setup and verification status

On the user's MacBook Air:

- Repository path: `~/Desktop/cad_by_shiv`
- Branch checked out: `feat/v1-results-visualization`
- Virtual environment: `.venv`
- Editable install completed successfully with `python -m pip install -e ".[dev]"`.
- Installed dependencies include Streamlit, Plotly, gmsh, meshio, VTK/PyVista, NumPy, SciPy, pytest, and reportlab.
- The installation emitted non-blocking packaging/leftover-metadata warnings; installation itself succeeded.
- **Next local verification step:** run `pytest -v` from the repository root with `.venv` active. This test run had not yet been reported as completed at the time this note was written.
- After tests, verify CalculiX with `ccx -v`, then launch with `streamlit run app.py` if appropriate.

## Real bracket demonstration run

The user successfully ran the bracket model at a target element size of **1.00 STEP units**.

Latest 1 mm run, with pressure returned to the intended **0.1 MPa** after temporarily setting it to 10 MPa solely to make the pressure arrows visible:

- Material selection: Aluminium 6061-T6 (nominal reference; illustrative values, not certified material data).
- Mesh nodes: **89,710**
- Tetrahedral elements: **464,154**
- Support nodes: **5,451**
- Pressure facets: **8,070**
- Pressure area: **3,279.8 model units²**
- Applied resultant: **(0, 0, -327.98) N**
- Reconciled support reaction: approximately **(0, 0, +327.98) N**
- Force-equilibrium residual: **4.850e-06 N**
- Maximum parsed von Mises stress: **4.70851 MPa**
- Maximum displacement: **0.00786728 model units**

The same 1 mm setup was temporarily run at 10 MPa to make the pressure arrows easier to see. That run showed approximately 100x the stress and displacement, as expected for the linear-elastic setup. Do not confuse that visualization run with the intended 0.1 MPa demonstration condition.

A previous 5 mm run at 0.1 MPa also completed:

- 1,804 nodes and 5,631 tetrahedra
- Maximum displacement: 0.00509425 model units
- Maximum parsed von Mises stress: 2.4768 MPa
- Applied load: 328.443 N; support reaction reconciled closely.

The 1 mm result screenshots show the bracket's stress concentration around the transition between the arm and loaded mounting region, and the displacement contour on the loaded mounting region. These are useful demonstration visuals, not independent proof of engineering accuracy.

## What has been demonstrated in software

The current prototype has demonstrated this end-to-end workflow:

1. Import and process a real STEP model.
2. Interact with geometry and select named faces for supports and pressure.
3. Configure mesh size and a nominal material reference.
4. Generate a tetrahedral mesh.
5. Export and execute a CalculiX static-analysis input deck.
6. Parse solver output for displacement and von Mises stress.
7. Render interactive 3D stress and displacement contours.
8. Adjust the deformed-shape visualization scale.
9. Preserve completed results across Streamlit reruns.
10. Export the CalculiX input deck and PDF report.

This is already a substantial software demonstration. Do not describe it as a certified or fully validated engineering solver.

## Plan for the next work session

Work backwards from the 29 December demonstration. Prioritize only changes that improve reliability, presentation, or ease of demonstration:

1. Run the local test suite and resolve any actual failures.
2. Verify CalculiX is available and the app starts cleanly.
3. Perform one clean, repeatable end-to-end run using the bracket at the intended 0.1 MPa setting.
4. Inspect the PDF report and improve its presentation if necessary.
5. Improve error messages and ensure the app handles common user mistakes gracefully.
6. Prepare a short demonstration sequence: load CAD → select faces → configure → run → inspect contours → export report.
7. Review branch/PR state and merge only the tested work needed for the V1 into `main`.

Do **not** start another mesh-convergence or solver-research campaign by default. Do not expand features unless they materially improve the demonstration or fix a blocker.

## Explicitly deferred

- Formal mesh-convergence study and engineering validation.
- Physical test correlation or comparison against a trusted commercial solver.
- Certification/allowables claims.
- Broad solver feature expansion.
- Nonessential refactoring or architecture redesign.

## Handoff

Resume from the local test-suite step. The user has installed the project and run the 1 mm bracket simulation successfully; the next session should focus on getting the application into a reliable, polished demonstration state for 29 December.


---

# Handover — 2026-12-27

## Latest verified state

The user has now completed the local test run on the current checkout:

```text
python -m pytest -v
collected 104 items
104 passed in 0.44s
```

The user also launched the application with:

```bash
streamlit run app.py
```

They report that the app loads and works perfectly. Treat this as a confirmed successful local launch, not as a formal usability review.

Use `python -m pytest` rather than bare `pytest`: the latter previously caused import-path collection errors in this environment, while module invocation works.

## Today's agenda and priority order

The user has explicitly reset the immediate agenda. The next work session has two major phases, in this order:

### Phase 1 — Make the application user-friendly and professionally presented

The user's assessment is that the current UI looks rushed and amateurish. The goal is to make it look and behave like credible professional engineering software, not merely to change a few colours.

Start by auditing the complete current UI and workflow before editing. Inspect `app.py`, relevant UI/view modules, and the actual running application. Identify the biggest visual and usability problems, then propose a coherent design direction and implement it incrementally.

Focus areas:
- Clear information hierarchy and restrained, consistent visual language.
- Professional typography, spacing, alignment, colour palette, and component styling.
- A well-structured workspace rather than a collection of default Streamlit controls.
- Clear workflow progression: CAD/model input → geometry and face selection → material and analysis setup → mesh/solver run → results → report/export.
- Better labels, units, helper text, sensible defaults, validation, and actionable error messages.
- Clear status/progress feedback during potentially long operations.
- Results should be presented as a deliberate engineering results workspace, with legible legends, units, and useful summaries.
- Avoid clutter, decorative gimmicks, oversized headings, inconsistent controls, and UI elements that look like a quick prototype.
- Keep the existing engineering workflow functional. Do not destabilize working solver, mesh, face-selection, or result logic while improving presentation.

Work in small reviewable steps. After each meaningful UI pass, run the tests and launch the app to inspect it. Ask the user for screenshots or feedback when visual judgement requires seeing their actual screen. Do not assume that a successful test suite proves UI quality.

The target is a coherent, polished desktop-oriented engineering application that can be demonstrated confidently. Do not turn this phase into a large architecture rewrite.

### Phase 2 — Research a material-reduction system, then plan its implementation

Only after the UI pass is in a satisfactory state, begin research into a material-reduction workflow for the CAD/FEA application.

The objective is to investigate how the software could help reduce material/weight while preserving specified structural performance and constraints. Do not jump straight into coding or assume a particular algorithm is the right answer.

Research should establish:
- What “material reduction” should mean in this product: weight minimization, geometry removal, topology optimization, size/shape optimization, or a staged combination.
- The distinction between topology optimization and simply removing low-stress regions; do not treat a stress contour as a sufficient material-removal prescription.
- Inputs required from the user: loads, supports, material properties, design space, non-design regions, manufacturing constraints, target mass/volume fraction, displacement/stress limits, and safety factors.
- Suitable algorithms and open-source libraries/solvers that can realistically integrate with the existing Python + Gmsh/meshio + CalculiX stack.
- Whether an external optimizer or a custom implementation is appropriate for the first demonstrable version.
- How to represent the optimized geometry and turn it into a manufacturable/exportable CAD result.
- How to validate each candidate design with a fresh FEA solve and compare baseline versus optimized mass, displacement, stress, and constraint compliance.
- Practical limitations: mesh dependence, minimum feature size, mesh-to-geometry reconstruction, manufacturing constraints, solver limitations, and the risk of misleading results.

Research output should be a concise technical decision document with:
1. Candidate approaches and their trade-offs.
2. Recommended V1 scope.
3. Proposed pipeline and module boundaries.
4. Data structures and required UI inputs.
5. Validation and acceptance criteria.
6. Risks and deferred capabilities.
7. Sources for the technical claims and libraries evaluated.

Do not promise certified structural optimization. Clearly distinguish exploratory optimization from validated engineering design. No material should be removed automatically from the model solely because a region has low stress in one load case.

## Working rules for this project

- User's immediate objective is a professional, demonstrable product. Keep recommendations tied to that objective.
- Do not drift back into mesh-convergence research or broad solver validation unless required by a specific defect or by the material-reduction research.
- Do not start implementing material reduction before the research and a design decision are complete.
- Preserve current working end-to-end FEA functionality.
- Prefer small, testable commits and incremental UI review over broad rewrites.
- Before modifying the repo, inspect the current branch and working tree; do not assume local state from an earlier session.
- Do not merge PRs or make destructive Git changes without the user's explicit direction.
- Existing PR #11 / branch state described above may have changed; verify live before relying on it.

## Immediate starting point

1. Confirm current local branch and working-tree status.
2. Inspect the current app UI and relevant source files on the active branch.
3. Make a concise UI audit identifying the highest-impact issues.
4. Agree on a professional visual direction and then implement the first focused UI pass.
5. Re-run `python -m pytest -v` and relaunch `streamlit run app.py` after changes.
6. Once the UI is satisfactory, begin the material-reduction research phase. Do not code the optimizer until the research decision document is reviewed.

**Latest test status:** 104 passed in 0.44s.
**Latest app status:** user reports successful launch and working app via `streamlit run app.py`.
**Next priority:** professional UI/UX redesign, followed by research and architecture planning for material reduction.


---

# UI redesign handover — 2026-12-27

## Branch and pull request

- Active branch: `feat/professional-ui-redesign`
- Draft PR: [#13 — Professional CAE workspace redesign](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/13)
- Base: `main`
- The PR remains a draft and has not been merged.
- Preserve the `backup/pre-ui-redesign` rollback branch.

## Implemented on this branch

- Added a restrained Streamlit theme and reorganized the original long page into an engineering workspace.
- Added a compact application header, project settings, and workflow stage/status navigation for Geometry, Mesh, Setup, Solve, and Results.
- Added selectable stage navigation and stage-aware empty-state guidance.
- Isolated STEP inspection and mesh generation behind the Geometry stage (or until a mesh has been generated).
- Gated the downstream model workspace to Mesh, Setup, Solve, and Results.
- Gated the explicit static-analysis action to Solve and the structural post-processing view to Results. Stage switching does not itself execute CalculiX.
- Preserved the existing Gmsh worker, mesh/session state, Plotly viewport, face-selection event handling, load/support constructors, CalculiX workflow, and result parsing.
- Invalidated previous solver results when a new mesh is generated.
- Added `UI_AUDIT.md` and maintained `GOALS.md` as the redesign tracker.

## CI evidence

The user supplied a screenshot of PR #13 showing:

- **All checks have passed**.
- Python tests / test (pull_request): successful.
- Python tests / test (push): successful.
- No conflicts with the base branch.

This confirms GitHub Actions passed for the PR state shown in the screenshot. It does not replace manual browser verification of each UI state or an end-to-end local solver run after the redesign.

## Current UI architecture and remaining work

The stage selector is functional, but some downstream UI remains shared. In particular, Mesh, Setup, and Solve currently render the same viewport/control region; Results is separately gated but still sits in the same enclosing model block. The next incremental change should make Mesh an inspection-only workspace and reserve pressure, face assignment, and support controls for Setup/Solve. Keep the Plotly selection event ordering intact and avoid changing solver inputs or calculations.

## Verification status

- GitHub Actions: passed for the PR state shown in the user's screenshot (two successful checks).
- Local test execution after the latest UI edits: not independently run in this session.
- Browser visual verification of empty, imported, meshed, setup, solve, and results states: pending.
- Full local STEP-to-CalculiX workflow after the UI edits: pending.

## Immediate next steps

1. Separate Mesh inspection from Setup/Solve assignment controls without changing face IDs or solver data.
2. Make Results a clean post-processing workspace with no setup controls.
3. Review stage status logic for incomplete or overlapping load/support assignments.
4. Run CI and ask the user to inspect the app in a browser with representative screenshots.
5. Do not merge PR #13 until visual and workflow verification is complete.
6. Once the UI is satisfactory, begin the separate material-reduction research phase; do not implement an optimizer before documenting and reviewing the technical decision.


## Follow-up increment — Mesh and Setup separation

- Mesh stage now presents the model/mesh inspection viewport and display controls without pressure, face-assignment, or fixed-support controls.
- Setup and Solve stages retain pressure, face selection, and support assignment controls.
- Plotly face-selection events are ignored while Mesh is active, so browsing the mesh does not mutate load-face assignments.
- Existing session-state values are retained when switching stages; no setup selections are deleted by navigation.
- CI should be checked for the latest code commits. Local runtime and browser verification remain outstanding.


## Follow-up increment — Independent Results workspace

- Extracted the structural post-processing view into render_results_workspace().
- Results now renders independently of the STEP upload and shared model/setup viewport block, using the persisted solver summary and solver output directory.
- Added a clear empty state when no completed solve is available.
- Workflow status now distinguishes imported geometry and flags overlapping pressure/support face assignments rather than marking setup as ready.
- Preserved FRD parsing, contour plotting, deformation display scale, peak-stress reporting, and percentile summaries.
- GitHub Actions for the preceding Mesh/Setup increment was shown as passing in the user's PR screenshot. CI for these latest Results changes still needs confirmation.
- Browser verification and a fresh end-to-end local solve remain pending.


## Follow-up increment — Setup editing and Solve review

- Setup is now the only stage that renders pressure input, load-face selection, and fixed-support selection.
- Solve reads the persisted setup values and presents a read-only summary of material, pressure, loaded-face count, and supported-face count before the explicit CalculiX run button.
- Plotly face-selection events are accepted only in Setup, preventing edits while reviewing/running the solve.
- No solver inputs, engineering calculations, units, or material definitions were changed.
- GitHub Actions for the Results workspace increment was shown passing in the user's screenshot. CI for this Setup/Solve change is pending.
- Browser verification and a fresh end-to-end local solve remain pending.


## Follow-up increment — Contextual project settings and assignment review

- Project settings are now stage-specific: target element size is editable in Geometry and material is editable in Setup; the chosen values are displayed read-only in other stages.
- Added a Setup assignment review with pressure-face count, support-face count, overlap count, and concise face labels.
- Setup now communicates whether assignments are complete, incomplete, or invalid because of overlap.
- Confirmed source no longer renders the face-assignment multiselects in Solve; face picking remains enabled only in Setup.
- GitHub Actions for the prior Setup/Solve increment was shown passing in the user's screenshot. CI for these latest changes remains to be checked.
- Browser walkthrough and end-to-end local solver verification remain pending.


## Follow-up increment — Geometry-only model replacement

- Disabled STEP replacement outside Geometry to prevent accidental model changes while setting up or solving.
- Persisted the uploaded STEP bytes and filename in Streamlit session state so Mesh, Setup, and Solve can continue using the same imported model when the uploader is disabled.
- A new model upload clears mesh, face assignments, and prior solver outputs before the new model is processed.
- CI for these latest commits is pending; browser testing is still required to confirm uploader persistence and stage transitions in the deployed Streamlit runtime.


## Follow-up increment — Viewport assignment-state palette

- Extended `build_face_figure()` with optional fixed-support face IDs while preserving existing callers.
- Surface geometry and selectable face markers now use a consistent assignment palette: amber for pressure-loaded faces, green for fixed supports, and blue-grey for unassigned faces.
- Added explicit legend entries for all three assignment states; individual CAD surface traces no longer clutter the legend.
- Setup and Solve pass the current pressure/support assignments to the viewport. Mesh remains neutral and does not display setup assignments.
- Added regression coverage for the three face states and updated existing selected-face colour assertions.
- The preceding model-persistence CI run `52082058970` completed successfully, including the regression suite. CI for the new viewport palette commits is still pending.
- Browser verification remains outstanding.


## CI correction — Viewport palette test

- GitHub Actions run `52082272758` failed in the new viewport test only; 99 other tests passed.
- Failure cause: the test looked up mesh trace names using untruncated face IDs, while `build_face_figure()` intentionally names face traces using the first eight characters of each ID.
- Corrected the test expectations to use the existing truncated trace-name contract. No production viewport code was changed in this correction.
- Commit: `2ec6aa0`.
- CI for the correction has not yet appeared in the workflow-run listing. Browser verification remains pending.


## CI correction — Explicit assignment legend visibility

- Follow-up run `52082613590` confirmed the trace-name test correction, but the same new test then failed because Plotly legend traces had `showlegend=None` rather than an explicit true value.
- Updated the three assignment-state legend traces to set `showlegend=True` explicitly. This makes the intended legend behavior deterministic instead of relying on Plotly defaults.
- Production fix: `6a299ab`.
- CI for this fix is pending. No browser verification has been performed yet.


## CI result and viewport colour consistency

- GitHub Actions run `52082835434` completed successfully: both pull-request and push checks passed for the explicit legend fix (`6a299ab`).
- Follow-up visual consistency fix aligns unassigned face marker colour (`#8aa6c1`) with unassigned CAD surface and legend colour. Previously markers used a darker blue-grey (`#4f789d`).
- Updated the viewport regression test to assert the unified palette.
- Commits: `f31c733` (renderer) and `74193fe` (test).
- CI for this final colour-consistency increment is pending. Browser verification remains outstanding.


## Follow-up increment — Stage-specific viewport context

- Confirmed the renderer-only colour commit failed because its test still expected the previous marker colour; the immediately following test update corrected the expectation and both checks passed in run `52083098129`.
- Added `show_assignment_legend` to `build_face_figure()`, defaulting to true to preserve existing callers.
- App now shows the assignment legend only in Setup and Solve. Mesh remains neutral and no longer displays a legend for assignments that are hidden in that stage.
- Added stage-specific workspace headings and short guidance for Mesh inspection, Simulation setup, and Analysis review.
- Added regression coverage asserting the assignment legend is absent when disabled.
- Commits: `d487ee1` (renderer), `131c32a` (app context), `05b30ee` (test).
- CI for the current increment and browser verification remain pending.


## Follow-up increment — Geometry-only prerequisites

- Confirmed stage-specific viewport increment passed GitHub Actions run `52083435742`: both pull-request and push checks succeeded.
- Corrected downstream stage behavior: STEP inspection and mesh generation now run only in Geometry. Mesh, Setup, and Solve no longer fall back to the Geometry import/mesh-generation UI when a mesh is missing.
- Added explicit prerequisite guidance when a downstream workspace is opened without an imported STEP model or generated mesh.
- Results remains independent and retains its own no-results empty state.
- Commits: `8e23b66`, `6de3409`, `2b68084`.
- CI for the prerequisite-flow change is pending. Browser verification remains outstanding.


## Verification update — Geometry-only prerequisites

- User supplied a PR #13 screenshot showing **All checks have passed**, with successful pull-request and push test jobs and no conflicts with `main`.
- Confirmed the corresponding GitHub Actions run `52083723691` completed with conclusion `success`.
- The Geometry-only prerequisite change is therefore CI-verified. The preceding stage-specific viewport change was also CI-verified by run `52083435742`.
- Updated `GOALS.md`: marked the application hierarchy, five-stage navigation, interactive stage navigation, and empty-state guidance as implemented; moved the current focus from Phase 2 to Phase 3 (Geometry and mesh workspace).
- Still outstanding: real-browser walkthrough and local end-to-end STEP-to-CalculiX verification. CI success does not establish visual correctness or runtime workflow behaviour.

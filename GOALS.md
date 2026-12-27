# CAD by Shiv — V1 Goals & Progress Tracker

> **Purpose:** Keep V1 focused on delivering a polished, demonstrable engineering application. Update this file whenever work is completed, deferred, or re-scoped.
>
> **Current branch:** `feat/professional-ui-redesign`  
> **Working principle:** Finish the product experience around the working FEA pipeline. Do not turn V1 into an open-ended solver-validation research project.

## V1 Definition of Done

V1 is ready to demonstrate when a new user can import a CAD model, prepare and run a static analysis, understand the results, and export useful files through a coherent, professional interface — without needing developer guidance.

The application must be reliable during a live demonstration, communicate its limitations honestly, and preserve the existing engineering workflow.

## Current baseline

- [x] STEP import and geometry inspection.
- [x] CAD face identification and interactive face selection.
- [x] Tetrahedral mesh generation with Gmsh.
- [x] Material selection.
- [x] Named surface-pressure and fixed-support assignment.
- [x] CalculiX static solve integration.
- [x] Displacement and von Mises stress extraction.
- [x] Interactive stress and displacement contour views.
- [x] Deformation display scaling.
- [x] Solver diagnostics and analysis-file downloads.
- [x] Automated regression suite passed before the latest result-download changes.
- [ ] Confirm CI is green on the latest branch commit.
- [ ] Complete manual end-to-end verification after the UI changes.

---

## Phase 1 — Product and UI/UX audit

**Goal:** Identify and resolve the reasons the application still feels like a Streamlit prototype.

- [x] Audit the current application source, relevant view modules, tests, theme, and supplied screenshots.
- [ ] Capture and review every major state in a real browser: empty, imported geometry, mesh ready, loads/supports assigned, solving, successful results, and failure.
- [x] Document usability issues, inconsistent spacing, typography, hierarchy, navigation, control placement, and excessive scrolling in `UI_AUDIT.md`.
- [x] Establish the visual direction and design-system principles in `UI_AUDIT.md`.
- [x] Define the main workspace layout and implementation sequence in `UI_AUDIT.md`.
- [x] Decide what belongs in persistent navigation, contextual controls, viewport, and results panels.

**Acceptance criteria**
- A written audit and agreed layout exist before large-scale UI implementation.
- The interface has a consistent visual language rather than isolated styling fixes.
- The 3D model remains the visual priority in model and result workflows.

## Phase 2 — Professional application shell and navigation

**Goal:** Make the application feel like a cohesive engineering tool.

- [x] Replace the current long-page feel with a clear application/workspace hierarchy.
- [x] Create clear navigation for Geometry, Mesh, Setup, Solve, and Results.
- [x] Add a first-pass workflow status indicator for Geometry, Mesh, Setup, Solve, and Results.
- [x] Establish a compact application header and clearer project-settings hierarchy.
- [x] Add interactive stage navigation and contextual actions.
- [ ] Redesign the sidebar so it provides useful navigation and model context without wasting viewport space.
- [ ] Standardise section headers, panel spacing, control sizing, button hierarchy, and status messages.
- [ ] Remove unnecessary Streamlit-default visual clutter where possible without introducing fragile hacks.
- [x] Ensure empty states explain the next action clearly.

**Acceptance criteria**
- A first-time user can identify the current stage and the next action.
- Related controls are grouped together.
- The model viewport has adequate space at the target desktop resolution.
- No workflow stage depends on reading developer-oriented instructions.

## Phase 3 — Geometry and mesh workspace

**Goal:** Make CAD preparation clear and usable.

- [ ] Improve the STEP import experience, including file name, import state, and actionable errors.
- [ ] Present geometry information in a compact, readable model summary.
- [ ] Improve mesh-generation progress, completion feedback, and failure feedback.
- [ ] Present mesh statistics clearly, including nodes and elements.
- [ ] Improve face identification and selection feedback.
- [ ] Make selected faces, pressure faces, and support faces visually distinguishable.
- [ ] Improve display controls for face IDs, mesh edges, opacity, camera reset, and selection clearing.
- [ ] Verify Plotly orbit, zoom, pan, lasso/box selection, and multiselect synchronisation.
- [ ] Prevent stale selections and stale solver results when a new CAD file or mesh is loaded.

**Acceptance criteria**
- Geometry and mesh state are obvious.
- Face-selection workflows are understandable without trial and error.
- Existing CAD face identity and selection behaviour remain intact.

## Phase 4 — Materials, loads, and constraints

**Goal:** Make simulation setup understandable and difficult to misconfigure accidentally.

- [ ] Give material selection a dedicated, readable presentation.
- [ ] Clearly display material properties and units where available.
- [ ] Clearly communicate that bundled material values are nominal references, not certified product data.
- [ ] Improve pressure-load controls and explain the positive pressure convention.
- [ ] Improve fixed-support assignment and explain the constrained degrees of freedom.
- [ ] Clearly distinguish loaded faces from supported faces in the viewport and selection summaries.
- [ ] Present setup validation and blocking issues before the solve action.
- [ ] Make overlapping pressure/support selections easy to identify and correct.
- [ ] Keep units visible and avoid implying STEP units have been inferred when they have not.

**Acceptance criteria**
- Users can review material, pressure, loaded faces, and supports before solving.
- Invalid or incomplete setup is explained before the solver is launched.
- No change is made to engineering calculations or load conventions as part of visual redesign.

## Phase 5 — Solve experience and result workspace

**Goal:** Present solver execution and structural results as a proper post-processing workflow.

- [x] Separate the solve action and solve status from unrelated setup controls.
- [ ] Improve solving, success, and failure states.
- [ ] Keep useful diagnostics available when a solve fails.
- [x] Present stress and displacement contours in a dedicated results workspace.
- [ ] Improve result-field selection and units.
- [ ] Improve contour legend readability and range presentation.
- [ ] Improve deformed-shape display and make amplification explicit as visual-only.
- [ ] Make camera, visibility, mesh-edge, and result display controls easy to find.
- [ ] Present maximum displacement, maximum von Mises stress, stress percentiles, and peak-stress location consistently.
- [ ] Make the relationship between the reported peak and the displayed contour clear.
- [ ] Present applied resultant, support reaction, and equilibrium residual without formatting defects.
- [ ] Keep the safety/limitations notice visible but proportionate.
- [ ] Ensure results from an earlier solve cannot be mistaken for the latest model or setup.

**Acceptance criteria**
- A user can inspect stress and displacement without navigating a cluttered page.
- Result values, units, and deformation amplification are clear.
- Existing FRD parsing and solver outputs are preserved.
- The UI does not present an unvalidated result as a certified design conclusion.

## Phase 6 — Reports and exports

**Goal:** Give the user a useful deliverable, not just an interactive screen.

- [ ] Design a professional analysis report layout.
- [ ] Include model identity and geometry summary.
- [ ] Include mesh statistics and selected element size.
- [ ] Include material reference and its limitations.
- [ ] Include pressure loads and fixed supports.
- [ ] Include solver status and key numerical results.
- [ ] Include stress and displacement contour images.
- [ ] Include warnings and engineering limitations.
- [ ] Include report generation date/time and application version where available.
- [ ] Verify all existing downloads: CalculiX input deck, FRD results, DAT diagnostics, and STA solver status.
- [ ] Make download labels and file descriptions understandable.

**Acceptance criteria**
- A successful analysis can produce a coherent report suitable for a V1 demonstration.
- Solver source files remain downloadable.
- Report content does not overstate validation or safety.

## Phase 7 — Reliability, regression, and demonstration readiness

**Goal:** Ensure the application behaves predictably during a live demonstration.

- [ ] Confirm GitHub Actions is green on the final V1 branch.
- [ ] Run the full automated regression suite locally.
- [ ] Test the full workflow with at least one representative STEP model.
- [ ] Test missing/invalid STEP input and mesh-generation failure.
- [ ] Test incomplete and overlapping load/support assignments.
- [ ] Test successful solve, failed solve, and download paths.
- [ ] Test changing the model after a previous successful solve.
- [ ] Check session-state behaviour across reruns and widget interactions.
- [ ] Check the app at the intended desktop resolution and browser zoom.
- [ ] Remove debug output, dead UI, temporary controls, and misleading placeholder text.
- [ ] Verify setup instructions and dependency installation from a clean environment.
- [ ] Prepare a short, repeatable demonstration sequence and known-good sample model.
- [ ] Update README with capabilities, installation, usage, limitations, and screenshots.
- [ ] Review and merge completed work into `main` only after verification.

**Acceptance criteria**
- The complete demo can be performed repeatedly without manual code edits.
- No known blocking UI or workflow defects remain.
- Automated and manual verification status is recorded honestly.

---

## Later milestone — Material reduction / generative design

**Not a V1 blocker. Do not start this until the core application UI and demonstration workflow are complete.**

- [ ] Define the intended material-reduction problem and user workflow.
- [ ] Research suitable approaches and their engineering assumptions.
- [ ] Decide which approach is appropriate for the current geometry, loads, supports, and solver capabilities.
- [ ] Define constraints, objectives, and measurable success criteria.
- [ ] Design how a user configures and reviews a material-reduction study.
- [ ] Implement a minimal, demonstrable workflow.
- [ ] Validate the generated geometry and resulting structural analysis before presenting it as an engineering recommendation.

## Scope guardrails

- Do not rewrite the FEA solver or change engineering calculations during UI work.
- Do not add dependencies unless there is a clear, justified need.
- Do not start broad mesh-convergence or solver-validation research as a prerequisite for V1.
- Do not claim engineering certification, validated design accuracy, or material suitability.
- Preserve Gmsh, meshio, CalculiX, CAD face identity, pressure/support assignment, FRD parsing, and existing exports.
- Prefer small, reviewable changes with regression tests.
- Update this tracker in the same branch when a milestone is completed or priorities change.

## Progress log

| Date | Change | Status / evidence |
|---|---|---|
| 2026-12-27 | Initial V1 goals tracker created | UI/product polish prioritised; material-reduction work deferred until after core V1. |
| 2026-12-27 | Source-level UI audit and redesign direction documented in `UI_AUDIT.md` | Supplied screenshots and source reviewed; real-browser state coverage remains pending. |
| 2026-12-27 | First application-shell increment | Added workflow status, compact header, project-settings label, and stale-result invalidation after mesh regeneration. Runtime and browser verification pending. |
| 2026-12-27 | Stage-based workspace rendering | Geometry import/inspection and mesh generation are gated to Geometry; Solve and Results content are stage-gated. |\n| 2026-12-27 | Mesh versus Setup separation | Mesh is now inspection-only: pressure, face assignment, and support controls appear only in Setup/Solve, and Plotly face picks are ignored in Mesh. |\n| 2026-12-27 | Independent Results workspace | Extracted post-processing into a dedicated Results renderer, removed dependence on the uploaded-file/model workspace, and added an explicit empty state. Workflow readiness now flags overlapping load/support faces. |\n| 2026-12-27 | Read-only Solve review | Setup owns load and support editing; Solve presents a read-only analysis definition and explicit run action. Plotly face picks are accepted only in Setup. |\n| 2026-12-27 | Setup assignment review | Added assignment counts, overlap diagnostics, assignment labels, and contextual project settings: mesh size is editable in Geometry and material is editable in Setup. |\n| 2026-12-27 | Geometry-only model replacement | Disabled STEP replacement outside Geometry and persisted the active uploaded model bytes/name so downstream workspaces can continue using the same model. |\n| 2026-12-27 | Downstream workspace prerequisites | Mesh generation is now restricted to Geometry. Mesh, Setup and Solve show clear guidance when no STEP model or generated mesh is available instead of falling back to Geometry controls. GitHub Actions run `52083723691` passed both pull-request and push checks; browser verification remains pending. |\n| 2026-12-27 | Stage-specific viewport context | Mesh, Setup and Solve now have distinct headings and guidance. Assignment legend is shown only in Setup and Solve; Mesh remains neutral. Regression coverage added. GitHub Actions run `52083435742` passed both checks; browser verification remains pending. |\n| 2026-12-27 | Viewport colour consistency | Aligned unassigned face marker colour with the neutral CAD surface and legend colour; regression assertion updated. CI pending. |\n| 2026-12-27 | Viewport assignment-state palette | Pressure faces are amber, fixed-support faces are green, and unassigned faces retain a neutral blue-grey. Added a persistent legend. CI exposed a second issue: Plotly legend traces relied on implicit `showlegend` defaults, which did not appear as enabled in the test. Set `showlegend=True` explicitly for the three assignment legend entries. The explicit legend fix passed both CI checks. Browser verification pending. |
| 2026-12-27 | Selectable workflow navigation | Added a sidebar stage selector for Geometry, Mesh, Setup, Solve, and Results, with stage-aware empty-state guidance. |

---

**Current focus:** Phase 3 — Geometry and mesh workspace.  
**Do next:** Verify the Geometry-only prerequisite flow and all five stages in the running app, then check face selection and assignment persistence against a real STEP model.

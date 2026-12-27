# Visual Progress Plan — CAD by Shiv

**Purpose:** Keep the remaining visual-refinement work consistent across implementation sessions, browser reviews, and regression testing.

**Status:** Planning baseline. Items below are proposed work, not claims that the work is already complete.

**Working branch:** `ui/presentation-only-handover`

**Last recorded baseline:** `826f6fd` — dark graphite theme, top workflow navigation, compact settings/status popovers.

---

## 1. Product direction

CAD by Shiv should present as a compact desktop engineering application for structural analysis, not as a generic SaaS dashboard. The interface should communicate precision, technical clarity, and control. The 3D model and engineering results must remain the visual focus wherever they are relevant.

The target is a credible, demonstrable version 1. Prioritise clarity and consistency over decorative complexity or speculative feature additions.

### Visual language

| Area | Direction |
|---|---|
| Overall canvas | Near-black, low-glare |
| Workspace surface | Graphite |
| Nested panels | Dark charcoal, subtly differentiated |
| Borders and dividers | Neutral mid/dark grey, low contrast |
| Primary text | Soft white / light grey |
| Secondary text | Muted neutral grey |
| Primary actions | Neutral silver/white; no blue accent |
| Success | Restrained green |
| Warning | Restrained amber |
| Error | Restrained red |
| Typography | Compact, legible, technical hierarchy |
| Spacing | Consistent, deliberate, denser than a consumer dashboard |
| Corners | Restrained radii; avoid excessive pill-shaped controls |
| Motion | Minimal and functional; no decorative animation |

The existing dark theme should remain the base. Do not reintroduce blue as the dominant accent. Status colours are allowed only where their meaning is clear.

### Layout direction

- Keep the approved top application bar.
- Keep the five-stage workflow in the existing order: Geometry → Mesh → Setup → Solve → Results.
- Keep Project settings and Stage status in compact top-bar popovers.
- Keep the sidebar collapsed by default unless a specific existing feature requires it.
- Preserve the current workflow stage key and state behaviour.
- Use the available width efficiently, especially for the 3D viewport and result plots.
- Prefer clear panel grouping and alignment over adding more containers.

---

## 2. Non-negotiable preservation rules

This is a presentation and usability refinement pass. It is not permission to redesign the engineering workflow.

Do not change:

1. Workflow stage sequence or the meaning of any stage.
2. Geometry import, CAD processing, face identity, face selection, or geometry data.
3. Mesh generation algorithms, mesh sizing semantics, mesh quality calculations, or mesh data.
4. Material definitions, units, load conventions, pressure calculations, or support constraints.
5. Solver inputs, CalculiX invocation, solver execution, result parsing, or numerical calculations.
6. Result values, stress/displacement calculations, topology optimisation calculations, or export contents.
7. Existing user actions, callbacks, state keys, or dependencies between stages.
8. Existing export formats or their underlying data.

Existing controls may be regrouped or visually restyled only when their behaviour, values, labels/meaning, callbacks, and state continuity are preserved. Any proposed control relocation that could alter UX must be checked before implementation.

Do not add fake metrics, decorative engineering data, dummy progress, or placeholder results to make the interface look populated.

---

## 3. Stage-by-stage visual plan

### 3.1 Geometry workspace

**Objective:** Make CAD import and geometry inspection feel like the entry point of a professional engineering tool. The model viewport should be the dominant element once a model is loaded.

Planned work:
- Refine the STEP import area into a compact, clearly labelled import panel.
- Improve hierarchy between the imported model identity, file information, geometry summary, and viewport.
- Give geometry metadata and face-selection information clear grouping without adding unnecessary panels.
- Improve viewport framing and surrounding layout so the 3D model receives the largest practical usable area.
- Make selection state and selected-face details easy to read.
- Keep units and model assumptions visible where they matter.
- Ensure the empty state is purposeful and informative without overpowering the workspace.

Preserve:
- STEP/STP upload constraints and import behaviour.
- Existing geometry inspection and face-selection interactions.
- Face IDs/identity and all geometry processing.

Acceptance checks:
- Empty Geometry state is clear and compact.
- Loaded-model state gives the viewport visual priority.
- Selecting a face still selects the same face and displays the same data.
- No new scroll trap or viewport clipping is introduced.

### 3.2 Mesh workspace

**Objective:** Separate mesh-generation controls from mesh diagnostics and make mesh quality easy to assess.

Planned work:
- Present mesh-generation controls as a compact, clearly grouped control area.
- Give node count, element count, element type, and mesh-quality information a consistent hierarchy.
- Distinguish summary metrics from warnings/diagnostics.
- Improve the relationship between mesh statistics and the mesh viewport.
- Make poor-quality or incomplete mesh warnings easy to identify without using oversized alert blocks.
- Keep numeric units and precision legible.

Preserve:
- Mesh generation and all mesh parameters.
- Existing mesh quality calculations and thresholds.
- Existing mesh display and diagnostics.

Acceptance checks:
- The user can identify mesh size and quality quickly.
- Warnings are visible but do not dominate the viewport.
- Mesh generation produces the same mesh for the same inputs as before the UI pass.

### 3.3 Setup workspace

**Objective:** Make materials, pressure loads, and fixed supports readable and auditable before solving.

Planned work:
- Group material properties, pressure loads, and fixed supports into a clear visual hierarchy.
- Distinguish editable controls from read-only summaries.
- Make units prominent beside relevant material/load values.
- Improve selected-face summaries so the user can verify where each condition applies.
- Make the relationship between the selected geometry and each applied condition clear.
- Present load/support summaries consistently, avoiding redundant cards or excessive borders.

Preserve:
- Material catalogue and material selection semantics.
- Pressure sign, magnitude, unit, and face mapping.
- Fixed support semantics and face mapping.
- Existing callbacks and state keys.

Acceptance checks:
- Material, pressure, and support values remain unchanged by presentation-only edits.
- Face assignments remain intact when navigating between stages.
- The user can verify each condition and its target faces before solving.
- Unit labels are not hidden or ambiguous.

### 3.4 Solve workspace

**Objective:** Make pre-solve readiness, execution, and diagnostics understandable without obscuring technical information.

Planned work:
- Present pre-solve readiness checks as a compact summary.
- Make missing prerequisites and validation errors easy to distinguish.
- Improve solver-running, completed, and failed visual states using restrained status styling.
- Present solver output/logs in a readable technical area with appropriate hierarchy.
- Avoid fake progress indicators; show only real solver progress or truthful execution state.
- Make the transition from solve completion to Results visually obvious.

Preserve:
- Solve action and its invocation semantics.
- Solver configuration and CalculiX execution.
- Validation conditions and actual status values.
- Solver output content and error information.

Acceptance checks:
- Solve is enabled/disabled under exactly the same conditions as before.
- No false progress or fabricated completion state appears.
- A failed solve remains diagnosable from visible technical output.
- Successful solve still exposes the same results.

### 3.5 Results workspace

**Objective:** Make engineering results the strongest and clearest part of the demonstration.

Planned work:
- Give the 3D stress/displacement contour the largest practical visual priority.
- Improve the hierarchy between result type selection, viewport, legend, and numeric summaries.
- Make legend ranges, units, and labels legible against the dark theme.
- Organise maximum/minimum and other result summaries without making unsupported claims.
- Improve the distinction between stress, displacement, and topology-optimisation views.
- Group report and data export actions into a compact, discoverable area.
- Ensure the colour scale remains perceptually clear and technically meaningful; do not recolour numerical data merely to match the UI palette.

Preserve:
- Result fields, values, units, and calculations.
- Stress/displacement result selection and plotting semantics.
- Topology optimisation results and interpretation.
- Export contents and formats.

Acceptance checks:
- Result legend is readable and not clipped.
- The plotted model remains visually dominant.
- Changing result type still selects the same underlying data.
- Exported results are identical to pre-polish outputs for the same analysis.

---

## 4. Cross-stage consistency work

Apply consistently after the stage-specific structure is understood:

- Heading sizes and weights should establish a predictable hierarchy.
- Panel titles, helper text, and numeric values should use consistent styles.
- Buttons should have consistent height, alignment, and emphasis.
- Inputs and dropdowns should have consistent sizing and neutral focus states.
- Alerts should be compact and semantically coloured.
- Numeric values should align cleanly and use consistent precision.
- Empty, loading, ready, warning, error, and completed states should use consistent language and visual treatment.
- Keep accessibility in view: readable contrast, visible keyboard focus, and labels that are not colour-only.
- Remove redundant dividers, oversized blank areas, and unnecessary nested surfaces where they reduce clarity.

Do not globally style every Streamlit element blindly. Prefer stable, scoped selectors and stage-specific containers. Check the effect on Plotly, file uploaders, multiselects, popovers, and disabled controls.

---

## 5. Implementation order

Work in this order to minimise rework:

1. **Baseline and inventory**
   - Inspect current app structure and identify all visible controls per stage.
   - Capture current screenshots at desktop and narrower widths.
   - Record current widget labels, state keys, and actions before moving or regrouping anything.

2. **Geometry**
   - Refine empty and loaded states.
   - Verify geometry viewport and face selection.

3. **Mesh**
   - Refine mesh controls, metrics, diagnostics, and viewport.

4. **Setup**
   - Refine material, pressure, and support presentation.
   - Verify face assignments and units.

5. **Solve**
   - Refine readiness, running, success, and failure states.
   - Verify actual solver output.

6. **Results**
   - Refine result viewport, legends, numeric summaries, and exports.
   - Inspect actual result plots, not only empty states.

7. **Cross-stage consistency**
   - Revisit typography, spacing, controls, alerts, and panel hierarchy across all stages.
   - Resolve inconsistencies revealed by the stage passes.

8. **Final verification**
   - Run the full test suite.
   - Run Ruff.
   - Inspect desktop and narrower viewports.
   - Test the full workflow with a representative STEP model where available.
   - Confirm no unintentional changes to solver/calculation/export behaviour.

Do not attempt all stages in one large unreviewed CSS rewrite. Implement, inspect, test, and record each stage before proceeding.

---

## 6. Verification matrix

For every stage, inspect at least:
- Default/empty state.
- Populated state with real data.
- Selected/active state where applicable.
- Warning/error state where applicable.
- Desktop viewport (target 1440px wide).
- Narrow viewport (target 768px wide).

Functional regression checks:
- [ ] Geometry upload and inspection.
- [ ] Face selection and selected-face identity.
- [ ] Mesh generation.
- [ ] Mesh statistics and quality diagnostics.
- [ ] Material selection and persistence.
- [ ] Pressure load assignment and persistence.
- [ ] Fixed support assignment and persistence.
- [ ] Solve readiness and validation.
- [ ] Solver execution and error handling.
- [ ] Stress result display.
- [ ] Displacement result display.
- [ ] Topology optimisation display where available.
- [ ] Report and data exports.

Engineering integrity checks:
- [ ] No numerical implementation changes.
- [ ] No changes to solver inputs for equivalent UI selections.
- [ ] No changes to result values for the same model and setup.
- [ ] No changes to export data or formats.
- [ ] Existing tests remain green.

Visual checks:
- [ ] No horizontal overflow.
- [ ] No clipped controls or popovers.
- [ ] Viewport is not unintentionally compressed.
- [ ] Text and legend contrast remain readable.
- [ ] Status is not communicated by colour alone.
- [ ] Focus state remains visible.
- [ ] Dark palette remains neutral; no dominant blue accent is reintroduced.

---

## 7. Progress log

Update this section as work is completed. Keep completed, in-progress, and not-yet-verified work distinct.

### Baseline completed before this plan
- [x] Dark graphite/charcoal theme with neutral silver accent.
- [x] Top-bar workflow dropdown for Geometry, Mesh, Setup, Solve, Results.
- [x] Project settings and Stage status popovers.
- [x] Sidebar collapsed by default.
- [x] Existing workflow stage state key retained.
- [x] Five workflow stages rendered without Streamlit AppTest exceptions.
- [x] Browser check at desktop and 768px showed no horizontal overflow.
- [x] Full test suite: 123 passed (one existing PyVista future warning).
- [x] Navigation change documented in `HANDOVER_PRESENTATION_ONLY_UI.md`.

### Stage-specific polish
- [x] Geometry: import/empty/overview presentation and loaded STEP browser verification (pre-mesh viewport remains outside the existing workflow).
- [ ] Mesh: metrics and quality presentation implemented; actual WebGL viewport interaction still needs local-browser verification.
- [ ] Setup: control grouping implemented and empty/assigned/overlap states verified with AppTest; real-browser visual inspection remains pending.
- [ ] Solve: readiness/completion/failure panels implemented; readiness AppTest passed; actual CalculiX running/success/failure states still need verification.
- [ ] Results: static and topology Plotly dark styling plus result controls/viewer panels implemented; synthetic FRD AppTest passed; real solver data and WebGL interaction still need verification.
- [ ] Cross-stage consistency pass.
- [ ] Full end-to-end visual and functional verification.

### Session update template
For each work session, append:
- Date.
- Commit hash.
- Stage/area changed.
- Specific presentation changes.
- Functional behaviour explicitly preserved.
- Tests and browser states verified.
- Known gaps or regressions.
- Next exact step.

---

## 8. Decision rule

When choosing between a more decorative design and a clearer engineering interface, choose clarity. When a visual improvement risks changing an interaction or numerical behaviour, preserve behaviour and find another presentation approach. When the real state has not been inspected, mark it unverified rather than assuming it works.


### 2026-12-27 — Geometry presentation pass

- **Commit:** pending at time of note; see the branch history for the published commit.
- **Area:** Geometry import and geometry overview.
- **Changes:** Added an explicit empty-state message inside a named import container; gave the STEP dropzone a neutral graphite treatment; grouped loaded-model geometry metrics in a named overview panel; applied restrained metric surfaces and compact metric typography; neutralised informational alert styling so it no longer reads as a blue dashboard callout.
- **Preserved:** STEP/STP upload rules, file replacement behaviour, geometry inspection worker, geometry metrics, bounding-box calculations, element-size setting, mesh-generation button and all mesh-generation/state-reset operations. No FEA or geometry algorithms changed.
- **Browser verification:** Uploaded a generated STEP box model (40 × 20 × 10 model units) in Chromium. The UI reported 1 solid body, 6 CAD surfaces, volume 8,000 model units³ and extents 40 × 20 × 10. The import and overview containers rendered; all six metric widgets were present. No horizontal overflow at 1440px or 768px.
- **App/test verification:** Ruff `--select F,I` passed. Full suite: 123 passed, one existing PyVista future warning. Streamlit AppTest verified Geometry empty state and all five stage selectors without exceptions.
- **Known limitation:** The current Geometry stage does not render a 3D preview before mesh generation. This pass intentionally did not add a new preview or alter the existing workflow; the existing mesh/face viewport remains in its current later-stage location.
- **Next:** Start the Mesh stage visual pass. Inspect a generated mesh in the browser, then refine mesh statistics, quality diagnostics, and viewport/control hierarchy.


### 2026-12-27 — Geometry and Mesh presentation pass

- **Geometry commit:** `ffa9a26` — Polish Geometry import and overview presentation.
- **Mesh commit:** `5592961` — Refine Mesh workspace and dark viewport presentation.
- **Geometry changes:** explicit empty-state message inside a named import container; neutral graphite STEP dropzone; grouped loaded-model geometry metrics; compact metric styling; neutral informational alerts.
- **Mesh changes:** added a compact summary row for nodes, tetrahedra, CAD faces, and minimum mean-ratio quality; added real pass/warning status messaging and a mean-quality/below-threshold summary. The existing viewport/control ratio and display controls remain unchanged.
- **Viewport theme:** Plotly face viewport now uses graphite paper/scene backgrounds, charcoal axis planes, neutral grid/axis typography, dark hover labels and legend, and neutral-grey unassigned face markers/mesh edges. Pressure and support colours remain amber and green because they encode load/support meaning.
- **Preserved:** mesh generation inputs and worker, quality assessment calculations and thresholds, mesh counts, face identities, viewport traces and selection data, stage order, and all state keys. Only presentation and the surfacing of existing quality fields changed.
- **Verification:** full test suite passed (123 tests); Ruff `--select F,I` passed. AppTest with a generated STEP block and real mesh state verified four summary metrics, the pass state, and a Plotly viewport. A separate AppTest verified the quality-warning presentation. Browser viewport checks at 1440px and 768px found no horizontal overflow. Plotly layout background values were verified as graphite. The sandbox's visible Chromium displayed a WebGL fallback message, so actual interactive 3D rendering/camera behaviour remains unverified in that environment.
- **Next:** inspect the Mesh viewport in a WebGL-capable local browser if possible, then continue to Setup presentation. Keep this renderer limitation recorded rather than treating it as a CAD rendering defect.


### 2026-12-27 — Setup control grouping pass

- **Commit:** `297ebc9` — Organise Setup workspace controls into panels.
- **Area:** Setup and shared viewport display controls.
- **Changes:** Grouped display controls, pressure input, pressure-face selection, fixed supports, and assignment review into separate named graphite panels. Placed selected-face count and selected area side by side to reduce vertical height. Added compact panel typography, metric styling, and neutral dark multiselect surfaces.
- **Preserved:** Existing pressure and support widget keys, callbacks, face IDs, face-selection logic, pressure values/units, fixed-support semantics, overlap validation, assignment review messages, and Plotly selection events.
- **AppTest verification:** Empty assignment state shows the existing incomplete-assignment warning; distinct pressure/support faces show the existing success state; overlapping faces show the existing error state. No exceptions in any state.
- **Regression verification:** Full suite remains at 123 passed; Ruff `--select F,I` and `git diff --check` passed.
- **Known gap:** The Setup stage has not yet been visually inspected in a real browser after panel grouping. Verify panel spacing and multiselect dropdown clipping before marking Setup visually complete.
- **Next:** Inspect Setup at desktop and 768px in a WebGL-capable browser if possible; then refine Solve readiness and Results presentation.


### 2026-12-27 — Solve and Results presentation pass

- **Commit:** `e063476` — Polish Solve and Results presentation.
- **Solve changes:** grouped static-analysis definition, readiness messages, and run action in a readiness panel; grouped successful solve metrics/force diagnostics/downloads in a completion panel; grouped failed-run diagnostics and downloads separately.
- **Results changes:** grouped result field/deformation controls and the structural contour/summary in dedicated panels. Static stress/displacement Plotly view now uses graphite scene and axis backgrounds, neutral typography, and a dark colourbar/hover treatment. Topology optimisation 3D view and history charts now use the same graphite presentation; retained material is neutral silver while removed material remains amber. The stress/displacement contour's Turbo data colour scale is preserved.
- **Preserved:** static solve button key, enable/disable conditions, solver invocation, solver output and error handling, download contents, FRD parsing, stress/displacement values, deformation scale semantics, topology optimisation calculations, active/removed element sets, and exported artifacts.
- **AppTest verification:** valid Setup state enables the static solve action. A synthetic FRD result fixture renders the structural results view and numerical summary without exceptions.
- **Regression verification:** full test suite passed (123 tests); Ruff `--select F,I` passed.
- **Known gaps:** no real CalculiX success/failure run was executed during this visual pass. Interactive Plotly/WebGL camera and selection behaviour still requires a WebGL-capable local browser. Setup/Solve/Results panels need visual inspection at desktop and 768px before declaring the UI pass complete.
- **Next:** local browser inspection of the full Geometry → Mesh → Setup → Solve → Results journey, including real solver output and downloads. Then complete cross-stage spacing/typography review and final regression checks.

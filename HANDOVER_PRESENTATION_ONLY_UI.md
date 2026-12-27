# CAD by Shiv — Presentation-Only UI Handover

**Prepared:** 2026-12-27  
**Purpose:** Carry the project into the next work session with a tightly constrained visual-polish objective.  
**Repository:** `sarkarshivaditya-lab/cad_by_shiv`

---

## 1. Next-session objective

Make the existing application look substantially more polished, deliberate, and professional **without changing its UX**.

This is a presentation-only pass. Preserve the current user journey, information architecture, workflow stages, navigation model, control locations and order, interaction patterns, and engineering task sequence. The goal is to improve the visual quality of the interface the user already knows—not to redesign how the application is used.

In practical terms, the next session should focus on visual treatment such as:
- Typography, font sizing, weight, and hierarchy.
- Consistent spacing, alignment, padding, and sizing.
- Surface, border, divider, and background treatment.
- Consistent styling of existing buttons, inputs, status messages, captions, and section headings.
- More coherent visual balance between the 3D viewport and the existing controls, without changing their arrangement or behavior.
- More polished presentation of existing result summaries, legends, metrics, and download controls.
- Small visual refinements to the existing sidebar and application header.

**Do not turn this into a UX redesign.** Do not reorganize stages, move controls to new locations, introduce new navigation, change labels or task order for the sake of redesign, add onboarding, hide controls behind new disclosure patterns, or create new workflows. If a change alters how a user finds, reaches, configures, or executes an existing task, it is outside this session's scope.

---

## 2. Repository and branch state

The new branch for the next work session is:

```
ui/presentation-only-handover
```

It was created directly from commit:

```
78cb9e2e2c5e9541ae857f621d090fd655911e28
```

That commit is the recorded head of the existing open draft PR #15 branch:

```
chore/v1-audit-and-baseline-cleanup
```

PR #15: https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/15

PR #15 is still open, draft, and unmerged at the time this handover was created. Its base is `main`, whose recorded baseline is:

```
b6f5996a50c95ebf4bc24090189ebc50cb424232
```

The new branch therefore inherits the audit/documentation cleanup and first UI pass from PR #15. It does not start from the old main branch. Do not merge PR #15 or the new branch as part of the handover task unless explicitly requested.

The branch creation was confirmed through GitHub. The local working copy has not been inspected or changed by this handover operation.

### Existing PR #15 context

PR #15 contains:
- V1 README, goals, progress, and audit documentation cleanup.
- Removal of the unused 65-file `vendor/topoopt` snapshot; the in-repository `cadshiv/optimization` implementation remains.
- A manual-only, guarded panic rollback workflow targeting the recorded V1 baseline.
- First-pass Streamlit shell and theme refinements.

Keep this work intact. Do not rebase the new branch onto `main` or discard the inherited work.

---

## 3. Current application and product baseline

CAD by Shiv is a Python/Streamlit structural CAD/FEA prototype. Its current stack includes:
- Streamlit for the application interface.
- Plotly for interactive 3D face selection and result visualization.
- Gmsh/OpenCASCADE for CAD geometry and tetrahedral meshing.
- meshio for mesh data handling.
- CalculiX for linear static FEA.
- PyVista/VTK for supporting visualization functionality.

The existing user workflow is:

1. Import and inspect STEP geometry.
2. Generate a C3D4 tetrahedral mesh and inspect mesh information.
3. Select CAD faces and configure fixed supports and surface pressure.
4. Run the static analysis using CalculiX.
5. Inspect stress/displacement results and export the report or solver files.

The application also contains an exploratory BESO topology optimization workflow. It is not the focus of this presentation-only task.

The application is a working engineering prototype, not a certified general-purpose CAE system. Existing warnings, engineering limitations, unit assumptions, and safety messaging must remain visible and accurate.

---

## 4. What has already changed visually

The inherited first UI pass made the following changes:

### Application shell
- Sidebar product identity changed to **CAD BY SHIV** with the **STRUCTURAL ANALYSIS** descriptor.
- Sidebar sections were made more distinct: workflow, project settings, and stage status.
- Current stage and stage-status markers were made more legible.
- The main page header now displays active model context when a model is loaded, or a static-FEA workspace descriptor otherwise.
- The current-stage indicator replaced a less useful workspace metric.
- The engineering prototype caution was shortened.

### Theme
The branch contains `.streamlit/config.toml` with a light neutral theme:
- Light grey workspace background.
- White secondary surfaces.
- Dark, high-contrast text.
- Restrained blue primary accent.
- Slightly differentiated light sidebar.

The theme was deliberately kept to options compatible with the project's declared Streamlit dependency range (`streamlit>=1.35`). Do not add newer configuration options without checking the installed Streamlit version and compatibility.

### Important qualification
The first pass was a source-level edit. The application had **not** been rendered and visually inspected after those changes when the progress record was written. The next session must not assume that the current shell is visually correct merely because the code was changed.

---

## 5. UX and behavior that must remain untouched

Treat the existing interaction model as a compatibility contract.

### Workflow and navigation
- Keep the current five workflow stages and their order: Geometry → Mesh → Setup → Solve → Results.
- Keep the existing sidebar workflow radio navigation and its current behavior.
- Keep project settings and stage status in their current locations.
- Keep the current stage-dependent availability of controls.
- Do not add a new wizard, page routing system, tabs, stepper, or alternate navigation.

### Geometry and mesh
- Preserve STEP upload behavior and model replacement behavior.
- Preserve geometry inspection, mesh generation, mesh-quality information, and existing status/error handling.
- Do not change mesh defaults, units, element type, mesh generation triggers, or numerical behavior.

### Face selection and boundary conditions
- Preserve Plotly face selection and the mapping from rendered face data to canonical CAD face IDs.
- Preserve face-selection behavior, selection mode, chart reruns, hover behavior, camera interaction, and reset behavior.
- Preserve pressure-face and fixed-support selection controls, their options, and their state persistence.
- Preserve pressure magnitude and material controls, including their existing values and update behavior.
- Preserve existing pressure direction cues, face markers, opacity, and mesh-edge controls.

### Solve and results
- Preserve the explicit solver action and its execution semantics.
- Preserve solver progress, errors, output handling, and result persistence.
- Preserve result-field selection, deformation scaling, stress/displacement display, legends, peak information, and statistics.
- Changing result display controls must not trigger another CalculiX solve.
- Preserve all existing downloads and export formats, including `.inp`, `.frd`, `.dat`, and `.sta`, along with the report export.
- Keep engineering warnings and limitations. Do not make results look more authoritative than they are.

### State and widget identity
Do not casually rename, remove, or repurpose Streamlit keys. Existing keys are part of the application's state behavior.

Known high-risk keys include:
- `cad_workflow_stage`
- `cad_face_picker` (Plotly chart key)
- `cad_pressure_face_widget`
- `cad_fixed_face_widget`
- `cad_material_widget`
- `cad_pressure_widget`

There are additional persistent `cad_*` session-state values. Trace readers and writers before changing any key. A visual-only task should not need to change them.

---

## 6. Explicitly out of scope

Do not do any of the following during the next session:

- Rework the UX, workflow, stage navigation, or information architecture.
- Move the viewport or existing controls into a different layout arrangement.
- Change widget labels, control order, control availability, or interaction semantics.
- Add features, settings, dashboards, onboarding, tooltips, or advanced panels unless a clearly existing visual defect requires a minimal clarification.
- Change FEA calculations, BESO behavior, mesh generation, CAD face identity, material data, loads, supports, units, solver settings, tolerances, or validation logic.
- Change report generation or file export behavior.
- Add dependencies, a frontend framework, a custom component library, or a new rendering engine.
- Use brittle CSS selectors that depend on Streamlit's private generated DOM classes, `data-testid` values, or unstable markup.
- Use `unsafe_allow_html=True` as a general styling mechanism or add custom JavaScript.
- Hide the Streamlit identity through brittle hacks.
- Claim that a visual issue is fixed without inspecting the rendered application.

If a genuine UX or functional defect is discovered, record it separately rather than silently expanding this visual-polish task. Ask before changing behavior.

---

## 7. Visual direction

Aim for a restrained, professional desktop engineering application. It should feel like a focused CAE tool, not a generic SaaS dashboard.

### Visual character
- Technical, precise, quiet, and utilitarian.
- Neutral light surfaces with a clear distinction between the application canvas, sidebar, and working regions.
- Dark readable primary text and subdued secondary metadata.
- One controlled blue accent for primary actions and active state.
- Status colours only where they communicate success, warning, or failure.
- Consistent typography and spacing.
- Clean alignment and consistent control heights.
- Borders and dividers used deliberately to define existing regions.
- The CAD/FEA viewport remains visually important; surrounding presentation should support it.

### Avoid
- Gradients and glassmorphism.
- Excessive rounded cards and decorative containers.
- Large marketing-style headings.
- Decorative animations.
- Too many competing accent colours.
- Heavy shadows and visual noise.
- Repeated status copy or duplicated data.
- Making every element a card.
- Over-customizing native Streamlit controls at the expense of stability.

The current theme is a starting point, not a requirement to preserve every exact colour. Adjust theme tokens if the rendered result shows a clear need, but keep the visual language coherent and restrained.

---

## 8. Recommended next-session execution plan

Work in small, reviewable increments. Do not rewrite the application in one pass.

### Step 1 — Establish the actual rendered baseline
Before editing:
- Read the root `SKILL.md` and relevant source modules.
- Launch the application from the user's existing local environment.
- Inspect the current interface at the normal desktop viewport.
- Capture or review the existing states/screenshots if available.
- Compare the rendered app with the first UI pass and identify actual visual defects.

Do not infer browser appearance from source alone.

### Step 2 — Define a presentation-only change list
Write a short list of visual adjustments only. For each proposed change, confirm:
- It does not move a control or change its position relative to other controls.
- It does not alter the task sequence or navigation.
- It does not change what a control does or when it appears.
- It does not require session-state or solver changes.

If any answer is no, exclude it from this task.

### Step 3 — Refine shared visual foundations
Prioritize the highest-leverage visual details:
- Theme tokens and consistent surface treatment.
- Typography hierarchy and text density.
- Spacing, padding, alignment, and section rhythm.
- Existing sidebar and header visual consistency.
- Existing buttons, inputs, status messages, and captions.

Prefer native Streamlit configuration and components. Use minimal scoped CSS only when native theming cannot address a demonstrated issue, and document the reason.

### Step 4 — Refine stage visuals without rearranging them
Inspect and polish the existing presentation in place:
- Geometry/import state.
- Mesh state.
- Setup and face-selection state.
- Solve readiness and completed state.
- Results and export state.

Preserve current control order and layout relationships. Adjust only styling, typography, spacing, and surface presentation.

### Step 5 — Verify that this remained presentation-only
- Review the diff and reject accidental changes to workflow or engineering logic.
- Confirm no widget keys, chart keys, callbacks, or solver calls were changed.
- Run focused tests if any code path beyond styling was touched.
- Run the full `python -m pytest` suite before declaring the pass complete.
- Manually inspect the real browser at desktop and a narrower viewport.
- Verify face selection, camera controls, and result display still behave as before.
- Verify result selector/deformation-scale changes do not trigger another solve.
- Record exactly which states were inspected and which checks were not performed.

Do not report a visual verification unless a real rendered application was inspected.

---

## 9. Repository instructions and engineering safeguards

The root `AGENTS.md` and `SKILL.md` are authoritative for repository work. The key principles are:

- Read existing implementation and callers before editing.
- Make the smallest complete change.
- Reuse existing architecture and dependencies.
- Do not add speculative abstractions or dependencies.
- Preserve validation, error handling, and data safety.
- For FEA work, state assumptions and validation limits; never imply certification.
- For Streamlit, prefer native theme/layout/widgets.
- Preserve stable widget keys and session-state behavior.
- Do not place expensive mesh or solver work in hidden tabs/expanders/containers.
- Preserve Plotly chart identity, selection callbacks, selection mode, face-ID mapping, camera, hover, and contour semantics.
- Use AppTest for supported state/widget checks, but real browser inspection is still required for Plotly interactions.
- State what was not checked and any material risk.

The specialized UI skill files referenced by `SKILL.md` are:
- `.agents/skills/cadshiv-ui-design/SKILL.md`
- `.agents/skills/streamlit-ui/SKILL.md`

Read them if needed before implementation.

---

## 10. Known risks and unresolved verification

- The first UI pass has not yet been confirmed in a live browser after its changes.
- The full current application state matrix has not been visually verified on this branch.
- Plotly's real browser-side selection and camera behavior cannot be validated from source inspection alone.
- Narrow viewport behavior has not been established.
- The inherited PR #15 still requires its own local application walkthrough, solver smoke test, and CI review before merge.
- The last recorded test result of 104 passing tests was user-reported historical evidence. It is not a fresh test run on this new branch.
- GitHub Actions was reported queued during the first UI pass; check current status rather than assuming a result.

Do not conflate inherited PR #15 verification requirements with the new presentation-only task.

---

## 11. Suggested local start commands

From the existing local repository, preserve any uncommitted work first. Then fetch and check out the new branch:

```bash
git fetch origin
git switch ui/presentation-only-handover
git pull --ff-only origin ui/presentation-only-handover
```

Launch the existing environment:

```bash
streamlit run app.py
```

Do not create a new clone or virtual environment unless the existing local setup is actually unavailable.

---

## 12. Definition of done

The next session is complete when:

1. The app has a noticeably more professional and consistent visual presentation.
2. The existing UX is unchanged: same workflow, stage navigation, control locations/order, labels, interaction patterns, and task sequence.
3. The existing engineering behavior, session-state contract, solver behavior, and exports are unchanged.
4. Plotly face selection and result visualization remain functional.
5. The visual changes are supported by real browser inspection, not source-only assumptions.
6. The relevant and full test results are recorded accurately.
7. The changes are committed to `ui/presentation-only-handover` in small, reviewable commits.
8. No merge into `main` is performed without separate review and explicit approval.

**Guiding rule:** Make the existing experience look finished. Do not change how the experience works.


---

## 13. User-authorized navigation update — 2026-12-27

After this handover was prepared, the user explicitly approved a limited navigation/layout change. This section supersedes earlier statements that required the sidebar navigation to remain in place. No other workflow redesign is authorized by this update.

### Implemented shell

- The five workflow stages remain in the original order: Geometry → Mesh → Setup → Solve → Results.
- Workflow navigation is now a top-bar selectbox using the existing `cad_workflow_stage` key.
- Project settings are in a compact top-bar popover. The existing target element size and material controls, values, and callbacks are retained.
- Stage status is in a separate top-bar popover.
- The sidebar is collapsed by default.
- Existing face-selection multiselects, viewport controls, solve action, result selectors, and exports remain in their existing stage layouts.
- The theme is now dark graphite/charcoal with neutral silver as the primary accent. Status colours remain for warnings and other meaningful feedback.

### Latest implementation commit

`c09038a0a7e9f3fc2f87b11fd70b9198d36a2013` — Move workflow navigation into compact top bar.

### Verification recorded for this update

- Streamlit 1.69.0 runtime.
- Streamlit AppTest rendered all five stages without exceptions.
- Playwright confirmed the workflow dropdown contains the five original stages, and both top-bar popovers open.
- Desktop and 768px viewport checks showed no horizontal overflow.
- Full test suite passed (123 tests). The existing PyVista extract_surface future warning remains.

### Remaining visual verification

The shell/empty Geometry state has been inspected in a real browser. A loaded STEP model, mesh, selected-face state, solver-running/completed state, stress/displacement result states, exports, and real Plotly camera/selection behavior have not yet been manually inspected after this navigation change. Verify these before calling the overall UI polish complete.

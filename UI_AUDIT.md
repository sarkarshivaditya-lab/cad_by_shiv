# CAD by Shiv — UI/UX Audit and Redesign Plan

**Audit scope:** Current `app.py`, the CAD face and result visualization modules, repository UI skills, current theme, and user-supplied screenshots of the mesh/setup, successful solve, stress contour, and displacement contour states.

**Audit outcome:** The existing FEA workflow is demonstrable, but the interface is still a single-page Streamlit prototype. The next work should restructure the user experience, not change the engineering pipeline.

## 1. Current experience

The current application follows this sequence on one long page:

1. Sidebar: model setup (element size and material) and a static four-line workflow list.
2. Main page: title, prototype warning, STEP uploader, geometry overview.
3. Model workspace: 3D face-selection viewport and display/pressure/face/support controls.
4. Static analysis: readiness message and solve button.
5. Successful solve: numerical summary, file downloads, and limitations warning.
6. Structural results: result-field selector, deformation scale, contour viewport, peak location, and percentile values.

The application has useful capabilities, but they are not presented as a cohesive sequence of engineering workspaces.

## 2. Findings

### High-priority experience issues

| ID | Finding | User impact | Direction |
|---|---|---|---|
| UI-01 | Geometry, setup, solve, downloads, and results are all rendered in one long vertical flow. | Users scroll between tasks and can lose the relationship between setup and results. | Introduce clear workflow navigation and stage-specific content. |
| UI-02 | The sidebar combines persistent model settings with a static workflow list. | The workflow list does not communicate actual completion, blockers, or current stage. | Use a compact workflow navigator with state and a separate contextual settings area. |
| UI-03 | The model viewport and its controls compete for space in a fixed two-column layout. | The model can feel cramped, while controls become a long stack. | Make the viewport dominant and let controls be contextual to the active task. |
| UI-04 | The results viewer is below the solve summary and downloads on the same page. | The contour is not presented as a distinct post-processing environment. | Create a dedicated Results workspace with field, legend, deformation, and statistics controls. |
| UI-05 | Material and mesh settings are distant from the model preparation controls. | Users must mentally connect global sidebar settings with the current model and mesh. | Keep project-level context persistent, but show a compact active model/mesh summary in the workspace. |
| UI-06 | Important information is repeated or spread across captions, warnings, metrics, and controls. | The user has to scan the page to understand readiness and current analysis state. | Use a single clear stage status and concise summaries; avoid duplicate status copy. |

### Visual consistency issues

- The page has no strong application header or clear project/model identity.
- The default Streamlit page chrome and sidebar are prominent; the sidebar uses substantial width without providing active navigation.
- Heading sizes and section hierarchy are inconsistent. Large Streamlit metric values dominate even when the 3D model should be the focus.
- Panels rely on default spacing and separators rather than a deliberate surface hierarchy.
- The 3D result view, legend, and peak statistics are visually separated by large vertical gaps.
- The theme is a useful light starting point, but the visual language is not yet consistently applied across controls, status messages, viewport, and result presentation.
- The screenshots show the contour itself is legible; the main problem is how the surrounding workspace is organised.

### Functional and state risks to protect

These are not merely styling details and must be handled deliberately during the redesign:

- Plotly chart key `cad_face_picker`, selection mode, rerun callback, customdata-to-canonical-face-ID mapping, and session-state ordering must remain intact.
- The face-selection and support multiselect keys are part of the existing Streamlit state contract.
- Changing mesh settings and generating a new mesh must not leave results from an older mesh looking current. The current mesh-generation path resets face selections but does not visibly clear all prior solve/result state.
- Changing material, pressure, or face assignments after a solve must not cause an earlier result to be mistaken for the current setup.
- The solver workspace and result files must remain accessible after a successful solve and while changing result display settings.
- Result-field and deformation-scale changes must not rerun CalculiX.
- Existing file exports must remain available: `.inp`, `.frd`, `.dat`, and `.sta`.
- The current code runs STEP inspection on page reruns inside a temporary workspace. Any future optimisation must preserve error handling and not introduce stale file references.
- The 3D viewport must retain orbit, zoom, pan, hover, face markers, mesh-edge visibility, opacity, pressure-direction cues, and camera reset.

## 3. Design direction

Build a restrained desktop CAE interface with the following structure:

- **Application header:** product identity, current model/file, current workflow stage, and high-value actions/status.
- **Workflow navigation:** Geometry → Mesh → Setup → Solve → Results, with clear current/completed/blocked states. Keep it compact and persistent.
- **Main viewport:** largest visual region in geometry, setup, and results workspaces. Avoid competing large metric cards.
- **Context panel:** controls relevant to the active stage only. Keep advanced display and diagnostic controls discoverable without making the default view dense.
- **Stage summary:** a compact status strip for the model, mesh, material, load/support state, or solve state as appropriate.
- **Results workspace:** a distinct post-processing layout with the 3D contour as the focus, field/scale controls adjacent to it, and numerical summaries and downloads grouped nearby.

### Visual system

Use the existing Streamlit theme as the foundation. Keep the palette restrained and technical:

- Neutral light workspace and slightly differentiated panel surfaces.
- Dark, high-contrast text and muted secondary metadata.
- One controlled blue accent for primary actions and active navigation.
- Status colours reserved for success, warning, and error states.
- Consistent spacing, typography hierarchy, borders, and control widths.
- Avoid gradients, glass effects, oversized marketing-style headings, and decorative cards.

Do not attempt to hide all Streamlit identity through brittle CSS. Use native components first. Any unavoidable CSS must target a stable, authored container and have a specific documented reason.

## 4. Proposed implementation sequence

1. **Application shell:** establish compact header, stage navigation, consistent page width, and persistent model status. Do not change solver or mesh behavior.
2. **Geometry and mesh workspace:** consolidate import, geometry summary, mesh controls, viewport, and face selection into a clear preparation workspace.
3. **Setup workspace:** present material, pressure, loaded faces, and fixed supports together with clear validation and viewport context.
4. **Solve and Results workspaces:** make solve status, numerical summary, contour viewer, diagnostics, and exports coherent and easy to navigate.
5. **State hardening:** invalidate stale results when a new mesh/model or changed analysis setup makes them obsolete, preserving existing session-state semantics where valid.
6. **Visual and workflow verification:** inspect empty, imported, meshed, selected, ready-to-solve, solving, completed, stress, displacement, and export states at desktop and narrower widths.

Each stage should be implemented in a small, reviewable commit. Do not change FEA algorithms, units, material properties, pressure conventions, boundary conditions, solver settings, or validation claims as part of the UI work.

## 5. Verification plan

- Run focused tests after each code change and the full `python -m pytest` suite before declaring a phase complete.
- Use Streamlit AppTest for supported widget and state checks.
- Manually inspect real browser screenshots for Plotly camera, hover, selection, and viewport sizing; AppTest cannot replace these checks.
- Verify that changing result display controls does not trigger another solve.
- Check the full workflow at a normal desktop viewport and a narrower viewport.
- Record precisely which states were actually checked. Do not claim browser verification from source inspection alone.

## 6. Current audit evidence and limitations

- Source inspection covered `app.py`, `cadshiv/face_view.py`, `cadshiv/results_view.py`, the current theme, relevant face/result tests, and project UI instructions.
- Supplied screenshots covered mesh/setup, successful solve/downloads, stress contour, and displacement contour.
- The empty state, live solving state, failure state, and narrower viewport have not yet been captured in a real browser during this audit.
- No application runtime, test suite, or browser session was executed as part of this source-level audit.

**Immediate next task:** implement the application shell and workflow navigation without changing the engineering workflow.

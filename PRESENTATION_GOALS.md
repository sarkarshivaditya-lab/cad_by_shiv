# Presentation Refinement Goals

## Primary goal
Make CAD by Shiv look and feel like a coherent, professional desktop engineering application suitable for a Version 1 demonstration, while preserving the existing user experience and engineering behaviour.

This is a presentation-only workstream. Improve visual clarity, hierarchy, consistency and polish without redesigning the workflow or introducing new engineering features.

## Non-negotiable constraints
- Preserve the existing Geometry → Mesh → Setup → Solve → Results workflow and navigation.
- Preserve all user interactions, control labels, defaults, widget keys, callbacks, session-state semantics and stage transitions unless a change is strictly required to fix a verified presentation defect.
- Do not change geometry processing, mesh generation, face identity, load/support definitions, solver inputs, numerical calculations, result interpretation or file exports.
- Do not change the meaning or scale of engineering plots, contours, pressure arrows or topology results.
- Keep changes scoped to presentation: CSS, Plotly visual styling, spacing, typography, panel composition and visual feedback.
- Maintain readable contrast, clear status communication and usable layouts at desktop and tablet widths.
- Avoid adding decorative elements that compete with the CAD model or engineering data.

## Visual direction
Use a restrained graphite engineering-workstation aesthetic:
- Consistent dark neutral surfaces and subtle borders.
- Clear hierarchy between workspace title, contextual guidance, engineering viewport and controls.
- Neutral, legible typography and compact but comfortable spacing.
- CAD geometry should remain the visual focus; mesh edges and grids must support inspection rather than overwhelm the model.
- Use existing semantic colours consistently: amber for pressure, green for fixed supports, and neutral tones for unassigned geometry.
- Make panels feel like parts of one application rather than unrelated Streamlit widgets.

## Work plan
1. **Mesh workspace:** refine surface shading, mesh-edge contrast, scene grid and control-panel composition. Preserve face selection and camera interactions.
2. **Geometry workspace:** refine import and geometry-summary presentation.
3. **Setup workspace:** improve grouping and hierarchy for pressure, face selection, fixed supports and assignment review.
4. **Solve workspace:** refine readiness, progress, completion and failure presentation.
5. **Results workspace:** refine result controls, plots, metrics, legends and topology-result presentation without changing data or interpretation.
6. **Responsive and consistency pass:** inspect desktop and tablet widths, verify typography, spacing, panel alignment and visual states across all five stages.

## Verification and acceptance criteria
- Existing automated tests continue to pass.
- Ruff and diff checks pass.
- No duplicate Streamlit element keys or runtime rendering errors.
- Existing controls and workflow interactions behave exactly as before.
- Plotly face selection, hover, camera orbit/zoom/pan, pressure arrows and assignment colours remain functional.
- Static analysis, result viewing and exports remain unchanged.
- Review screenshots of every workflow stage at desktop width and at a narrower tablet-like width.
- Any visual change that risks altering UX or engineering meaning must be reverted.

## Current execution focus
Mesh viewport, Geometry, Setup, Solve and Results presentation refinements have been implemented and visually reviewed at desktop width. The Solve material metric now allows long material names to wrap. Remaining acceptance work: run the full test/lint/diff checks locally and inspect tablet-width layouts across all stages. No workflow or solver behaviour is to be changed.

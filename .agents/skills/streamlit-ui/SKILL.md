---
name: streamlit-ui
description: Use when implementing or modifying CAD by Shiv's Streamlit interface, layout, theme, widgets, navigation, Plotly charts, session state, or UI tests.
---

# Streamlit UI implementation for CAD by Shiv

Use this skill together with `cadshiv-ui-design`. It translates the product design into maintainable Streamlit code while protecting the existing CAD/FEA workflow.

## Before editing

- Inspect `pyproject.toml`, the active environment's installed Streamlit version, `app.py`, relevant `cadshiv/` modules, and tests.
- The dependency currently declares `streamlit>=1.35`; do not assume APIs from the newest Streamlit release are available. Check the installed version and consult version-matched official docs before using newer parameters or components.
- Read the official guidance:
  - [Streamlit best practices](https://docs.streamlit.io/develop/concepts/design/best-practices)
  - [Theming](https://docs.streamlit.io/develop/concepts/configuration/theming)
  - [Layouts and containers](https://docs.streamlit.io/develop/concepts/design/layouts-and-containers)
  - [Multipage navigation](https://docs.streamlit.io/develop/concepts/multipage-apps/overview)
  - [Plotly charts](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart)
  - [App testing](https://docs.streamlit.io/develop/api-reference/app-testing)
- Check the existing Plotly event-selection behavior before changing chart keys, chart placement, or rerun behavior.

## Implementation rules

- Prefer native Streamlit layout, widgets, status elements, and theme configuration. Prefer `.streamlit/config.toml` for global colors, fonts, borders, and radii.
- Do not style Streamlit by targeting private generated class names, `data-testid`, or unstable DOM structure. Use custom CSS only when native theming/layout cannot meet a documented requirement; scope any unavoidable CSS to a stable keyed container and document why it is needed.
- Do not use `unsafe_allow_html=True` as a general styling system. Do not enable JavaScript in `st.html` for this application.
- Do not add a third-party component or frontend framework just to imitate a sidebar, tab bar, card, or navigation pattern already supported by Streamlit.
- Use descriptive labels, sentence case, Material Symbols icons where supported, and explicit engineering units. Never use an empty widget label.
- Give widgets stable, unique keys. Preserve existing keys when possible because they are part of Streamlit's state behavior.
- Initialize and manage `st.session_state` deliberately. Do not rename or clear existing session keys without tracing every reader and writer.
- Avoid placing expensive mesh generation or solver work inside tabs, expanders, or other containers that execute while hidden. Keep native Gmsh work isolated in the existing worker process and run meshing/solver actions only on explicit user action.
- Do not change the semantics or timing of solver execution while rearranging presentation.
- Preserve Plotly selection callbacks, `selection_mode`, chart identity, and event-to-face-ID mapping. A chart re-key or re-render can reset the camera or selection; test these behaviors explicitly.
- Keep 3D scientific visualization in Plotly unless a measured requirement justifies another renderer. Preserve camera controls, hover, selection, aspect ratio, mesh overlays, contour units, and colorbar semantics.
- Prefer small presentation functions/modules for repeated panels. Keep engineering calculations and solver orchestration out of UI-only helpers.
- Use `st.form` only when batching inputs is appropriate; do not make a solver action happen on every widget rerun.
- Keep expensive computations after the fast UI shell where practical. Use caching only for deterministic reusable work; never cache mutable per-user solver workspaces or results across incompatible models.

## Verification

- Run relevant tests after each change and the full `python -m pytest` suite before declaring completion.
- Use Streamlit AppTest for widget/state behavior where it can cover the flow, but do not treat AppTest as a substitute for checking Plotly's real browser-side 3D interactions.
- Manually verify the real app at: no model, STEP inspected, mesh generated, faces selected, loads/supports configured, solver running, solver completed, stress contour, displacement contour, and report/deck downloads.
- Verify that changing a result selector or deformation scale does not rerun CalculiX or discard the last completed analysis.
- Check a normal desktop viewport and a narrower viewport. Confirm that controls remain reachable and the model viewport remains usable.
- Record tests actually run, screenshots checked, and any unverified browser-only behavior. Never imply numerical correctness or engineering certification from UI tests.

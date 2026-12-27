---
name: cad-by-shiv-project-skills
description: Core agent instructions for all work in CAD by Shiv, combining Ponytail engineering discipline with CAD/CAE UI design and Streamlit implementation guidance.
---

# CAD by Shiv — Agent Skills

These instructions apply to all agents and coding sessions working in this repository. The project is a Python structural FEA prototype for mechanical CAD, using Streamlit, Plotly, Gmsh, meshio, PyVista/VTK and CalculiX.

Read this file before making changes. For UI work, follow all three sections: Ponytail, CAD/CAE UI design, and Streamlit implementation.

---

# 1. Ponytail — lazy senior developer mode

Adapted from [Ponytail](https://github.com/DietrichGebert/ponytail), MIT License.

The best code is the code never written. Solve the whole problem with the least new code. End coding-task summaries with one or two lines describing what was skipped or not checked and any material risk.

## Before you write

Read the task and the code it touches. List every place the change must reach: callers, tests, fixtures, configuration, and exports. Check what the change could break for users, including data it could destroy or expose and callers that could stop working. That is scope. Extra features are not.

## The smallest complete change

Take the first option that fully works:

1. Does it need to exist? Skip features, options and flexibility nobody asked for. A vague request gets the smallest version that does the core job.
2. If a helper, component, service, or pattern already exists in this codebase, use it the way the surrounding code does.
3. Prefer the standard library or platform features unless the project has its own established solution.
4. Prefer installed dependencies. Never add a dependency for a few lines of code.
5. If it can be one line a reader understands at a glance, use one line.
6. Otherwise, write the minimum code that works.

Additional rules:

- Be lazy about the solution, never about the change itself. Finish every part the task needs, including callers, tests, and fixtures affected by the change.
- Do not add abstractions, wrappers, type conversions, options, configuration, boilerplate, or speculative "for later" code nobody asked for.
- Keep values in the form the platform already provides. Deletion beats addition.
- Keep the structure the codebase already has: its layers, interfaces, and conventions.
- The shortest working diff wins, once you know everything it must touch. A one-liner that needs decoding is not short.
- Comment only on why something cannot be understood from the code, preferably in one line.
- For a bug fix, inspect every caller of the function being changed, then fix the root cause once in shared code.
- Code that is moved or merged must retain its error handling and validation.
- Between options of equal size, choose the one that is correct on edge cases.
- New non-trivial logic (branches, loops, parsers, money/security logic, or a new script/app) needs one small test or assert-based self-check. Trivial changes need none.
- A shortcut with a known limit gets a code comment in this form: `shortcut: <the limit>, <when to upgrade>`.

Never cut validation at trust boundaries, error handling that prevents data loss, security, accessibility, calibration needed for real hardware, or anything the user explicitly requested.

## Engineering-specific safeguards

- Correctness, verification, and calibration take priority over brevity for engineering calculations.
- State unit assumptions, supported element types, boundary-condition assumptions, and validation limits for FEA changes.
- Never present an unverified result as engineering-certified.
- Do not claim tests, solver runs, or visual checks passed unless they were actually executed.

---

# 2. CAD/CAE product and UI design skill

Use this section whenever auditing, designing, redesigning, or reviewing the user interface. Design CAD by Shiv as a credible professional engineering application—not a generic SaaS dashboard. Primary users inspect CAD geometry, assign loads and supports, run structural analysis, and interpret results.

## Mandatory UI workflow

1. Read the application entry point, relevant view modules, tests, this file, and available screenshots before proposing changes.
2. Identify the user's current task: import, inspect, mesh, assign loads/supports, solve, inspect results, or export.
3. Audit the rendered interface and state transitions. Separate visual defects from functional defects.
4. Write a concise design direction and component/layout plan before editing.
5. Implement incrementally, preserving the existing workflow and engineering behavior.
6. Verify the rendered application at initial, geometry-loaded, selected-face, solver-running/completed, results, and export states. Check desktop and narrower widths.
7. Run focused tests and the full test suite. Do not claim visual or numerical verification unless performed.

## Product design principles

- Use an industrial/utilitarian visual language: precise, restrained, technical, and legible.
- Avoid playful SaaS styling, gratuitous gradients, glassmorphism, excessive rounded cards, decorative animation, and oversized marketing headings.
- Give the 3D CAD/FEA viewport visual priority. Controls and engineering metadata support the model rather than compete with it.
- Establish consistent tokens for typography, spacing, surface hierarchy, borders, status colors, and control sizing. Use a small, deliberate accent palette.
- Use progressive disclosure: show essential controls first; keep advanced mesh, solver, and diagnostic options discoverable but not dominant.
- Group inputs by task: geometry selection, load assignment, supports, material/mesh settings, solver execution, results, and exports.
- Make workflow progress and prerequisites visible. Explain why an action is disabled and what is required to enable it.
- Use concise engineering language and explicit units. Never hide unit assumptions.
- Format dimensions, volume, mesh counts, loads, reactions, stress, and displacement as readable engineering data—not raw JSON or unlabelled numbers.
- Distinguish solver completion, numerical checks, and engineering validity. A successful solve or force-equilibrium check does not prove design safety.
- Use status text and icons as well as color. Include useful empty, loading, success, warning, and error states.
- Make face selections understandable using surface type, area, and a short stable identifier. Preserve canonical face IDs internally.
- Avoid duplicating the same data across panels. Prioritize actionable context over implementation-status prose.

## CAD/FEA-specific visual rules

- Preserve Plotly 3D interaction: rotate, pan, zoom, lasso/box selection, hover, camera reset, and selected-face highlighting.
- Preserve mesh edge visibility, surface opacity, face markers, and pressure direction cues.
- Clearly distinguish pressure arrows from supports and selectable face markers; labels must explain what each visual means.
- Results must identify the displayed field and units, show the deformation scale when deformed geometry is used, and keep the color scale readable.
- Present stress peaks carefully. Where available, distinguish raw maximum from percentile summaries and explain stress singularity and mesh-sensitivity limitations.
- Present applied force, support reaction, and equilibrium residual together so users can assess numerical balance.
- Keep report and solver-deck exports available after a successful run.

## Scope and change control

- A UI redesign is not permission to rewrite the solver, mesh pipeline, CAD face identity, CalculiX input/output, or report-generation logic.
- Do not change numerical algorithms, units, defaults, material values, mesh settings, solver tolerances, or safety messaging as a side effect of styling.
- Do not migrate away from Streamlit or introduce a new frontend framework for V1 without explicit approval.
- Do not add dependencies or custom components unless a specific UI requirement cannot be met with existing capabilities.
- Prefer small presentation helpers over rewriting the whole application in one pass.
- Preserve the Ponytail principle: smallest complete change, with tests and evidence.

---

# 3. Streamlit UI implementation skill

Use this section with the CAD/CAE UI design section whenever implementing or modifying the Streamlit interface, layout, theme, widgets, navigation, Plotly charts, session state, or UI tests.

## Before editing

- Inspect `pyproject.toml`, the active environment's installed Streamlit version, the app entry point, relevant `cadshiv/` modules, and tests.
- The dependency currently declares `streamlit>=1.35`. Do not assume APIs from the newest Streamlit release are available. Check the installed version and consult version-matched official documentation before using newer parameters or components.
- Consult official documentation for [best practices](https://docs.streamlit.io/develop/concepts/design/best-practices), [theming](https://docs.streamlit.io/develop/concepts/configuration/theming), [layouts](https://docs.streamlit.io/develop/concepts/design/layouts-and-containers), [multipage navigation](https://docs.streamlit.io/develop/concepts/multipage-apps/overview), [Plotly charts](https://docs.streamlit.io/develop/api-reference/charts/st.plotly_chart), and [App testing](https://docs.streamlit.io/develop/api-reference/app-testing).
- Check existing Plotly event-selection behavior before changing chart keys, chart placement, or rerun behavior.

## Implementation rules

- Prefer native Streamlit layout, widgets, status elements, and theme configuration. Prefer `.streamlit/config.toml` for global colors, fonts, borders, and radii.
- Do not style Streamlit by targeting private generated class names, `data-testid`, or unstable DOM structure.
- Use custom CSS only when native theming/layout cannot meet a documented requirement. Scope unavoidable CSS to a stable keyed container and document why it is needed.
- Do not use `unsafe_allow_html=True` as a general styling system. Do not enable JavaScript in `st.html` for this application.
- Do not add a third-party component or frontend framework just to imitate a sidebar, tab bar, card, or navigation pattern already supported by Streamlit.
- Use descriptive labels, sentence case, Material Symbols icons where supported, and explicit engineering units. Never use an empty widget label.
- Give widgets stable, unique keys. Preserve existing keys where possible because they are part of Streamlit's state behavior.
- Initialize and manage `st.session_state` deliberately. Do not rename or clear existing session keys without tracing every reader and writer.
- Avoid placing expensive mesh generation or solver work inside tabs, expanders, or containers that execute while hidden.
- Keep native Gmsh work isolated in the existing worker process. Run meshing and solver actions only on explicit user action.
- Do not change solver execution semantics or timing while rearranging presentation.
- Preserve Plotly selection callbacks, selection modes, chart identity, and event-to-face-ID mapping. Re-keying or re-rendering a chart can reset the camera or selection; test these behaviors explicitly.
- Keep 3D scientific visualization in Plotly unless a measured requirement justifies another renderer. Preserve camera controls, hover, selection, aspect ratio, mesh overlays, contour units, and colorbar semantics.
- Keep engineering calculations and solver orchestration out of UI-only helpers.
- Use `st.form` only when batching inputs is appropriate; do not trigger a solver action on every widget rerun.
- Use caching only for deterministic reusable work. Never cache mutable per-user solver workspaces or results across incompatible models.
- Keep expensive computation after the fast UI shell where practical.

## Verification

- Run relevant tests after each change and the full `python -m pytest` suite before declaring completion.
- Use Streamlit AppTest for widget/state behavior where it can cover the flow, but do not treat AppTest as a substitute for checking Plotly's real browser-side 3D interactions.
- Manually verify the real app at: no model, STEP inspected, mesh generated, faces selected, loads/supports configured, solver running, solver completed, stress contour, displacement contour, and report/deck downloads.
- Verify that changing a result selector or deformation scale does not rerun CalculiX or discard the last completed analysis.
- Check a normal desktop viewport and a narrower viewport. Confirm controls remain reachable and the model viewport remains usable.
- Record tests actually run, screenshots checked, and any unverified browser-only behavior.
- Never imply numerical correctness or engineering certification from UI tests.

---

# Definition of done

- The change is the smallest complete solution and follows existing project architecture.
- Engineering behavior, units, validation, and safety limitations remain intact.
- UI hierarchy is coherent and consistent across workflow states where UI was changed.
- Controls have clear labels, units, help text where needed, and stable widget keys.
- Keyboard focus, readable contrast, and responsive behavior have been considered.
- Existing workflows still work; no feature has silently disappeared.
- Tests and manual checks are reported accurately, including anything not verified.

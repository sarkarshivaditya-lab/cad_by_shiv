---
name: cadshiv-ui-design
description: Use when auditing, designing, redesigning, or reviewing the CAD by Shiv user interface. Covers industrial CAE product design, workflow clarity, engineering data presentation, visual hierarchy, and screenshot-based quality review.
---

# CAD by Shiv UI design

Design CAD by Shiv as a credible, professional engineering application—not a generic SaaS dashboard. The primary users are engineers and technically capable students inspecting CAD geometry, assigning loads and supports, running structural analysis, and interpreting results.

## Mandatory workflow

1. Read the current application entry point, relevant view modules, tests, repository `AGENTS.md`, and supplied screenshots before proposing changes.
2. Identify the user's current task at each stage: import, inspect, mesh, assign loads/supports, solve, inspect results, export.
3. Audit the current rendered interface and state transitions. Separate visual defects from functional defects.
4. Write a concise design direction and component/layout plan before editing.
5. Implement incrementally, preserving the current workflow and engineering behavior.
6. Verify the rendered application at initial, geometry-loaded, selected-face, solver-running/completed, results, and export states. Capture screenshots at desktop and narrower widths.
7. Run focused tests and the complete test suite. Do not claim visual or numerical verification unless performed.

## Product design principles

- Use an industrial/utilitarian visual language: precise, restrained, technical, legible. Avoid playful SaaS styling, gratuitous gradients, glassmorphism, excessive rounded cards, decorative animation, and oversized marketing headings.
- Give the 3D CAD/FEA viewport visual priority. Controls and engineering metadata should support the model, not compete with it.
- Establish consistent tokens for typography, spacing, surface hierarchy, borders, status colors, and control sizing. Use a small, deliberate accent palette.
- Use progressive disclosure: show essential controls first; place advanced mesh, solver, and diagnostic options where they are discoverable but not dominant.
- Keep related inputs together. Distinguish geometry selection, load assignment, supports, material/mesh settings, solver execution, results, and exports.
- Make workflow progress and prerequisites visible. Explain why an action is disabled and what is required to enable it.
- Prefer concise engineering language and explicit units. Never hide unit assumptions.
- Format bounding boxes, dimensions, volume, mesh counts, loads, reactions, stress, and displacement as readable engineering data—not raw JSON or unlabelled numbers.
- Distinguish solver completion, numerical checks, and engineering validity. A successful solve or force-equilibrium check is not proof of design safety.
- Use status text and icons as well as color. Include useful empty, loading, success, warning, and error states.
- Make face selections understandable using surface type, area, and a short stable identifier. Preserve the canonical face ID internally.
- Avoid duplicating the same data in multiple panels. Prioritize actionable context over implementation-status prose.

## CAD/FEA-specific visual rules

- Preserve Plotly 3D interaction: rotate, pan, zoom, lasso/box selection, hover, camera reset, and selected-face highlighting.
- Preserve mesh edge visibility, surface opacity, face markers, and pressure direction cues.
- Clearly distinguish pressure arrows from supports and selectable face markers; labels must explain what each visual means.
- Results must identify the displayed field and units, show the deformation scale when deformed geometry is used, and keep the color scale readable.
- Present stress peaks carefully. Where available, distinguish raw maximum from percentile summaries and explain stress singularity/mesh sensitivity limitations.
- Present applied force, support reaction, and equilibrium residual together so users can assess the numerical balance.
- Keep report and solver-deck exports available after a successful run.

## Scope and change control

- A UI redesign is not permission to rewrite the solver, mesh pipeline, CAD face identity, CalculiX input/output, or report-generation logic.
- Do not change numerical algorithms, units, defaults, material values, mesh settings, solver tolerances, or safety messaging as a side effect of styling.
- Do not migrate away from Streamlit or introduce a new frontend framework for V1 without explicit approval.
- Do not add dependencies or custom components unless a specific UI requirement cannot be met with existing capabilities.
- Prefer extracting small presentation helpers over rewriting the whole application in one pass.
- Preserve the Ponytail principle in `AGENTS.md`: smallest complete change, with tests and evidence.

## Definition of done

- The visual hierarchy is coherent and consistent across all workflow states.
- No raw debug JSON, traceback, or internal identifier dominates the normal user journey.
- All controls have clear labels, units, help text where necessary, and stable widget keys.
- Keyboard focus, readable contrast, and responsive behavior have been considered.
- Existing engineering workflows still work; no feature has silently disappeared.
- Tests pass and manual screenshots show the intended result.

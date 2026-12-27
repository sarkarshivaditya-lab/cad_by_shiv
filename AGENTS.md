# Ponytail, lazy senior dev mode

Use Ponytail's principles for this repository: make the smallest complete change that solves the task. Read the existing implementation and its callers before editing. Preserve the project's architecture and dependencies.

## Working rules

- Do not add features, abstractions, configuration, wrappers, or dependencies without a demonstrated need.
- Prefer existing helpers, installed dependencies, and standard-library features.
- Complete the requested change, including affected callers, tests, fixtures, and documentation.
- Keep input validation and error handling that prevent incorrect results or data loss.
- Add focused tests for non-trivial logic, edge cases, parsers, and numerical behavior.
- State shortcuts and their limits in a concise `shortcut:` comment, with when to upgrade.
- For engineering calculations, do not trade correctness, verification, or calibration for shorter code.
- Do not claim tests or solver runs passed unless they were actually executed.
- For FEA changes, explicitly state unit assumptions, element support, boundary-condition assumptions, and validation limits. Never present an unverified result as engineering-certified.

Before changing code, inspect the relevant code path, tests, and callers. Prefer a small diff over speculative generality. End coding-task summaries with what was not checked and any material risk.


## UI design and implementation

For any UI audit, design, or redesign task, read these repository skills before editing:

- `.agents/skills/cadshiv-ui-design/SKILL.md`
- `.agents/skills/streamlit-ui/SKILL.md`

Treat the supplied application screenshots and existing engineering workflow as requirements. Preserve CAD face identity, Plotly selection behavior, mesh generation, CalculiX execution, result persistence, and report exports. UI work must not silently alter engineering calculations, units, solver settings, material data, or safety limitations.

# V1 Code Audit — 2026-12-27

## Audit baseline and method

- Audited commit: `b6f5996a50c95ebf4bc24090189ebc50cb424232`.
- Audit branch: `chore/v1-audit-and-baseline-cleanup`.
- Scope: repository tree, application entry point, core geometry/mesh/face/FEA/result/report modules, topology optimization modules, packaging, CI, project instructions, and current project documentation.
- This is a source-level review. No local test suite, browser session, or CalculiX solve was run during this remote audit.

## Executive assessment

The repository is beyond a minimal proof of concept. It contains a usable linear-static CAD-to-FEA workflow and an integrated, exploratory BESO module. The largest immediate risk is not a missing solver feature; it is communicating the capabilities and limitations accurately and ensuring the product workflow is reliable and understandable.

The application code is separate from the vendored FreeCAD TopoOpt source snapshot. The snapshot is explicitly described by its own UPSTREAM file as a reference copy that is not integrated into the application. The root project license is MIT. Removing the unused snapshot as a whole is cleaner than deleting its license files while retaining its code.

## Findings by severity

### High — optimization objective is not total system compliance

`cadshiv/optimization/runner.py` calculates element strain energy, sets inactive element energies to zero, sums only active-element energies, and reports twice that sum as compliance. The FE solve still contains inactive elements with soft-void stiffness, so this reported value excludes their nonzero contribution. It should not be described without qualification as total FE compliance.

**Action:** label and document it as an active-material strain-energy objective, or change the calculation to a physically justified total-system compliance definition and add tests. Do not silently compare this value to total compliance from another solver or formulation.

### High — topology optimization is a constrained prototype

The current runner is limited to C3D4 tetrahedra and one pressure load case. It protects support/load-adjacent elements and removes material using filtered element strain-energy density. The result is a faceted element distribution; it is not reconstructed into a clean parametric CAD solid. Manufacturing constraints and general multi-load-case robustness are not established.

**Action:** keep the UI and documentation explicit about these limits. Treat material reduction as a product-design/research milestone before broadening the algorithm.

### High — CI does not execute the solver

`.github/workflows/tests.yml` installs Python dependencies and runs pytest. It does not install CalculiX or run the solver-backed benchmark scripts.

**Action:** distinguish regression-test success from local solver verification. Keep a separate local solver smoke-test checklist for release candidates.

### Medium — topology stop condition can be over-interpreted

The runner can mark the run converged when the active topology no longer changes. This is a discrete stopping condition; it does not by itself prove structural convergence, target constraint satisfaction, or manufacturing feasibility.

**Action:** use precise UI language such as “topology unchanged” or “stopped: no element changes”, and keep numerical and engineering acceptance checks separate.

### Medium — face identity is intentionally bounded

The face manifest binds deterministic IDs to a specific STEP hash/import and uses geometry fingerprints for unique-match reconciliation. It does not provide history-aware persistent naming across arbitrary CAD edits, topology splits, merges, or feature-history changes.

**Action:** retain the current caveat in the UI/docs. Do not advertise fully persistent CAD topology identity.

### Medium — unit and material assumptions remain user responsibilities

The workflow uses an intended N, mm, MPa convention in benchmark material, load and result examples, but STEP units are not automatically normalized. Material entries are illustrative reference data. The application asks users to verify model units.

**Action:** keep unit confirmation visible at geometry import and show units alongside all load/result values. Do not imply that material names alone establish certified allowables.

### Medium — solver reaction reconciliation is specialized

`cadshiv.results.reconcile_support_reaction` is documented as an accounting adjustment for a specific CalculiX TOTALS=ONLY behavior where constrained-node applied-load contributions were not included in the reported support total. It requires the constrained-node load vector independently and is not a general equilibrium validator.

**Action:** preserve the warning and validate each new load/output mode independently before reusing the adjustment.

### Medium — result parsing and mapping have bounded assumptions

The FRD parser and result-view mapping are tailored to the current CalculiX output and exporter conventions. The project has tests for current paths, but source review does not establish coverage of every FRD record variant, solver version, or arbitrary external deck.

**Action:** describe supported output scope accurately and add fixtures before expanding parser claims.

### Low — validation helper input checks can be strengthened

`cadshiv/validation.py` contains compact analytical comparison helpers. The reviewed code does not consistently reject NaN/Infinity and invalid physical input ranges at every public helper boundary.

**Action:** add finite/range checks if these helpers become user-facing input boundaries; avoid unrelated refactoring for V1.

### Low — packaging and CI quality gates

The package metadata declares Python >=3.11 and a `dev` extra. CI runs tests but does not currently run Ruff, build/install a wheel, or verify the console entry point in a clean package environment.

**Action:** add lint/package checks only if they can be introduced without delaying the product walkthrough. Existing test CI should remain the primary merge gate.

## Module-level review summary

| Area | Review |
|---|---|
| `app.py` | Streamlit workflow orchestrates geometry, face selection, static solve, result display, report export and topology optimization. Large single-file UI surface; avoid broad rewrite. Preserve session-state keys and Plotly selection semantics. |
| `cadshiv/geometry.py` | Gmsh/OpenCASCADE STEP inspection with explicit solid check and Gmsh lifecycle cleanup. STEP unit normalization is not performed. |
| `cadshiv/mesh.py` | Gmsh tetra meshing, meshio conversion, quality gate and face-tag manifest generation. Current accepted structural element is linear C3D4. |
| `cadshiv/mesh_quality.py` | Validates coordinates/connectivity and reports degeneracy, orientation and mean-ratio quality. Thresholds are project guardrails, not universal acceptance criteria. |
| `cadshiv/faces.py` | Stores source/mesh hashes, CAD surface metadata and deterministic IDs; reconciliation is unique geometry-fingerprint matching only. |
| `cadshiv/inp.py` | Exports supported C3D4 CalculiX decks, fixed supports, nodal loads and named/coordinate pressure definitions with validation. Do not generalize beyond supported load and element paths. |
| `cadshiv/calculix.py` / `cadshiv/workflow.py` | Solver execution and static workflow integration. Solver availability and actual local execution remain external environment requirements. |
| `cadshiv/results.py` / `results_view.py` | FRD result extraction and contour preparation. Current behavior is bounded by supported CalculiX records and the project's mesh/export mapping. |
| `cadshiv/report.py` | PDF report helper. Verify report content and layout against a real completed run before release. |
| `cadshiv/optimization/*` | Independent in-repository BESO prototype; key limitations and objective semantics are recorded above. |
| `pyproject.toml` | Python 3.11+, declared runtime dependencies and pytest/Ruff development extra. |
| `.github/workflows/tests.yml` | Python regression tests only; no CalculiX solver execution. |

## Licensing and provenance decision

- Root `LICENSE` is MIT and applies to original CAD by Shiv code.
- `vendor/topoopt` is a 65-file upstream FreeCAD TopoOpt snapshot at imported commit `4de953cf7bb4d4bc6d3991c26361bf39e33a217e`. Its own provenance file says it was retained for evaluation/reference and was not integrated into the application.
- The snapshot contains separate LGPL, CC0 asset, and bundled BESO license material. Deleting only these notices while retaining the corresponding snapshot would be inappropriate.
- The cleanup removes the complete unused snapshot, including its code, assets, tests, and license files.
- This does not change the licenses of runtime dependencies or external tools. Their upstream license obligations remain in force.
- BESO is an established optimization method. The application's in-repository implementation is independent application code; this does not mean the underlying BESO method was invented by this project.

## Panic rollback

No existing panic-rollback script or workflow was present in the audited repository tree. The new workflow is designed for manual dispatch only, requires the exact confirmation phrase, records the current main HEAD on a uniquely named backup branch, and then force-updates main to the immutable V1 baseline SHA using a lease against the observed current HEAD. Branch protection or repository policy may still block the operation.

The rollback target is:

`b6f5996a50c95ebf4bc24090189ebc50cb424232`

The workflow must be merged into the default branch before GitHub exposes it for normal manual dispatch. It is not an automatic rollback trigger.

## Release verification still required

- Run `python -m pytest` on the final branch.
- Run Ruff if available in the project environment.
- Launch `streamlit run app.py` and walk through STEP import, mesh, face assignment, solve, result contours, and PDF/deck export.
- Run one representative CalculiX-backed smoke test using the local `ccx` binary.
- Confirm the rollback workflow is visible after merge and inspect its confirmation/backup behavior without executing a rollback.
- Check that no vendor TopoOpt files remain and that no application imports/references them.

## Audit conclusion

The current architecture is adequate as the base for a demonstrable V1. The next high-value work is product usability, error recovery, clear result communication, and a repeatable end-to-end demo. Avoid adding new solver or optimization scope until the existing workflow is professionally presented and verified.

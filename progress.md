# Project Progress — 2026-12-27

## Repository baseline

- Baseline branch: `main`
- Baseline commit: `b6f5996a50c95ebf4bc24090189ebc50cb424232`
- Baseline state reported locally: clean working tree, synchronized with `origin/main`.
- Audit/cleanup branch: `chore/v1-audit-and-baseline-cleanup`, created from the exact baseline commit.
- No changes in this audit have been merged into `main`.

## Current product state

The baseline is a working Python/Streamlit structural CAD/FEA prototype with:
- STEP import and geometry inspection.
- Gmsh C3D4 meshing and mesh-quality assessment.
- CAD face identity metadata and interactive face selection.
- Named fixed supports and named surface-pressure loads.
- CalculiX linear static analysis integration.
- FRD result parsing and interactive stress/displacement visualization.
- PDF report and input-deck export.
- Exploratory BESO topology optimization and element-distribution visualization.

The user previously reported a successful local end-to-end bracket solve and a successful application launch. The latest recorded local regression run was `python -m pytest -v`: 104 passed in 0.44 s. These are historical user-reported results, not a test execution performed during this remote audit.

## Scope limits

The primary FEA path is a linear-elastic, small-displacement C3D4 workflow. The BESO implementation is a constrained prototype with a single pressure load case, C3D4 elements, protected support/load regions, and faceted output. It is not yet a general-purpose or manufacturing-ready material-reduction system.

The application does not establish engineering certification. STEP units require user verification. Material values are illustrative. Mesh-quality and equilibrium checks are diagnostics, not proof of model correctness.

## Audit and repository hygiene

- [x] Create a separate audit branch from the verified V1 baseline.
- [x] Confirm the root project license is MIT.
- [x] Identify the unused vendored FreeCAD TopoOpt snapshot and its separate license files.
- [x] Confirm no existing panic-rollback file or workflow is present in the repository tree.
- [ ] Complete the full source and UI audit.
- [x] Update README, GOALS, and this progress record to match the current code.
- [x] Remove the unused vendored snapshot as a single coherent unit, not just its license files.
- [x] Add a guarded manual rollback workflow pointing to the V1 baseline.
- [ ] Run tests and review the resulting branch diff before proposing a merge.

## Technical audit findings to track

1. **BESO compliance semantics:** the current runner sums strain energy for active elements only and reports twice that quantity as compliance. This is not the total FE system strain energy when inactive soft-void elements carry nonzero strain energy. The reported quantity must be clearly labelled as an active-material objective or corrected and tested before it is presented as total structural compliance.
2. **BESO validation scope:** the runner currently supports a single pressure load case and C3D4 tetrahedra. It does not establish manufacturability, minimum feature size, general load-case robustness, or reconstructed CAD geometry.
3. **Convergence semantics:** the runner's discrete unchanged-topology stop condition is not equivalent to satisfying all structural or optimization convergence criteria. The UI should avoid presenting it as a general engineering convergence guarantee.
4. **CI scope:** GitHub Actions installs Python dependencies and runs pytest, but does not install CalculiX or execute solver-backed benchmark scripts. A green CI result therefore does not verify the live solver workflow.
5. **UI verification:** source inspection is not a substitute for a browser walkthrough. The app's real Plotly interactions, responsive layout, long-running solver feedback, and export behavior need manual verification.
6. **CAD face identity:** deterministic IDs and unique geometry-fingerprint matching do not guarantee identity across arbitrary CAD edits, topology splits/merges, or feature-history changes.

## Immediate next steps

1. Finish repository audit and documentation/license cleanup on the audit branch.
2. Run the local regression suite and inspect CI.
3. Perform a clean application walkthrough with the representative bracket model.
4. Fix only demonstrated UI or workflow defects; do not reopen solver research without a concrete failure.
5. Once product usability is acceptable, research and define the material-reduction system before extending its algorithm.

## Verification record

No tests, browser checks, or CalculiX runs have been executed by the assistant during this remote repository audit. The historical user-reported test and solver results above remain attributed as such.


## Completed repository changes on the audit branch

- Rewrote `README.md` to document the current V1 workflow, setup, capabilities, and limitations.
- Replaced `GOALS.md` with a product-focused V1 goal hierarchy.
- Added `AUDIT.md` with source-level findings and release verification requirements.
- Repointed `docs/PROGRESS.md` and `docs/ROADMAP.md` to the root canonical records to prevent contradictory status.
- Removed all 65 files under the unused `vendor/topoopt` snapshot. The branch tree has no remaining `vendor/topoopt` paths.
- Added `.github/workflows/panic-rollback.yml`. It requires an exact manual confirmation, backs up current main to a uniquely named branch, and restores the fixed baseline SHA using a force-with-lease check.
- Kept the root MIT license unchanged because it already identifies the project license correctly.

The rollback workflow is only available for normal manual dispatch after this branch is merged into the default branch. It has not been executed. Tests and browser/solver checks remain outstanding for this branch.


## UI refinement — first pass

- Updated the Streamlit theme to a restrained neutral workspace with a controlled blue accent and a slightly differentiated sidebar.
- Refined the application shell: compact product identity, active model context, current-stage label, clearer sidebar grouping, and more legible workflow status.
- Preserved the existing stage names, widget keys, solver orchestration, face-selection chart key, and result rendering logic in this first pass.
- This is a source-level UI pass only. The application has not yet been rendered or visually inspected after these changes.
- GitHub Actions for the current PR head was queued at the time of this record; no final result is claimed here.

Next UI pass should focus on the geometry/setup viewport and control hierarchy, followed by a dedicated results layout. Real browser screenshots are required before deciding that the design is complete.

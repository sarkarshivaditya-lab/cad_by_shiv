# SHIV ENGINE — External Solver and FEM Submodules

**Integration branch:** `feat/shiv-engine-autonomous-optimisation`  
**Integration model:** Git submodules pinned to immutable upstream commits  
**Status:** Integration plan and exact upstream pins documented. Actual Git submodule gitlinks are not yet committed; see the execution note below.

## 1. Purpose and scope

SHIV ENGINE remains the optimisation and orchestration layer. External FEM/FEA projects are independent numerical backends or development resources. They do not replace the application's CAD workflow, optimisation logic, constraint handling, candidate ranking, or independent verification.

The current structural workflow remains CalculiX-based. The existing solver integration is deliberately retained while the additional projects are evaluated. No new backend is considered production-ready merely because its source is present as a submodule.

## 2. Registered upstream repositories

| Project | Submodule path | Official upstream | Pinned revision | Licence noted upstream | Intended role |
|---|---|---|---|---|---|
| CalculiX | `external/CalculiX` | https://github.com/Dhondtguido/CalculiX | `ca981bc119f415d0f177a25a547107740dbe7863` | GPL-2.0 | Existing structural solver; current backend remains the installed external `ccx` executable. |
| Elmer FEM | `external/elmerfem` | https://github.com/ElmerCSC/elmerfem | `a1dc880ef32f6a293327db13fab547c525e6e876` | Mixed GPL/LGPL; component-specific | Candidate multiphysics and structural backend for later evaluation. |
| MFEM | `external/mfem` | https://github.com/mfem/mfem | `a9f3662fb416f0a03fb1c0a4ed8970203cbfc02e` | BSD-3-Clause | Finite-element library for possible custom numerical methods; not a turnkey solver. |
| Code_Aster | `external/code_aster` | https://gitlab.com/codeaster/src | **Deferred — full commit SHA not yet verified** | GPL-family / component-specific; verify exact files and distribution obligations | Potential advanced structural solver. Official upstream is GitLab, not the GitHub mirror. |

The three GitHub submodule revisions above are pinned to the full commit identifiers recorded during upstream inspection on 2026-12-29. Do not replace them with floating branch references. Before updating any pin, inspect upstream changes and refresh this document.

### Code_Aster import status

Code_Aster's official `src` repository was verified at the `main` branch. The GitLab web interface exposed the current abbreviated revision `22a1269f`, but the full 40-character commit SHA could not be independently retrieved in this integration session. A Git submodule gitlink requires the exact commit object ID. Therefore Code_Aster is documented but intentionally not registered as a submodule yet. Do not create a gitlink using an abbreviated SHA or substitute an unofficial GitHub mirror. Complete this entry only after retrieving and verifying the full SHA from the official GitLab remote.

## 3. Repository registration status and exact local commands\n\nThe documentation commit records the intended upstreams and pins, but the parent repository still needs Git tree entries with mode `160000` (gitlinks) for these to become actual submodules. The GitHub file-editing interface available during this session can create ordinary files but cannot safely construct a new tree from the branch's existing tree because it does not expose the branch tree object SHA. A temporary `.gitmodules` file was therefore removed rather than leaving misleading metadata without gitlinks. No source code has been copied into the application repository.\n\nRun the following from the repository root on `feat/shiv-engine-autonomous-optimisation` to create the three verified GitHub submodules at the exact recorded revisions:\n\n```bash\ngit switch feat/shiv-engine-autonomous-optimisation\ngit submodule add https://github.com/Dhondtguido/CalculiX.git external/CalculiX\ngit -C external/CalculiX checkout ca981bc119f415d0f177a25a547107740dbe7863\ngit submodule add https://github.com/ElmerCSC/elmerfem.git external/elmerfem\ngit -C external/elmerfem checkout a1dc880ef32f6a293327db13fab547c525e6e876\ngit submodule add https://github.com/mfem/mfem.git external/mfem\ngit -C external/mfem checkout a9f3662fb416f0a03fb1c0a4ed8970203cbfc02e\n```\n\nThen confirm `.gitmodules` contains the three URLs and paths, and run `git submodule status`. Commit `.gitmodules` and the three gitlink entries together. Do not commit the submodule working-tree contents as ordinary files. Code_Aster remains deferred until its full 40-character official GitLab commit SHA is verified.\n\n## 4. Why the repositories are separate

These upstream projects have independent build systems, native dependencies, release cycles, and licences. Copying their source into the application would create unnecessary maintenance and provenance problems. Submodules preserve upstream history and make the selected revision explicit.

A submodule is a source checkout reference, not a built or integrated solver. Cloning the parent repository does not automatically initialise the submodule working trees.

## 5. Current architecture decision

- Keep the current CalculiX input generation, process execution, and FRD/DAT result handling working as-is.
- Do not rewrite the existing BESO optimiser around an imported solver.
- Do not introduce a generic solver abstraction until a second backend has a concrete, tested use case.
- Evaluate Elmer and Code_Aster as separate command-line solver candidates. Each requires its own input-deck generation, result extraction, unit mapping, supported element/load/constraint mapping, error handling, and benchmark validation.
- Treat MFEM as a lower-level library for potential custom FEM development, not as a drop-in replacement for CalculiX.
- Every backend must pass benchmark cases with documented units, element formulations, boundary conditions, convergence checks, force/moment equilibrium, and comparison against analytical or independently trusted results before it can influence design selection.
- The optimisation controller must remain solver-independent at the product level: it defines design variables, objectives, constraints, budgets, and candidate selection. Solver-specific implementation remains behind explicit integration code.

## 6. Build and checkout behaviour

Initialise the registered submodules after cloning:

```bash
git submodule update --init --recursive
```

Inspect the pinned revisions:

```bash
git submodule status
```

Update a submodule only deliberately. After checking out a reviewed upstream revision inside the submodule, commit the changed gitlink in the parent repository and update this document with the new full SHA and review date.

The parent project's ordinary Python test suite does not build or execute these native solver projects. Their dependencies and build instructions must be followed from each upstream repository. Do not add their build dependencies to the Python application environment simply because the source is checked out.

## 7. Licensing and distribution cautions

The licence labels above are a starting point from upstream project licence files and policies, not legal advice or a complete file-by-file audit.

- CalculiX is GPL-2.0.
- Elmer FEM has a mixed licensing model. Core solver libraries and selected components may be LGPL, while other components are GPL. Identify the exact component before linking, embedding, modifying, or distributing it.
- MFEM is BSD-3-Clause; retain required copyright and licence notices if its code is copied or redistributed.
- Code_Aster licensing and third-party components must be checked against the exact version and files used.

A submodule does not automatically remove copyleft obligations from a distributed combined product. Process separation and independent executable invocation may help maintain architectural separation, but distribution, linking, modification, and bundling must be reviewed before commercial release. Preserve each upstream licence and notices. Do not copy source files out of these repositories without a separate provenance and licence review.

## 8. Integration checklist before a backend is used

1. Confirm the upstream revision and licence for the exact components used.
2. Record supported physics, element types, material models, loads, constraints, and nonlinear capabilities.
3. Define unit conventions and map CAD/mesh entities without losing named-face identity.
4. Implement input generation and robust process invocation with timeouts and captured logs.
5. Parse required result fields and reject incomplete or non-converged runs.
6. Run canonical benchmark cases and compare against analytical or trusted reference results.
7. Add focused automated tests for input generation, parsing, failure handling, and result validation.
8. Only then expose the backend to the SHIV ENGINE optimisation controller.

**Important:** Source availability is not evidence of numerical validation, application integration, solver compatibility, or commercial redistribution permission.

# Project Progress — 2026-12-26

## Immediate objective

Prepare a convincing, working V1 demonstration for 29 December. The goal is to demonstrate competent software engineering: a coherent application that integrates CAD input, meshing, a solver, result extraction, interactive visualization, and report export.

This is **not** a deadline to prove that the solver is suitable for certified engineering design. Avoid expanding the scientific-validation scope unless a concrete software defect requires it.

## Current implementation

The active results-visualization work is on:

- Branch: `feat/v1-results-visualization`
- PR: [#11 — Add interactive FEA result contours and PDF report](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/11)
- Latest known branch commit: `e4ab592139bb8e4505c26ca57053f9d030a7f0d5`
- PR #11 was left as a draft and has **not** been merged.
- PR #10 remains separate and untouched.

The branch includes the interactive Plotly stress/displacement result contours, deformed-shape scale control, PDF report export, and a Streamlit session-state fix so completed analysis results remain visible across UI reruns.

## Local setup and verification status

On the user's MacBook Air:

- Repository path: `~/Desktop/cad_by_shiv`
- Branch checked out: `feat/v1-results-visualization`
- Virtual environment: `.venv`
- Editable install completed successfully with `python -m pip install -e ".[dev]"`.
- Installed dependencies include Streamlit, Plotly, gmsh, meshio, VTK/PyVista, NumPy, SciPy, pytest, and reportlab.
- The installation emitted non-blocking packaging/leftover-metadata warnings; installation itself succeeded.
- **Next local verification step:** run `pytest -v` from the repository root with `.venv` active. This test run had not yet been reported as completed at the time this note was written.
- After tests, verify CalculiX with `ccx -v`, then launch with `streamlit run app.py` if appropriate.

## Real bracket demonstration run

The user successfully ran the bracket model at a target element size of **1.00 STEP units**.

Latest 1 mm run, with pressure returned to the intended **0.1 MPa** after temporarily setting it to 10 MPa solely to make the pressure arrows visible:

- Material selection: Aluminium 6061-T6 (nominal reference; illustrative values, not certified material data).
- Mesh nodes: **89,710**
- Tetrahedral elements: **464,154**
- Support nodes: **5,451**
- Pressure facets: **8,070**
- Pressure area: **3,279.8 model units²**
- Applied resultant: **(0, 0, -327.98) N**
- Reconciled support reaction: approximately **(0, 0, +327.98) N**
- Force-equilibrium residual: **4.850e-06 N**
- Maximum parsed von Mises stress: **4.70851 MPa**
- Maximum displacement: **0.00786728 model units**

The same 1 mm setup was temporarily run at 10 MPa to make the pressure arrows easier to see. That run showed approximately 100x the stress and displacement, as expected for the linear-elastic setup. Do not confuse that visualization run with the intended 0.1 MPa demonstration condition.

A previous 5 mm run at 0.1 MPa also completed:

- 1,804 nodes and 5,631 tetrahedra
- Maximum displacement: 0.00509425 model units
- Maximum parsed von Mises stress: 2.4768 MPa
- Applied load: 328.443 N; support reaction reconciled closely.

The 1 mm result screenshots show the bracket's stress concentration around the transition between the arm and loaded mounting region, and the displacement contour on the loaded mounting region. These are useful demonstration visuals, not independent proof of engineering accuracy.

## What has been demonstrated in software

The current prototype has demonstrated this end-to-end workflow:

1. Import and process a real STEP model.
2. Interact with geometry and select named faces for supports and pressure.
3. Configure mesh size and a nominal material reference.
4. Generate a tetrahedral mesh.
5. Export and execute a CalculiX static-analysis input deck.
6. Parse solver output for displacement and von Mises stress.
7. Render interactive 3D stress and displacement contours.
8. Adjust the deformed-shape visualization scale.
9. Preserve completed results across Streamlit reruns.
10. Export the CalculiX input deck and PDF report.

This is already a substantial software demonstration. Do not describe it as a certified or fully validated engineering solver.

## Plan for the next work session

Work backwards from the 29 December demonstration. Prioritize only changes that improve reliability, presentation, or ease of demonstration:

1. Run the local test suite and resolve any actual failures.
2. Verify CalculiX is available and the app starts cleanly.
3. Perform one clean, repeatable end-to-end run using the bracket at the intended 0.1 MPa setting.
4. Inspect the PDF report and improve its presentation if necessary.
5. Improve error messages and ensure the app handles common user mistakes gracefully.
6. Prepare a short demonstration sequence: load CAD → select faces → configure → run → inspect contours → export report.
7. Review branch/PR state and merge only the tested work needed for the V1 into `main`.

Do **not** start another mesh-convergence or solver-research campaign by default. Do not expand features unless they materially improve the demonstration or fix a blocker.

## Explicitly deferred

- Formal mesh-convergence study and engineering validation.
- Physical test correlation or comparison against a trusted commercial solver.
- Certification/allowables claims.
- Broad solver feature expansion.
- Nonessential refactoring or architecture redesign.

## Handoff

Resume from the local test-suite step. The user has installed the project and run the 1 mm bracket simulation successfully; the next session should focus on getting the application into a reliable, polished demonstration state for 29 December.

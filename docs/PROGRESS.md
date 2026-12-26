# Project Progress Log

Last updated: 2026-12-26
Branch: `feat/surface-pressure-loads`
Pull request: [#2](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/2)

## Current state

The automated cantilever mesh-convergence benchmark has completed successfully on the development machine using CalculiX 2.23.

Benchmark setup:
- Geometry: 100 × 10 × 10 mm rectangular cantilever.
- Material: generic illustrative structural steel; Young's modulus 200,000 MPa and Poisson's ratio 0.30.
- Load: 1 N downward.
- Element formulation: linear tetrahedral C3D4.
- Units used in the report: mm, N, MPa.

## Latest benchmark results

Euler–Bernoulli analytical tip-displacement reference: **−0.00200000 mm**.

| Target mesh size (mm) | Nodes | Tetrahedra | Mean free-end Uz (mm) | Error vs. beam theory |
|---:|---:|---:|---:|---:|
| 3.0 | 695 | 2,106 | −0.00156113 | 21.94% |
| 2.0 | 1,688 | 6,070 | −0.00175596 | 12.20% |
| 1.0 | 9,570 | 43,398 | −0.00192954 | 3.52% |
| 0.75 | 20,605 | 99,889 | −0.00195917 | 2.04% |
| 0.5 | 61,832 | 325,099 | −0.00198192 | 0.90% |

The change in mean free-end displacement between the 0.75 mm and 0.5 mm cases is 1.15%.

### Outer-fibre bending stress comparison

FEA and beam-theory values were compared using the same section-band nodes. Relative errors for the 0.5 mm mesh:

| Section x (mm) | Relative error |
|---:|---:|
| 5 | 0.62% |
| 10 | 0.68% |
| 20 | 0.42% |
| 50 | 0.13% |

### Force equilibrium

All five mesh cases reported:
- Applied vertical load: −1.0 N.
- Fixed-end vertical reaction: +1.0 N.
- Vertical force imbalance: 0 N at the report's displayed precision.

## Interpretation and limitations

These results are encouraging evidence that this specific cantilever model converges toward its analytical displacement and bending-stress references as the mesh is refined. They are not evidence of general accuracy for arbitrary parts.

Current benchmark limitations:
- Linear elastic analysis only.
- First-order C3D4 tetrahedral elements.
- Nodal-extrapolated stress output.
- Axis-aligned cantilever geometry and loading assumptions.
- No validation of contact, plasticity, buckling, fatigue, or complex boundary conditions.
- This prototype is not certified engineering software and must not be used as the sole basis for safety-critical design decisions.

## Application/UI status

The recent work has focused on the solver pipeline, benchmark automation, and numerical checks. The new benchmark workflow is currently driven through scripts; it has **not yet been integrated into the application UI**. Do not expect new visible UI screens from this milestone.

## Next work session

1. Run `PYTHONPATH=. python scripts/run_pressure_convergence.py` locally and review all five mesh cases plus the mirrored pressure-direction case. P2 is implemented but remains pending solver execution.
2. Make the package importable in the active virtual environment so plain `pytest -q` works without a temporary `PYTHONPATH` override.
3. Add mesh-quality and element-distortion checks with explicit thresholds and tests.
4. Review benchmark assumptions and validation evidence before broadening accuracy claims.
5. After solver and mesh validation, plan application integration: STEP import, material selection, loads and constraints, mesh inspection, solver execution, displacement and von Mises stress visualisation, reaction reporting, and an analysis report.

## Reproduction commands

Run from the repository root with the project virtual environment active:

```bash
python scripts/create_benchmark_beam.py
python scripts/run_cantilever_benchmark.py
python scripts/benchmark_report.py
```

The geometry-generation command is included for reproducibility; it need not be rerun if the benchmark STEP file already exists and is correct.


## Surface-pressure benchmark runner added

A reproducible solver-backed benchmark runner is now available at
`scripts/run_pressure_benchmark.py`. It reuses the 0.75 mm cantilever mesh,
applies 0.0001 MPa inward pressure to the top z-max exterior facets, and checks:

- The selected triangular surface area and integrated pressure resultant.
- The expected 0.1 N downward global-Z load for the 100 × 10 × 10 mm beam.
- Presence of finite, nonzero CalculiX nodal displacement results.
- The reported support reaction after accounting for the independently
  reconstructed pressure load on constrained support nodes.
- Global force equilibrium within the script's numerical tolerance.

The script has now been executed locally against CalculiX. The selected
pressure area was 1,000 mm², the integrated load was −0.1 N, and the
reconciled support reaction was +0.099999999369 N. The vertical force
imbalance was −6.306 × 10⁻¹⁰ N; maximum displacement was
7.37125644 × 10⁻⁵ mm. The solver-backed pressure benchmark passed.


## Uniaxial-compression benchmark runner added

A second solver-backed validation case is available at
`scripts/run_compression_benchmark.py`. It generates a 20 × 20 × 80 mm
solid block, meshes it with 3 mm target C3D4 elements, fixes the bottom face,
and applies 1 MPa inward pressure to the top face. The analytical references
are 0.0004 mm axial shortening and −1 MPa axial stress in the interior. The
runner checks mean top-face displacement, mean interior SZZ, and bottom
reaction equilibrium. It has been committed but **has not yet been executed
locally**; its numerical tolerances are provisional until the first solver run.


## P2: pressure mesh convergence and direction validation

Added `scripts/run_pressure_convergence.py` to extend the pressure checks
beyond the single 0.75 mm case. It runs the 100 x 10 x 10 mm cantilever
under 0.0001 MPa pressure on the z-max face at 3, 2, 1, 0.75 and 0.5 mm
target mesh sizes. Each case checks:

- The selected exterior surface area and integrated pressure resultant.
- The sign and magnitude of mean free-end displacement against the
  Euler-Bernoulli uniformly distributed-load reference.
- The support reaction after accounting for pressure loads on constrained
  support nodes, with a 1e-6 N force-imbalance limit.
- The displacement change between the two finest meshes, with a provisional
  10% acceptance threshold.

A mirrored 1 mm case applies the same positive pressure to the z-min face
and verifies that inward pressure reverses the free-end displacement sign.
The runner and its tolerances are implemented but **have not yet been run
locally**. Do not treat P2 as passed until its CalculiX output is reviewed.

Reproduction:

```bash
PYTHONPATH=. python scripts/run_pressure_convergence.py
```


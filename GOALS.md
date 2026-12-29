# SHIV ENGINE — Goals, Architecture & Development Plan

**Project:** CAD by Shiv  
**Subsystem:** SHIV ENGINE  
**Document status:** Planning baseline / v1.0  
**Branch:** `main`  
**Merged source branch:** `feat/shiv-engine-autonomous-optimisation`  
**Date:** 2026-12-29

---

## 1. Executive vision

SHIV ENGINE is the proposed autonomous computational-engineering subsystem within CAD by Shiv.

Its purpose is to take either:

1. an existing CAD component supplied by an engineer or manufacturer, or
2. a structured engineering specification for a new component,

and systematically explore, simulate, evaluate and improve candidate designs against engineering objectives and hard constraints.

The central operating loop is:

`Specification → Candidate design → Geometry validation → Meshing → FEA → Engineering evaluation → Candidate modification → Repeat → Independent verification`

The engine is intended to reduce the amount of repetitive manual work involved in design iteration. It is not intended to replace engineering judgement, domain expertise, solver verification, design review or applicable certification processes.

### Product principle

**SHIV ENGINE should be solver-driven, optimisation-controlled and ML-accelerated.**

Physics-based numerical simulation remains the authority for engineering acceptance. Optimisation algorithms select and propose candidates. Machine-learning models may accelerate exploration, estimate responses and guide expensive simulations, but predictions must not be presented as verified FEA results.

The long-term objective is a general-purpose, multi-objective structural design and optimisation system, with fatigue-aware and manufacturing-aware capabilities added as the physics, data and validation foundations mature.

---

## 2. Product scope and operating modes

SHIV ENGINE must support two first-class workflows using shared geometry, meshing, simulation, optimisation, data and verification infrastructure.

### 2.1 Existing-component optimisation

Input: an existing CAD model, typically STEP initially.

The user should be able to identify or configure:

- geometry and unit convention;
- design regions and protected/non-design regions;
- material and relevant material properties;
- load cases and load application regions;
- supports, constraints and interfaces;
- design variables and permissible parameter ranges;
- optimisation objectives;
- hard engineering constraints;
- manufacturing constraints and process assumptions;
- solver and computational-budget settings.

The optimiser should explore modifications without silently changing protected interfaces or invalidating engineering references.

Initial optimisation approaches:

1. **Parametric optimisation:** adjust explicitly defined dimensions and features such as thickness, rib dimensions, hole diameters, fillet radii, offsets and other supported parameters.
2. **Topology optimisation:** redistribute material inside a defined design space using established numerical methods such as the existing BESO prototype and, after separate implementation and validation, SIMP/MMA.
3. **Hybrid optimisation:** combine parameter changes with material-distribution optimisation once each individual workflow is reliable.

The system must preserve or deliberately remap supports, loads, contacts/interfaces and named-face references after geometry changes. Ambiguous mappings must stop the workflow and request review; they must never silently attach a load or support to a different surface.

### 2.2 New-component generation

Input: a structured engineering specification, optionally accompanied by envelope geometry, interface dimensions, sketches or reference geometry.

The first implementation must be controlled and parameterised. It should not claim arbitrary text-to-mechanical-part generation.

Start with selected component families whose geometry can be represented by explicit parameters and checked constraints. Candidate initial families:

- mounting brackets;
- plates and gussets;
- supports and connecting members;
- shafts;
- simple frames and load-bearing members.

For each family, define:

- parameter schema and units;
- valid ranges and geometric dependencies;
- fixed interfaces and protected regions;
- construction rules;
- geometry validity checks;
- supported load and boundary-condition patterns;
- manufacturing limits where known.

The generator constructs initial candidates. The shared optimisation and simulation infrastructure then evaluates and improves them.

### 2.3 Shared infrastructure

Both modes must use the same canonical engineering specification, design-candidate representation, geometry validation, meshing adapters, solver interface, objective evaluation, optimisation controller, simulation store and final verification pathway.

Do not create separate FEA or optimisation implementations for the two product modes unless a measured technical requirement makes separation necessary.

---

## 3. Non-goals and explicit exclusions for the first release

The following are not first-milestone deliverables:

- a general-purpose autonomous AI that can design any arbitrary mechanical object from free-form text;
- a huge pretrained neural network trained before the engine can perform optimisation;
- replacing the working CalculiX backend before a controlled comparison demonstrates a technical need;
- claiming global mathematical optimality for arbitrary engineering design problems;
- automatic engineering certification or safety approval;
- automatic fatigue-life certification without appropriate material data, load histories, methods and validation;
- arbitrary contact, plasticity, hyperelasticity, large-deformation, thermal, dynamic, fracture or multiphysics capabilities before each is implemented and verified;
- guaranteed manufacturability from a visually attractive topology result;
- a complete commercial CAD kernel or full parametric feature-history system as part of the first milestone;
- changing the existing CAD by Shiv user interface or replacing its application framework as a side effect of engine development.

The engine should report a best-found feasible candidate under a specified search procedure and computational budget. It must not claim that this is the globally optimal or “most optimal humanly possible” design.

---

## 4. Repository baseline: what exists today

This plan is based on a source-level inspection of the repository's `main` branch on 2026-12-29. It is not a fresh-project plan.

### 4.1 Existing application and technical stack

The repository currently contains:

- Python desktop-oriented engineering application implemented with Streamlit;
- Gmsh/OpenCASCADE STEP import and geometry inspection;
- Gmsh tetrahedral meshing;
- meshio-based mesh handling;
- named CAD-face metadata and a `.faces.json` manifest;
- CalculiX input-deck generation and linear-static solver execution;
- FRD/DAT result parsing;
- stress and displacement result visualisation;
- reports and solver-deck export;
- an exploratory element-based BESO topology-optimisation workflow;
- benchmark scripts and a Python regression suite.

The existing stack includes Python, Streamlit, Plotly, Gmsh, meshio, PyVista/VTK, NumPy/SciPy and CalculiX. Exact installed package versions and the local solver environment must be checked before implementation work.

### 4.2 Existing modules worth auditing and reusing

The following paths were identified in the repository tree and should be read with their callers and tests before changes:

- `cadshiv/geometry.py` — STEP geometry inspection.
- `cadshiv/faces.py` — CAD-face identity manifest and geometric reconciliation.
- `cadshiv/mesh.py`, `cadshiv/mesh_quality.py`, `cadshiv/mesh_worker.py` — meshing and mesh checks.
- `cadshiv/inp.py` — CalculiX input export.
- `cadshiv/calculix.py` — solver execution and analysis workflow.
- `cadshiv/results.py`, `cadshiv/results_view.py`, `cadshiv/visualization.py` — results and display.
- `cadshiv/workflow.py` — existing workflow orchestration.
- `cadshiv/optimization/runner.py` — BESO optimisation orchestration.
- `cadshiv/optimization/element_energy.py` — element energy calculations.
- `cadshiv/optimization/sensitivity.py` — sensitivity calculations.
- `cadshiv/optimization/mesh_data.py` and `inp_adapter.py` — optimisation mesh/input adapters.
- `cadshiv/optimization/view.py` — existing optimisation presentation.
- `scripts/` — existing structural benchmarks and diagnostics.
- `tests/` — regression coverage for geometry, faces, mesh, solver inputs/results and BESO.

These are candidate reuse points, not a claim that they already implement the new SHIV ENGINE contracts.

### 4.3 Baseline limitations that must remain visible

The README and audit documentation describe important limitations in the current product:

- current core structural workflow is small-displacement, linear-elastic, isotropic material behaviour;
- current mesh/solver workflow centres on first-order C3D4 tetrahedra;
- current BESO prototype supports one pressure load case and element-level material removal;
- current topology result is faceted and is not reconstructed into a clean parametric CAD solid;
- topology manufacturing constraints and general multi-load-case robustness are not established;
- face reconciliation is based on unchanged-source identity and unique geometric fingerprints, not a full history-aware CAD naming system;
- fatigue, fracture, dynamics, thermal analysis, buckling, contact, plasticity, nonlinear materials, large deformation and certification are not current general capabilities;
- illustrative material data must be verified before use in real engineering.

An earlier audit also identified that the reported BESO objective should not be casually described as total system compliance if inactive/soft-void element contributions are omitted. Preserve this caveat until the objective definition is independently reviewed and corrected or explicitly named.

### 4.4 Preserve the existing application

- Do not rewrite working modules simply to match the proposed target folder structure.
- Do not duplicate the existing solver, mesh, face identity, BESO or result-processing functionality.
- Do not destabilise the current CAD-by-Shiv v1 application.
- Add new engine interfaces around proven existing functionality, with adapters where necessary.
- Keep existing user workflows, tests and exports working.
- Read `AGENTS.md` and root `SKILL.md` before any coding task. Follow the repository's engineering safeguards and verification rules.

---

## 5. System architecture

The intended architecture contains the following subsystems.

### 5.1 Engineering Specification and Constraint Manager

This is the canonical input contract for both operating modes.

Proposed conceptual data model:

```python
EngineeringSpecification:
    schema_version
    design_mode
    units
    geometry_reference
    component_family
    material
    load_cases
    boundary_conditions
    design_regions
    protected_regions
    objectives
    constraints
    manufacturing
    solver_settings
    optimisation_settings
    verification_settings
```

The final implementation must use validated typed models consistent with repository conventions. The pseudocode above is illustrative, not a committed interface.

Responsibilities:

- validate required fields and physically meaningful ranges;
- make unit conventions explicit and reject ambiguous inputs;
- distinguish objectives from hard constraints;
- represent multiple load cases explicitly;
- retain material source/provenance and confidence;
- identify design and non-design regions;
- define fixed interfaces and geometric envelopes;
- specify manufacturing assumptions;
- serialise reproducible input specifications;
- produce a stable specification identifier/hash.

#### Objectives

Examples include:

- minimise mass;
- minimise compliance;
- minimise displacement;
- minimise manufacturing cost when a defensible cost model exists;
- maximise stiffness;
- maximise fatigue life when the required fatigue model and data are available.

#### Hard constraints

Examples include:

- maximum allowable stress under a specified criterion;
- maximum displacement;
- minimum safety factor;
- target or maximum material volume;
- minimum feature/wall thickness;
- maximum design envelope;
- interface and mounting geometry preservation;
- manufacturing process limitations;
- solver/mesh validity and acceptance requirements.

Do not mix a hard constraint with a weighted objective in a way that allows the optimiser to trade away a mandatory requirement without an explicit user-approved formulation.

### 5.2 Geometry Optimiser and Design Generator

Keep existing-component optimisation and new-component generation as separate front-end strategies, but make them produce the same internal candidate-design contract.

Candidate-design concepts:

- candidate/design ID;
- parent candidate IDs;
- specification ID;
- geometry reference and geometry hash;
- parameter vector and parameter schema;
- design-space/material-density representation where applicable;
- protected-interface references;
- geometry validation status;
- creation method and optimiser metadata;
- version and provenance.

All geometry changes must be reproducible from stored parameters or a durable geometry artifact.

### 5.3 Geometry and Mesh Engine

Responsibilities:

- operate through a replaceable geometry-kernel adapter;
- validate imported/generated/modified geometry;
- track persistent or reconciled geometric references;
- protect fixed interfaces and non-design regions;
- regenerate meshes when required;
- check element quality and supported cell types;
- record mesh parameters, hashes and provenance;
- remap engineering references after modification;
- stop on ambiguous or unsafe mapping.

Gmsh/OpenCASCADE remains the initial geometry/meshing foundation. meshio remains the initial interchange tool. A more capable CAD kernel or topology-history solution should be considered only when an explicit requirement and benchmark justify it.

The engine must not equate a successful mesh operation with a valid engineering model.

### 5.4 Solver-independent Simulation Engine

Create a standard interface around existing CalculiX execution and result handling.

Conceptual responsibilities:

1. receive validated candidate, mesh, material and load/constraint specification;
2. create a reproducible solver workspace;
3. export solver-specific input;
4. execute the selected solver with resource and timeout controls;
5. detect solver failure and incomplete/non-converged output;
6. parse results into a canonical result object;
7. run numerical sanity checks;
8. retain inputs, outputs, logs and provenance;
9. return a structured simulation record.

Conceptual result contract:

```python
SimulationResult:
    simulation_id
    design_id
    specification_id
    solver_name
    solver_version
    mesh_hash
    input_deck_hash
    execution_status
    convergence_status
    displacement_summary
    stress_summary
    strain_summary
    compliance_metrics
    reaction_and_equilibrium_metrics
    mass_and_volume
    fields_artifact_reference
    warnings
    errors
    execution_time
```

The final contract must describe field locations, interpolation/averaging, units, element support and missing data explicitly. Do not collapse distinct stress measures or solver statuses into one ambiguous metric.

CalculiX is the first solver adapter. Keep the orchestration layer solver-independent so another solver can be introduced later without rewriting the optimisation controller.

#### 5.4.1 Multi-solver strategy and evaluation roadmap

SHIV ENGINE should evolve toward a solver-independent simulation architecture with multiple validated solver backends. The optimisation controller, engineering specification, candidate store and canonical result model must not be coupled directly to one solver's input-deck format or output conventions.

The initial backend strategy is:

- **CalculiX — baseline and first production adapter.** Retain the existing integration and current benchmark workflow. Do not discard working functionality or migrate merely for feature-count reasons.
- **Code_Aster — advanced structural mechanics candidate.** Evaluate it for broader nonlinear structural and thermomechanical analysis, fatigue-related workflows and advanced structural capabilities. Treat it as a candidate requiring a focused integration and validation study, not an assumed drop-in replacement.
- **Elmer FEM — multiphysics candidate.** Evaluate it for structural mechanics and future coupling with thermal and other physics. Its suitability for each intended analysis must be demonstrated independently.
- **MFEM — optional future custom-solver foundation.** Keep it on the research list if a specific requirement eventually justifies developing and maintaining solver functionality ourselves. It is not a near-term replacement for an established solver.

The first comparison must use a controlled, reproducible benchmark. Start with the current cantilever and add a simple benchmark with a well-understood analytical solution if needed. Hold geometry, units, material properties, loading, supports and acceptance definitions constant. Use equivalent element formulations and mesh quality where possible, and document unavoidable differences.

Record and compare:

- tip displacement and its difference from analytical expectations;
- stress measures and their extraction/averaging conventions;
- support reactions and global force/moment equilibrium;
- mesh-refinement behaviour and convergence;
- solver success, convergence status and numerical warnings;
- wall-clock time and resource requirements;
- supported structural/nonlinear/thermal capabilities relevant to the roadmap;
- automation, installation, deployment and Python integration effort;
- licence obligations and redistribution implications for the intended product.

Do not compare a single raw stress maximum across solvers without checking element formulation, integration-point output, extrapolation, nodal averaging and singularities. A solver that produces a different number is not automatically less accurate. Define benchmark-specific tolerances and compare against analytical or independently validated references wherever possible.

The outcome must be a documented backend decision:

1. retain CalculiX alone if it meets the validated near-term requirements;
2. add Code_Aster as an optional advanced structural backend if its capabilities justify the integration cost;
3. add Elmer when a concrete multiphysics use case justifies it;
4. consider MFEM only if a measured requirement cannot be met effectively by available solvers.

A common adapter interface does not make solver results interchangeable. Each backend requires its own input validation, supported-feature matrix, result mapping, regression tests and numerical verification. The final design acceptance path must remain explicit about which solver and formulation produced each result. No backend may silently substitute an unsupported material model, element type, contact formulation or load condition.

Before distributing any solver with CAD by Shiv, review the exact upstream licence, bundled dependencies, modification obligations, notices and the proposed distribution/deployment model. Record that review; do not infer commercial redistribution rights from the fact that a solver is open source.


### 5.5 Engineering Intelligence and Optimisation

This subsystem selects and evaluates candidate designs.

Initial algorithmic tools to investigate:

- **NSGA-II:** multi-objective candidate search and Pareto fronts.
- **CMA-ES:** continuous parameter optimisation where appropriate.
- **Bayesian optimisation:** expensive black-box objective evaluation.
- **Gaussian Process regression:** low-dimensional surrogate modelling with predictive uncertainty.
- **Latin Hypercube Sampling:** initial design-space exploration.
- **BESO:** reuse and improve the existing exploratory topology workflow.
- **SIMP/MMA:** a separately implemented and benchmarked density-based topology workflow.
- **Graph Neural Networks / MeshGraphNet:** possible later models for mesh-based physical relationships.
- **Neural operators:** possible later models for learned mappings across physical problems.

These methods are not interchangeable and should not be combined indiscriminately. Select algorithms based on design-variable type/dimension, objective cost, constraints, noise, available derivatives and validation evidence.

The first release should not require a deep-learning model. A deterministic numerical optimiser and a local surrogate can provide the first measurable autonomous loop.

### 5.6 Design Modification Engine

This subsystem applies selected candidate parameters to geometry.

Initial scope should favour explicit, safe parameter modifications:

- thickness changes;
- fillet-radius changes;
- rib dimensions and placement;
- hole/slot dimensions where supported;
- component-family parameters;
- controlled material redistribution through topology methods.

Every modification must:

- be tied to a candidate and its parent;
- stay within declared parameter bounds;
- preserve protected interfaces or explicitly remap them;
- pass geometry validation;
- record a modification log;
- produce a stable new design ID and geometry hash;
- trigger remeshing and re-simulation when the change affects engineering results.

Never modify the original user CAD file in place. Keep source geometry immutable and generate versioned candidates/artifacts.

### 5.7 Verification and Delivery

Final candidate acceptance is a separate stage, not an automatic consequence of optimiser termination.

It should include, as applicable:

- geometry validity;
- mesh validity and quality;
- solver success and convergence;
- constraint checks for every required load case;
- objective values and Pareto trade-offs;
- equilibrium checks where applicable;
- mesh sensitivity or refinement evidence where required;
- independent final FEA rather than relying on a surrogate prediction;
- manufacturing-rule checks;
- complete provenance and reproducible report.

The engine must distinguish:
- optimisation terminated;
- candidate is feasible under configured checks;
- numerical verification passed;
- independent validation completed;
- engineer review required;
- engineering certification (outside the engine's automatic claim).

---

## 6. The learning strategy: online, simulation-driven intelligence

### 6.1 Core decision

Do not make a huge pretrained AI model or a huge external training dataset a prerequisite for SHIV ENGINE.

The central learning strategy is **online, simulation-driven learning**:

1. define one engineering optimisation problem;
2. sample an initial set of candidate designs;
3. run real FEA simulations;
4. build a local surrogate from the observed input/output pairs;
5. use the surrogate to guide the next candidate selection;
6. run FEA on selected candidates;
7. add results to the local dataset;
8. update the surrogate;
9. repeat until the optimisation budget or justified termination criteria are reached;
10. independently simulate and verify final candidates.

The local model learns the current design space from the current problem. It does not need to recognise a component by name or retrieve a previously seen finished part.

### 6.2 Research inspiration: SOLO

Study the paper **“Self-directed online machine learning for topology optimization”**, published in *Nature Communications* in 2022.

The paper is a particularly relevant research reference because it investigates online learning within topology optimisation, using newly generated simulation evidence to improve the search process rather than requiring a large pre-collected dataset.

Reference:
- https://www.nature.com/articles/s41467-022-28363-5

Treat this paper as research inspiration, not as a drop-in implementation or proof that the same performance will transfer to our codebase and problem classes. Read the complete paper, identify its problem formulation, model, data representation, assumptions, baselines, failure modes and limits before implementing a similar strategy.

### 6.3 Local surrogate model progression

Initial candidate:

- Gaussian Process regression for low-dimensional, parameterised engineering problems where the sample count is modest and uncertainty estimates are useful.

Alternative/next options:

- tree-based regression models for mixed/tabular variables and robust baselines;
- neural-network surrogates when data volume and problem complexity justify them;
- graph models for irregular mesh-level inputs and outputs;
- neural operators for reusable mappings across families of physical problems.

Do not select a model because it is fashionable. Benchmark prediction error, calibration/uncertainty, sample efficiency, inference cost, generalisation and impact on total optimisation wall time.

### 6.4 Active learning and candidate selection

A surrogate should help decide which candidate to simulate next.

Candidate selection may balance:

- predicted objective improvement;
- probability of satisfying constraints;
- predictive uncertainty;
- distance/diversity from already evaluated candidates;
- Pareto-front contribution;
- simulation cost.

The system must not accept a candidate solely because a surrogate predicts that it is feasible. High-uncertainty or high-consequence candidates require actual solver evaluation.

### 6.5 Two levels of learning

Long-term architecture may support:

**Local optimisation intelligence**
- created/updated for a specific engineering assignment;
- learns the current design space and candidate response;
- can be discarded after the task while retaining provenance and simulation data.

**Global engineering intelligence**
- trained from curated, versioned simulations across supported problem families;
- attempts to learn reusable physical/geometric relationships;
- may warm-start or guide local optimisation;
- must report out-of-distribution/uncertainty indicators;
- must not assume that knowledge transfers to a new geometry or condition without validation.

The local model is the initial priority. Global pretrained intelligence is a later research programme, not a dependency for Milestone 1.

### 6.6 Data strategy

Avoid manual collection of a giant dataset at the outset.

Generate structured data from our own verified simulations and carefully selected public benchmark problems.

Each experiment should record:

- specification and specification hash;
- component family and geometry provenance;
- geometry and mesh hashes;
- material properties and their source;
- units;
- load cases and boundary conditions;
- design parameters or density representation;
- solver name/version/settings;
- solver inputs, logs and status;
- result fields and summary metrics;
- objective/constraint values;
- optimiser and candidate-selection metadata;
- model version and predictions, if used;
- uncertainty estimates;
- independent verification status.

Use explicit dataset splits. Where testing transfer to unseen geometry families, split by geometry family or source geometry—not just by randomly splitting near-duplicate simulation rows.

Potential storage choices to assess:
- SQLite for initial metadata and experiment records;
- HDF5 or Zarr for large mesh/field arrays;
- existing project artifact patterns where they are already suitable.

Do not commit large generated simulation datasets or model checkpoints to Git by default. Establish a deliberate local artifact/cache policy and document reproducibility.

---

## 7. Multi-objective optimisation formulation

The initial priority is general-purpose multi-objective structural optimisation.

Possible objectives include:

- minimise mass;
- minimise structural compliance;
- minimise maximum or appropriately aggregated displacement;
- minimise a justified stress measure;
- maximise a defined stiffness metric.

Not all objectives can be meaningfully optimised simultaneously in every problem. The specification must define which objective is active and how each metric is calculated.

A conceptual objective vector could be:

`minimise [mass(x), compliance(x), -performance_metric(x)]`

subject to the mandatory stress, displacement, volume, dimensional, interface, manufacturing and numerical-validity constraints.

Use Pareto-front methods for competing objectives instead of hiding arbitrary weights in a single score. Provide a user-facing means to inspect trade-offs and select among feasible alternatives.

The engine must document:
- objective definitions;
- aggregation across load cases;
- stress measures and averaging choices;
- feasibility rules and tolerances;
- scaling/normalisation;
- treatment of failed simulations;
- duplicate-candidate policy;
- deterministic seeds where supported.

### 7.1 Optimisation termination

Termination must be explicit and reproducible. It may consider:

- objective improvement over a defined window;
- constraint satisfaction;
- Pareto-front stability;
- population diversity;
- candidate novelty;
- maximum generations/evaluations;
- wall-clock and resource budgets;
- surrogate uncertainty or lack of useful expected improvement.

The engine must distinguish:
- feasible candidate found;
- no feasible candidate found;
- search budget exhausted;
- convergence criterion met;
- no meaningful progress;
- solver/mesh failures prevented evaluation;
- run interrupted or cancelled.

Do not use “optimal” as an unqualified status. Prefer “best feasible candidate found within the configured search budget” where that is what has been established.

---

## 8. Manufacturing-oriented design requirements

SHIV ENGINE is intended to serve both research workflows and companies that manufacture build-to-specification parts.

Manufacturing constraints must therefore be treated as first-class design inputs, not decorative post-processing.

Potential process-specific requirements to add progressively:

- minimum wall/feature thickness;
- minimum internal/external radius;
- hole and tool-access constraints;
- machining accessibility and tool direction;
- additive-manufacturing overhang/support constraints;
- extrusion or casting direction constraints;
- draft angles and parting constraints;
- assembly/interface preservation;
- stock/material availability;
- tolerances and dimensional envelope;
- surface-finish and post-processing assumptions.

Do not claim a design is manufacturable until the relevant process-specific checks exist and have been validated.

The initial generator should work with constrained component families and known process rules. Advanced manufacturing-aware topology optimisation is a later milestone.

---

## 9. Fatigue and cyclic-loading roadmap

Fatigue is a major long-term differentiator, but is not part of the first general-purpose optimisation milestone.

Static stress alone cannot establish fatigue life.

A credible fatigue workflow will require:
- suitable material fatigue data and provenance;
- stress-life (S–N) methods for appropriate regimes;
- strain-life methods where cyclic plasticity makes them necessary;
- load histories or properly justified cycle definitions;
- rainflow counting for variable-amplitude histories where applicable;
- mean-stress corrections such as Goodman or Gerber where appropriate;
- cumulative damage models such as Miner’s rule with documented assumptions;
- surface, size, notch, manufacturing and environmental effects where material;
- mesh and stress-concentration review;
- validation against relevant benchmarks or test data.

A later optimisation specification may express required cycle life, loading amplitude/history, mean stress, material/heat treatment, safety factors and other applicable operating conditions.

The system must never infer a fatigue-life guarantee from a single static FEA result or generic material value.

---

## 10. Proposed module boundaries

The following is a conceptual target, not an instruction to create all these folders immediately.

Reuse the existing package and make the smallest complete change at each milestone.

```text
cadshiv/
  specification/
    models.py
    validation.py
    objectives.py
    constraints.py

  geometry/
    existing geometry and face identity modules
    adapters.py
    modification.py
    validation.py

  meshing/
    existing mesh modules
    quality.py

  simulation/
    interfaces.py
    existing CalculiX adapter/orchestration
    results.py
    provenance.py

  optimisation/
    existing BESO implementation
    controller.py
    candidate.py
    search/
      nsga2.py
      bayesian.py
      sampling.py
    topology/
      beso/
      simp/

  intelligence/
    surrogate/
      base.py
      gaussian_process.py
      evaluation.py
    active_learning/
      acquisition.py
    graph_models/       # later
    global_models/      # later

  data/
    experiment_store.py
    artifact_store.py
    schemas.py

  verification/
    geometry.py
    mesh.py
    structural.py
    report.py
```

Do not reorganise the repository wholesale. Introduce only the module boundaries needed by the next milestone. Existing files can remain where they are and be wrapped by small, tested interfaces if appropriate.

---

## 11. Development milestones

### Milestone 0 — Repository reconnaissance and design freeze

Before implementation:

- read root `AGENTS.md` and `SKILL.md`;
- inspect current `main` and this branch's diff;
- inspect relevant implementation modules and all callers;
- inspect tests and benchmark scripts;
- run the existing test suite locally;
- verify CalculiX availability/version and Gmsh runtime;
- record current branch, commit and working-tree state;
- map existing functions to the proposed specification, mesh, simulation, optimisation and result responsibilities;
- identify any missing capabilities and risks;
- agree exact contracts before large refactors.

**Exit criteria:** a short reuse/refactor/new-work matrix and a tested local baseline. No duplicate engine implementation created.

### Milestone 1 — Autonomous simulation and design-iteration loop

This is the first implementation priority.

Initial demonstrator: a parameterised mechanical mounting bracket or another existing benchmark geometry that can be modified reproducibly.

Required workflow:

1. load a known-valid baseline geometry;
2. load a validated engineering specification;
3. define a bounded parameter vector and protected interfaces;
4. generate a small initial candidate population using a reproducible sampling method;
5. validate each candidate geometry;
6. mesh each candidate;
7. run the existing CalculiX static workflow;
8. parse results into a common structured record;
9. evaluate objectives and hard constraints;
10. select/propose the next candidate(s);
11. repeat within explicit evaluation and wall-clock budgets;
12. retain all candidates, results and logs;
13. independently re-run the selected final candidate;
14. produce a comparison report.

Initially, the optimiser may be a simple, well-tested search method over a small number of continuous parameters. It does not need ML to prove the closed-loop workflow.

The first loop should target robust, interpretable parameter optimisation rather than unrestricted free-form geometry modification.

**Exit criteria:**
- a benchmark runs end-to-end without manual geometry edits between iterations;
- each candidate has unique identity and provenance;
- failed geometry/mesh/solver runs are handled safely;
- objective and constraint calculations have tests;
- the search terminates under explicit budget/criteria;
- final candidate is re-simulated independently;
- original source geometry is not modified;
- benchmark comparison is reproducible;
- existing application regression tests remain passing.

### Milestone 1.5 — Solver-backend evaluation and abstraction

**Progress update — 2026-12-29:** The CalculiX axial-bar baseline was executed locally with CalculiX 2.23 and is recorded in `SOLVER_BENCHMARK.md`. The Elmer 26.2 smoke test has now been executed locally on all three shared meshes (5.0, 2.5 and 1.25 mm). All runs completed and emitted the expected displacement and six stress-component fields plus von Mises stress. The fine-mesh iterative convergence issue was resolved by using ILU1, 10,000 maximum iterations and a 1e-8 tolerance while retaining abort-on-nonconvergence. Focused Elmer runner tests pass (3/3). This demonstrates mesh import, named-group preservation, solver completion and VTU field production; it does not yet establish numerical agreement or reaction equilibrium.

**Current task — CalculiX–Elmer numerical validation:** a comparison harness has been added to extract Elmer loaded-face mean Ux and central-gauge Sxx from the VTU files, compare them with the matching CalculiX baseline and analytical reference, and evaluate support reactions where Elmer's `displacement loads` field supports a defensible extraction. Source-mesh hashes must match before any pair is compared. The field's reaction semantics and the observed fixed/load boundary area/count differences must be checked rather than assumed.

**Next evidence required:** run `PYTHONPATH=. python scripts/run_shiv_engine_solver_comparison.py` locally after pulling the comparison harness. Review the cross-solver differences, stress averaging conventions, mesh group areas and force balance. If the Elmer reaction field cannot be established as a support reaction, report equilibrium as unavailable and add an independent reaction extraction method; do not infer it from solver completion. No production Elmer adapter or backend substitution is authorised by this benchmark alone.

### Milestone 2 — General multi-objective optimisation

- formalise multiple objectives and hard constraints;
- add a Pareto-based optimiser such as NSGA-II where appropriate;
- implement constraint domination/feasibility rules;
- handle failed/infeasible simulations explicitly;
- record objective scales and load-case aggregation;
- display Pareto candidates and trade-offs;
- test deterministic/reproducible runs;
- benchmark evaluation efficiency and solution quality against simpler baselines.

**Exit criteria:** the demonstrator returns multiple feasible trade-off designs, with reproducible metrics and no hidden objective weighting.

### Milestone 3 — Specification-driven new-component generation

- define the initial supported component families;
- implement validated parameter schemas;
- construct candidate geometry from engineering specifications;
- preserve required interfaces and envelope constraints;
- integrate generated geometry with the common meshing/simulation loop;
- validate geometry family boundaries and parameter edge cases;
- provide a clear explanation of unsupported specification requests.

**Exit criteria:** at least one supported family can be generated from a structured specification, automatically simulated and optimised through the same engine used for existing geometry.

### Milestone 4 — Topology optimisation and geometry reconstruction

- audit the current BESO formulation/objective and document its assumptions;
- verify multiple load cases and protected regions before claiming robust generality;
- address filtering, convergence and mesh-dependence;
- investigate and implement SIMP/MMA as a separately validated method;
- compare results on common benchmark problems;
- develop a defensible density/element-to-geometry reconstruction path;
- validate reconstructed geometry with fresh meshing and FEA;
- investigate process-specific topology constraints.

**Exit criteria:** topology candidates are not merely attractive density plots; reconstructed candidates can be re-meshed, re-analysed and evaluated against the same acceptance criteria.

### Milestone 5 — Online learning and surrogate acceleration

- study the SOLO paper in detail;
- define a local optimisation dataset schema;
- implement an initial Latin Hypercube sampling strategy;
- establish a non-ML optimisation baseline;
- implement and benchmark a Gaussian Process surrogate on a low-dimensional parameterised benchmark;
- record uncertainty and calibration/coverage metrics;
- use active-learning/Bayesian acquisition to select the next simulation;
- compare total wall-clock time, number of FEA calls, final objective quality and constraint reliability;
- prevent surrogate-only acceptance;
- evaluate whether global model transfer is useful for the tested problem families.

**Exit criteria:** evidence that online surrogate assistance reduces expensive simulation effort or improves search efficiency without degrading independently verified engineering performance. If it does not, retain conventional optimisation and revise the model strategy.

### Milestone 6 — Global engineering intelligence

Only after local learning has demonstrated value:

- evaluate MeshGraphNet/graph-learning representations;
- investigate neural operators for transferable physical mappings;
- curate a dataset with documented geometry-family splits;
- evaluate out-of-distribution behaviour;
- compare model performance across unseen geometries, loads and material cases;
- quantify uncertainty and failure detection;
- test transfer learning/warm starts against fresh local models;
- keep a conventional solver fallback.

**Exit criteria:** measurable, reproducible transfer benefits across clearly defined problem families. No claim of universal geometry generalisation.

### Milestone 7 — Industrial fatigue and manufacturing workflows

- add validated material fatigue-data structures;
- implement appropriate fatigue evaluation methods;
- support load histories and cycle extraction;
- evaluate variable-amplitude and mean-stress effects where applicable;
- add manufacturing-process-specific constraints;
- validate against recognised benchmarks and, when available, physical tests;
- develop traceable reports and review workflows.

**Exit criteria:** narrow, explicitly supported industrial workflows with documented assumptions, validation evidence and review requirements. Do not claim generic certification.

---

## 12. First demonstrator specification

The first SHIV ENGINE demonstrator should be deliberately narrow and measurable.

### Target

A parameterised structural mounting bracket, preferably using an existing repository benchmark or a simple new benchmark whose geometry and analytical expectations can be independently checked.

### Input

- STEP or deterministic parameterised geometry;
- explicit unit system;
- a verified material definition;
- fixed mounting faces/interfaces;
- one or more clearly defined static load cases supported by the current solver workflow;
- bounded geometry parameters;
- a mass objective;
- a displacement constraint;
- a stress constraint only after the stress measure, extraction and singularity treatment are appropriate for the benchmark;
- a finite evaluation budget.

### Loop

- produce initial candidates;
- modify geometry parameters;
- run geometry checks;
- generate mesh;
- execute CalculiX;
- parse results and verify solver status;
- evaluate candidate objectives and constraints;
- select next candidates;
- repeat and retain history.

### User-visible evidence

The demonstrator should show:

- original geometry and selected design candidate;
- candidate/iteration count;
- mass and material volume;
- compliance definition and value;
- maximum displacement and units;
- stress summaries with extraction caveats;
- constraint satisfaction status;
- solver runtime and total evaluation count;
- optimisation progress and termination reason;
- selected Pareto trade-offs when available;
- original-versus-final geometry;
- independent final simulation status.

### Acceptance

A visually lighter component is not sufficient. Acceptance requires:
- reproducible geometry;
- valid mesh;
- successful solver execution;
- objective improvement under the declared metric;
- all hard constraints satisfied;
- final independent FEA;
- clear limitations and provenance.

---

## 13. Benchmarking and evidence policy

Every claimed improvement must be benchmarked against a baseline.

Record at minimum:

- baseline geometry/specification;
- solver and version;
- mesh settings and quality;
- objective values;
- constraint violations;
- number of solver evaluations;
- total wall-clock time;
- optimisation method and settings;
- termination reason;
- final independent verification;
- reproducibility seed and artifact references.

For ML-assisted optimisation, compare:
1. conventional optimisation without surrogate;
2. surrogate-guided optimisation;
3. optionally, random or space-filling search as a reference baseline.

Compare not just surrogate prediction accuracy but the engineering outcome and total computational cost.

Do not claim acceleration from model inference time alone. Count all simulations needed to create training data and all verification simulations.

---

## 14. Quality, safety and engineering integrity rules

These rules apply to all SHIV ENGINE work.

1. Units must be explicit, validated and carried through geometry, materials, loads, solver input, results and reports.
2. Material properties must have source/provenance and appropriate temperature, processing and condition assumptions where relevant.
3. Geometry modification must be deterministic and auditable.
4. CAD-face identity and boundary-condition mapping must not silently change.
5. Every solver run must retain the exact input deck, solver identity/version, logs and output references.
6. Solver completion is not equivalent to numerical convergence.
7. Numerical convergence is not equivalent to engineering validity.
8. Constraint satisfaction depends on the declared metric, mesh adequacy and modelling assumptions.
9. Surrogate predictions are not verified simulation results.
10. Failed, non-converged or invalid candidates must not be silently discarded if doing so biases optimisation or hides search failure.
11. Stress singularities, mesh dependency, element limitations and result averaging must be considered in acceptance criteria.
12. Reconstructed geometry must be re-meshed and re-simulated.
13. Never modify the user's source CAD artifact in place.
14. No result is certified merely because SHIV ENGINE reports success.
15. Safety-critical applications require competent engineering review, appropriate standards and independent validation.

---

## 15. Testing strategy

Testing must be layered.

### Unit tests

- specification validation;
- unit and range checks;
- objective and constraint calculations;
- candidate identity and ancestry;
- deterministic geometry parameter application;
- geometry validity failure paths;
- mesh quality and cell-type support;
- result parsing and unit conversion;
- optimiser selection/termination logic;
- surrogate fitting, uncertainty and acquisition logic;
- experiment-store persistence and hash consistency.

### Integration tests

- candidate generation → geometry validation → mesh → solver input;
- solver execution → result parsing → objective evaluation;
- optimisation controller with a deterministic fake solver;
- optimisation controller with real CalculiX on supported local benchmark configurations;
- failed mesh/solver handling;
- interrupted runs and resumability where implemented;
- independent final re-simulation;
- preservation of the original CAD artifact.

### Numerical benchmarks

Retain and extend existing benchmark scripts, including cantilever, compression, pressure, named-face and mesh-refinement checks.

Add small parameterised optimisation benchmarks with analytical or independently checked results.

### Regression

Run the existing full test suite after changes. Do not state solver-backed verification passed unless CalculiX was actually run. CI regression results and local solver benchmark results must be reported separately.

---

## 16. Proposed implementation sequence for the next work sessions

1. Re-establish the current branch, clean working tree, submodule revisions and CI state before implementation.
2. Complete the controlled CalculiX baseline defined in `SOLVER_BENCHMARK.md`; review the benchmark assumptions and acceptance criteria before treating results as evidence.
3. Record mesh provenance, quality, solver version, displacement, stress extraction, reactions/equilibrium, runtime and mesh-refinement behaviour.
4. Evaluate one additional solver (Elmer or Code_Aster) against the same benchmark, documenting any unavoidable differences.
5. Make an evidence-based backend decision and only then implement the smallest required adapter boundary.
6. Return to the autonomous optimisation roadmap: extend the beam-search proof of concept toward a bounded, parameterised bracket benchmark.
7. Prove the end-to-end candidate generation, geometry validation, meshing, simulation, constraint evaluation and independent final verification loop.
8. Add multi-objective optimisation and Pareto reporting after the single-objective loop is reliable.
9. Expand to supported component-family generation and validated topology improvements.
10. Add online surrogate learning only after the conventional optimisation loop has a trustworthy baseline.

Do not skip directly to neural-network training or broad solver abstraction.
 
## 17. Definition of done for the SHIV ENGINE initiative

SHIV ENGINE is not complete merely because an optimiser or AI model runs.

A release-ready capability must have:

- a clearly defined supported problem scope;
- validated input specification;
- reproducible candidate generation;
- robust geometry and boundary-condition handling;
- supported and documented mesh/element types;
- verified solver execution and result parsing;
- transparent objective and constraint definitions;
- bounded and observable optimisation;
- traceable candidate/simulation provenance;
- independent final FEA;
- meaningful benchmark comparisons;
- regression tests;
- explicit limitations and engineering review requirements;
- user-facing reports that distinguish prediction, simulation and validation.

## 18. Current project state and next work session

**Checkpoint date:** 2026-12-29  
**Active branch:** `main`  
**Merged branch:** `feat/elmer-linear-static-adapter`  
**Merge PR:** [#18](https://github.com/sarkarshivaditya-lab/cad_by_shiv/pull/18)  
**Merged feature head:** `556ee09bf02f52691d2415174d6b4fa71e91e804`  
**Merge commit on main:** `c22c5f360e5286a5e8577652113c884b74dc9728`  
**PANIC ROLLBACK COMMIT ID (main):** `c22c5f360e5286a5e8577652113c884b74dc9728`  
**Previous rollback checkpoint:** `7f8acdc3ccf0a5169286360a50e3983e56953b0f` (merge commit for PR #17).  
**Rollback rule:** for future regressions, first inspect `git log` and working-tree state; use the panic rollback commit above as the current known-good baseline. Do not force-reset shared `main`; create a recovery branch or revert subsequent commits unless a deliberate destructive rollback is explicitly authorised.

### Completed since the initial planning baseline

- Added the first autonomous parameter-search demonstrator in `scripts/run_autonomous_beam_optimization.py`.
- Added focused tests in `tests/test_autonomous_beam_optimization.py`.
- Corrected direct-script import handling so the demonstrator can be launched from the repository root with the documented Python command.
- GitHub Actions passed for the focused test implementation before the direct-execution fix; the later workflow run must be checked before claiming the latest branch head is CI-green.
- The user ran the beam search locally with CalculiX. All 16 tested candidates were reported feasible under the configured displacement constraint. The lightest reported feasible candidate was width 6 mm × height 6 mm, mass 0.02826 kg, maximum displacement 0.00874008 mm against a 0.01 mm limit. These are user-reported local results, not a fresh assistant-run verification.
- Registered three actual Git submodules in the feature branch and pushed them in commit `38f02c15ffd694f0d5caefdc7a893101de2cb846`:
  - CalculiX: `ca981bc119f415d0f177a25a547107740dbe7863`
  - Elmer FEM: `a1dc880ef32f6a293327db13fab547c525e6e876`
  - MFEM: `a9f3662fb416f0a03fb0c1a4ed8970203cbfc02e`
- The user verified locally that all three submodules were checked out at those exact revisions, and that the parent working tree was clean after the push.
- Updated `submodule.md` to record the completed registration and the exact pins.

### Current solver integration status

The repositories are present as pinned source submodules. CalculiX remains the established application backend and default. Elmer has passed the documented axial-bar comparison and its named-face adapter is integrated into the application on `main`, with solver selection and result visualisation.

Roles remain deliberately distinct:
- CalculiX: established default structural solver and reference backend.
- Elmer FEM: optional linear-static structural backend, locally validated on the documented axial-bar benchmark but not yet exposed in the application UI. The first adapter scope is limited to C3D4-equivalent tetrahedra, triangular boundary facets, isotropic linear elasticity, full fixed supports and inward normal pressure.
- MFEM: lower-level FEM library for a future custom numerical-method requirement; not a drop-in solver.
- Code_Aster: documented candidate, not yet registered. Its official GitLab full commit SHA must be verified before adding it.

### Controlled CalculiX–Elmer benchmark — executed locally

The focused comparison regression suite was subsequently run by the user on macOS with Python 3.11.18: **6 tests passed in 0.03 seconds** (`tests/test_shiv_engine_solver_comparison.py`). This confirms the covered extraction, comparison and boundary-area helper behaviour; it does not replace the local solver execution evidence below.

The axial-compression benchmark is no longer merely a specification. The user ran the CalculiX baseline, Elmer smoke tests and the cross-solver comparison locally on 2026-12-29.

The comparison runner reported, at all three common mesh levels:
- 5.00 mm: 0.0000% cross-solver difference in mean loaded-face Ux and central-gauge Sxx; Elmer force imbalance 2.976e-06 N.
- 2.50 mm: 0.0000% cross-solver difference in mean loaded-face Ux and central-gauge Sxx; Elmer force imbalance 4.423e-05 N.
- 1.25 mm: 0.0000% cross-solver difference in mean loaded-face Ux and central-gauge Sxx; Elmer force imbalance 8.596e-05 N.

The comparison runner completed and wrote the local artifact `runs/shiv_engine_axial_bar/calculix_elmer_comparison.json`. The four-decimal percentages are reported precision, not proof of mathematically exact equality. These results support strong agreement for this one 3D, small-displacement, isotropic linear-elastic C3D4 axial-bar case; they do not validate other geometries, materials, load types, formulations or nonlinear physics. See the measured record and caveats in `SOLVER_BENCHMARK.md`.

### First named-face Elmer adapter — end-to-end benchmark passed

A separate branch, `feat/elmer-linear-static-adapter`, was created from the validated benchmark branch. The first backend implementation now includes:

- `cadshiv/elmer.py`: ElmerGrid conversion, named CAD-face group resolution through the face manifest, SIF generation, guarded ElmerSolver execution, VTU result extraction, pressure resultant integration and optional support-reaction/equilibrium extraction.
- `cadshiv/mesh.py`: named physical groups `CAD_VOLUME_<entity-tag>` and `CAD_FACE_<entity-tag>` so ElmerGrid can preserve the production mesh's CAD-face assignments.
- `tests/test_elmer.py` and additional checks in `tests/test_mesh.py`: focused parser, SIF, force-integration and physical-group coverage.
- `scripts/run_shiv_engine_elmer_adapter_benchmark.py`: end-to-end runner using the same STEP → `mesh_step` → face manifest path as the application, over three axial-bar mesh sizes.
- `tests/test_elmer_adapter_benchmark.py`: face-selection tests for the adapter benchmark.

The user has now executed the production adapter benchmark locally with Elmer 26.2 at all three mesh levels. The focused adapter/mesh suite passed **13/13 tests**. The benchmark completed with:
- 5.00 mm: 350 nodes, 797 C3D4, loaded-face mean Ux = -0.0099689293 mm, gauge Sxx = -10 MPa, force imbalance = 9.566e-06 N.
- 2.50 mm: 2,097 nodes, 7,036 C3D4, loaded-face mean Ux = -0.0099757875 mm, gauge Sxx = -9.9999999 MPa, force imbalance = 3.312e-05 N.
- 1.25 mm: 10,558 nodes, 45,118 C3D4, loaded-face mean Ux = -0.0099812602 mm, gauge Sxx = -10 MPa, force imbalance = 7.453e-05 N.

The displacement approaches the 0.01 mm analytical shortening under refinement; the stress matches the nominal -10 MPa value to the displayed precision; and force imbalance is negligible relative to the 1,000 N applied resultant. The run wrote `runs/shiv_engine_elmer_adapter/elmer_adapter_benchmark.json` locally. This artifact has not been committed. The user subsequently reran the full Python suite after the final SIF syntax fix: **152 passed, 1 non-blocking PyVistaFutureWarning, 0 failed**. GitHub Actions run #540 also passed on this branch.

This is successful local end-to-end validation of the narrow named-face adapter path for this axial-bar case. It is not broad validation of arbitrary CAD models, materials, supports, loads, or physics. The application now exposes Elmer as an optional backend within this limited feature set.

### Next work session — recommended order

1. Continue from `main` at merge commit `c22c5f360e5286a5e8577652113c884b74dc9728`.
2. The user has pulled the updated `main` branch to the Mac. The latest reported local regression run before merge was 157 passed with 3 non-blocking PyVista future warnings; GitHub Actions for the final PR head passed.
3. If further validation is required, manually verify the Solve workspace's solver selection, CalculiX default, Elmer execution, both result contours, downloads and failure diagnostics, and confirm BESO remains on CalculiX.
4. Keep Code_Aster as a later candidate and MFEM deferred unless a concrete custom-FEM requirement emerges.

Do not treat one successful benchmark as validation of general CAD or physics support. Do not modify the existing BESO implementation or broaden Elmer support beyond the stated linear-static feature set.

**Progress update (2026-12-29):** the named-face Elmer adapter passed its three-resolution axial-bar benchmark; the user subsequently reported 157 local tests passed with 3 non-blocking PyVista future warnings. GitHub Actions passed on the final PR #18 head. PR #18 merged `feat/elmer-linear-static-adapter` into `main` at `c22c5f360e5286a5e8577652113c884b74dc9728`. The Streamlit Solve workspace now has an explicit CalculiX/Elmer FEM selector (CalculiX default), solver dispatch, Elmer VTU stress/displacement contours, and Elmer case/diagnostic ZIP downloads. BESO remains explicitly CalculiX-only. FEA remains the engineering authority; ML remains an optional accelerator, not a replacement for verification.

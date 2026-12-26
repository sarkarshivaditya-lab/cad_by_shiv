# Project Progress

_Last updated: 2026-12-26_

## Current workstream: C3D10 quadratic tetrahedra

Branch: `feat/cad-edge-continuity-c3d10-investigation`  
Repository: `sarkarshivaditya-lab/cad_by_shiv`  
Status: investigation only; C3D10 is **not production-supported** by the CalculiX deck exporter or named-face pressure/reaction workflow. Do not merge or enable it for production yet.

### Repository and local development state

- C3D10 mesh-generation support and exploratory script are present on this branch.
- The local developer rebased the branch successfully after divergence.
- Ruff import-order correction was committed locally as `38ad4ce` after the rebase. The local commit had not yet been confirmed pushed to GitHub at the last checkpoint.
- Local test result reported by the developer: `100 passed in 0.52s`.
- The script `scripts/generate_quadratic_mesh.py` was made runnable from the repository root and its import order was fixed.

### Actual bracket C3D10 mesh

Input STEP:
`/Users/shivadityasarkar/Desktop/result/New 3D_Bracket_Design_V1.STEP`

Command used:
```bash
python scripts/generate_quadratic_mesh.py \
  "$HOME/Desktop/result/New 3D_Bracket_Design_V1.STEP" \
  runs/bracket-edge63-c3d10/component.msh \
  --element-size 2.0 \
  --refine-edge 63 \
  --refinement-size 0.35 \
  --refinement-radius 4.0
```

Reported output:
- Nodes: 98,459
- C3D10 elements: 62,441
- Cell blocks: 42 vertex, 986 line3, 15,640 triangle6, 62,441 tetra10
- Corner-node quality: pass; minimum mean-ratio = 0.3678

Important limitation: this is only the existing corner-node quality check. Curved C3D10 Jacobian certification / midside geometry validity has not yet been implemented. Do not interpret this as full quadratic-element quality certification.

### Connectivity checks

Developer inspected meshio output:
- Mesh points: (98,459, 3)
- C3D10 connectivity: (62,441, 10)
- Triangle6 connectivity: (15,640, 6)
- Repeated nodes within C3D10 elements: 0
- Non-finite coordinates: 0
- Connectivity index range: 0..98,458

For one sampled element, all six midside nodes matched their expected corner-edge midpoints to floating-point precision (errors approximately 3.6e-15 to 7.1e-15). This supports the meshio local ordering convention:
1-2, 2-3, 3-1, 1-4, 2-4, 3-4.
Only one sampled element was explicitly checked for midpoint correspondence; broader automated validation remains outstanding.

### CalculiX solver smoke test

CalculiX 2.23 accepted a one-element C3D10 static deck:
- One C3D10 element, 10 nodes
- Four integration points
- Solver completed successfully
- No connectivity / element-recognition errors
- Fixed-support reaction resultant balanced an applied -1.0 Z concentrated load to approximately (0, 0, +1).

This confirms basic C3D10 solver recognition and a successful stiffness/solution path for the simple test.

### C3D10 face-pressure investigation

Test element coordinates:
- Node 1: (0,0,0)
- Node 2: (1,0,0)
- Node 3: (0,1,0)
- Node 4: (0,0,1)
- Midside nodes at the six edge midpoints.

Test deck uses:
`*ELEMENT, TYPE=C3D10` with connectivity `1,2,3,4,5,6,7,8,9,10`.

CalculiX tetrahedral face 2 is being tested, with corner nodes 1-4-2 and corresponding midside nodes. Independent geometry calculation confirmed:
- Face area = 0.5
- Geometric normal = (0, +1, 0)

Pressure run:
- `*DLOAD`, `EALL, P2, -1.0` (the sign was reversed during the test; +1.0 gave the opposite reaction direction).
- Support set FIXED = nodes 1,2,3,5,6,7, all translations constrained.
- The loaded face and support face overlap at corner nodes 1 and 2 and midside node 5.
- Reported support reaction resultant for pressure -1.0: approximately (0, +0.3333333784, 0).
- For pressure +1.0, reaction resultant was approximately (0, -0.3333333784, 0).
- Thus sign reversal reverses the reaction, but the support reaction magnitude is 1/3.

A subsequent concentrated-load control test replaced `*DLOAD` with:
```
*CLOAD
4, 2, 0.5
```
CalculiX completed and the six support reactions summed to approximately (0, -0.5, 0). This validates the reaction extraction and equilibrium accounting for a known nodal force.

**Interpretation status:** The 1/3 support reaction in the pressure test is consistent with the support/loaded-face overlap and the quadratic equivalent nodal load distribution, but the complete pressure resultant has not yet been independently established. Do not describe this as a pressure integration failure, nor claim full pressure validation. The earlier assumption that the total pressure resultant must be 0.5 is not yet verified against the exact CalculiX C3D10 face-load convention and constraints.

### Next steps (in order)

1. Build a non-overlapping support/pressure test for one C3D10 tetrahedron: keep face 2 loaded and constrain a different face, including its three corner and three midside nodes. Ensure the setup is stable and does not constrain any loaded-face nodes.
2. Read and verify the CalculiX 2.23 documentation/source for C3D10 face pressure equivalent nodal forces, sign convention, and face numbering. Calculate the complete equivalent nodal load resultant, not only the support reactions on a subset of the loaded face.
3. Re-run the pressure test for both pressure signs and verify global force equilibrium from all applied and reaction forces.
4. Add automated tests for C3D10 local connectivity ordering across many/all elements and for triangle6-to-C3D10-owner-face mapping.
5. Implement curved-element Jacobian / quality checks before considering real bracket C3D10 results trustworthy.
6. Only after the isolated pressure test passes, investigate full-bracket named-CAD-face pressure mapping and reaction accounting.
7. Keep C3D10 out of the production exporter and named-face workflow until all gates above pass.

### Existing FEA caveats (unchanged)

- Existing production workflow is C3D4-only.
- Force equilibrium has been checked in prior workflows; moment equilibrium is not yet implemented.
- STEP units / pressure units must be confirmed before treating stresses as physical design values.
- The previous bracket hotspot stress was mesh-sensitive and may be associated with a sharp-corner singularity; peak stress is not yet a converged design stress.
- No results should be described as certified FEA.

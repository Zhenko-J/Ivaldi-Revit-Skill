---
name: ivaldi-revit-skill
description: >-
  When a 3D Revit shape has curves or voids (fillets, holes, revolutions, curved sweeps, shaped legs): builds it
  through a Revit API script, with any MCP server that runs Python inside Revit (RIFT, pyRevit…). On "make this
  armchair lighter", an off-the-shelf object seen in an image, "1200 × 600 top with R50 corners". Not for custom
  joinery (designed for the site).
version: 0.3.1
status: experimental
scope: domain:revit-mcp
compatible_agents: []
---

# Ivaldi — decompose, shape, measure

The sons of Ivaldi forged Sif's hair (reproducing from a model), Skíðblaðnir, the ship that folds into a pocket
(lightening), and Gungnir, the spear that never misses (the right dimension); then the gods judged their works.
Here: we decompose, compute, build, **measure**, and have it reviewed. Nothing is delivered without proof.

Claude fails at difficult shapes because it writes coordinates without a plan, because "point-based" family tools
only make straight lines (a rounded edge turns into facets), and because it does not measure what it has built.
`scripts/ivaldi_shapes.py` uses only the Revit API: it works with any server.

## Before starting
- **Server**: you need an MCP server (or a tool) that runs a Python script inside Revit with the API. Three
  capabilities are used: (1) a script that writes into a family document, (2) a read-only or rolled-back script,
  (3) a view capture. The mapping per server and what each one lacks: `references/adapters.md`.
  If the machine mandates a server, stick to it.
- The user must not be working in Revit at the time (MEM-WKF-0022). If the server has a guard mode
  (RIFT: Heimdall / Loki), the user chooses it, in the chat.
- **Smoke test**: if eval 1 of `evals/evals.json` has never passed with this server on this machine (see
  `CHANGELOG.md`), run it first, in the displayed document (test family saved outside the library; test copy only if
  the user asks for it). Otherwise the first real test tests the script, not the method.

## Three inputs
| Input | Starting point | Reading |
|---|---|---|
| **A. Lighten** | family placed in the project | `family_weight(instance)` through a read-only script + identity sheet (`references/lightening.md`) |
| **B. Image** | photo, product page | `references/image-reading.md`; off-the-shelf furniture (seat, table, light fixture). Custom joinery: out of scope |
| **C. Dimensions** | dictated, sketch | the description; any missing dimension = written assumption |

## Process — each step has an output; no output, no moving on

### 1. Read
A: weigh-in of the source at all three detail levels, radii of the cylindrical faces, nested families, materials,
subcategories, shared parameters, origin and orientation. B: viewpoint, scale, symmetries, counts, curves at the
stations. Always: every radius, every void.
**Output**: filled-in inventory table; known dimension obtained (B) or written assumption.

### 2. Decompose — in writing, before any code
Tree of parts, one native operation per node (`references/decomposition.md`; seats: `references/seating.md`):
```
armchair
├─ seat        extrusion  top  rounded_polygon R50   thk 60
├─ back        extrusion  top  arc-shaped band       h 450
├─ base        extrusion  top  5-spoke star with fillets
└─ casters     extrusion  top  5 circles (ONE multi-loop form)
```
Rules: coplanar parts of the same thickness = a single multi-loop extrusion; holes in the profile
(`polar`) rather than voids; a non-coplanar repetition = array, never N forms written by hand.
**Output**: each node has operation + plane + profile + radii + solid/void.

### 3. Compute
Expected volume and overall size of each node and of the total (`area`, `net_area`, formulas from
`references/checks.md`). A: weight budget (absolute thresholds from `lightening.md`).
**Output**: expected values written down.

### 4. Build
- A build script that pastes **only the useful blocks** of `scripts/ivaldi_shapes.py` (CORE always,
  then PROFILES, PURE MEASURE, REVIT; REVIT MEASURE for the report; DOCUMENT if the server does not create, save or
  load the family itself) and calls them. Template, transaction, saving, loading: as per
  `references/adapters.md`.
- Planes: `sketch_plane(fdoc, on)` accepts `"ref_level"`, the name of a reference plane or its **role**
  (`center_x`, `center_y`, `front`, `top`…), which works whatever the template language.
- Vertical planes: (u, v) = (world horizontal, +Z), set by `_frame`, whatever the direction the plane was drawn in.
  Print the overall size after the first form to check the direction.
- Dry run first if the server allows it (otherwise a rolled-back script, or a throwaway test family), read the
  return value, then build.
**Output**: error-free trial, then family built.

### 5. Measure
`shapes_report(fdoc)` at the end of the script (final geometry, combinations included). For input A, in addition,
`family_weight` on a placed instance of the new family, through a separate read-only script.
Failures: built volume ≠ expected by ±1 %; overall size ±1 mm (C); functional dimensions out of tolerance (A, B);
`curved_faces` = 0 on a rounded shape; a cut solid whose volume does not drop.
Then captures (server tool, or `export_png` from the DOCUMENT block): 3D front three-quarter, front, top
(B: from the image's viewpoint; A: next to the source).
**Output**: measured / expected table, everything within thresholds.

### 6. Review
B: a fresh sub-agent that sees only the image and the captures (fidelity reviewer),
score out of 10, threshold 7. A: before/after table + identical identity sheet +
side-by-side captures.
**Output**: score ≥ 7 (B) or compliant identity sheet and weight thresholds met (A).

### 7. Rework — three rounds at most
Fix only what is wrong, measure again, review again (fresh agent each round). After three rounds: keep the
best round, state the remaining gaps plainly.

### 8. Deliver
Tree, measurement table, captures, assumptions, what was deliberately omitted, limits, server used, list of
files and elements created or modified (MEM-PRF-0020). The source family is never modified or deleted.

## References
- `references/adapters.md` — MCP servers: where the script goes, transaction, template, saving, capture.
- `references/decomposition.md` — shape → native operation; two orthogonal profiles; DirectShape.
- `references/fillets.md` — fillets, chamfers, biarcs, 3D edge fillet.
- `references/voids.md` — voids in families (`cut_with`) and in projects.
- `references/lightening.md` — input A: weigh-in, identity sheet, absolute thresholds.
- `references/image-reading.md` — input B: reading an image of furniture.
- `references/seating.md` — office armchair and wooden chair recipes; difficulty scale.
- `references/checks.md` — volume formulas, thresholds.
- `references/pitfalls.md` — API pitfalls paid for (MEM-AGF-*), limits of point-based family tools.
- `scripts/ivaldi_shapes.py` — helpers in blocks, Revit API only; `scripts/selftest.py` — pure computation outside
  Revit; `scripts/selftest_revit.py` — Revit blocks pasted and run on the fake module `scripts/revit_stub.py`.
- `evals/evals.json` — progressive cases with assertions, trigger queries.

## Improvement loop
Each failure goes to one place only: API pitfall → `pitfalls.md`; server quirk → `adapters.md`;
bad decomposition → `decomposition.md` or `seating.md`; wrong or missing helper → `ivaldi_shapes.py` + a case
in `selftest.py` (computation) or `selftest_revit.py` (Revit call); new typical case → `evals.json`. Version recorded
in `CHANGELOG.md`.

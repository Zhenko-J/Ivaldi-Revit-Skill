# Changelog — ivaldi-revit-skill (formerly rift-ivaldi, formerly rift-formes-complexes)

## 0.3.2 — 2026-12-15
- Status: no longer **experimental** (user's decision). `SKILL.md`: `status: active`. `README.md`: status note
  rewritten (working; known limit: complex free-form geometry; smoke test advised with a server not used before).
- No change to the scripts, references or evals.

## 0.3.1 — 2026-12-15
- `_finish`: `material=` on a void now raises a clear error (before: silently ignored), like `material_param=`.
- `export_png`: an absolute path is required (clear message instead of a .NET error), a trailing `.png` is stripped,
  the folder is created.
- `measure_element`: dead line removed.
- Fake Revit module: image export, `System.IO` and `DateTime` simulated; 3 checks added (relative path refused, export
  returned, material on a void refused).

## 0.3.0 — 2026-12-15
- **Independent of the MCP server** (user's request): works with any server that runs Python in
  Revit (RIFT, pyRevit, "execute code" servers, Dynamo, RevitPythonShell).
- `ivaldi_shapes.py`: no more calls to `rift_family` (`F`). New native helpers `ref_level`, `ref_plane`,
  `sketch_plane` (by name **or by role** `center_x`, `front`, `top`…: works with a template in any
  language), `get_material`, `get_subcategory`; native `_finish` (no longer invents a subcategory: when lightening,
  no new one; message listing the existing ones; refuses to associate a material parameter with a void).
- New **DOCUMENT block** for servers without a family tool: `tx` (transaction that adapts if the server has
  already opened one, error if Revit rolls back on commit), `find_template`, `new_family`, `save_family` (refuses
  to overwrite without `overwrite`), `load_family`, `close_family`, `view_3d`, `export_png` (returns the actual PNG name).
- **Fix** `_frame`: on a vertical plane at 45° (splayed legs), the frame depended on the direction in which the
  plane was drawn (form possibly mirrored); tie broken by X.
- Stated compatibility: IronPython 2.7 / 3.4 and CPython 3 + pythonnet (`IFamilyLoadOptions` with `__namespace__`).
- **Self-test of the Revit blocks outside Revit**: `scripts/revit_stub.py` (fake API module, as strict as Revit: no
  operators on `XYZ`, creation and `Regenerate` forbidden outside a transaction, curve outside the sketch plane refused,
  simulated commit failures) + `scripts/selftest_revit.py` (blocks pasted as an agent would, 73 checks).
  `selftest.py`: ALL OK; `selftest_revit.py`: ALL OK.
- After an independent review (`revit-api-reviewer` agent):
  - **Old bug fix (since 0.1.0)**: `_arc_angle` misclassified an arc whose point `pm` is not the midpoint (270° arc
    counted as 90°) → wrong length, area, `ensure_ccw`, `blend_loops`. Criterion: `pm` on the same side as the center.
  - `_arc_tangent`: exact half-circle without a misleading error; impossible `biarc` → clear `ValueError`; `check`
    reports a degenerate arc instead of raising; `polar` flattens a profile with holes.
  - `_frame`: tilted and nearly horizontal planes (v in the plane, pointing up); 45° tolerance at 1e-6.
  - No more operators on `XYZ` (`Add` / `Multiply`): pythonnet does not always bind them.
  - `shapes_report`, `polar_array`, `mirror_copy`: `Regenerate` only inside a transaction (measuring afterwards is possible).
  - `mirror_copy` returns the copy (`MirrorElements`); subcategory on a void and non-Material parameter refused.
  - `tx`: failures preprocessor (warnings deleted, errors → rollback with Revit's text in the
    exception), no modal dialog, `Dispose` guaranteed.
  - `load_family`: `out` parameters handled the IronPython way (box) and the pythonnet way (tuple), shared family
    source set, refused if a document is in a transaction; unique `__namespace__` per run.
  - `export_png`: typed .NET list, returns only a PNG written by this export.
  - Not verifiable outside Revit (to test): pythonnet version of each host, `out` under pythonnet 2.5,
    `ExportImage` of a family document that is not displayed, values of `ELEM_REFERENCE_NAME`, IronPython 2.7 not run.
- `SKILL.md` describes capabilities (write, read, capture) instead of RIFT tools; new reference
  `references/adapters.md` (mapping per server, recipe for a script outside RIFT, first time with a
  server); references and evals made generic (RIFT cited as an example); pyRevit trigger query added.
- Published as open source under the name `ivaldi-revit-skill` (Apache-2.0).
- **Revit part still not tested in Revit**, neither with RIFT nor with another server (smoke test = eval 1).

## 0.2.3 — 2026-12-14
- Shipped in the NORN-Setup installer: references to internal files removed.
  The `MEM-*` identifiers stay as labels. User's first name replaced with "the user" in
  `SKILL.md` and `references/pieges.md` (the older entries of this changelog, not shipped, keep it).

## 0.2.2 — 2026-12-11
- Description shortened (889 → ≤ 450 characters); boundary with the separate custom-joinery skill (`norn-trace`) kept; strict YAML made valid (`>-` block).

## 0.2.1 — 2026-12-11
- Smoke test: no more SANDBOX copy by default (full-auto rule); in the displayed document, test family outside the
  library, copy only at the user's request.

## 0.2.0 — 2026-12-09
- After a brainstorm by 5 agents (Revit API critique, skill design, family lightening, image reading,
  naming), at the user's request.
- **Renamed `rift-ivaldi`**: the sons of Ivaldi (Sif, Skíðblaðnir, Gungnir) cover the three inputs, and their
  works are judged = measure then review; no confusion with the separate NORN_Forge add-in.
- `rift_shapes.py`:
  - Fixes: deterministic world frame `_frame` (the `XVec`/`YVec` of a vertical reference plane could
    flip the form); sweep profile with holes; fillet void extended at the ends; `shapes_report` measures the
    final geometry of the combinations, absolute value of volumes, safe overall size, integer id; guard on
    `BLEND_END_PARAM`; import error visible in Revit.
  - Additions: chamfers `("C", d)`, `biarc`, `rotate`, `polar`, `mirror_u`, `extend_path`, `polar_array`,
    `mirror_copy`, `measure_element`, `family_weight`. `cut_with` accepts several solids.
  - Split into blocks to paste as needed (token cost).
- SKILL.md: tighter description with exclusions (simple box, system elements, custom joinery →
  the separate `norn-trace` skill); output required at each step; "Resume" step (3 rounds); smoke test mandatory before the first
  test; weigh-in of input A through `run_query` on an instance (no document to open).
- References: `allegement.md` rewritten (blocking identity sheet, absolute thresholds instead of percentages, ±1 % volume
  only built/planned); `controle.md` (a single set of thresholds); new `lecture-image.md` and
  `sieges.md` (office chair and chair recipes, difficulty ladder 5 to 13); `decomposition.md` (multi-loop,
  holes in the profile, two orthogonal profiles, frame); `vides.md`, `arrondis.md`, `pieges.md` completed.
- Evals: verifiable assertions, eval 8 chair with given dimensions, positive and negative trigger queries.
- Self-test outside Revit: all OK. **Revit part still not tested in Revit** (list in `pieges.md`).

## 0.1.0 — 2026-12-09
- Creation (`rift-formes-complexes`): read → decompose → compute → build → measure → review process; three
  inputs; `rift_shapes.py` with true arcs; evals 1 to 7; real tests planned: T1 (office chair to lighten), T2
  (wooden chair from a web image).

# Adapters — one Revit MCP server, three capabilities

Ivaldi requires only one thing: running a Python script inside Revit with the API loaded. `ivaldi_shapes.py` calls
only the Revit API (blocks CORE to DOCUMENT); what changes from one server to another is **where** the script goes,
**who** opens the transaction, **who** creates, saves and loads the family, and **how** a view is captured.

If the machine mandates a server (local rule), stick to it, even if another one would do the job.

## The three capabilities
| Capability | Used for | If the server lacks it |
|---|---|---|
| (1) Script that writes into a family document | step 4 | DOCUMENT block: `new_family` + `tx` + `save_family` + `load_family` in a project script |
| (2) Read-only or rolled-back script | steps 1 (input A) and 5, eval grader | ordinary script without a transaction (the MEASURE blocks modify nothing) |
| (3) View capture | steps 5 and 6 | `export_png(doc, view_3d(doc), path_without_extension)` from the DOCUMENT block, then read the PNG |

## Per server
| Server | (1) Build | (2) Read | (3) Capture | Transaction | Python engine |
|---|---|---|---|---|---|
| **RIFT** | `create_family {template, name, body, save_to, place}`: `fdoc` exists, transaction, saving and loading done by the tool; `edit_family` to rework | `run_query` (always rolled back) | `capture_view` | done by the tool | IronPython 3.4 |
| **pyRevit** (script, Routes relay, MCP extension) | project script + DOCUMENT block | script without a transaction | DOCUMENT block `export_png` | `tx` (pyRevit does not open one for a raw script) | IronPython 2.7 by default, CPython 3 optionally |
| **"Execute code" server** (`execute_revit_code` tool or equivalent) | script + DOCUMENT block | script without a transaction | the server's tool if it has one, otherwise `export_png` | to be checked: `tx` adapts (opens nothing if `doc.IsModifiable`) | to be checked (Python or C#) |
| **Dynamo** (Python node) | script + DOCUMENT block | same | `export_png` | `TransactionManager.EnsureInTransaction` opens the project transaction: `tx(doc)` does not add one; `tx(fdoc)` opens one in the family | CPython 3 |
| **RevitPythonShell** | script + DOCUMENT block | same | `export_png` | `tx` | IronPython |

Variables to set at the top of the script depending on the server: `doc` (project), `app` (`doc.Application`), `fdoc` (family).
pyRevit: `doc = __revit__.ActiveUIDocument.Document`. Dynamo: `doc = DocumentManager.Instance.CurrentDBDocument`.

### RIFT: limits to know
- In Heimdall, `System` is restricted (no `System.IO`, no `open()`): the DOCUMENT block functions that read
  the disk (`find_template`, `save_family`, `export_png`) fail there. Not needed anyway: `create_family` takes
  the template, `save_to` and `place`; `capture_view` captures.
- Do not mix `F.extrusion` / `F.sweep` (straight lines only, `XVec`/`YVec` frame) with the `ivaldi_shapes` helpers
  on the same vertical plane (`pitfalls.md`).

## Recipe outside RIFT — a single script run in the open project
```python
# paste: CORE, PROFILES, PURE MEASURE, REVIT, REVIT MEASURE, DOCUMENT (only the useful blocks)
app = doc.Application
fdoc = new_family(app, "Metric Generic Model")          # template name without .rft (machine language)
try:
    with tx(fdoc, "Ivaldi: top"):
        top = extrude(fdoc, rect(-600, -300, 1200, 600, 50), 30)
    report = shapes_report(fdoc)                        # measure BEFORE leaving the document
    save_family(fdoc, r"C:\Families\Tests\Top R50.rfa")
    load_family(fdoc, doc)                              # outside the project transaction
finally:
    close_family(fdoc)                                  # a document opened by the script is closed here
print(report)
```
- IronPython host that does not reference the API by default (Dynamo's IronPython package, custom host): at the top
  of the script, `import clr; clr.AddReference("RevitAPI")` before the blocks (not in CORE: refused by some guarded servers).
- Template names depend on the installation language (`Modèle générique métrique` (French install)…): `find_template`
  reports the folder searched; list `app.FamilyTemplatePath` if the name does not work.
- `tx` suppresses warnings, rolls back on a Revit error and puts the error text in the exception: no
  dialog box opens on the background document.
- `load_family` refuses if the project or the family is in a transaction. Dynamo: call
  `TransactionManager.Instance.ForceCloseTransaction()` beforehand; elsewhere, load in a second script, or through
  the server's loading tool.
- `shapes_report` works inside or outside a transaction (it regenerates only inside a transaction; `Commit` has already regenerated).
- Dry run without a server tool: same script without `save_family` or `load_family`; the family document
  closes without leaving anything behind.

## First time with a server
1. `selftest.py` and `selftest_revit.py` pass on the machine (outside Revit).
2. Eval 1 (smoke test) with this server; record in `CHANGELOG.md`: server, Revit version, Python engine, result.
3. Any quirk observed (variables, transaction, encoding, script return value) → this file.

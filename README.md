# Ivaldi — Revit shapes with real curves, for AI agents

An agent skill (Claude Code `SKILL.md` format) that builds Revit 3D family shapes with **true arcs and voids** —
fillets, chamfers, holes, revolutions, bent sweeps, shaped legs — and **measures what it built** before delivering.

It works with **any Revit MCP server that runs Python in Revit** with the Revit API loaded: RIFT, pyRevit,
"execute code" servers, Dynamo Python nodes, RevitPythonShell. The helpers use the Revit API only.

> Status: **working**. The skill is used for real family work: filleted and chamfered plates, drilled parts,
> revolutions, bent sweeps. Known limit: complex free-form geometry is still a weak spot. The pure geometry and the
> Revit calls are also tested outside Revit (see Tests). With a server you have not used it with before, run the smoke
> test (eval 1) first.

## Why

Agents get curved shapes wrong in three ways: they write coordinates without a plan, point-based family tools turn
every arc into facets, and nobody measures the result. Ivaldi makes the agent **decompose → calculate → build →
measure → review**, with one required output per step and fixed tolerances (volume ±1 %, overall size ±1 mm).

Three inputs:

| Input | Start from | Example |
|---|---|---|
| A. Lighten | a heavy family placed in a project | "rebuild this office chair lighter" |
| B. Image | a product photo | "reproduce this wooden chair" |
| C. Dimensions | dictated sizes or a sketch | "tabletop 1200 × 600, R50 corners" |

## Install

```bash
git clone https://github.com/Zhenko-J/Ivaldi-Revit-Skill ~/.claude/skills/ivaldi-revit-skill
```

Other agents: point them at `SKILL.md`; the references and scripts are plain files.

You also need a Revit MCP server able to run a Python script in Revit. How each server maps to the three
capabilities the skill uses (write in a family document, read-only script, view capture), and a full script recipe
for servers without a family tool: [`references/adapters.md`](references/adapters.md).

## Contents

| Path | What |
|---|---|
| `SKILL.md` | The process, step by step |
| `references/` | Decomposition table, fillets and biarcs, voids, lightening thresholds, image reading, seating recipes, volume formulas, API pitfalls, server adapters |
| `scripts/ivaldi_shapes.py` | Helpers in blocks to paste into a script: profiles with true arcs, exact areas and volumes, Revit builders (extrusion, revolution, sweep, blend, fillet voids, combinations), measurement report, family document handling |
| `scripts/selftest.py` | Pure geometry tests, prints the expected volumes of the evals |
| `scripts/selftest_revit.py`, `scripts/revit_stub.py` | Revit blocks pasted as an agent would and run on a strict fake Revit API |
| `evals/evals.json` | Progressive cases with assertions, trigger queries |

## Tests

```bash
cd scripts
python selftest.py
python selftest_revit.py
```

Both run with CPython 3, no Revit needed. They prove the geometry and the calls sent to the Revit API, not that Revit
accepts every shape: the first run in Revit is the smoke test (eval 1).

## Compatibility

Revit 2025–2027. IronPython 2.7 / 3.4 and CPython 3 with pythonnet (no f-strings, no operators on `XYZ`, .NET `out`
parameters handled both ways).

## License

Apache-2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).

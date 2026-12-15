# Self-test of the Revit blocks of ivaldi_shapes.py outside Revit: python selftest_revit.py
# Pastes the blocks the way an agent does (CORE + chosen blocks), runs them on the fake revit_stub module, and
# checks: plane resolution (name, role, language), world frame of vertical planes, curves sent to Revit
# (lines/arcs, mm -> feet conversion), material and subcategory, combinations, transactions. No call to
# a module specific to an MCP server.
import io
import math
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import revit_stub as R  # noqa: E402

R.install()
fails = []


def ok(name, cond, detail=""):
    print("%-4s %s %s" % ("ok" if cond else "FAIL", name, detail if not cond else ""))
    if not cond:
        fails.append(name)


def raises(name, fn, needle=""):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        ok(name, needle.lower() in str(e).lower(), "message: %s" % e)
        return
    ok(name, False, "no error raised")


def blocks():
    src = io.open(os.path.join(HERE, "ivaldi_shapes.py"), encoding="utf-8").read()
    parts = re.split(r"^# === BLOCK ([A-Z ]+?) [(=]", src, flags=re.M)
    out = {}
    for i in range(1, len(parts), 2):
        out[parts[i].strip()] = "# === BLOCK " + parts[i] + parts[i + 1]
    return out


B = blocks()
ok("blocks found", set(B) >= {"CORE", "PROFILES", "PURE MEASURE", "REVIT", "REVIT MEASURE", "DOCUMENT"}, sorted(B))
for name, code in B.items():
    ok("block %s without server module" % name, not re.search(r"\bF\.|rift_family|import rift", code))


def paste(*names):
    """What an agent pastes at the top of its script: CORE, then the requested blocks."""
    ns = {"__name__": "body"}
    exec(compile("\n".join(B[n] for n in ("CORE",) + names), "<body>", "exec"), ns)
    return ns


S = paste("PROFILES", "PURE MEASURE", "REVIT", "REVIT MEASURE")
ok("CORE sees the API (fake module)", S["_REVIT"] is True)

# Template from a French install: the names differ from the English ones, the roles do not.
Y0, X0 = 0.0, 0.0
fdoc = R.FamilyDocument(planes=[
    ("Centre (Gauche/Droite)", R.XYZ(-1, 0, 0), R.XYZ(X0, 0, 0), 1),   # normal drawn towards -X: XVec/YVec trap
    ("Centre (Avant/Arrière)", R.XYZ(0, -1, 0), R.XYZ(0, Y0, 0), 4),
    ("Façade", R.XYZ(0, 1, 0), R.XYZ(0, -200 / R.FT, 0), 3),
], subcategories=["Legs", "Tabletop"])
fdoc.IsModifiable = True   # as in RIFT's create_family: the server has opened the transaction

# 1. Sketch planes
sp = S["sketch_plane"](fdoc, "ref_level")
ok("ref_level -> level", sp.host.Name == "Ref. Level")
ok("role center_y found in a French template", S["sketch_plane"](fdoc, "center_y").host.Name == "Centre (Avant/Arrière)")
ok("role front found", S["sketch_plane"](fdoc, "front").host.Name == "Façade")
ok("exact name, case ignored", S["sketch_plane"](fdoc, "façade").host.Name == "Façade")
raises("unknown plane: useful message", lambda: S["sketch_plane"](fdoc, "Gauche"), "planes:")

# 2. World frame: whatever the drawing direction, u horizontal towards +X/+Y, v = +Z
for nm, n in (("normal Y", R.XYZ(0, 1, 0)), ("normal X", R.XYZ(1, 0, 0)), ("oblique 30°", R.XYZ(-0.5, 0.866, 0)),
              ("45° (splayed legs)", R.XYZ(1, 1, 0)), ("-45°", R.XYZ(1, -1, 0))):
    frames = [S["_frame"](R.Plane(k, R.XYZ(0, 0, 0))) for k in (n, n.Negate())]
    o, u, v, direct = frames[0]
    good = abs(v.Z - 1) < 1e-9 and abs(u.Z) < 1e-9 and abs(u.GetLength() - 1) < 1e-9
    ok("frame %s: u horizontal unit, v = +Z" % nm, good, (u, v))
    ok("frame %s: same u whatever the drawing direction" % nm, frames[1][1].DistanceTo(u) < 1e-9, (u, frames[1][1]))
    ok("frame %s: consistent direct flag" % nm, direct == (u.CrossProduct(v).DotProduct(n.Normalize()) > 0)
       and frames[1][3] != direct)
o, u, v, d = S["_frame"](R.Plane(R.XYZ(0, 0, 1), R.XYZ(0, 0, 500 / R.FT)))
ok("horizontal plane: u = X, v = Y, origin at the elevation", (u.X, v.Y, round(o.Z * R.FT, 6)) == (1, 1, 500))

# 3. Extrusion: true arcs, right place in space
prof = S["rect"](-600, 0, 1200, 30, 10)
ex = S["extrude"](fdoc, prof, 600, on="center_y", start=-300)
curves = list(ex.loops)[0].items
ok("extrusion: 4 lines + 4 Revit arcs", sorted(c.kind for c in curves) == ["A"] * 4 + ["L"] * 4)
pts = [p.mm() for c in curves for p in c.pts]
ok("vertical plane: v in Z, u in X, Y = plane", all(abs(p[1] - Y0) < 1e-6 for p in pts)
   and min(p[0] for p in pts) == -600 and max(p[2] for p in pts) == 30, pts[:3])
ok("extrusion start/end in feet", abs(ex.params["EXTRUSION_START_PARAM"].value * R.FT + 300) < 1e-6
   and abs(ex.params["EXTRUSION_END_PARAM"].value * R.FT - 300) < 1e-6)
hole = S["extrude"](fdoc, [S["circle"](0, 0, 50), S["reverse"](S["circle"](0, 0, 20))], 10)
ok("profile with a hole: 2 loops", list(hole.loops)[0].items and len(list(hole.loops)) == 2)
raises("broken profile refused before Revit", lambda: S["extrude"](fdoc, [("L", (0, 0), (10, 0)), ("L", (10, 0), (10, 10))], 5),
       "invalid profile")

# 4. Material, material parameter, subcategory
f = S["extrude"](fdoc, S["rect"](0, 0, 100, 100), 10, material="Wood - Oak", subcategory="Tabletop")
mats = [e for e in fdoc.elements.values() if isinstance(e, R.Material)]
ok("material created once and set", len(mats) == 1 and f.params["MATERIAL_ID_PARAM"].value == mats[0].Id)
S["extrude"](fdoc, S["rect"](0, 0, 50, 50), 10, material="wood - oak")
ok("existing material reused (case ignored)", len([e for e in fdoc.elements.values() if isinstance(e, R.Material)]) == 1)
ok("existing subcategory set", f.params["FAMILY_ELEM_SUBCATEGORY"].value is not None)
raises("missing subcategory: never created", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, subcategory="Screws"),
       "existing: Legs, Tabletop")
raises("missing material parameter: message", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, material_param="Mat"),
       "no family parameter")
fdoc.FamilyManager.params["Mat"] = R.FamilyParameter("Mat")
S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, material_param="Mat")
ok("material parameter associated", fdoc.FamilyManager.links and fdoc.FamilyManager.links[-1][1] == "Mat")
raises("void + material parameter refused", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, solid=False,
                                                                 material_param="Mat"), "has no material")

# 5. Blend, revolution, sweep, combination
bl = S["blend_loops"](fdoc, S["circle"](0, 0, 30), S["circle"](0, 0, 20), 700)
ok("blend: height set", abs(bl.params["BLEND_END_PARAM"].value * R.FT - 700) < 1e-6)
rv = S["revolve"](fdoc, S["rect"](50, -10, 20, 20), ((0, -100), (0, 100)), on="center_y")
ok("revolution: vertical axis on the plane", abs(rv.extra["axis"].pts[1].mm()[2] - 100) < 1e-6)
path = S["rounded_polyline"]([(0, 0), (1200, 0), (1200, 700)], [0, 200, 0])
sw = S["sweep_path"](fdoc, path, S["circle"](0, 0, 20))
ok("sweep: path with an arc", [c.kind for c in sw.extra["path"]] == ["L", "A", "L"])
vd = S["fillet_edge_void"](fdoc, [("L", (0, 0), (600, 0))], 20)
ok("fillet void extended by 1 mm at each end", abs(vd.extra["path"].items[0].pts[0].mm()[0] + 1) < 1e-6 and not vd.IsSolid)
S["cut_with"](fdoc, f, [vd])
ok("solid + void combination", fdoc.log[-1][0] == "Combine" and len(fdoc.log[-1][1]) == 2)

# 5a. Inclined and nearly horizontal planes: the curves stay in the plane (the fake module checks it)
for nm, n in (("inclined 30°", R.XYZ(0, -math.sin(math.radians(30)), math.cos(math.radians(30)))),
              ("nearly horizontal", R.XYZ(0.0, -0.1, 0.995)), ("oblique 45° roof", R.XYZ(0.5, 0.5, 0.7071))):
    pl = R.Plane(n, R.XYZ(0, 0, 300 / R.FT))
    try:
        S["extrude"](fdoc, S["rect"](0, 0, 400, 200, 20), 10, on=pl)
        ok("plane %s: curves in the plane" % nm, True)
    except ValueError as e:
        ok("plane %s: curves in the plane" % nm, False, e)
    f1, f2 = S["_frame"](pl), S["_frame"](R.Plane(n.Negate(), R.XYZ(0, 0, 300 / R.FT)))
    ok("plane %s: same frame whatever the direction" % nm, f1[1].DistanceTo(f2[1]) < 1e-9 and f1[2].DistanceTo(f2[2]) < 1e-9
       and f1[2].Z > 0)

# 5b. Measuring outside a transaction, mirror, guards
fdoc.IsModifiable = False
try:
    S["shapes_report"](fdoc)
    ok("shapes_report outside a transaction (Regenerate avoided)", True)
except Exception as e:  # noqa: BLE001
    ok("shapes_report outside a transaction (Regenerate avoided)", False, e)
fdoc.IsModifiable = True
m = S["mirror_copy"](fdoc, f, 0)
ok("mirror_copy returns the copy", len(m) == 1 and fdoc.log[-1][0] == "Mirror")
fdoc.FamilyManager.params["Long"] = R.FamilyParameter("Long", spec="length")
raises("non-Material family parameter refused", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, material_param="Long"),
       "not of type Material")
raises("void + subcategory refused", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, solid=False, subcategory="Legs"),
       "has no subcategory")

# 6. Transactions (DOCUMENT block pasted alone with CORE)
D = paste("DOCUMENT")
doc = R.FamilyDocument()
with D["tx"](doc, "trial"):
    pass
ok("tx: opens and commits a transaction", ("Transaction", "trial") in doc.log and not doc.IsModifiable)
doc.IsModifiable, n0 = True, len(doc.log)
with D["tx"](doc, "nested"):
    pass
ok("tx: opens nothing if the server already has a transaction", len(doc.log) == n0)
doc.IsModifiable = False
try:
    with D["tx"](doc, "error"):
        raise RuntimeError("boom")
except RuntimeError:
    pass
ok("tx: rolled back on error", not doc.IsModifiable)
doc.pending_failures = [(R.FailureSeverity.Error, "Revit refuses")]


def _rolled():
    with D["tx"](doc, "refused"):
        pass


raises("tx: rollback by Revit on commit reported", _rolled, "rolled back transaction")

doc = R.FamilyDocument()
doc.pending_failures = [(R.FailureSeverity.Warning, "Lines slightly off axis"), (R.FailureSeverity.Error, "Self-intersecting profile")]
try:
    with D["tx"](doc, "failure"):
        pass
    ok("tx: Revit error -> exception", False, "no error")
except ValueError as e:
    ok("tx: Revit error -> exception with the Revit text", "Self-intersecting profile" in str(e), e)
t = doc.transactions[-1]
ok("tx: no modal box, preprocessor set", t.opts.modal is False and t.opts.pre is not None and t.opts.clear)
ok("tx: warning deleted", doc.deleted_warnings == ["Lines slightly off axis"])
ok("tx: transaction released (Dispose)", t.disposed)
doc = R.FamilyDocument()
doc.pending_failures = [(R.FailureSeverity.Warning, "Warning only")]
with D["tx"](doc, "warning"):
    pass
ok("tx: warning only -> committed", doc.transactions[-1].state == "ended")

# 7. Loading: out parameters the IronPython way (box) and the pythonnet way (tuple)
fam, proj = R.FamilyDocument(title="Tabletop R50.rfa"), R.FamilyDocument(title="Project")
proj.IsModifiable = True
raises("load_family refused if the project is in a transaction", lambda: D["load_family"](fam, proj), "transaction is open")
proj.IsModifiable = False
loaded = D["load_family"](fam, proj)
entry = [x for x in fam.log if x[0] == "LoadFamily"][-1]
ok("load_family returns the loaded family", isinstance(loaded, R.Family))
ok("IronPython callback: returns False, out set to False", entry[1] is False and entry[2] is False)
ok("pythonnet callback: tuple (return, out)", entry[3] == (False, False))
ok("IronPython shared family: source = Family", entry[4] is False and entry[5] == R.FamilySource.Family and entry[6] is False)
ok("pythonnet shared family: tuple", entry[7] == (False, R.FamilySource.Family, False))
proj.add(R.Family(proj, "Tabletop R50"))
raises("family with the same name: no reload without overwrite", lambda: D["load_family"](fam, proj), "overwrite=True")
D["load_family"](fam, proj, overwrite=True)
ok("overwrite=True passed to the callback", [x for x in fam.log if x[0] == "LoadFamily"][-1][1] is True)

# 8. Image export and material on a void
import tempfile
tmp = tempfile.mkdtemp()
doc = R.FamilyDocument()
doc.ExportImage = types.MethodType(R._export_image, doc)
raises("export_png refuses a relative path", lambda: D["export_png"](doc, R.Element(doc), "capture"), "absolute path")
out = D["export_png"](doc, R.Element(doc), os.path.join(tmp, "sub", "capture.png"))
ok("export_png: .png stripped, folder created, file returned", os.path.isfile(out) and out.startswith(os.path.join(tmp, "sub", "capture - ")))
fdoc.IsModifiable = True
raises("material on a void refused", lambda: S["extrude"](fdoc, S["rect"](0, 0, 9, 9), 1, solid=False, material="Wood - Oak"),
       "has no material")

print("\n%s" % ("ALL OK (Revit blocks)" if not fails else "FAILURES: %s" % ", ".join(fails)))
sys.exit(1 if fails else 0)

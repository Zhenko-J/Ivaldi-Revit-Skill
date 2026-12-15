# ivaldi_shapes — true-arc shape helpers for the Revit family editor, native Revit API only.
# Works with any MCP server (or tool) that runs a Python script inside Revit with the API loaded: RIFT
# (create_family, run_modify, run_query), pyRevit relay, execute_revit_code from other MCP servers, RevitPythonShell.
# Usage: paste at the top of the script ONLY the blocks you use ("# === BLOCK" markers), always with the CORE
# block; the script usually cannot import a file from disk. Expected variables: `fdoc` (family document) in the
# REVIT and REVIT MEASURE blocks; `app` / `doc` for the DOCUMENT block. No dependency on a server-specific module.
# Compatible with IronPython 2.7 and 3.4, CPython 3 + pythonnet (no f-strings, no annotations, no nonlocal).
# Tested outside Revit by selftest.py (pure maths, then the Revit blocks on a fake API module).
#
# A profile = a list of segments in mm in the (u, v) frame of the sketch plane:
#   ("L", p0, p1)        line
#   ("A", p0, p1, pm)    arc from p0 to p1 through pm
# A closed loop = segments end to end; several loops = list of loops (the first one is the outer one).
# (u, v) frame — set by _frame, independent of the direction in which the reference planes were drawn:
#   horizontal plane: u = world X, v = world Y; vertical plane: u = plane horizontal (+X or +Y), v = +Z.

# === BLOCK CORE (always) =============================================================================================
import math

try:
    from Autodesk.Revit.DB import *
    _REVIT = True
except ImportError:
    _REVIT = False
    if "doc" in globals() or "fdoc" in globals():
        raise   # inside Revit, an import failure must show here, not as a NameError further down

_MM3 = 304.8 ** 3
SHORT_MM = 0.8      # ~ app.ShortCurveTolerance
_EPS = 1e-6


def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _add(a, b): return (a[0] + b[0], a[1] + b[1])
def _mul(a, k): return (a[0] * k, a[1] * k)
def _len(a): return math.hypot(a[0], a[1])
def _cross(a, b): return a[0] * b[1] - a[1] * b[0]
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]


def _norm(a):
    n = _len(a)
    if n < _EPS:
        raise ValueError("zero vector (two coincident vertices?)")
    return (a[0] / n, a[1] / n)


def _is_loop(x):
    return len(x) > 0 and isinstance(x[0], tuple) and isinstance(x[0][0], str)


def _loops(x):
    return [x] if _is_loop(x) else list(x)


# === BLOCK PROFILES ==================================================================================================

def _fillet(a, p, b, r):
    """Fillet of radius r at vertex p between sides p-a and p-b: (T1, T2, M, t)."""
    u1, u2 = _norm(_sub(a, p)), _norm(_sub(b, p))
    theta = math.acos(max(-1.0, min(1.0, _dot(u1, u2)))) / 2.0
    if theta < 1e-4 or abs(theta - math.pi / 2) < 1e-6:
        raise ValueError("vertex %r: collinear sides, no fillet possible" % (p,))
    t = r / math.tan(theta)
    bis = _norm(_add(u1, u2))
    c = _add(p, _mul(bis, r / math.sin(theta)))
    return _add(p, _mul(u1, t)), _add(p, _mul(u2, t)), _sub(c, _mul(bis, r)), t


def _radii(radii, n):
    if radii is None:
        return [0.0] * n
    if isinstance(radii, (int, float)) or (isinstance(radii, tuple) and radii and radii[0] == "C"):
        return [radii] * n
    if len(radii) != n:
        raise ValueError("%d radii for %d vertices" % (len(radii), n))
    return list(radii)


def _build(points, rr, closed):
    """rr[i]: fillet radius (number) or chamfer ("C", d) at vertex i."""
    n = len(points)
    corners = []   # per vertex: (in, out, middle or None for a chamfer) or None
    tdist = [0.0] * n
    for i in range(n):
        r = rr[i]
        end = not closed and (i == 0 or i == n - 1)
        if end or r == 0 or r is None:
            corners.append(None)
            continue
        a, p, b = points[i - 1], points[i], points[(i + 1) % n]
        if isinstance(r, tuple):
            d = float(r[1])
            corners.append((_add(p, _mul(_norm(_sub(a, p)), d)), _add(p, _mul(_norm(_sub(b, p)), d)), None))
            tdist[i] = d
        else:
            t1, t2, m, t = _fillet(a, p, b, float(r))
            corners.append((t1, t2, m))
            tdist[i] = t
    edges = range(n) if closed else range(n - 1)
    for i in edges:
        j = (i + 1) % n
        side = _len(_sub(points[j], points[i]))
        if tdist[i] + tdist[j] > side + 1e-6:
            raise ValueError("side %d-%d (%.1f mm) too short for the fillets (%.1f + %.1f mm)" % (i, j, side, tdist[i], tdist[j]))
    segs = []
    for i in edges:
        j = (i + 1) % n
        start = corners[i][1] if corners[i] else points[i]
        stop = corners[j][0] if corners[j] else points[j]
        if _len(_sub(stop, start)) > 1e-6:
            segs.append(("L", start, stop))
        if corners[j]:   # closed loop: the corner of vertex 0 comes last (edge n-1 -> 0)
            t1, t2, m = corners[j]
            segs.append(("L", t1, t2) if m is None else ("A", t1, t2, m))
    return segs


def rounded_polygon(points, radii=0):
    """Closed polygon (vertices = tangent intersections, mm); per vertex a fillet radius or ("C", d)."""
    pts = [tuple(map(float, p[:2])) for p in points]
    return _build(pts, _radii(radii, len(pts)), True)


def rounded_polyline(points, radii=0):
    """Open polyline (sweep path) with fillets at the inner vertices."""
    pts = [tuple(map(float, p[:2])) for p in points]
    return _build(pts, _radii(radii, len(pts)), False)


def rect(x, y, w, h, r=0):
    """Rectangle with bottom-left corner (x, y), w × h, fillets r (number or 4 values: bl, br, tr, tl)."""
    return rounded_polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], r)


def circle(cx, cy, r):
    """Circle = two half arcs (Revit refuses a closed arc), counter-clockwise."""
    a, b = (cx + r, cy), (cx - r, cy)
    return [("A", a, b, (cx, cy + r)), ("A", b, a, (cx, cy - r))]


def slot(x0, y0, x1, y1, r):
    """Slot with axis (x0, y0)-(x1, y1), width 2r, round ends."""
    d = _norm(_sub((x1, y1), (x0, y0)))
    nrm = (-d[1], d[0])
    p0, p1 = (x0, y0), (x1, y1)
    a, b = _add(p1, _mul(nrm, -r)), _add(p1, _mul(nrm, r))
    c, e = _add(p0, _mul(nrm, r)), _add(p0, _mul(nrm, -r))
    return [("L", e, a), ("A", a, b, _add(p1, _mul(d, r))), ("L", b, c), ("A", c, e, _add(p0, _mul(d, -r)))]


def ring(cx, cy, r_out, r_in):
    """Ring: [outer loop, hole]."""
    return [circle(cx, cy, r_out), reverse(circle(cx, cy, r_in))]


def fillet_void_profile(r, e=1.0):
    """Void profile for an edge fillet: material in the quadrant u <= 0, v <= 0, edge at the origin.
    Square r × r minus the quarter circle centred at (-r, -r), overshooting by e mm outside the material."""
    k = r * (1 - 1 / math.sqrt(2))
    return reverse([("L", (-r, 0.0), (-r, e)), ("L", (-r, e), (e, e)), ("L", (e, e), (e, -r)), ("L", (e, -r), (0.0, -r)),
                    ("A", (0.0, -r), (-r, 0.0), (-k, -k))])


def _map(x, fn):
    """Applies fn(point) to a loop or to a list of loops."""
    if _is_loop(x):
        return [tuple([s[0]] + [fn(p) for p in s[1:]]) for s in x]
    return [_map(l, fn) for l in x]


def translate(x, du, dv):
    return _map(x, lambda p: (p[0] + du, p[1] + dv))


def rotate(x, deg, cx=0.0, cy=0.0):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return _map(x, lambda p: (cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c))


def reverse(x):
    if not _is_loop(x):
        return [reverse(l) for l in x]
    return [("L", s[2], s[1]) if s[0] == "L" else ("A", s[2], s[1], s[3]) for s in reversed(x)]


def mirror_u(x, u0=0.0):
    """Mirror about the line u = u0 (the direction of travel is set back to the original one)."""
    return reverse(_map(x, lambda p: (2 * u0 - p[0], p[1])))


def polar(loop, n, cx=0.0, cy=0.0, start_deg=0.0):
    """n copies of a loop (or of a profile with holes) around (cx, cy): flat list of loops
    (e.g. 6 holes in a single profile)."""
    out = []
    for k in range(n):
        r = rotate(loop, start_deg + 360.0 * k / n, cx, cy)
        if _is_loop(r):
            out.append(r)
        else:
            out.extend(r)
    return out


def _arc_tangent(p, t, q):
    """Arc starting at p with tangent t (unit) and ending at q; a line if aligned."""
    c = _sub(q, p)
    cr = _cross(t, c)
    if abs(cr) < 1e-9 * max(1.0, _dot(c, c)):
        return ("L", p, q)
    r = _dot(c, c) / (2 * cr)                    # signed: > 0 turns left
    ctr = _add(p, _mul((-t[1], t[0]), r))
    # arc midpoint: perpendicular to the chord, side given by the turning direction (minor, half or major arc)
    dirm = _mul((c[1], -c[0]), (1.0 if r > 0 else -1.0) / _len(c))
    return ("A", p, q, _add(ctr, _mul(dirm, abs(r))))


def biarc(p0, t0, p1, t1):
    """Two tangent arcs from p0 (tangent t0) to p1 (tangent t1): replaces a spline (MEM-AGF-0226)."""
    p0, p1 = tuple(map(float, p0)), tuple(map(float, p1))
    t0, t1 = _norm(t0), _norm(t1)
    v = _sub(p1, p0)
    t = _add(t0, t1)
    vt, tt = _dot(v, t), _dot(t0, t1)
    if abs(1 - tt) < 1e-9:
        if abs(_dot(v, t0)) < 1e-9:
            raise ValueError("biarc impossible: parallel tangents and end points side by side (perpendicular)")
        d = _dot(v, v) / (4 * _dot(v, t0))
    else:
        d = (-vt + math.sqrt(vt * vt + 2 * (1 - tt) * _dot(v, v))) / (2 * (1 - tt))
    pm = _mul(_add(_add(p0, _mul(t0, d)), _sub(p1, _mul(t1, d))), 0.5)
    first = _arc_tangent(p0, t0, pm)
    back = _arc_tangent(p1, _mul(t1, -1), pm)
    second = ("L", pm, p1) if back[0] == "L" else ("A", pm, p1, back[3])
    return [first, second]


# === BLOCK PURE MEASURE ==============================================================================================

def arc_center(p0, p1, pm):
    ax, ay = p0; bx, by = pm; cx, cy = p1
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < _EPS:
        raise ValueError("degenerate arc (three collinear points)")
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    return (ux, uy), _len(_sub(p0, (ux, uy)))


def _arc_angle(p0, p1, pm):
    c, r = arc_center(p0, p1, pm)
    chord = _len(_sub(p1, p0))
    alpha = 2 * math.asin(min(1.0, chord / (2 * r)))
    # major arc if pm (any point of the arc) is on the same side of the chord as the centre
    if _cross(_sub(p1, p0), _sub(pm, p0)) * _cross(_sub(p1, p0), _sub(c, p0)) > 0:
        alpha = 2 * math.pi - alpha
    return alpha, r


def seg_length(s):
    if s[0] == "L":
        return _len(_sub(s[2], s[1]))
    alpha, r = _arc_angle(s[1], s[2], s[3])
    return alpha * r


def area(segs):
    """Signed area of a loop (positive when counter-clockwise), exact arcs."""
    a = 0.0
    for s in segs:
        p0, p1 = s[1], s[2]
        a += _cross(p0, p1) / 2.0
        if s[0] == "A":
            alpha, r = _arc_angle(p0, p1, s[3])
            seg = r * r / 2.0 * (alpha - math.sin(alpha))
            a += seg if _cross(_sub(p1, p0), _sub(s[3], p0)) < 0 else -seg
    return a


def net_area(loops):
    """Area of a profile with holes: outer loop minus the holes (absolute values)."""
    ls = _loops(loops)
    return abs(area(ls[0])) - sum(abs(area(l)) for l in ls[1:])


def path_length(segs):
    return sum(seg_length(s) for s in segs)


def ensure_ccw(segs):
    return segs if area(segs) > 0 else reverse(segs)


def check(segs, closed=True):
    """Blocking errors of a loop: continuity, closure, segments too short."""
    errs = []
    for i, s in enumerate(segs):
        try:
            L = seg_length(s)
        except ValueError as e:
            errs.append("segment %d: %s" % (i, e))
            continue
        if L < SHORT_MM:
            errs.append("segment %d too short (%.3f mm < %.1f)" % (i, L, SHORT_MM))
        if not closed and i == len(segs) - 1:
            break
        nxt = segs[(i + 1) % len(segs)]
        if _len(_sub(s[2], nxt[1])) > 1e-3:
            errs.append("gap between segments %d and %d" % (i, (i + 1) % len(segs)))
    return errs


def extend_path(segs, e):
    """Extends the straight ends of an open path by e mm (voids: no coplanar face)."""
    out = list(segs)
    if e <= 0:
        return out
    s0, s1 = out[0], out[-1]
    if s0[0] != "L" or s1[0] != "L":
        raise ValueError("extend_path: the path to extend must have straight ends")
    d0 = _norm(_sub(s0[1], s0[2]))
    d1 = _norm(_sub(s1[2], s1[1]))
    out[0] = ("L", _add(s0[1], _mul(d0, e)), s0[2])
    out[-1] = ("L", out[-1][1], _add(s1[2], _mul(d1, e)))
    return out


# === BLOCK REVIT (construction) ======================================================================================

def _ft(v): return float(v) / 304.8


def _frame(pl):
    """Deterministic world frame of a plane: (origin, u, v, direct) — direct = u × v along the normal.
    Horizontal: (X, Y). Vertical: (plane horizontal towards +X/+Y, +Z). Inclined: u horizontal, v in the plane,
    pointing up. Independent of the direction in which the plane was drawn (sign of the normal)."""
    n = pl.Normal
    if abs(n.Z) > 1 - 1e-9:
        u, v = XYZ.BasisX, XYZ.BasisY
    else:
        u = XYZ.BasisZ.CrossProduct(n).Normalize()
        s = u.X + u.Y
        if s < -1e-6 or (abs(s) <= 1e-6 and u.X < 0):   # 45° plane: tie broken by X, otherwise u follows the normal
            u = u.Negate()
        v = n.CrossProduct(u).Normalize()                # in the plane, = +Z on a vertical plane
        if v.Z < 0:
            v = v.Negate()
    o = n.Multiply(n.DotProduct(pl.Origin))
    return o, u, v, u.CrossProduct(v).DotProduct(n) > 0


def _to_xyz(fr, uv):
    # methods, not operators: the C# operators of XYZ are not bound by every pythonnet version
    return fr[0].Add(fr[1].Multiply(_ft(uv[0]))).Add(fr[2].Multiply(_ft(uv[1])))


def _curve(fr, s):
    p0, p1 = _to_xyz(fr, s[1]), _to_xyz(fr, s[2])
    return Line.CreateBound(p0, p1) if s[0] == "L" else Arc.Create(p0, p1, _to_xyz(fr, s[3]))


def _assert_ok(segs, closed=True):
    errs = check(segs, closed)
    if errs:
        raise ValueError("invalid profile: " + "; ".join(errs))


def curve_array(segs, fr, closed=True):
    _assert_ok(segs, closed)
    ca = CurveArray()
    for s in segs:
        ca.Append(_curve(fr, s))
    return ca


def curve_arr_array(loops, fr):
    arr = CurveArrArray()
    for l in _loops(loops):
        arr.Append(curve_array(l, fr))
    return arr


def curve_loop(segs, plane):
    """Revit CurveLoop (GeometryCreationUtilities / DirectShape). plane: Autodesk.Revit.DB.Plane."""
    _assert_ok(segs)
    fr = _frame(plane)
    cl = CurveLoop()
    for s in segs:
        cl.Append(_curve(fr, s))
    return cl


# Roles of the template reference planes (ELEM_REFERENCE_NAME parameter): English name or role -> value.
_ROLES = {"left": 0, "center_x": 1, "center (left/right)": 1, "right": 2, "front": 3, "center_y": 4,
          "center (front/back)": 4, "back": 5, "bottom": 6, "center_z": 7, "center (elevation)": 7, "top": 8}


def ref_level(fdoc):
    """Reference level of the family document (Ref. Level)."""
    levels = sorted(FilteredElementCollector(fdoc).OfClass(Level), key=lambda l: l.Elevation)
    if not levels:
        raise ValueError("no level in the document (2D family?)")
    return levels[0]


def ref_plane(fdoc, ref):
    """Reference plane by name ('Center (Left/Right)', 'Avant' on a French install...) or by role (center_x,
    front, top...). The role works whatever the template language."""
    if isinstance(ref, ReferencePlane):
        return ref
    key = str(ref).strip().lower()
    rps = list(FilteredElementCollector(fdoc).OfClass(ReferencePlane))
    for rp in rps:
        if rp.Name.lower() == key:
            return rp
    role = _ROLES.get(key)
    if role is not None:
        for rp in rps:
            p = rp.get_Parameter(BuiltInParameter.ELEM_REFERENCE_NAME)
            if p is not None and p.AsInteger() == role:
                return rp
    raise ValueError("no reference plane '%s' (planes: %s)" % (ref, ", ".join(rp.Name for rp in rps) or "none"))


def sketch_plane(fdoc, on):
    """Sketch plane: 'ref_level' (top of it), name or role of a reference plane, or a given SketchPlane / Plane.
    'niveau' is the French alias of 'level'."""
    if isinstance(on, SketchPlane):
        return on
    if isinstance(on, Plane):
        return SketchPlane.Create(fdoc, on)
    if str(on).lower() in ("ref_level", "level", "ref. level", "niveau"):
        return SketchPlane.Create(fdoc, ref_level(fdoc).Id)
    return SketchPlane.Create(fdoc, ref_plane(fdoc, on).Id)


def _sp(fdoc, on):
    sp = sketch_plane(fdoc, on)
    return sp, _frame(sp.GetPlane())


def get_material(fdoc, name):
    """Document material by name, created if missing (name it as in the project template)."""
    for m in FilteredElementCollector(fdoc).OfClass(Material):
        if m.Name.lower() == str(name).lower():
            return m
    return fdoc.GetElement(Material.Create(fdoc, str(name)))


def get_subcategory(fdoc, name):
    """Existing subcategory of the family category. Does not create one: when lightening a family, no new
    subcategory (references/lightening.md); to create one, call Settings.Categories.NewSubcategory explicitly."""
    parent = fdoc.OwnerFamily.FamilyCategory
    for c in parent.SubCategories:
        if c.Name.lower() == str(name).lower():
            return c
    raise ValueError("no subcategory '%s' under %s (existing: %s)"
                     % (name, parent.Name, ", ".join(c.Name for c in parent.SubCategories) or "none"))


def _finish(fdoc, el, material=None, subcategory=None, material_param=None):
    """Material (fixed value) or associated family material parameter, then existing subcategory."""
    if subcategory:
        sub = get_subcategory(fdoc, subcategory) if isinstance(subcategory, str) else subcategory
        ps = el.get_Parameter(BuiltInParameter.FAMILY_ELEM_SUBCATEGORY)
        if ps is None:
            raise ValueError("this element has no subcategory (a void?)")
        ps.Set(sub.Id)
    p = el.get_Parameter(BuiltInParameter.MATERIAL_ID_PARAM)
    if p is None and (material_param or material):
        raise ValueError("this element has no material (a void?): neither a material nor a material parameter can be set")
    if material_param:
        fp = fdoc.FamilyManager.get_Parameter(str(material_param))
        if fp is None:
            raise ValueError("no family parameter '%s' (create it first, type Material)" % material_param)
        if fp.Definition.GetDataType() != SpecTypeId.Reference.Material:
            raise ValueError("family parameter '%s' is not of type Material" % material_param)
        fdoc.FamilyManager.AssociateElementParameterToFamilyParameter(p, fp)
    elif material and p is not None:
        p.Set(get_material(fdoc, material).Id)
    return el


def extrude(fdoc, loops, depth, on="ref_level", start=0.0, solid=True, material=None, subcategory=None, material_param=None):
    """True-arc extrusion. loops: one loop or [outer, holes...] in (u, v) mm of the plane `on`.
    The depth runs along the NORMAL of the sketch plane: check the overall size afterwards."""
    sp, fr = _sp(fdoc, on)
    ex = fdoc.FamilyCreate.NewExtrusion(bool(solid), curve_arr_array(loops, fr), sp, _ft(start + depth))
    if start:
        ex.get_Parameter(BuiltInParameter.EXTRUSION_START_PARAM).Set(_ft(start))
        ex.get_Parameter(BuiltInParameter.EXTRUSION_END_PARAM).Set(_ft(start + depth))
    return _finish(fdoc, ex, material, subcategory, material_param)


def revolve(fdoc, loops, axis_uv, on="center_y", start_deg=0, end_deg=360, solid=True, material=None, subcategory=None, material_param=None):
    """Revolution of a true-arc half section around the axis ((u0, v0), (u1, v1)) of the plane `on`.
    The half section must not cross the axis."""
    sp, fr = _sp(fdoc, on)
    axis = Line.CreateBound(_to_xyz(fr, axis_uv[0]), _to_xyz(fr, axis_uv[1]))
    rv = fdoc.FamilyCreate.NewRevolution(bool(solid), curve_arr_array(loops, fr), sp, axis,
                                         math.radians(start_deg), math.radians(end_deg))
    return _finish(fdoc, rv, material, subcategory, material_param)


def sweep_path(fdoc, path_segs, profile, on="ref_level", solid=True, material=None, subcategory=None, material_param=None):
    """Sweep of a profile (one loop or [outer, holes]) along an open path with arcs in the plane `on`.
    Profile frame (horizontal path, ProfilePlaneLocation.Start): origin at the start of the path, u to the left of
    the tangent, v towards +Z (MEM-AGF-0225). Path on a vertical plane: frame not verified, check the overall size."""
    sp, fr = _sp(fdoc, on)
    path = curve_array(path_segs, fr, closed=False)
    prof = CurveArrArray()
    for lp in _loops(profile):
        _assert_ok(lp)
        loop = CurveArray()
        for s in lp:
            p0 = XYZ(_ft(s[1][0]), _ft(s[1][1]), 0)
            p1 = XYZ(_ft(s[2][0]), _ft(s[2][1]), 0)
            loop.Append(Line.CreateBound(p0, p1) if s[0] == "L" else Arc.Create(p0, p1, XYZ(_ft(s[3][0]), _ft(s[3][1]), 0)))
        prof.Append(loop)
    sweep_prof = fdoc.Application.Create.NewCurveLoopsProfile(prof)
    sw = fdoc.FamilyCreate.NewSweep(bool(solid), path, sp, sweep_prof, 0, ProfilePlaneLocation.Start)
    return _finish(fdoc, sw, material, subcategory, material_param)


def blend_loops(fdoc, base_segs, top_segs, height, on="ref_level", solid=True, material=None, subcategory=None, material_param=None):
    """Blend: two loops (same number of segments recommended), oriented counter-clockwise as seen from the
    plane normal (MEM-AGF-0223)."""
    sp, fr = _sp(fdoc, on)
    orient = ensure_ccw if fr[3] else (lambda s: reverse(ensure_ccw(s)))
    bl = fdoc.FamilyCreate.NewBlend(bool(solid), curve_array(orient(top_segs), fr), curve_array(orient(base_segs), fr), sp)
    p = bl.get_Parameter(BuiltInParameter.BLEND_END_PARAM)
    if p is not None:
        p.Set(_ft(height))
    return _finish(fdoc, bl, material, subcategory, material_param)


def cut_with(fdoc, solid_el, voids):
    """Makes a solid cut by its voids (MEM-AGF-0075: CombineElements). A void goes into ONE combination only:
    for a void that cuts two solids, a single combination with both solids."""
    arr = CombinableElementArray()
    for el in (solid_el if isinstance(solid_el, (list, tuple)) else [solid_el]):
        arr.Append(el)
    for v in voids:
        arr.Append(v)
    return fdoc.CombineElements(arr)


def fillet_edge_void(fdoc, path_segs, r, on="ref_level", e=1.0):
    """Edge fillet void along a path, extended by e mm at both ends. Material expected to the right of the
    tangent and below the path (frame MEM-AGF-0225); check by the volume, see fillets.md."""
    return sweep_path(fdoc, extend_path(path_segs, e), fillet_void_profile(r, e), on, solid=False)


def polar_array(fdoc, el, n, center_mm=(0, 0), start_index=1):
    """n - 1 rotated copies of an element around the vertical axis through center_mm (≈ 0.25 s / copy,
    MEM-AGF-0227). For holes, prefer polar() in a single profile."""
    _regen(fdoc)
    c = XYZ(_ft(center_mm[0]), _ft(center_mm[1]), 0)
    axis = Line.CreateBound(c, c.Add(XYZ.BasisZ))
    out = []
    for k in range(start_index, n):
        ids = ElementTransformUtils.CopyElement(fdoc, el.Id, XYZ.Zero)
        for i in ids:
            ElementTransformUtils.RotateElement(fdoc, i, axis, 2 * math.pi * k / n)
            out.append(fdoc.GetElement(i))
    return out


def mirror_copy(fdoc, el, x_mm=0.0, normal=None):
    """Mirrored copy of an element through the plane x = x_mm (or the given normal); returns the created elements."""
    from System.Collections.Generic import List
    _regen(fdoc)
    pl = Plane.CreateByNormalAndOrigin(normal or XYZ.BasisX, XYZ(_ft(x_mm), 0, 0))
    ids = ElementTransformUtils.MirrorElements(fdoc, List[ElementId]([el.Id]), pl, True)
    return [fdoc.GetElement(i) for i in ids]


def _regen(doc):
    """Regenerate requires an open transaction: outside a transaction (measuring afterwards), Commit has already
    regenerated."""
    if doc.IsModifiable:
        doc.Regenerate()


# === BLOCK REVIT MEASURE =============================================================================================

def _solids(geo, out):
    if geo is None:
        return out
    for g in geo:
        if isinstance(g, Solid) and abs(g.Volume) > 1e-9:
            out.append(g)
        elif isinstance(g, GeometryInstance):
            _solids(g.GetInstanceGeometry(), out)
    return out


def _eid(e):
    v = getattr(e, "Value", None)
    return int(v if v is not None else e.IntegerValue)


def _box(bb):
    if bb is None:
        return None
    return [round(bb.Min.X * 304.8, 1), round(bb.Min.Y * 304.8, 1), round(bb.Min.Z * 304.8, 1),
            round(bb.Max.X * 304.8, 1), round(bb.Max.Y * 304.8, 1), round(bb.Max.Z * 304.8, 1)]


def shapes_report(fdoc):
    """Measures the family document: forms (solid/void, volume, faces, curved faces, overall size) and a total
    computed on the final geometry (cut combinations + forms outside any combination). Usable inside or outside
    a transaction."""
    if fdoc.IsModifiable:
        fdoc.Regenerate()
    opt = Options()
    combined = set()
    finals = []
    n_comb = 0
    for gc in FilteredElementCollector(fdoc).OfClass(GeomCombination):
        for m in gc.AllMembers:
            combined.add(_eid(m.Id))
        finals.append(gc)
        n_comb += 1
    rows = []
    for el in FilteredElementCollector(fdoc).OfClass(GenericForm):
        sols = _solids(el.get_Geometry(opt), [])
        rows.append({"id": _eid(el.Id), "kind": el.GetType().Name, "solid": bool(el.IsSolid),
                     "combined": _eid(el.Id) in combined,
                     "volume_mm3": round(sum(abs(s.Volume) for s in sols) * _MM3, 0),
                     "faces": sum(s.Faces.Size for s in sols),
                     "curved_faces": sum(1 for s in sols for f in s.Faces if not isinstance(f, PlanarFace)),
                     "bbox": _box(el.get_BoundingBox(None))})
        if el.IsSolid and _eid(el.Id) not in combined:
            finals.append(el)
    tot_v, tot_f, tot_c = 0.0, 0, 0
    lo, hi = [1e18] * 3, [-1e18] * 3
    for el in finals:
        sols = _solids(el.get_Geometry(opt), [])
        tot_v += sum(abs(s.Volume) for s in sols) * _MM3
        tot_f += sum(s.Faces.Size for s in sols)
        tot_c += sum(1 for s in sols for f in s.Faces if not isinstance(f, PlanarFace))
        b = _box(el.get_BoundingBox(None))
        if b:
            for k in range(3):
                lo[k], hi[k] = min(lo[k], b[k]), max(hi[k], b[k + 3])
    size = [round(hi[k] - lo[k], 1) for k in range(3)] if hi[0] > lo[0] else None
    return {"forms": rows, "total": {"volume_mm3": round(tot_v, 0), "faces": tot_f, "curved_faces": tot_c,
                                     "size_mm": size, "combinations": n_comb}}


def measure_element(el, detail="Fine"):
    """Weigh-in of a placed element (project or family) at one detail level: solids, faces by type, radii of the
    cylindrical faces, triangles, meshes, nested components, volume, overall size. Read-only (run_query)."""
    opt = Options()
    opt.DetailLevel = getattr(ViewDetailLevel, detail)
    geo = el.get_Geometry(opt)
    sols = _solids(geo, [])
    kinds, radii, tri = {}, set(), 0
    for s in sols:
        for f in s.Faces:
            k = f.GetType().Name
            kinds[k] = kinds.get(k, 0) + 1
            try:
                tri += f.Triangulate().NumTriangles
            except Exception:
                pass
            if k == "CylindricalFace":
                try:
                    radii.add(round(f.get_Radius(0).GetLength() * 304.8, 1))
                except Exception:
                    pass
    def _walk(g):
        n = 0
        if g is None:
            return 0
        for x in g:
            if isinstance(x, Mesh):
                n += x.NumTriangles
            elif isinstance(x, GeometryInstance):
                n += _walk(x.GetInstanceGeometry())
        return n
    meshes = _walk(geo)
    nested = 0
    try:
        nested = len(list(el.GetSubComponentIds()))
    except Exception:
        pass
    return {"detail": detail, "solids": len(sols), "faces": sum(kinds.values()), "faces_by_type": kinds,
            "cylinder_radii_mm": sorted(radii), "triangles": tri + meshes, "mesh_triangles": meshes,
            "nested": nested, "volume_mm3": round(sum(abs(s.Volume) for s in sols) * _MM3, 0),
            "bbox": _box(el.get_BoundingBox(None))}


def family_weight(el):
    """Weigh-in at the three detail levels (input A: do it on the source AND on the placed lightened family)."""
    return dict((d, measure_element(el, d)) for d in ("Coarse", "Medium", "Fine"))


# === BLOCK DOCUMENT (server without a family creation tool) ==========================================================
# Not needed when the server creates, saves and loads the family itself (RIFT: create_family / edit_family).
# Elsewhere: new document from a template, transaction, save, load into the project, capture.
# A document opened by the script is closed in the same script (close_family).

_NET = {}


def _net_class(key, build):
    """Python class implementing a Revit interface, created once per engine. Under pythonnet, a .NET interface
    implemented in Python requires a __namespace__; unique per run, otherwise a rerun in the same process
    (Dynamo, pyRevit CPython) redefines the same .NET type."""
    if key not in _NET:
        from System import Guid
        _NET[key] = build("Ivaldi_" + str(Guid.NewGuid()).replace("-", ""))
    return _NET[key]


def _failures_class(ns):
    class _Failures(IFailuresPreprocessor):
        __namespace__ = ns

        def PreprocessFailures(self, fa):
            for m in list(fa.GetFailureMessages()):
                if m.GetSeverity() == FailureSeverity.Warning:
                    fa.DeleteWarning(m)
                else:
                    self.errors.append(m.GetDescriptionText())
            return FailureProcessingResult.ProceedWithRollBack if self.errors else FailureProcessingResult.Continue
    return _Failures


class tx(object):
    """with tx(doc, 'name'): one transaction, rolled back on error; raises if Revit rolls it back on commit, with
    the text of the Revit errors. Warnings deleted, no dialog box (background document: a modal box would block
    the user). If the server has already opened a transaction (doc.IsModifiable), does not open a second one and
    leaves error handling to the server."""

    def __init__(self, doc, name):
        self.doc, self.name, self.t, self.pre = doc, name, None, None

    def __enter__(self):
        if not self.doc.IsModifiable:
            self.t = Transaction(self.doc, self.name)
            opts = self.t.GetFailureHandlingOptions()
            self.pre = _net_class("failures", _failures_class)()
            self.pre.errors = []
            opts.SetFailuresPreprocessor(self.pre)
            opts.SetForcedModalHandling(False)
            opts.SetClearAfterRollback(True)
            self.t.SetFailureHandlingOptions(opts)
            if self.t.Start() != TransactionStatus.Started:
                self.t.Dispose()
                raise ValueError("transaction '%s' not started: nothing changed" % self.name)
        return self.t

    def __exit__(self, kind, value, tb):
        if self.t is None:
            return False
        try:
            if kind is None:
                if self.t.Commit() != TransactionStatus.Committed:
                    why = "; ".join(self.pre.errors) or "reason not reported"
                    raise ValueError("Revit rolled back transaction '%s' on commit (%s): nothing is built"
                                     % (self.name, why))
            elif self.t.HasStarted() and not self.t.HasEnded():
                self.t.RollBack()
        finally:
            self.t.Dispose()
        return False


def find_template(app, name):
    """Path of a family template (.rft) by name without extension, searched under app.FamilyTemplatePath; or an
    absolute path returned as is. E.g. 'Metric Generic Model', 'Modèle générique métrique' (French install)."""
    from System.IO import Directory, File, SearchOption
    ref = str(name).strip().strip('"')
    if ref.lower().endswith(".rft") and File.Exists(ref):
        return ref
    stem = ref[:-4] if ref.lower().endswith(".rft") else ref
    root = app.FamilyTemplatePath
    hits = [f for f in Directory.GetFiles(root, "*.rft", SearchOption.AllDirectories)
            if f.replace("/", "\\").split("\\")[-1][:-4].lower() == stem.lower()]
    if len(hits) != 1:
        raise ValueError("%s template named '%s' under %s" % ("no" if not hits else "more than one", stem, root))
    return hits[0]


def new_family(app, template):
    """New family document from a template (name or path)."""
    fdoc = app.NewFamilyDocument(find_template(app, template))
    if fdoc is None:
        raise ValueError("Revit did not create the family from '%s'" % template)
    return fdoc


def save_family(fdoc, path, overwrite=False):
    """Saves the family as `path` (absolute .rfa); refuses to overwrite without overwrite=True."""
    from System.IO import File
    if not str(path).lower().endswith(".rfa"):
        raise ValueError(".rfa path expected: %s" % path)
    if File.Exists(path) and not overwrite:
        raise ValueError("%s exists: overwrite=True to replace it (keep a backup first)" % path)
    opts = SaveAsOptions()
    opts.OverwriteExistingFile = bool(overwrite)
    opts.Compact = True
    fdoc.SaveAs(path, opts)
    return path


def _load_options_class(ns):
    # Out parameters: IronPython passes a box (.Value); pythonnet expects a tuple (return, out1, out2...).
    class _LoadOptions(IFamilyLoadOptions):
        __namespace__ = ns
        overwrite = False                       # constructor without arguments (pythonnet), value set afterwards

        def OnFamilyFound(self, familyInUse, overwriteParameterValues):
            if hasattr(overwriteParameterValues, "Value"):
                overwriteParameterValues.Value = False
                return self.overwrite
            return (self.overwrite, False)

        def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
            if hasattr(source, "Value"):
                source.Value = FamilySource.Family
                overwriteParameterValues.Value = False
                return self.overwrite
            return (self.overwrite, FamilySource.Family, False)
    return _LoadOptions


def load_family(fdoc, project, overwrite=False):
    """Loads the family into the project (document title = family name: save first); reloads a family with the
    same name only with overwrite=True. Both documents must be outside any transaction."""
    if project.IsModifiable or fdoc.IsModifiable:
        raise ValueError("cannot load while a transaction is open (Dynamo: "
                         "TransactionManager.Instance.ForceCloseTransaction() first; otherwise a second script)")
    name = fdoc.Title[:-4] if fdoc.Title.lower().endswith(".rfa") else fdoc.Title
    exists = any(f.Name == name for f in FilteredElementCollector(project).OfClass(Family))
    if exists and not overwrite:
        raise ValueError("a family '%s' exists in the project: overwrite=True to reload it" % name)
    opts = _net_class("load", _load_options_class)()
    opts.overwrite = bool(overwrite)
    return fdoc.LoadFamily(project, opts)


def close_family(fdoc):
    """Closes without saving a document opened by the script (never the displayed document)."""
    fdoc.Close(False)


def view_3d(doc):
    """First non-template 3D view of the document (family templates have one, 'View 1', or 'Vue 1' on a French
    install)."""
    for v in FilteredElementCollector(doc).OfClass(View3D):
        if not v.IsTemplate:
            return v
    raise ValueError("no 3D view in the document")


def export_png(doc, view, path_no_ext, px=1600):
    """Captures a view as PNG (for servers without a capture tool). Revit adds the view name to the file name:
    returns the path actually written by THIS export (PNG starting with path_no_ext, written after the start)."""
    from System import DateTime
    from System.Collections.Generic import List
    from System.IO import Directory, File, Path
    if path_no_ext.lower().endswith(".png"):
        path_no_ext = path_no_ext[:-4]
    if not Path.IsPathRooted(path_no_ext):
        raise ValueError("export_png: an absolute path (with its folder) is required, got %r" % path_no_ext)
    Directory.CreateDirectory(Path.GetDirectoryName(path_no_ext))
    t0 = DateTime.UtcNow.AddSeconds(-1).Ticks
    opts = ImageExportOptions()
    opts.ExportRange = ExportRange.SetOfViews
    opts.SetViewsAndSheets(List[ElementId]([view.Id]))
    opts.FilePath = path_no_ext
    opts.HLRandWFViewsFileType = ImageFileType.PNG
    opts.ShadowViewsFileType = ImageFileType.PNG
    opts.ImageResolution = ImageResolution.DPI_150
    opts.ZoomType = ZoomFitType.FitToPage
    opts.PixelSize = int(px)
    doc.ExportImage(opts)
    folder, stem = Path.GetDirectoryName(path_no_ext), Path.GetFileName(path_no_ext)
    hits = [f for f in Directory.GetFiles(folder, stem + "*.png") if File.GetLastWriteTimeUtc(f).Ticks >= t0]
    if not hits:
        raise ValueError("the export wrote no PNG under %s" % path_no_ext)
    return sorted(hits, key=lambda f: File.GetLastWriteTimeUtc(f).Ticks)[-1]

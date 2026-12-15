# Self-test of the pure part of ivaldi_shapes.py (outside Revit): python selftest.py
# Checks the exact areas of the arc profiles and prints the expected volumes of the cases in evals/evals.json.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ivaldi_shapes as S  # noqa: E402

PI = math.pi
fails = []


def near(name, got, want, tol=1e-6):
    ok = abs(got - want) <= tol * max(1.0, abs(want))
    print("%-4s %-38s %16.4f  expected %16.4f" % ("ok" if ok else "FAIL", name, got, want))
    if not ok:
        fails.append(name)


r = S.rect(0, 0, 1200, 600, 50)
near("rect 1200x600 R50", S.area(r), 1200 * 600 - (4 - PI) * 50 ** 2)
near("rect reversed", S.area(S.reverse(r)), -(1200 * 600 - (4 - PI) * 50 ** 2))
near("circle R20", S.area(S.circle(5, 7, 20)), PI * 400)
near("slot 120x30", S.area(S.slot(0, 0, 90, 0, 15)), 90 * 30 + PI * 225)
near("oblique slot", S.area(S.slot(10, 10, 73.6, 73.6, 15)), math.hypot(63.6, 63.6) * 30 + PI * 225)
near("ring 50/30", S.net_area(S.ring(0, 0, 50, 30)), PI * (2500 - 900))
near("fillet void profile r20 e1", S.area(S.fillet_void_profile(20, 1)), 21 ** 2 - PI * 400 / 4)
L = S.rounded_polygon([(0, 0), (200, 0), (200, 100), (100, 100), (100, 200), (0, 200)], [0, 0, 0, 10, 0, 0])
near("L inner fillet R10", S.area(L), 30000 + (4 - PI) / 4 * 100)
path = S.rounded_polyline([(0, 0), (1200, 0), (1200, 700)], [0, 200, 0])
near("L path + arc R200", S.path_length(path), 1000 + PI * 100 + 500)
near("arc 270 deg", S.seg_length(("A", (10, 0), (0, -10), (-10, 0))), 1.5 * PI * 10)
for name, loop in (("rect", r), ("circle", S.circle(0, 0, 20)), ("slot", S.slot(0, 0, 90, 0, 15)), ("L", L)):
    errs = S.check(loop)
    print("%-4s check %s %s" % ("ok" if not errs else "FAIL", name, errs or ""))
    if errs:
        fails.append("check " + name)
near("ensure_ccw", S.area(S.ensure_ccw(S.reverse(r))), S.area(r))
ch = S.rect(0, 0, 100, 50, ("C", 10))
near("rect chamfers 10", S.area(ch), 5000 - 4 * 50)
near("6 polar holes (total area)", sum(S.area(l) for l in S.polar(S.circle(80, 0, 10), 6)), 6 * PI * 100)
near("mirror keeps counter-clockwise", S.area(S.mirror_u(r, 0)), S.area(r))
near("translated ring", S.net_area(S.translate(S.ring(0, 0, 50, 30), 100, 5)), PI * 1600)
ba = S.biarc((0, 0), (1, 0), (100, 100), (0, 1))
near("biarc = quarter circle R100", S.path_length(ba), PI * 50)
c0 = S.arc_center(ba[0][1], ba[0][2], ba[0][3])[0]
c1 = S.arc_center(ba[1][1], ba[1][2], ba[1][3])[0]
near("biarc centre 1", math.hypot(c0[0], c0[1] - 100), 0, 1e-6)
near("biarc centre 2", math.hypot(c1[0], c1[1] - 100), 0, 1e-6)
bs = S.biarc((0, 0), (1, 0), (300, 80), (1, 0))   # S shape: two opposite arcs
print("%-4s S-shaped biarc: %s" % ("ok" if not S.check(bs, closed=False) else "FAIL", S.check(bs, closed=False) or "continuous"))
pm270 = (10 * math.cos(math.radians(-10)), 10 * math.sin(math.radians(-10)))   # any point, not the midpoint
near("arc 270° through any point", S.seg_length(("A", (10, 0), (0, 10), pm270)), 1.5 * PI * 10)
pm90 = (10 * math.cos(math.radians(80)), 10 * math.sin(math.radians(80)))
near("arc 90° through any point", S.seg_length(("A", (10, 0), (0, 10), pm90)), 0.5 * PI * 10)
near("circle through any points (area)", S.area([("A", (10, 0), (-10, 0), (6, 8)), ("A", (-10, 0), (10, 0), (-8, -6))]), PI * 100)
semi = S._arc_tangent((0, 0), (1, 0), (0, 20))
near("tangent arc: half circle", S.seg_length(semi), PI * 10)
maj = S._arc_tangent((0, 0), (1, 0), (-10, 10))
near("tangent arc: major arc 270°", S.seg_length(maj), 1.5 * PI * 10)
near("polar of a ring: flat loops", len(S.polar(S.ring(100, 0, 20, 10), 4)), 8)
try:
    S.biarc((0, 0), (1, 0), (0, 50), (1, 0))
    fails.append("impossible biarc accepted")
    print("FAIL impossible biarc accepted")
except ValueError as e:
    print("ok   impossible biarc refused: %s" % e)
deg = S.check([("A", (0, 0), (10, 0), (5, 0)), ("L", (10, 0), (0, 0))])
print("%-4s check: degenerate arc reported %s" % ("ok" if any("degenerate" in m for m in deg) else "FAIL", deg))
if not any("degenerate" in m for m in deg):
    fails.append("check degenerate arc")
ep = S.extend_path([("L", (0, 0), (600, 0))], 1)
near("extend_path", S.path_length(ep), 602)
try:
    S.rect(0, 0, 100, 50, 30)
    fails.append("radius too large accepted")
    print("FAIL radius too large accepted")
except ValueError as e:
    print("ok   radius too large refused: %s" % e)

print("\nExpected eval volumes (mm3)")
ev = {
    "1 tabletop 1200x600x30 R50": S.area(S.rect(0, 0, 1200, 600, 50)) * 30,
    "2 plate 400x300x10, 6 holes D40, slot 120x30": (400 * 300 - 6 * PI * 400 - S.area(S.slot(0, 0, 90, 0, 15))) * 10,
    "3 torus R60 r10": 2 * PI ** 2 * 60 * 100,
    "4 tapered leg D60->D40 h700": PI * 700 / 3 * (30 ** 2 + 30 * 20 + 20 ** 2),
    "5 handrail D40 on L+arc R200": PI * 400 * (1000 + PI * 100 + 500),
    "6 box 600x400x300 fillet R20 front-top edge": 600 * 400 * 300 - (1 - PI / 4) * 400 * 600,
    "7 cabinet 800x400x900 niche 600x300 R30 depth 350": 800 * 400 * 900 - S.area(S.rect(0, 0, 600, 300, 30)) * 350,
    "8 dimensioned chair": 4 * 35 * 35 * 430 + S.area(S.rect(0, 0, 420, 420, 20)) * 20 + 2 * 35 * 35 * 400 + 350 * 20 * 80,
}
for k, v in ev.items():
    print("  %-52s %16.0f" % (k, v))

print("\n%s" % ("ALL OK" if not fails else "FAILURES: %s" % ", ".join(fails)))
sys.exit(1 if fails else 0)

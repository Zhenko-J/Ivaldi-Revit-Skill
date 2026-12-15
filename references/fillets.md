# Fillets — fillets, arcs, tangency

## Why it comes out faceted
"Point-based" family tools (e.g. `F.extrusion`, `F.sweep`, `F.blend`, `F.revolution` from RIFT's
`rift_family` module) build their loops with `Line.CreateBound` between the given points: an arc given as points becomes a series of facets (heavy, planar faces, poor rendering).
For a true arc: the helpers in `scripts/ivaldi_shapes.py`, which create Revit `Arc`s.

## Fillet at a polygon vertex
Vertex P, neighbors A and B, radius r:
```
u1 = norm(A − P), u2 = norm(B − P)
θ  = angle(u1, u2) / 2
t  = r / tan θ            # distance P → tangency points
T1 = P + u1·t, T2 = P + u2·t
b  = norm(u1 + u2)
C  = P + b · r / sin θ    # center
M  = C − b · r            # point on the arc (midpoint)
Arc.Create(T1, T2, M)
```
- Constraint: `t` ≤ length of both adjacent sides minus the tangent length of the neighboring fillet. Otherwise the shape changes:
  `rounded_polygon` refuses (error) instead of silently reducing.
- Radius = half-side (slot, round end): the straight segment drops to 0 and is omitted.
- A fillet also rounds a reentrant corner (same computation).
- The given vertex is the **intersection of the tangents**, not a point on the arc (read an image dimension this way).

## Useful values
- Midpoint of a 90° fillet: at `r·(1 − 1/√2)` ≈ `0.293·r` from the corner along each axis, i.e. `r·(√2 − 1)` ≈ `0.414·r` along the diagonal.
- Area removed by 4 90° fillets from a rectangle: `(4 − π)·r²`.
- Arc length: `r·α` (α in radians).

## Direction and orientation
- Outer loop counter-clockwise as seen from the sketch plane's normal (`ensure_ccw`); hole in the opposite direction
  — Revit accepts both for an extrusion, but a blend comes out flipped if the direction is wrong (MEM-AGF-0223).
- Smallest allowed curve: `app.ShortCurveTolerance` (≈ 0.8 mm). The helpers refuse any shorter non-zero segment.

## Fillet on a 3D edge
The family editor has no edge fillet tool. A **void** is swept along the edge:
profile `fillet_void_profile(r)` = r×r square minus a quarter circle, overhanging by 1 mm outside the material to avoid
coplanar faces. Profile orientation on a horizontal sweep with `ProfilePlaneLocation.Start`: X to the left
of the tangent, Y toward +Z (MEM-AGF-0225). Check through the volume (expected removal `(1 − π/4)·r²·L`).
Simpler when possible: round the part's **profile** (edge parallel to the extrusion direction).

## Chamfers
At the vertex, `("C", d)` instead of a radius: `rect(0, 0, w, h, ("C", 10))`, or mixed per vertex in
`rounded_polygon(points, [0, 15, ("C", 10), 0])`.

## Biarcs (light free curve)
`biarc(p0, t0, p1, t1)`: two tangent arcs from p0 (tangent t0) to p1 (tangent t1). For a curve read at
stations: one biarc between each pair of stations, tangents estimated from the previous and the next station.

## Free curves
- Large 3-point arc in a parametric sketch: blocks flexing (MEM-AGF-0216); keep it for a non-parametric family
  or go through fillets.
- Spline: `HermiteSpline` deviates by 15 to 35 mm between distant stations (MEM-AGF-0226); densify and give the
  end tangents. Prefer a series of tangent arcs (biarcs) when the curve must stay light.

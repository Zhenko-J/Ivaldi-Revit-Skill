# Seating — recipes and difficulty ladder

## Light office chair (T1) — 6 forms, 0 nested families, 0 imports
| Part | Operation | Plane | Profile | Visible |
|---|---|---|---|---|
| Star base | 1 extrusion | top | 5-arm star with true arcs (`rounded_polygon` + `rotate`), th. ≈ 30 | Medium, Fine |
| Casters ×5 | 1 extrusion with 5 loops | top | `polar(circle(...), 5)`, Ø ≈ 55, h ≈ 55 | Fine |
| Gas lift + hub | 1 revolution, Z axis | front | stepped half-section | all |
| Seat | 1 extrusion | top | `rounded_polygon` R40–60 | all |
| Backrest | 1 extrusion | top | arc-shaped band (crescent), height = backrest | all |
| Armrests ×2 | 1 extrusion with 2 loops | front | two inverted "L" shapes with fillets | Medium, Fine |

Coarse: seat + backrest + footprint cylinder. Plan: 3D unchecked in Plan/RCP, outline in symbolic lines
(seat, backrest, armrests, base footprint circle in Medium/Fine); no masking region (refused in a
3D family, MEM-AGF-0159).

## Wooden chair (T2)
| Part | Operation |
|---|---|
| Front legs | blend (square taper) or revolution (turned) |
| Back leg + backrest post | ONE part: extrusion of the profile read from the side (biarcs), thickness = section; ×2 by mirror or extrusion with 2 loops on the offset side plane |
| Seat rail | straight extrusions; trapezoid in plan if the seat is wider at the front |
| Seat | extrusion seen from the top (`rounded_polygon`); dish = large-radius revolution void |
| Bent backrest top rail | extrusion of an arc-shaped band seen from the top, or sweep along an arc |
| Spindles | one spindle + array, along the same arc if the backrest is bent |
| Stretchers | thin extrusions or revolutions |
| Shaped leg (cabriole, sabre) | two orthogonal profiles (`decomposition.md`) |

## Difficulty ladder (after evals 1 to 7)
| Level | Object | What it tests |
|---|---|---|
| 5 | Chair with given dimensions (input C) | construction only, no image reading |
| 6 | T1 office chair to lighten | weigh-in, identity sheet, multi-loop |
| 7 | T2 wooden chair from an image | image reading, biarcs, mirror |
| 8 | Stool with splayed turned legs | tilted revolutions, stretchers |
| 9 | Bentwood bistro chair | sweeps along arcs, ring |
| 10 | Armchair with shaped armrests, backrest with bent spindles | 3D sweeps, array along a path |
| 11 | Chair with cabriole legs, fiddle-back backrest | two orthogonal profiles, cutouts |
| 12 | Spindle rocking chair | arc rockers, fanned spindles, saddle seat |
| 13 | Double-curved molded shell | multiple blends, loft, DirectShape fallback |

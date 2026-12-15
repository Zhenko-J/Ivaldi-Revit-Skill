# Lightening an existing family (input A)

Goal: same use in the project (position, rotation, tags, schedules), same functional dimensions, same
plan reading, with far less geometry. A **new** family is built; the source is neither
modified nor deleted.

## 1. Weigh-in of the source — on a placed instance, not in the family document
Through a read-only (or rolled-back: RIFT `run_query`) script, no document to open: `family_weight(instance)` from `ivaldi_shapes.py` (CORE
+ REVIT MEASURE blocks). For Coarse, Medium and Fine it returns: solids, faces by type, radii of cylindrical faces,
triangles (faces + meshes), mesh triangles, nested families, volume, overall size.
`shapes_report` is not enough: it ignores nested families and imports.
Complete with collectors: `ImportInstance` / `DirectShape` in the family, materials, subcategories.

## 2. Identity sheet — blocking before/after check
| Item | Must stay identical |
|---|---|
| Origin and "front" direction | otherwise replaced instances shift or rotate |
| Category, hosting, Shared flag | |
| Type names | |
| Shared parameters (same GUIDs) read by schedules and tags | |
| Identity data (manufacturer, model, description, code) | |
| Subcategories | those of the source, no new one (MEM-AGF-0084) |
| Materials | 2 to 3, as parameters, named as in the template (MEM-AGF-0156) |

Recommended substitution test, in a rolled-back transaction: swap the type on one instance, check
position, rotation, tag, schedule counts.

## 3. Absolute thresholds (to calibrate on T1)
Percentages are misleading (a 20,000-face source is still heavy at −70 %, an import has 0 faces).

| Metric | Threshold |
|---|---|
| Triangles | Fine ≤ 2,500, Coarse ≤ 600 |
| Faces | Fine ≤ 150, Coarse ≤ 50 |
| Forms (`GenericForm`) | ≤ 8 |
| Imports / meshes | 0 |
| Nested families | 0 (1 non-shared tolerated) |
| Materials | ≤ 3; new subcategories: 0 |
| `.rfa` size | ≤ 450 KB and never heavier than the source |
| Regeneration (100 instances moved, rolled-back transaction, median of 3) | ≤ 25 % of the source |
| Functional dimensions (solids only) | seat and armrest height ±2 mm; overall and footprint ±5 mm |

The ±1 % volume check compares **built to planned**, never lightened to source.

## 4. What adds weight, and the answer
| Cause | Answer |
|---|---|
| CAD import / mesh | rebuild as native forms |
| Faceted arcs | true arcs (`rounded_polygon`, `circle`, `biarc`) |
| Screws, nuts, mechanism under the seat | omitted (listed in the deliverable) |
| Detailed, nested, arrayed casters | one extrusion with 5 loops, visible in Fine |
| Buttoned cushion, warped surfaces | extrusion or filleted blend that keeps the silhouette |
| Everything visible in Coarse | visibility by detail level (`references/seating.md`) |
| Useless parameters | keep those of the identity sheet and those that drive the overall size |

## 5. Pitfalls
- Shared nested family: counted separately in schedules, type read-only in the project.
- Subcategory recreated by the host: overrides the nested family's settings (MEM-AGF-0084).
- `LoadFamily` copies every material, even unused ones (MEM-AGF-0156).

# Checks — measure what was built

## Volume formulas (mm³)
| Shape | Volume |
|---|---|
| Extrusion of a profile of area A over a thickness e | `A·e` (area: `net_area(loops)`) |
| w×h rectangle with 4 fillets r | `(w·h − (4 − π)·r²)·e` |
| w×h rectangle with 4 chamfers d | `(w·h − 2·d²)·e` |
| Slot, length L, width 2r | `((L − 2r)·2r + π·r²)·e` |
| Cylinder | `π·r²·h` |
| Truncated cone | `π·h/3·(R² + R·r + r²)` |
| Torus (section r around R) | `2·π²·R·r²` |
| Revolution of a half-section of area A, centroid at d from the axis | `2·π·d·A` (Pappus) |
| Sweep of a section A along a path L (path radius ≫ section) | `A·L` (`path_length`) |
| Edge fillet r over a length L (material removed) | `(1 − π/4)·r²·L` |

## `shapes_report(fdoc)` report
Per form: `id`, `kind`, `solid`, `combined`, `volume_mm3`, `faces`, `curved_faces`, `bbox`. Total computed on the
final geometry: combinations (cut solids) + solids outside any combination; `combinations` = number of
combinations.

## Thresholds (one set, everywhere)
| Measure | Threshold | If exceeded |
|---|---|---|
| Built / planned volume | ±1 % | compare form by form |
| Overall size (input C) | ±1 mm | frame, sketch plane, normal direction |
| Functional dimensions (inputs A, B) | seat, armrest ±2 mm; overall, footprint ±5 mm | dimension or scale |
| `curved_faces` of a rounded form | > 0 | faceted profile: go through `ivaldi_shapes` |
| Volume of a solid after `cut_with` | must drop | void outside the material or not combined |
| Blend | Z from 0 to h | loops to reorient (MEM-AGF-0223) |
| Weight (input A) | absolute thresholds of `lightening.md` | revisit the decomposition |

## Visual
Capture (server tool, or `export_png` from the DOCUMENT block): 3D front three-quarter, front, top. Input B: from the image's viewpoint (azimuth, elevation,
focal length as read), next to it. Input A: next to the placed source, from the same viewpoint.

## Independent grader (evals)
An eval's score comes from a separate read-only script that runs `shapes_report` / `family_weight` and compares with the
`assertions` of `evals.json`; never from the tested model's report.

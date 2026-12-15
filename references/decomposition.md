# Decomposition — shape read → native operation

Rules:
- the simplest operation that gives the shape; one form = one node of the tree; a void = a node marked `void`
  under the form it cuts;
- **coplanar parts of the same thickness = ONE multi-loop extrusion** (5 casters, 2 armrests, 4 straight
  legs);
- **holes = profile loops** (`polar`, `circle`, `slot`) rather than combined voids, whenever they go through the
  whole thickness.

| Shape read | Operation | Sketch plane | Profile | `ivaldi_shapes` helper |
|---|---|---|---|---|
| Top, shelf, panel with rounded corners | extrusion | top | polygon + fillets | `rounded_polygon` + `extrude` |
| Cut-out panel (shaped back seen from the front) | extrusion | front | outline with arcs | `rounded_polygon` / `arc` segments |
| Through round hole | loop in the part's profile | drilled face | circle | `circle`, `polar` |
| Blind hole, counterbore | combined **void** extrusion | drilled face | circle | `circle` + `extrude(solid=False)` + `cut_with` |
| Slotted hole, recessed handle | profile loop or void extrusion | drilled face | slot | `slot` |
| Shaped leg (cabriole, sabre) | **two orthogonal profiles**: extrusion of the side profile + complementary void of the front profile | side, front | biarcs | `biarc`, `cut_with` |
| Tube, ring, collar | extrusion (2 loops) or revolution | perpendicular to the axis | ring | `ring` |
| Turned leg, knob, basin, lampshade | revolution | plane containing the axis | half-section | `revolve` |
| Round or square tapered leg | blend | top | 2 loops, same number of segments | `blend_loops` |
| Armrest, handrail, bent frame | sweep | path plane | section (circle, oval, rounded rect.) | `sweep_path` |
| Skirting, molding, rounded edge | sweep | path plane | molding profile | `sweep_path` |
| Fillet on a 3D edge | **void** sweep along the edge | path plane | `fillet_void_profile(r)` | `fillet_edge_void` |
| Chamfer of an outline | in the profile | — | `("C", d)` at the vertex | `rounded_polygon` |
| 3D edge chamfer | void sweep (triangle) | path plane | triangle | `sweep_path(solid=False)` |
| Open niche, recess | void extrusion from the face | face | rounded rect. | `rounded_polygon` |
| Shell, seat curved in 2 directions | blend between profiles, or free form | — | — | DirectShape (below) or mesh fallback |
| Coplanar slats, flutes, bars | one multi-loop extrusion | front or top | repeated loops | `polar`, `translate` |
| Non-coplanar bars, inclined spokes | 1 part + array | — | — | `polar_array`, `mirror_copy` |
| Casters ×5 | **one** 5-loop extrusion (no nested family, no array) | top | 5 circles | `polar(circle(...), 5)` |
| Gas lift + hub | one revolution | front | stepped half-section | `revolve` |
| Screws, mechanism, hardware invisible at 1:50 | omitted (list of omissions in the deliverable) | — | — | — |

## Two orthogonal profiles (intersection without a boolean)
The family editor has no intersection. For a shaped leg read from the side AND from the front: solid = extrusion of the
side profile over the full width; void = extrusion of the front profile "bounding rectangle (1 mm overhang) minus
front silhouette", combined with `cut_with`. Result = intersection of the two silhouettes. Check: volume
drops, `curved_faces` > 0. Outside a family: `BooleanOperationsType.Intersect` then DirectShape.

## Planes and frame
- Family frame in mm: X width, Y depth, Z height; origin at center-front-bottom or as per the template (read
  the template's reference planes before writing).
- `sketch_plane(fdoc, on)`: `"ref_level"` (top), name of a reference plane, or its role (`center_x`,
  `center_y`, `front`, `back`, `left`, `right`, `top`…), independent of the template language.
- The `ivaldi_shapes` helpers ignore the plane's `XVec` / `YVec` (they depend on the direction the reference plane was
  drawn in) and set a world frame through `_frame`: horizontal plane (u, v) = (X, Y); vertical plane (u, v) = (horizontal
  of the plane, oriented +X or +Y, then +Z). An extrusion goes along the plane's normal: check the overall size.
- A server's point-based family tools (RIFT: `F.extrusion` / `F.sweep`) use `XVec` / `YVec`: do
  not mix them with the `ivaldi_shapes` helpers on a vertical plane without checking.

## Free form — DirectShape (project) or frozen family
When no native operation is enough (ruled surface, organic shell):
1. Build `Solid`s with `GeometryCreationUtilities`: `CreateExtrusionGeometry`, `CreateRevolvedGeometry`,
   `CreateSweptGeometry`, `CreateBlendGeometry`, `CreateLoftGeometry` (profiles = `CurveLoop`, `ivaldi_shapes.curve_loop`).
2. Combine with `BooleanOperationsUtils.ExecuteBooleanOperation(a, b, BooleanOperationsType.Union | Difference)`.
3. Place with `DirectShape.CreateElement(doc, ElementId(BuiltInCategory.OST_GenericModel))` then `SetShape([solid])`.
4. Large mesh: `TessellatedShapeBuilder` in `AnyGeometry` with `Mesh` fallback, never `Salvage` (MEM-AGF-0217).
A DirectShape is neither parametric nor a loadable family: tell the user.

# Voids — holes, niches, recesses

## In a family
- Create the void with `IsSolid = False` (`extrude(..., solid=False)`).
- **A void created through the API cuts no solid** in an ordinary family, and `SolidSolidCutUtils` is refused there
  (MEM-AGF-0075) — so a cutting tool built on it (e.g. RIFT's `F.cut`) fails there. Cutting: `Document.CombineElements` (the solid + its
  voids), **one combination per cut solid** → helper `cut_with(fdoc, solid, [voids])`.
- Always check with `shapes_report` (total computed on the geometry of the combinations): it must drop by the
  volume of the void inside the material. Unchanged volume = void that does not cut. A void's volume can come out negative
  (inverted normals, MEM-AGF-0075): the report takes the absolute value.
- A void must **extend beyond** the material (1 mm at least) on each side it passes through: no coplanar face.
- Length of a parametric cone or sector: cut by a combined void (MEM-AGF-0085).
- For a family to cut a host wall or floor: `family_settings(cut_with_voids=True)` and a suitable template.

## Order of operations
1. Base solids.
2. Voids, each placed under the solid it cuts in the tree.
3. `cut_with` per solid.
4. Measure.
A void goes into **one** combination only (likely refused otherwise): for a void that cuts two solids, a single
combination with both solids (`cut_with(fdoc, [s1, s2], [void])`), or one void per solid.
Before any void: a through hole is better written as a loop of the profile (no void, no combination).

## In a project (outside a family)
- A void family instance cuts an element through `InstanceVoidCutUtils.AddInstanceVoidCut(doc, element, instance)`.
- Opening in a wall or floor: the server's opening tool (RIFT: `create_opening`), or
  `doc.Create.NewOpening(...)` in a script.
- Free geometry: `BooleanOperationsUtils.ExecuteBooleanOperation(solid, void, Difference)` then DirectShape.

## Open niche
Void extrusion from the face, depth = niche depth + 1 mm outwards. Rounded corners: `rounded_polygon`
profile on the face's plane. Never model it by assembling boards if a single part + void
is enough (lighter).

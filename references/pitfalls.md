# API pitfalls already encountered (forms)

Each row carries the identifier of the original memory entry; check the pitfall on the actual form before applying it.

| Entry | Pitfall | Consequence for this skill |
|---|---|---|
| MEM-AGF-0075 | A void created through the API cuts nothing; `SolidSolidCutUtils` refused in an ordinary family | `cut_with` (CombineElements), volume check |
| MEM-AGF-0085 | Parametric cone / sector | revolution with associated angles + combined void |
| MEM-AGF-0155 | Unconstrained arc center frozen | `NewAlignment(..., modelArc.CenterPointReference)` if the arc must flex |
| MEM-AGF-0209 | First `NewAlignment` regenerates and invalidates the following faces | collect all references before aligning |
| MEM-AGF-0213 | `NewExtrusion` adds automatic permanent dimensions | remove them if the form must flex (deletion: user's consent) |
| MEM-AGF-0215 | Dimension to the level in a family elevation fails | dimension to the horizontal reference plane |
| MEM-AGF-0216 | Large 3-point arc blocks flexing | fillets yes, large free arcs no (parametric family) |
| MEM-AGF-0217 | `TessellatedShapeBuilder` in `Salvage` throws an exception | `AnyGeometry` + `Mesh` fallback |
| MEM-AGF-0223 | `NewBlend(solid, top, bottom, plane)`: top first, loop direction decides the rising direction | `blend_loops` enforces counter-clockwise |
| MEM-AGF-0224 | `MoveElement` on a blend in its creation transaction = double move | build it in the right place |
| MEM-AGF-0225 | Profile frame of a horizontal `NewSweep` | X to the left of the tangent, Y towards +Z |
| MEM-AGF-0226 | `HermiteSpline` with few stations deviates by 15–35 mm | densify, end tangents |
| MEM-AGF-0227 | Copy + rotation ≈ 0.25 s / copy | arrays and nested families, time budget |

## A server's point-based family tools (observed in RIFT's `rift_family`, 2026-12-09)
Ivaldi does not use them; worth knowing if they are mixed with the `ivaldi_shapes` helpers.
- `F.extrusion`, `F.sweep`, `F.blend`, `F.revolution`: loops made of lines only (no arc).
- `F.sweep`: path made of lines only.
- `F.cut`: `SolidSolidCutUtils`, contrary to MEM-AGF-0075 in an ordinary family.
- A server script generally cannot import a file from disk (RIFT in Heimdall: neither `open()` nor
  import) → paste the needed blocks of `ivaldi_shapes.py` into the script (the whole file ≈ 12k tokens per call).
- `XVec` / `YVec` of a `SketchPlane` created on a reference plane depend on the direction in which the plane was drawn: on a
  vertical plane, v can be −Z (upside-down leg, mirrored path). `ivaldi_shapes._frame` fixes a world frame.
- Sweep on a vertical plane: profile frame undocumented (MEM-AGF-0225 only covers the horizontal case) →
  check the overall size on the first try and record the result here.
- `ivaldi_shapes.check` detects neither self-intersection, nor a hole outside the outline, nor a half-section crossing the axis
  of a revolution: review the decomposition.

## To test on the first run in Revit (v0.3.0, nothing run in Revit yet)
Direction of `_frame` on the template's planes, `GeomCombination.AllMembers` and cut geometry, `Face.Triangulate`
on every face, `get_Radius(0)` on `CylindricalFace`, `MirrorElement` in a family. Each result → this
page, then `CHANGELOG.md`.

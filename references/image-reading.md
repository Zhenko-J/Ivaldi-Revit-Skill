# Reading a furniture image (input B)

For off-the-shelf furniture (seat, table, light fixture). Custom joinery
(furniture designed for the place) is out of scope.

## Steps
1. **Collect**: every view on the website (front, side, three-quarter, detail) and the data sheet (W × D × H,
   seat height). The website's dimensions override any estimate.
2. **Viewpoint**: three families of edges (width, depth, verticals). Parallel verticals = no
   downward view; converging downward = downward view. Azimuth ≈ ratio of apparent front / side widths. Product photo
   = telephoto (15 to 25° field of view), almost axonometric.
3. **Scale**: one dimension on an edge facing the camera. Without a data sheet: seat height 450 (chair), 650
   (low bar stool), 750 (high) — always written down as an assumption. Cross-check: seat 400 to 450 wide,
   backrest at 800–850, leg section 30 to 45.
4. **Symmetries and counts**: YZ symmetry plane → model one half then `mirror_u` / `mirror_copy`. Count
   legs, rails (seat rail, H or frame stretchers), spindles, slats, zooming in.
5. **Curves at stations**: 5 to 7 stations per curved part (height → offset), then 2 or 3 tangent arcs
   (`biarc`), never a loose spline (MEM-AGF-0226). Orders of magnitude: bent backrest sag 20 to 40 mm,
   seat dish 8 to 15, backrest tilt 8 to 12°, splayed back legs.
6. **Joinery reading**: hidden parts follow standard practice (seat rail 60–80 × 20–25, set back 3 to 5 mm). Model
   flush faces and setbacks, not tenons.
7. **Written tree + expected volume and overall size** before any code.

## Verification
Capture at the same azimuth, elevation and field of view as the image, side by side, plus front, side, top. Fresh reviewer (image
+ captures only), score out of 10, threshold 7, three rounds; deviations stated in mm per zone.

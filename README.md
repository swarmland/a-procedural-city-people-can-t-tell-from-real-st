# a-procedural-city-people-can-t-tell-from-real-st
A procedural city people can't tell from real streets: An open-source procedural city generator tested blind against real street photos until people can't spot the fake.

## Render a Philadelphia rowhouse block

The first scene is an original procedural model of an attached rowhouse street. Each seed sets the widths, heights, masonry and door colors along the block. The camera stands 1.65 metres above the sidewalk. A CPU renderer writes a 960 × 540 RGB PNG.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python render_street.py --seed 17 --output block.png
python render_street.py --seed 17 --narrow --output narrow.png
python -m unittest discover -s tests
```

The [example frames](examples/) include seeds 17 and 29 and the narrow variant of seed 17. They show a starting geometry baseline. Windows, pavement and distant buildings are simplified. Human blind-test scores are still to come.

## Render a detailed preview

Pass `--detailed-street` to combine the effects below. Set the street width, viewpoint and daylight with the usual options.

```sh
python render_street.py --seed 443 --heading 74 --sun-azimuth 248 --sun-altitude 43 --detailed-street --output detailed.png
```

The preset is equivalent to these flags:

```text
--glazing --road-repairs --roof-shadows --varied-stoops --street-utilities
--masonry-weathering --recessed-windows --leaf-off-trees --front-gardens
--varied-cars --facade-shadows --brick-filtering --sidewalk-slabs --door-details
--varied-rooflines --directional-clouds --stoop-railings --window-shades
```

## Prepare the blind-test corpus

Run `python prepare_corpus.py /path/to/new/corpus` in the renderer environment. It renders five seeds and normalizes both image classes to 960 × 540 RGB PNGs of equal byte length. The output is built in a temporary staging directory. Supply a new destination for each revision. Source records, credit and reuse terms are in the [photograph manifest](reference/philadelphia/README.md).

## Compare window glass

Pass `--glazing` to render street-facing panes with reflections of the opposing row and sky. Render the same seed, layout and heading without the flag to compare. The published baseline corpus uses the default glass.

```sh
python render_street.py --seed 33 --heading 82 --glazing --output front-glass.png
python render_street.py --seed 17 --glazing --output along-glass.png
```

The [comparison image](examples/window-glazing.jpg) shows the default glass on the left and the reflection pass on the right. The top row faces the houses. The lower row looks down the street. Reflections sample a low-resolution elevation of the opposite frontage. They include its roofline, frames and doors.

## Compare road repairs

Pass `--road-repairs` to add seeded asphalt patches, feathered seams and flush utility covers. The [matched road crops](examples/asphalt-seams.jpg) show the earlier treatment on the left and the weathered patches on the right, using the same seeds, headings and lighting settings.

```sh
python render_street.py --seed 71 --heading 31 --road-repairs --output road-repairs.png
python render_street.py --seed 71 --heading 31 --narrow --road-repairs --output narrow-repairs.png
```

## Compare shadows from the roofline

With `--roof-shadows`, pavement darkens where the seeded roof mass blocks direct sunlight. [The side-by-side comparison](examples/roofline-shadows.jpg) shows both widths using seed 93 at a 28° heading. The left column uses the baseline lighting and the right column uses the roofline shadows. Both images use the same camera. The public study deck is already frozen.

```sh
python render_street.py --seed 93 --heading 28 --roof-shadows --output roof-shadows.png
python render_street.py --seed 93 --heading 28 --narrow --roof-shadows --output narrow-shadows.png
```

## Vary rowhouse stoops

Pass `--varied-stoops` to choose an outer entrance bay and a three- or four-step stoop for each rowhouse from the block seed. The [comparison image](examples/varied-stoops.jpg) shows the default on the left and varied entrances on the right.

```sh
python render_street.py --seed 83 --heading 76 --varied-stoops --output stoops.png
python render_street.py --seed 97 --narrow --heading 73 --varied-stoops --output narrow-stoops.png
```

## Add curbside utilities

Pass `--street-utilities` to render a seeded row of timber poles and sagging overhead cables. The [matched comparison](examples/street-utilities.jpg) shows the utilities on the right, with the same camera and other renderer settings on both sides.

```sh
python render_street.py --seed 103 --heading 32 --glazing --road-repairs --roof-shadows --varied-stoops --street-utilities --output utilities.png
python render_street.py --seed 131 --narrow --heading 32 --glazing --road-repairs --roof-shadows --varied-stoops --street-utilities --output narrow-utilities.png
```

## Weather exposed brick

Pass `--masonry-weathering` to add seeded tonal patches to brick walls and darken portions near the sidewalk. The [matched comparison](examples/masonry-weathering.jpg) shows the treatment on the right.

```sh
python render_street.py --seed 149 --heading 63 --glazing --varied-stoops --masonry-weathering --output weathering.png
python render_street.py --seed 153 --narrow --heading 77 --glazing --varied-stoops --masonry-weathering --output narrow-weathering.png
```

## Paint selected brick rowhouses

Pass `--painted-rowhouses` to give a few first-block houses a cream, sage or blue finish. Their brick faces and mortar share the paint color, with darker joints to keep the courses visible. The finish covers recessed masonry and decorative brick arches. The [matched views](examples/painted-rowhouses.jpg) show the original brick on the left and the painted houses on the right.

```bash
python render_street.py --seed 1515 --camera-along 15 --sun-azimuth 245 --sun-altitude 39 --camera-sidewalk right --heading 38 --camera-height 1.65 --camera-pitch 7 --horizontal-fov 71 --detailed-street --brick-window-arches --basement-windows --door-transoms --entry-lanterns --painted-rowhouses --output standard-painted-rowhouses.png
python render_street.py --seed 1529 --narrow --camera-along 19 --sun-azimuth 248 --sun-altitude 44 --camera-sidewalk right --heading 38 --camera-height 1.65 --camera-pitch 7 --horizontal-fov 71 --detailed-street --brick-window-arches --basement-windows --door-transoms --entry-lanterns --painted-rowhouses --output narrow-painted-rowhouses.png
```

## Recess rowhouse windows

Pass `--recessed-windows` to set the sashes into the masonry. The [matched views](examples/recessed-windows.jpg) show the window depth on the right. At oblique angles, the brick edges partially hide the trim and glass.

```sh
python render_street.py --seed 163 --heading 65 --glazing --roof-shadows --varied-stoops --masonry-weathering --recessed-windows --output recessed.png
python render_street.py --seed 167 --narrow --heading 48 --glazing --roof-shadows --varied-stoops --masonry-weathering --recessed-windows --output narrow-recessed.png
```

## Shade decorative brick arches above upper windows

Pass `--brick-window-arches` for a shallow segmental course above selected upper-window heads. The [matched masonry crops](examples/brick-window-arches.jpg) show the decorative course on the right.

```bash
python render_street.py --seed 1337 --camera-sidewalk right --camera-along 4.90 --heading 68 --camera-height 1.65 --camera-pitch 13 --horizontal-fov 72 --sun-azimuth 110 --sun-altitude 42 --detailed-street --glazing --window-units --utility-drops --street-lamps --rounded-downspouts --brick-window-arches --output standard-brick-arches.png
python render_street.py --seed 1343 --narrow --camera-sidewalk left --camera-along 2.53 --heading 58.4 --camera-height 1.65 --camera-pitch 13 --horizontal-fov 72 --sun-azimuth 250 --sun-altitude 39 --detailed-street --glazing --window-units --utility-drops --street-lamps --rounded-downspouts --brick-window-arches --output narrow-brick-arches.png
```

## Recess small basement windows

Pass `--basement-windows` for dark sashes set into selected limestone foundations below the main windows. The [matched sidewalk crops](examples/basement-windows.jpg) show the openings on the right.

```bash
python render_street.py --seed 971 --heading -26 --camera-pitch -15 --camera-along 50.9 --camera-sidewalk left --horizontal-fov 73 --camera-height 1.35 --sun-azimuth 105 --sun-altitude 38 --detailed-street --glazing --stoop-weathering --basement-windows --output standard-basement-windows.png
python render_street.py --seed 977 --narrow --heading -26 --camera-pitch -15 --camera-along 27.9 --camera-sidewalk right --horizontal-fov 73 --camera-height 1.35 --sun-azimuth 255 --sun-altitude 37 --detailed-street --glazing --stoop-weathering --basement-windows --output narrow-basement-windows.png
```

## Render leaf-off street trees

Pass `--leaf-off-trees` to add sparse deciduous trees in curbside planting pits. When utility poles are enabled, the trees use the opposite sidewalk. With `--roof-shadows`, their branches also cast shadows on the pavement. The [matched street views](examples/leaf-off-trees.jpg) show the treatment on the right.

```sh
python render_street.py --seed 174 --heading 35 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --output trees.png
python render_street.py --seed 179 --narrow --heading 33 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --output narrow-trees.png
```

## Add shallow front gardens

Pass `--front-gardens` to set back groups of rowhouses behind low retaining walls and planted strips. Each garden has a paved path aligned with its stoop. The [matched views](examples/front-gardens.jpg) show the gardens on the right.

With `--glazing` enabled, reflections follow the opposite frontage's depth. At oblique angles, the near party wall can hide a recessed frontage in the reflection. The [matched views](examples/setback-reflections.jpg) compare the fixed-plane result on the left with the setback-aware result on the right. Reflective colors use the facade's elevation map.

```sh
python render_street.py --seed 204 --heading 48 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --output gardens.png
python render_street.py --seed 209 --narrow --heading 52 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --output narrow-gardens.png
```

## Park cars along the curb

Pass `--parked-cars` to place seeded compact cars along one curb. Their wheels contact the road and a soft shadow grounds the body in shaded areas. The [matched views](examples/parked-cars.jpg) show the cars on the right.

```sh
python render_street.py --seed 229 --heading 30 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --output cars.png
python render_street.py --seed 235 --narrow --heading 32 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --output narrow-cars.png
```

## Set the sun direction

Use `--sun-azimuth` to set the bearing in degrees, from positive Y along the street toward positive X. Use `--sun-altitude` for the angle above the horizon, from 1° through 90°. Either option enables projected pavement shadows. The [matched views](examples/sun-directions.jpg) use bearings of 68° and 248° with 40° altitude.

```sh
python render_street.py --seed 251 --heading 35 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 40 --output daylight.png
```

## Cast trim shadows onto brick

Pass `--facade-shadows` to let modeled sills, lintels, and cornices shade the sun-facing brick. The [matched views](examples/trim-shadows.jpg) show the effect on the right.

```sh
python render_street.py --seed 263 --heading 65 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --output trim-shadows.png
python render_street.py --seed 269 --narrow --heading 57 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --output narrow-trim-shadows.png
```

## Filter distant brick detail

Pass `--brick-filtering` to average mortar over the projected pixel footprint on vertical brick. Nearby joints remain visible, and distant or oblique brickwork has fewer false bands. The [matched views](examples/brick-filtering.jpg) show the filtered result on the right.

```sh
python render_street.py --seed 283 --heading 56 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --output brick.png
python render_street.py --seed 293 --narrow --heading 43 --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --output narrow-brick.png
```

## Sidewalk slab tone and joints

Pass `--sidewalk-slabs` for varied concrete, shallow-looking joints and subtle curbside dirt. The walking surface remains continuous through each joint. In the [matched views](examples/sidewalk-slabs.jpg), the treatment is on the right.

```sh
python render_street.py --seed 303 --heading 57 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --output sidewalk.png
python render_street.py --seed 313 --narrow --heading 43 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --output narrow-sidewalk.png
```

## Set small service lids into the sidewalk

Pass `--sidewalk-service-lids` for small cast-iron covers seated flush in selected concrete slabs. The [matched sidewalk crops](examples/sidewalk-service-lids.jpg) show the lids on the right.

```bash
python render_street.py --seed 1399 --camera-sidewalk left --camera-along -2.70 --heading -3 --camera-height 1.44 --camera-pitch -15 --horizontal-fov 72 --sun-azimuth 112 --sun-altitude 39 --detailed-street --glazing --ground-contact --curb-weathering --clustered-foliage --sidewalk-service-lids --output standard-service-lids.png
python render_street.py --seed 1409 --narrow --camera-sidewalk right --camera-along -2.35 --heading -3 --camera-height 1.42 --camera-pitch -15 --horizontal-fov 72 --sun-azimuth 249 --sun-altitude 43 --detailed-street --glazing --ground-contact --curb-weathering --parked-bicycles --sidewalk-service-lids --output narrow-service-lids.png
```

## Rowhouse door details

Pass `--door-details` for inset panel profiles, a varied latch side and two hardware finishes. The fitted details sit below the glass on the existing door leaf. The [matched crops](examples/door-details.jpg) show the new details on the right.

```sh
python render_street.py --seed 331 --heading 79 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --output doors.png
python render_street.py --seed 347 --narrow --heading 63 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --output narrow-doors.png
```

## Add divided glass above rowhouse doors

Pass `--door-transoms` for small divided panes above selected rowhouse doors. The [matched entrance crops](examples/door-transoms.jpg) show the transoms on the right.

```bash
python render_street.py --seed 1300 --camera-sidewalk left --camera-along 17.04 --heading -29.5 --camera-height 1.66 --camera-pitch 8 --horizontal-fov 72 --sun-azimuth 110 --sun-altitude 41 --detailed-street --entry-lanterns --door-numbers --window-boxes --window-units --glazing --door-transoms --output standard-door-transoms.png
python render_street.py --seed 1303 --narrow --camera-sidewalk right --camera-along 26.92 --heading -18.8 --camera-height 1.66 --camera-pitch 8 --horizontal-fov 72 --sun-azimuth 250 --sun-altitude 38 --detailed-street --entry-lanterns --door-numbers --window-boxes --window-units --glazing --door-transoms --output narrow-door-transoms.png
```

## Pedestrian camera framing

Set `--camera-height` to 0.9–2.2 metres, `--camera-pitch` to −15–15 degrees, and `--horizontal-fov` to 40–95 degrees. Positive pitch looks up. With the options omitted, the camera retains its original 1.79 m height, slight upward tilt, and 68° field of view. The [matched views](examples/camera-framing.jpg) show the custom settings on the right.

Set `--camera-along` to move along the sidewalk, from −12 to 116 metres. Zero is the original position and positive values approach the far intersection.

Set `--camera-sidewalk right` to stand on the opposite sidewalk. Positive headings look across the road from either side. See the [matched sidewalk views](examples/camera-sidewalk.jpg) for the same two streets from both sides.

```sh
python render_street.py --seed 359 --heading 64 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --camera-height 1.6 --camera-pitch -5 --horizontal-fov 79 --output wide-view.png
python render_street.py --seed 367 --narrow --heading 63 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --parked-cars --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --camera-height 1.48 --camera-pitch 3 --horizontal-fov 55 --output tight-view.png
```

## Parked car rooflines

Pass `--varied-cars` to park a seeded mix of compact and upright cars. The cabins use different roof heights and rear profiles while the cars keep their curb positions and tire contacts. The [matched views](examples/varied-cars.jpg) compare `--parked-cars` on the left with `--varied-cars` on the right.

```sh
python render_street.py --seed 229 --heading 32 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --output varied-cars.png
python render_street.py --seed 235 --narrow --heading 32 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --output narrow-varied-cars.png
```

## Vary rowhouse rooflines

Pass `--varied-rooflines` to give each rowhouse a slightly different cornice height and add occasional masonry chimneys. The stacks sit on the roof and cast shadows with it. The [matched views](examples/varied-rooflines.jpg) show the new rooflines on the right.

```sh
python render_street.py --seed 373 --heading 47 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 35 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --camera-height 1.65 --camera-pitch 9 --horizontal-fov 76 --varied-rooflines --output rooflines.png
python render_street.py --seed 383 --narrow --heading 37 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 52 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --camera-height 1.65 --camera-pitch 9 --horizontal-fov 76 --varied-rooflines --output narrow-rooflines.png
```

## Directional clouds

Pass `--directional-clouds` for thin seeded clouds. Their positions follow world directions across camera settings. With `--glazing`, a window that reflects open sky samples the same cloud field. The [matched views](examples/directional-clouds.jpg) show the cloudy sky on the right.

```sh
python render_street.py --seed 401 --heading 50 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --camera-height 1.65 --camera-pitch 13 --horizontal-fov 83 --directional-clouds --output cloudy-street.png
python render_street.py --seed 419 --narrow --heading 38 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --camera-height 1.65 --camera-pitch 13 --horizontal-fov 83 --directional-clouds --output cloudy-narrow-street.png
```

## Soften distant blocks with daylight haze

Pass `--daylight-haze` to gradually soften surfaces more than 27 metres from the camera toward the daylight horizon. The [matched street crops](examples/daylight-haze.jpg) show the haze on the right.

```bash
python render_street.py --seed 1171 --heading 11 --camera-pitch -2 --camera-along 3.5 --camera-sidewalk left --horizontal-fov 72 --camera-height 1.66 --sun-azimuth 220 --sun-altitude 41 --detailed-street --glazing --marked-crosswalks --street-signs --second-block-trees --clustered-foliage --street-lamps --utility-drops --daylight-haze --output standard-daylight-haze.png
python render_street.py --seed 1181 --narrow --heading 13 --camera-pitch -4 --camera-along 19.6 --camera-sidewalk right --horizontal-fov 69 --camera-height 1.61 --sun-azimuth 88 --sun-altitude 33 --detailed-street --glazing --open-cross-street --second-block-trees --clustered-foliage --street-lamps --daylight-haze --output narrow-daylight-haze.png
```

## Stoop handrails

Pass `--stoop-railings` for dark metal handrails seated on the original treads. They follow each stair's rise while leaving room to walk between them. The [matched crops](examples/stoop-railings.jpg) show the rails on the right.

```sh
python render_street.py --seed 431 --heading 70 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --directional-clouds --stoop-railings --output railings.png
python render_street.py --seed 439 --narrow --heading 61 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --directional-clouds --stoop-railings --output narrow-railings.png
```

## Fabric window shades

Pass `--window-shades` for seeded fabric shades behind selected window panes. Shade edges shift with the viewpoint because the fabric sits behind the glass. Short door panes retain their existing treatment. The [matched crops](examples/window-shades.jpg) show the shaded windows on the right.

```sh
python render_street.py --seed 443 --heading 74 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --directional-clouds --stoop-railings --window-shades --output window-shades.png
python render_street.py --seed 451 --narrow --heading 67 --road-repairs --glazing --roof-shadows --varied-stoops --street-utilities --masonry-weathering --recessed-windows --leaf-off-trees --front-gardens --sun-azimuth 248 --sun-altitude 43 --facade-shadows --brick-filtering --sidewalk-slabs --door-details --varied-cars --varied-rooflines --directional-clouds --stoop-railings --window-shades --output narrow-window-shades.png
```

## Continue the street through the far crossing

Pass `--open-cross-street` for an open intersection and a second block beyond it. The [matched views](examples/open-cross-street.jpg) look along the street, with the open crossing on the right.

The second block has framed sash windows and entrances with shallow stone thresholds. The [near-crossing comparison](examples/second-block-fronts.jpg) shows these details on the right, using the camera positions in the last section.

Two more rows of low-detail buildings extend the skyline beyond that block. The [far skyline comparison](examples/far-skyline.jpg) shows the longer view with the roadway still open.

```sh
python render_street.py --seed 458 --heading 2 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 40 --sun-azimuth 220 --sun-altitude 41 --detailed-street --open-cross-street --output crossing.png
python render_street.py --seed 468 --narrow --heading 2 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 40 --sun-azimuth 220 --sun-altitude 41 --detailed-street --open-cross-street --output narrow-crossing.png
```

## Plant low garden shrubs

Pass `--garden-shrubs` to populate selected front garden beds with rounded shrubs. This option enables front gardens and keeps the stoops and paths clear. The [matched crops](examples/garden-shrubs.jpg) show the planted beds on the right.

```sh
python render_street.py --seed 480 --heading 68 --sun-azimuth 248 --sun-altitude 43 --detailed-street --garden-shrubs --output garden-shrubs.png
python render_street.py --seed 484 --narrow --heading 62 --sun-azimuth 248 --sun-altitude 43 --detailed-street --garden-shrubs --output narrow-shrubs.png
```

## Mark the far crosswalks

Pass `--marked-crosswalks` to open the far crossing and paint weathered pedestrian stripes on all four approaches. The [matched crops](examples/marked-crosswalks.jpg) show the same crossing with the paint on the right.

```sh
python render_street.py --seed 458 --heading 2 --camera-height 2.2 --camera-pitch 0 --horizontal-fov 40 --sun-azimuth 220 --sun-altitude 47 --glazing --road-repairs --roof-shadows --varied-rooflines --marked-crosswalks --output marked-crossing.png
python render_street.py --seed 468 --narrow --heading 2 --camera-height 2.2 --camera-pitch 0 --horizontal-fov 40 --sun-azimuth 220 --sun-altitude 47 --glazing --road-repairs --roof-shadows --varied-rooflines --marked-crosswalks --output marked-narrow-crossing.png
```

## View the crossing from farther along the sidewalk

The [paired views](examples/camera-along.jpg) show each scene from the original position on the left and from near the crossing on the right.

```sh
python render_street.py --seed 458 --heading 14 --camera-along 108 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 52 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --output near-crossing.png
python render_street.py --seed 468 --narrow --heading 12 --camera-along 109 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 52 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --output near-narrow-crossing.png
```

## Add spring foliage

Pass `--leaf-on-trees` to add light foliage to the existing street trees. The clusters sit on the twig tips and cast shadows onto the pavement. The [matched views](examples/spring-foliage.jpg) show the leafy trees on the right.

```sh
python render_street.py --seed 177 --heading 31 --sun-azimuth 72 --sun-altitude 37 --camera-height 1.70 --camera-pitch 7 --horizontal-fov 69 --detailed-street --garden-shrubs --leaf-on-trees --output spring-street.png
python render_street.py --seed 179 --narrow --heading 37 --sun-azimuth 72 --sun-altitude 48 --camera-height 1.70 --camera-pitch 7 --horizontal-fov 69 --detailed-street --garden-shrubs --leaf-on-trees --output narrow-spring-street.png
```

## Add street names at the crossing

Pass `--street-signs` to add two sidewalk posts with seeded street-name plates. The [matched views](examples/street-signs.jpg) show the signs on the right.

```sh
python render_street.py --seed 458 --heading 7 --camera-along 116 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 52 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --output street-signs.png
python render_street.py --seed 468 --narrow --heading 8 --camera-along 115 --camera-height 1.65 --camera-pitch 0 --horizontal-fov 52 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --output narrow-street-signs.png
```

## Add stop signs at the far crossing

Pass `--stop-signs` to open the crossing and add two grounded stop signs facing the main street approaches. The [matched crossing crops](examples/corner-stop-signs.jpg) show the nearer red face and the far sign's metal back.

```bash
python render_street.py --seed 1451 --camera-sidewalk right --camera-along 116 --heading 12 --camera-height 1.65 --camera-pitch 4 --horizontal-fov 46 --sun-azimuth 165 --sun-altitude 42 --detailed-street --street-signs --curb-ramps --marked-crosswalks --street-lamps --utility-drops --stop-signs --output standard-stop-signs.png
python render_street.py --seed 1459 --narrow --camera-sidewalk right --camera-along 116 --heading 10 --camera-height 1.65 --camera-pitch 4 --horizontal-fov 46 --sun-azimuth 165 --sun-altitude 37 --detailed-street --street-signs --curb-ramps --marked-crosswalks --street-lamps --utility-drops --stop-signs --output narrow-stop-signs.png
```

## View the street from either sidewalk

The sidewalk position changes the viewpoint while the seeded street and daylight retain their world coordinates.

```sh
python render_street.py --seed 517 --heading 57 --camera-along 22 --camera-sidewalk right --camera-height 1.7 --camera-pitch 4 --horizontal-fov 67 --sun-azimuth 72 --sun-altitude 43 --detailed-street --garden-shrubs --leaf-on-trees --output right-sidewalk.png
python render_street.py --seed 529 --narrow --heading 42 --camera-along 35 --camera-sidewalk right --camera-height 1.7 --camera-pitch 4 --horizontal-fov 67 --sun-azimuth 72 --sun-altitude 43 --detailed-street --garden-shrubs --leaf-on-trees --output narrow-right-sidewalk.png
```

## Soften pavement shadows

Pass `--soft-roof-shadows` to average the geometric pavement shadow across five nearby sun directions. The [matched pavement crops](examples/soft-roof-shadows.jpg) show the softened edges on the right.

```sh
python render_street.py --seed 533 --heading 41 --sun-azimuth 72 --sun-altitude 48 --camera-height 1.7 --camera-pitch -4 --horizontal-fov 67 --detailed-street --garden-shrubs --leaf-on-trees --soft-roof-shadows --output soft-shadows.png
python render_street.py --seed 537 --narrow --heading 50 --sun-azimuth 72 --sun-altitude 63 --camera-height 1.7 --camera-pitch -4 --horizontal-fov 67 --detailed-street --garden-shrubs --leaf-on-trees --soft-roof-shadows --output narrow-soft-shadows.png
```

## Add curb ramps at the far crossing

Pass `--curb-ramps` to open the far crossing and slope four sidewalk ends down to the asphalt. The corner posts stand on level strips beside the ramps. The [matched crossing crops](examples/curb-ramps.jpg) show the ramps on the right.

```bash
python render_street.py --seed 541 --heading 20 --camera-along 116 --camera-height 1.65 --camera-pitch -6 --horizontal-fov 75 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --soft-roof-shadows --curb-ramps --output curb-ramps.png
python render_street.py --seed 547 --narrow --heading 20 --camera-along 116 --camera-height 1.65 --camera-pitch -6 --horizontal-fov 75 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --soft-roof-shadows --curb-ramps --output narrow-curb-ramps.png
```

## Weather the exposed curb stone

Pass `--curb-weathering` for a dark band at pavement level and gentle variation across the original limestone. The [matched curb crops](examples/curb-weathering.jpg) show the weathering on the right.

```bash
python render_street.py --seed 811 --heading 15 --camera-pitch -13 --camera-along 6.5 --camera-sidewalk left --horizontal-fov 67 --camera-height 1.45 --sun-azimuth 244 --sun-altitude 44 --detailed-street --curb-weathering --output standard-curb-weathering.png
python render_street.py --seed 827 --narrow --heading 13 --camera-pitch -12 --camera-along 3.5 --camera-sidewalk left --horizontal-fov 65 --camera-height 1.42 --sun-azimuth 136 --sun-altitude 38 --detailed-street --curb-weathering --output narrow-curb-weathering.png
```

## Add storm drains at the far crossing

Pass `--curb-drains` to add four rectangular grates in the asphalt beside the curbs. The slot pattern averages to a darker tone at a distance. The [matched crops](examples/curb-drains.jpg) show the grates on the right.

```bash
python render_street.py --seed 557 --heading 20 --camera-along 116 --camera-height 1.65 --camera-pitch -6 --horizontal-fov 75 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --soft-roof-shadows --curb-ramps --curb-drains --output curb-drains.png
python render_street.py --seed 563 --narrow --heading 20 --camera-along 116 --camera-height 1.65 --camera-pitch -6 --horizontal-fov 75 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --soft-roof-shadows --curb-ramps --curb-drains --output narrow-curb-drains.png
```

## Number the rowhouse doors

Pass `--door-numbers` to add small numbered plaques below the glass on the first block's doors. Odd and even numbers run along opposite sidewalks. See the [matched door crops](examples/door-numbers.jpg) for views from both sides of the street.

```bash
python render_street.py --seed 571 --heading 84 --camera-along 12 --camera-height 1.7 --camera-pitch 1 --horizontal-fov 45 --sun-azimuth 250 --sun-altitude 42 --detailed-street --door-numbers --output door-numbers.png
python render_street.py --seed 577 --narrow --heading 82 --camera-along 15 --camera-sidewalk right --camera-height 1.7 --camera-pitch 1 --horizontal-fov 45 --sun-azimuth 70 --sun-altitude 42 --detailed-street --door-numbers --output narrow-door-numbers.png
```

## Round the rowhouse downspouts

Pass `--rounded-downspouts` for round iron pipes with short wall straps at the original downspout sites. The [matched façade crops](examples/rounded-downspouts.jpg) show the pipes on the right.

```bash
python render_street.py --seed 1249 --camera-sidewalk left --camera-along 4.60 --heading -23 --camera-height 1.65 --camera-pitch 10 --horizontal-fov 78 --sun-azimuth 110 --sun-altitude 40 --detailed-street --street-lamps --utility-drops --window-boxes --window-units --glazing --rounded-downspouts --output standard-downspouts.png
python render_street.py --seed 1259 --narrow --camera-sidewalk right --camera-along 28.4 --heading -10 --camera-height 1.65 --camera-pitch 10 --horizontal-fov 78 --sun-azimuth 250 --sun-altitude 38 --detailed-street --street-lamps --utility-drops --window-boxes --window-units --glazing --rounded-downspouts --output narrow-downspouts.png
```

## Plant trees beyond the crossing

Pass `--second-block-trees` to open the far intersection and add three trees on alternating sidewalks beyond the crossing. They are bare by default and follow `--leaf-on-trees` for spring foliage. The [matched crossing crops](examples/second-block-trees.jpg) show the added trees on the right.

```bash
python render_street.py --seed 593 --heading 8 --camera-along 116 --camera-height 1.7 --camera-pitch 1 --horizontal-fov 48 --sun-azimuth 220 --sun-altitude 47 --detailed-street --marked-crosswalks --street-signs --curb-ramps --curb-drains --soft-roof-shadows --leaf-on-trees --second-block-trees --output second-block-trees.png
python render_street.py --seed 599 --narrow --heading 8 --camera-sidewalk right --camera-along 116 --camera-height 1.7 --camera-pitch 1 --horizontal-fov 48 --sun-azimuth 68 --sun-altitude 44 --detailed-street --marked-crosswalks --street-signs --curb-ramps --curb-drains --soft-roof-shadows --second-block-trees --output narrow-second-block-trees.png
```

## Continue the overhead line onto the next block

Pass `--second-block-utilities` to open the far intersection and continue the two overhead wires onto three poles on the same sidewalk. The first span clears the crossing, and the higher poles on the next block keep the wires above the tree crowns. Street lamps and service drops stay on the original poles. The [matched renders](examples/second-block-utilities.jpg) show the original line on the left and the extension on the right, with the standard street above the narrow street.

```bash
python render_street.py --seed 593 --camera-sidewalk right --sun-azimuth 220 --sun-altitude 47 --camera-along 89 --heading 12 --camera-height 1.65 --camera-pitch 5 --horizontal-fov 46 --detailed-street --glazing --second-block-trees --clustered-foliage --street-lamps --utility-drops --curb-ramps --stop-signs --market-awning --second-block-utilities --output standard-second-block-utilities.png
python render_street.py --seed 599 --narrow --camera-sidewalk left --sun-azimuth 68 --sun-altitude 44 --camera-along 89 --heading 12 --camera-height 1.65 --camera-pitch 5 --horizontal-fov 46 --detailed-street --glazing --second-block-trees --clustered-foliage --street-lamps --utility-drops --curb-ramps --stop-signs --market-awning --second-block-utilities --output narrow-second-block-utilities.png
```

## Add daylight streetlights

Pass `--street-lamps` to add the utility line with unlit fixtures on alternating poles. The [matched views](examples/street-lamps.jpg) show the pole brackets, arms and housings on the right.

```bash
python render_street.py --seed 607 --heading 34 --camera-along 4 --camera-height 1.67 --camera-pitch 7 --horizontal-fov 63 --sun-azimuth 230 --sun-altitude 48 --detailed-street --leaf-on-trees --street-lamps --output street-lamps.png
python render_street.py --seed 617 --narrow --heading 26 --camera-along -4 --camera-sidewalk right --camera-height 1.67 --camera-pitch 7 --horizontal-fov 63 --sun-azimuth 80 --sun-altitude 47 --detailed-street --leaf-on-trees --street-lamps --output narrow-street-lamps.png
```

## Connect utility poles to nearby rowhouses

Pass `--utility-drops` with `--street-utilities` or `--street-lamps` to run a few thin cables from existing poles to brick between the window rows. The [matched street crops](examples/utility-drops.jpg) show the added drops on the right.

```bash
python render_street.py --seed 1061 --camera-sidewalk right --camera-along 8 --heading 0 --camera-height 1.55 --camera-pitch 14 --horizontal-fov 82 --sun-azimuth 245 --sun-altitude 43 --detailed-street --street-lamps --entry-lanterns --utility-drops --output standard-utility-drops.png
python render_street.py --seed 1093 --narrow --camera-sidewalk left --camera-along 6 --heading 0 --camera-height 1.55 --camera-pitch 14 --horizontal-fov 82 --sun-azimuth 105 --sun-altitude 40 --detailed-street --street-lamps --entry-lanterns --utility-drops --output narrow-utility-drops.png
```

## Break spring crowns into smaller clusters

Pass `--clustered-foliage` for smaller overlapping clumps on the spring trees. The same clumps shape the pavement shadows. The [matched canopy crops](examples/clustered-foliage.jpg) show the clustered version on the right.

```bash
python render_street.py --seed 177 --heading 36 --camera-along 2 --camera-height 1.7 --camera-pitch 9 --horizontal-fov 60 --sun-azimuth 237 --sun-altitude 46 --detailed-street --leaf-on-trees --street-lamps --soft-roof-shadows --clustered-foliage --output clustered-foliage.png
python render_street.py --seed 179 --narrow --heading 28 --camera-along 2 --camera-height 1.7 --camera-pitch 9 --horizontal-fov 60 --sun-azimuth 246 --sun-altitude 42 --detailed-street --leaf-on-trees --street-lamps --soft-roof-shadows --clustered-foliage --output narrow-clustered-foliage.png
```

## Texture the larger street-tree trunks

Pass `--tree-bark` for subtle longitudinal ridges on larger trunks. The [matched trunk crops](examples/tree-bark.jpg) show the texture on the right.

```bash
python render_street.py --seed 769 --camera-sidewalk right --camera-along 14.4 --heading 10 --camera-height 1.42 --camera-pitch -6 --horizontal-fov 62 --sun-azimuth 245 --sun-altitude 43 --detailed-street --clustered-foliage --gutter-leaves --tree-bark --output tree-bark.png
python render_street.py --seed 775 --narrow --camera-along 12.4 --heading 10 --camera-height 1.42 --camera-pitch -6 --horizontal-fov 62 --sun-azimuth 80 --sun-altitude 42 --detailed-street --clustered-foliage --gutter-leaves --tree-bark --output narrow-tree-bark.png
```

## Texture the soil around street trees

Pass `--tree-pit-mulch` with a street-tree option for muted wood fragments on the original tree-pit soil. Texture fades as the pits recede. The [matched pit crops](examples/tree-pit-mulch.jpg) show the shaded soil on the right.

```bash
python render_street.py --seed 919 --heading 16 --camera-pitch -14 --camera-along 19.2 --camera-sidewalk left --horizontal-fov 73 --camera-height 1.45 --sun-azimuth 244 --sun-altitude 44 --detailed-street --leaf-on-trees --gutter-leaves --tree-pit-mulch --output standard-pit-mulch.png
python render_street.py --seed 937 --narrow --heading 15 --camera-pitch -14 --camera-along 9.1 --camera-sidewalk right --horizontal-fov 73 --camera-height 1.42 --sun-azimuth 120 --sun-altitude 40 --detailed-street --leaf-on-trees --gutter-leaves --tree-pit-mulch --output narrow-pit-mulch.png
```

## Add damp patches to the road

Pass `--damp-asphalt` for irregular patches of darker aggregate with a slight sheen at low viewing angles. The [matched road crops](examples/damp-asphalt.jpg) show the damp version on the right.

```bash
python render_street.py --seed 631 --heading 36 --camera-along 1 --camera-height 1.72 --camera-pitch -7 --horizontal-fov 68 --sun-azimuth 227 --sun-altitude 45 --detailed-street --clustered-foliage --damp-asphalt --output damp-asphalt.png
python render_street.py --seed 641 --narrow --heading 32 --camera-sidewalk right --camera-along 1 --camera-height 1.72 --camera-pitch -7 --horizontal-fov 66 --sun-azimuth 67 --sun-altitude 40 --detailed-street --clustered-foliage --damp-asphalt --output narrow-damp-asphalt.png
```

## Add grille and plate details to parked cars

Pass `--bumper-details` to park cars with a front grille and a small rear plate. The [matched front and rear crops](examples/bumper-details.jpg) show the additions on the right.

```bash
python render_street.py --seed 653 --heading 33 --camera-along 5.73 --camera-height 1.43 --camera-pitch -12 --horizontal-fov 62 --sun-azimuth 155 --sun-altitude 38 --detailed-street --damp-asphalt --bumper-details --output front-bumper.png
python render_street.py --seed 673 --narrow --heading 33 --camera-sidewalk right --camera-along 3 --camera-height 1.43 --camera-pitch -12 --horizontal-fov 62 --sun-azimuth 205 --sun-altitude 38 --detailed-street --damp-asphalt --bumper-details --output rear-bumper.png
```

## Mount lanterns beside rowhouse doors

Pass `--entry-lanterns` to place small unlit lanterns on the brick beside selected entrances. The [matched doorway crops](examples/entry-lanterns.jpg) show the mounts on flush and setback rowhouses.

```bash
python render_street.py --seed 697 --camera-sidewalk right --camera-along 3.5 --heading 74 --camera-height 1.7 --camera-pitch 0 --horizontal-fov 46 --sun-azimuth 75 --sun-altitude 43 --detailed-street --door-numbers --entry-lanterns --output entry-lanterns.png
python render_street.py --seed 719 --narrow --camera-along 8.3 --heading 76 --camera-height 1.7 --camera-pitch 0 --horizontal-fov 46 --sun-azimuth 250 --sun-altitude 42 --detailed-street --door-numbers --entry-lanterns --output setback-entry-lanterns.png
```

## Fence the front gardens

Pass `--garden-fences` to place low iron pickets on the garden walls. The rails end at each garden path. The [matched garden crops](examples/garden-fences.jpg) show the fences on the right.

```bash
python render_street.py --seed 739 --camera-sidewalk right --camera-along 6 --heading -24 --camera-height 1.6 --camera-pitch -11 --horizontal-fov 66 --sun-azimuth 250 --sun-altitude 43 --detailed-street --garden-shrubs --entry-lanterns --garden-fences --output garden-fences.png
python render_street.py --seed 733 --narrow --camera-sidewalk right --camera-along 3 --heading 64 --camera-height 1.6 --camera-pitch -7 --horizontal-fov 57 --sun-azimuth 75 --sun-altitude 42 --detailed-street --garden-shrubs --entry-lanterns --garden-fences --output narrow-garden-fences.png
```

## Reflect daylight in parked-car glass

Pass `--car-glazing` for soft sky reflections in the parked cars' windshield and side windows. The glass reflects more at grazing angles. The [matched crops](examples/car-glazing.jpg) show the reflections on the right.

```bash
python render_street.py --seed 653 --camera-along 5.73 --heading 22 --camera-height 1.49 --camera-pitch -8 --horizontal-fov 62 --sun-azimuth 155 --sun-altitude 38 --detailed-street --bumper-details --car-glazing --output car-glazing.png
python render_street.py --seed 673 --narrow --camera-sidewalk right --camera-along 3 --heading 22 --camera-height 1.49 --camera-pitch -8 --horizontal-fov 62 --sun-azimuth 205 --sun-altitude 38 --detailed-street --bumper-details --car-glazing --output narrow-car-glazing.png
```

## Fit side mirrors to the parked cars

Pass `--side-mirrors` for small body-mounted mirror housings and rearward glass. The [matched crops](examples/side-mirrors.jpg) show the housing and the glass from opposite approaches.

```bash
python render_street.py --seed 653 --camera-along 7.55 --heading 23 --camera-pitch -12 --camera-height 1.45 --horizontal-fov 65 --sun-azimuth 210 --sun-altitude 42 --detailed-street --bumper-details --car-glazing --side-mirrors --output side-mirrors.png
python render_street.py --seed 673 --narrow --camera-sidewalk right --camera-along 6.65 --heading 23 --camera-pitch -12 --camera-height 1.45 --horizontal-fov 65 --sun-azimuth 130 --sun-altitude 42 --detailed-street --bumper-details --car-glazing --side-mirrors --output narrow-side-mirrors.png
```

## Detail parked-car hubcaps

Pass `--wheel-hubs` for inset slots and muted center caps inside the original wheel hubs. The [matched wheel crops](examples/wheel-hubs.jpg) show the detailed caps on the right.

```bash
python render_street.py --seed 1031 --camera-sidewalk right --camera-along 6.4 --heading 26 --camera-height 1.38 --camera-pitch -15 --horizontal-fov 70 --sun-azimuth 115 --sun-altitude 39 --detailed-street --bumper-details --car-glazing --side-mirrors --wheel-hubs --output standard-wheel-hubs.png
python render_street.py --seed 1039 --narrow --camera-sidewalk left --camera-along 6.85 --heading 26 --camera-height 1.39 --camera-pitch -15 --horizontal-fov 70 --sun-azimuth 242 --sun-altitude 40 --detailed-street --bumper-details --car-glazing --side-mirrors --wheel-hubs --output narrow-wheel-hubs.png
```

## Weather stoop treads and risers

Pass `--stoop-weathering` for pale wear along the step noses and darker marks on the risers. The [matched stoop crops](examples/stoop-weathering.jpg) show the treatment on the right.

```bash
python render_street.py --seed 751 --camera-sidewalk right --camera-along 9.8 --heading -31 --camera-height 1.49 --camera-pitch -13 --horizontal-fov 66 --sun-azimuth 255 --sun-altitude 43 --front-gardens --garden-shrubs --garden-fences --stoop-railings --door-details --entry-lanterns --glazing --roof-shadows --sidewalk-slabs --stoop-weathering --output stoop-weathering.png
python render_street.py --seed 757 --narrow --varied-stoops --camera-along 11.9 --heading -12 --camera-height 1.49 --camera-pitch -13 --horizontal-fov 64 --sun-azimuth 65 --sun-altitude 42 --front-gardens --garden-shrubs --garden-fences --stoop-railings --door-details --entry-lanterns --glazing --roof-shadows --sidewalk-slabs --stoop-weathering --output narrow-stoop-weathering.png
```

## Scatter fallen leaves in the gutter

Pass `--gutter-leaves` for a small scatter of fallen leaves beside street trees. The [matched gutter crops](examples/gutter-leaves.jpg) show the leaves on the right.

```bash
python render_street.py --seed 769 --camera-sidewalk right --camera-along 14.4 --heading 19 --camera-height 1.31 --camera-pitch -14 --horizontal-fov 70 --sun-azimuth 245 --sun-altitude 43 --detailed-street --clustered-foliage --damp-asphalt --gutter-leaves --output gutter-leaves.png
python render_street.py --seed 775 --narrow --camera-along 12.4 --heading 19 --camera-height 1.31 --camera-pitch -14 --horizontal-fov 70 --sun-azimuth 80 --sun-altitude 42 --detailed-street --clustered-foliage --damp-asphalt --gutter-leaves --output narrow-gutter-leaves.png
```

## Add planted window boxes

Pass `--window-boxes` for occasional bracket-mounted planters beneath ground-floor windows. The [matched crops](examples/window-boxes.jpg) show the boxes below the sashes on flush and setback façades.

```bash
python render_street.py --seed 784 --camera-sidewalk right --camera-along 5.21 --heading -18 --camera-height 1.49 --camera-pitch -9 --horizontal-fov 65 --sun-azimuth 250 --sun-altitude 43 --detailed-street --garden-fences --entry-lanterns --window-boxes --output window-boxes.png
python render_street.py --seed 781 --narrow --camera-along 4.65 --heading -36 --camera-height 1.49 --camera-pitch -9 --horizontal-fov 65 --sun-azimuth 75 --sun-altitude 42 --detailed-street --garden-fences --entry-lanterns --window-boxes --output narrow-window-boxes.png
```

## Fit small air conditioners in upper windows

Pass `--window-units` for a few sill-mounted air conditioners with exterior grilles. The [matched façade crops](examples/window-units.jpg) show the units on the right.

```bash
python render_street.py --seed 1201 --camera-sidewalk left --camera-along 4.06 --heading -24 --camera-height 1.65 --camera-pitch 14 --horizontal-fov 72 --sun-azimuth 105 --sun-altitude 42 --detailed-street --street-lamps --utility-drops --window-boxes --glazing --window-units --output standard-window-units.png
python render_street.py --seed 1217 --narrow --camera-sidewalk right --camera-along 21.96 --heading -13 --camera-height 1.65 --camera-pitch 14 --horizontal-fov 72 --sun-azimuth 253 --sun-altitude 36 --detailed-street --street-lamps --utility-drops --window-boxes --glazing --window-units --output narrow-window-units.png
```

## Add a corner market

Pass `--corner-storefront` to open the far intersection and give one corner building a market storefront. The [matched views](examples/corner-storefront.jpg) show the display windows, fascia and threshold on the right.

```bash
python render_street.py --seed 812 --heading 32 --camera-along 116 --camera-height 1.65 --camera-pitch -2 --horizontal-fov 46 --sun-azimuth 215 --sun-altitude 43 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --corner-storefront --output corner-market.png
python render_street.py --seed 813 --narrow --camera-sidewalk right --heading 27 --camera-along 116 --camera-height 1.65 --camera-pitch -2 --horizontal-fov 46 --sun-azimuth 215 --sun-altitude 43 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --corner-storefront --output narrow-corner-market.png
```

## See into the corner market display windows

Pass `--market-display-glass` to open the crossing and show recessed shelves and packages through the corner market's two display windows. The shelves stay fixed as the pedestrian camera moves, so they shift behind the mullions. The [matched crops](examples/market-display-glass.jpg) show the flat and recessed treatments for the standard and narrow streets in the first two rows. The last row shows the same display from opposite sidewalks.

```bash
python render_street.py --seed 812 --camera-sidewalk left --camera-along 116 --heading 32.4 --camera-height 1.65 --camera-pitch -1.4 --horizontal-fov 40 --sun-azimuth 215 --sun-altitude 59 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --market-awning --market-display-glass --output standard-market-display.png
python render_street.py --seed 813 --narrow --camera-sidewalk right --camera-along 116 --heading 26.7 --camera-height 1.65 --camera-pitch -1.4 --horizontal-fov 40 --sun-azimuth 215 --sun-altitude 59 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --market-awning --market-display-glass --output narrow-market-display.png
python render_street.py --seed 812 --camera-sidewalk right --camera-along 116 --heading -9.6 --camera-height 1.65 --camera-pitch -1.4 --horizontal-fov 40 --sun-azimuth 215 --sun-altitude 59 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --market-awning --market-display-glass --output market-display-other-sidewalk.png
```

## Add a cloth awning over the corner market

Pass `--market-awning` to add the corner storefront and a sloped striped awning. The [matched market crops](examples/market-awning.jpg) show the awning and the fascia beneath it.

```bash
python render_street.py --seed 812 --heading 32 --camera-along 116 --camera-height 1.65 --camera-pitch -2 --horizontal-fov 46 --sun-azimuth 215 --sun-altitude 43 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --market-awning --output market-awning.png
python render_street.py --seed 813 --narrow --camera-sidewalk right --heading 27 --camera-along 116 --camera-height 1.65 --camera-pitch -2 --horizontal-fov 46 --sun-azimuth 215 --sun-altitude 43 --detailed-street --marked-crosswalks --curb-ramps --curb-drains --street-signs --second-block-trees --market-awning --output narrow-market-awning.png
```

## Park bicycles by the curb

Pass `--parked-bicycles` to add two parked bikes with small racks on the curb side of the sidewalk. The [matched views](examples/parked-bicycles.jpg) show the racks, tires, and clear paths around them.

```bash
python render_street.py --seed 829 --camera-along 38 --heading 79 --camera-height 1.5 --camera-pitch -6 --horizontal-fov 47 --sun-azimuth 255 --sun-altitude 43 --detailed-street --street-lamps --leaf-on-trees --garden-fences --parked-bicycles --output parked-bicycles.png
python render_street.py --seed 839 --narrow --camera-sidewalk right --camera-along 20 --heading 75 --camera-height 1.5 --camera-pitch -8 --horizontal-fov 47 --sun-azimuth 75 --sun-altitude 42 --detailed-street --street-lamps --leaf-on-trees --garden-fences --parked-bicycles --output narrow-parked-bicycles.png
```

## Place curbside fire hydrants

Pass `--curb-hydrants` for small painted castings on level sidewalk beside the curb. The [matched sidewalk crops](examples/curb-hydrants.jpg) show the hydrants on the right.

```bash
python render_street.py --seed 1471 --camera-sidewalk left --camera-along 31.10 --heading 9 --camera-height 1.47 --camera-pitch -13 --horizontal-fov 73 --sun-azimuth 105 --sun-altitude 41 --detailed-street --glazing --clustered-foliage --parked-bicycles --street-lamps --utility-drops --curb-ramps --curb-hydrants --output standard-curb-hydrants.png
python render_street.py --seed 1481 --narrow --camera-sidewalk right --camera-along 57.10 --heading 9 --camera-height 1.47 --camera-pitch -13 --horizontal-fov 73 --sun-azimuth 250 --sun-altitude 39 --detailed-street --glazing --clustered-foliage --parked-bicycles --street-lamps --utility-drops --curb-ramps --curb-hydrants --output narrow-curb-hydrants.png
```

## Cast bicycle shadows onto the pavement

Pass `--bicycle-shadows` to include the parked bicycles and cast shadows from their wheels, frames, and racks. The [matched pavement crops](examples/bicycle-shadows.jpg) show the shadow shapes under two daylight directions.

```bash
python render_street.py --seed 829 --camera-along 38 --heading 79 --camera-height 1.5 --camera-pitch -6 --horizontal-fov 47 --sun-azimuth 255 --sun-altitude 43 --detailed-street --street-lamps --leaf-on-trees --garden-fences --parked-bicycles --soft-roof-shadows --bicycle-shadows --output bicycle-shadows.png
python render_street.py --seed 839 --narrow --camera-sidewalk right --camera-along 20 --heading 75 --camera-height 1.5 --camera-pitch -8 --horizontal-fov 47 --sun-azimuth 75 --sun-altitude 42 --detailed-street --street-lamps --leaf-on-trees --garden-fences --parked-bicycles --soft-roof-shadows --bicycle-shadows --output narrow-bicycle-shadows.png
```

## Shade the pavement next to walls and stoops

Pass `--ground-contact` to soften the pavement tone close to masonry, stoop bases and garden walls. The [matched sidewalk crops](examples/ground-contact.jpg) show how the shade fades away from the footprints.

```bash
python render_street.py --seed 751 --camera-sidewalk right --camera-along 9.8 --heading -31 --camera-height 1.49 --camera-pitch -13 --horizontal-fov 66 --sun-azimuth 255 --sun-altitude 43 --front-gardens --garden-shrubs --garden-fences --stoop-railings --sidewalk-slabs --glazing --roof-shadows --ground-contact --output ground-contact.png
python render_street.py --seed 757 --narrow --varied-stoops --camera-along 11.9 --heading -12 --camera-height 1.49 --camera-pitch -13 --horizontal-fov 64 --sun-azimuth 65 --sun-altitude 42 --front-gardens --garden-shrubs --garden-fences --stoop-railings --sidewalk-slabs --glazing --roof-shadows --ground-contact --output narrow-ground-contact.png
```

## Filter fine asphalt at a distance

Pass `--asphalt-filtering` to average the fine road grain over each ground pixel footprint. The [matched road crops](examples/asphalt-filtering.jpg) show the filtered pavement on the right.

```bash
python render_street.py --seed 631 --heading 31 --camera-along 1 --camera-height 1.72 --camera-pitch -12 --horizontal-fov 68 --sun-azimuth 227 --sun-altitude 45 --detailed-street --damp-asphalt --asphalt-filtering --output asphalt-filtering.png
python render_street.py --seed 641 --narrow --camera-sidewalk right --heading 28 --camera-along 1 --camera-height 1.72 --camera-pitch -12 --horizontal-fov 66 --sun-azimuth 67 --sun-altitude 40 --detailed-street --damp-asphalt --asphalt-filtering --output narrow-asphalt-filtering.png
```

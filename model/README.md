model

Flux as it stands | stock A1 mini plus every fitted mod | one STL per part, world frame | local only

renders `renders/` flux | flux-detail | flux-chains | stock | stock-detail | `zones/` A-K | `*-before-after.png` clip fix | local only, community meshes

frame
- mm | +X printer left, toward the bed | +Y front | Z up | z 0 under Flux's feet: riser deck, or the table for stock | x 0 y 0 base footprint centre | same as Solder's model
- stock 347 x 305 x 365 W D H, end cap to motor box, no purge arm, spool holder or cables | official 347 x 315 x 365
- Flux whole 407.5 x 420.3 x 621.5, riser, chains and spool holder in

pose
- plate centre under the nozzle, `BED_Y` | bed rail fixed to the base | nozzle 100 mm over the plate, `NOZZLE_GAP` | chains show their run
- chains: rigid links hinged pin on pin, mount pin to mount pin | joint angles solved for the smoothest bend that lands, `articulate()`
- pins found on the meshes, `tools/pins.py` | pitch side 20.2, head 24.1, bed 16.2 | clip on every link
- every chain starts at the mount with outer lobes, ends at the one with inner lobes: side base to box, head bracket to hood, bed to base
- joint cap 40 deg, `BEND_MAX` | mesh stops only the floor side, near 54 | assemble prints joint range and end miss per chain
- cables: round tubes on each chain's pin line, out to their ports | side loom, head USB + PTFE side by side in the 9.2 mm channel, bed cable

sources | per part, with pose note and bounds: `parts.json`
| source | parts | kind |
|---|---|---|
| MakerWorld 2266460, 1:2 A1 mini, scaled x2 | base, bed, tower, x motor box, beam, rails, screen, feet, purge arm | community |
| MakerWorld 770920, A1 STEP measured on a real A1, ±0.2 mm | toolhead, one body, its front cover and dial dome off on Flux | community 1:1 |
| MakerWorld 588771 STEP | z top cap, stock only, off Flux | community 1:1 |
| MakerWorld 3287063 STEP | z top cap, unused, agrees with 588771 within 0.6 mm | community 1:1 |
| MakerWorld 452803 STEP | x beam end cap, stock | community 1:1 |
| `../jobs/x-end-cap/` 452803 cut | x beam end cap on Flux: no purge arm socket, no logo, soft corners | community 1:1 |
| MakerWorld 1769411 spool holder | arm + roller on the tower's back, root centre z 135 `HOLDER_Z` | community, stand-in for the stock holder |
| `../jobs/handle/` MakerWorld 2051485 | top handle, in the z top cap's place | community |
| `../jobs/skull-cover/` MakerWorld 1637023 | skull cover, in the toolhead cover's place | community |
| `../jobs/camera/` | front cover = MakerWorld 385794 X motor front cover, hole cover in the camera's recess | community |
| `../jobs/bed-handle/` Grove3D | bed handle top + bottom | community |
| `../jobs/cable-chain/` MakerWorld 581347 963526 899755 | side, head, bed chain: links + clips + 2 mounts each | community |
| `../jobs/drybox/src/` MakerWorld 617618 | riser platform, cross, legs, sol's print, floor arms left out | community |
| `assemble.py` `tube()` | side loom, head USB, head PTFE, bed cable, chained on Flux, hung free + filament off Flux | rebuilt |
no official A1 mini CAD exists | nothing here is official or rebuilt
1:1 per-part STEP found only for the parts above | MakerWorld and Printables searched for base, bed, box, screen, tower: replicas are covers, toys or 1:13 minis

files
- `assemble.py`/ builds every part, writes `stl/`, `parts.json`, `views.json` | placements live here, never edit an STL
- `tools/seat.py`/ pockets and clip check | `clashes 0` only proves the pockets were cut, `CUTS` in `assemble.py` holds each one's volume | every build cuts each part by the ones before it in `ORDER`, then lists pairs that share volume, exit 1 on any | toolhead is an open mesh: cut by boxes, checked by surface samples, patches under 1 mm2 can slip
- `stl/stock/`/ stock machine, pockets cut where Flux's parts seat | `stl/stock-bare/`/ same parts uncut, stock renders | `stl/stock-only/`/ off Flux: purge arm, x end cap, z top cap, toolhead cover, camera bump, free cables, filament | `stl/mods/`/ fitted mods
- `render.py`/ black-on-black tiles, style from `tools/preview.py` | close-ups `head` `xmotor` `spool` `covers` `base` `xend` `side-chain` `head-chain` `bed-chain` framed in `views.json`
- `scene.py`/ writes `Flux.blend` | collections `Stock`, `Stock/Off Flux` hidden, `Flux`
- `tools/mw3mf.py`/ Bambu 3mf loader | `items(path, scale)` | CLI
- `tools/step2parts.py`/ `<step> <out dir> [label ...]` every leaf solid to STL, 0.05 mm
- `tools/preview.py`/ render style: `camera()` `shoot()` `frame()`, shared with `../plate-render.py`
- `tools/pins.py`/ `<stl> [axis]` pin bosses and holes by a Hough vote on face normals | `lobe()` finds a turned mount's pin axis
- `ref/riser/`/ 617618 riser, `riser.py` output, riser frame | `ref/stock-community/`/ 2266460 meshes at x2 | `ref/measured/`/ 1:1 meshes from the STEPs in `src/`, solid renamed: `Bambulab_A1_Toolhead` toolhead-a1 | `Cut008` z-top-cap | `End_cap_+_logo__Solid_` x-end-cap | `z-top-cap-588771` whole STEP compound, 4 unnamed solids, build123d `export_stl` 0.05 mm, unturned
- `src/`/ downloads + `SHA256SUMS` | `src/printables-685475/` crude toy, unused

regenerate
```sh
cd ~/Projects/Devices/flux/model
~/Projects/Assets/draw/.venv/bin/python -I assemble.py
B=/Applications/Blender.app/Contents/MacOS/Blender
V=front,back,left,right,top,iso,iso-rear,iso-left,head,xmotor,spool,covers,base,xend
$B -b --factory-startup -P render.py -- /tmp/tiles flux stl/stock stl/mods --views $V,side-chain,head-chain,bed-chain --px 900
$B -b --factory-startup -P render.py -- /tmp/tiles stock stl/stock-bare stl/stock-only --views $V --px 900
$B -b --factory-startup -P render.py -- /tmp/zones flux stl/stock stl/mods --views zones --px 1000
$B -b --factory-startup -P scene.py
```
sheets: `montage` six sides 3x2, the rest 4x2, flux chains 3x1, `renders/zones/` one 4x2 sheet per zone A-K, tile code names a fault, then `magick <sheet> -colors 96 -strip PNG8:<sheet>`
run from a folder with no stray `.py`

revisions | not in the model | a part enters `assemble.py` only once it is printed and on Flux, then its line goes
| part | file | goes on | state |
|---|---|---|---|
| top handle | `../jobs/handle/handle.stl` 2051485 | tower top, first | printing |
| tube coupler | `../jobs/inlet/src/coupler-2155121.stl` | slides into the top handle, stock spool arm bolts on top | printing |
| usb foot + latch | `../jobs/usb-foot/out/` | toolhead USB-C housing, takes the head chain's end | printing, fit unproven |
| single tube toolhead inlet | none yet | in place of the 4 port hub | part not picked |
| inlet box | `../jobs/inlet/flux-inlet-box*.gcode.3mf` | top handle, round the inlet | sliced, stock connector to measure |
| dry box, 1 spool | `../jobs/drybox-single/` | under the riser, floor arms out | sliced |
| dry box, 3 spools | `../jobs/drybox/` | riser legs | design only |

guesses | none measured on Flux
- every placement read off the community mesh and photos
- base outline 202 x 305, notches 45 wide, front 55 deep, back 22 deep, feet on (±85, ±137): bottom-plate photos scaled to 202 wide, agree within ±3 mm | mesh foot pockets sit at (±80, ±131.5), photo puts the pads nearer the corners
- screen on the base pod pocket's floor, 36.9 deg read off the base mesh
- camera front cover centred on the x motor box front, 1 mm proud | hole cover flush with the box's lower inner corner, 0.2 mm proud
- head chain arch: joint angles traced from sol's front photo, `ARCH` | smallest smooth change that lands on the mounts
- toolhead: nozzle on the community nozzle's X and Z, carriage back seated on the beam front | A1 and A1 mini share the module
- motor box, beam and rails 45 mm outboard of the tower, `BOX_X`, from sol's top photo | end cap to box lands on the official 347
- z top cap top held at the community cap's, keeps 365 tall | x end cap 2 mm past the beam end
- spool holder arm level, out to the rear and outboard | height from the two screw holes in the maker's rear photo
- top handle plate on the tower rim, loop toward the bed | the tower mesh's centre tongue and rail top end run into it
- tower in the middle of the base's 50.4 mm socket, `TOWER` | gantry, chains and spool holder follow it
- z carriage cut to the tower and rail outline over its whole height, clears both at any Z | the community slab's boss ran 12 mm into the tower
- z carriage pocket around the rail, `CARRIAGE_POCKET` | top handle's tab drops into it at full Z, every build checks that | pocket seen in sol's photo, sizes guessed
- gantry depth: nozzle 113.5 in front of the tower face, 31 in front of the base centre | the base's end stops allow the bed about ±95, 180 travel needs the nozzle within 5 of centre | likely 23 to 31 too deep, measure tower face to nozzle tip on Flux
- beam 22 mm deep, sized by the 1:1 end cap's opening, not measured
- bed handle ears 8 mm over the plate's front tab, threaded posts down, squared to the plate by `HANDLE_SKEW` | flush with the plate's tower side, sol's photos
- skull cover flat back on the toolhead body front, `COVER_SEAT` | no gap on the flat face, corner clips cut into the toolhead by boxes set off the cover
- chain mounts posed by `mount()`: print directions onto world X Y, then a seat read off sol's photos and the maker's step shots, `../jobs/cable-chain/*-assembly.jpg`
- head chain bracket runs into the cutter lever's finger end: the real lever is hollow there, the community mesh solid
- head chain plane turned 13 deg, its two end pins sit at different Y
- side chain S-bends to take up its slack at this gantry height | link counts sol's: side 12, head 16 + 1 short, bed 17 (`bed-chain-17` job) | short head link `3-3` 16.2 pitch, first at the x motor box | head chain loop shape solved, arch matches sol's photo
- riser: `ref/riser/` from `../jobs/drybox/tools/riser.py` | feet on the platform deck, z 129 of the riser, so riser z -129..6.4 | deck read off the mesh | centred on the base, long side Y | its rim lips cut 2.8 mm into the base edge, inside the base outline's ±3 mm
- cable diameters, the PTFE inlet on the x motor side, port spots on the community datums
- stock cables: sag and rise read off 2051485 photos | filament from the roller hub, spool not modelled

not modelled
- not printer mods: cutter handle, cutter grips, OOTP lens
- on Flux, no mesh found: black top cover on the toolhead, black pad on the motor box top
- not fitted on Flux: scraper `retainer.stl` + M3 nut

licence
downloaded meshes BY-NC or MakerWorld exclusive | local only, never published

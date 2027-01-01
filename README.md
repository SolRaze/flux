flux

A1 mini | LAN-only | firmware 01.04, no Authorization Control | driven from OrcaSlicer on the Mac

device
- model N1 A1 mini | serial in pass entry `Flux` field `sn:` | IP `5.0.0.11`, modem DHCP reservation by MAC `68:ee:8f:48:fe:5c`
- firmware `01.04.00.00` | esp32 `01.11.33.52` | mc `00.00.29.76` | th `00.00.07.72` | nozzle 0.4 stainless | no AMS
- toolhead USB-C cable fault, repaired | calibration passed
- name `Flux`, set over MQTT `{"update":{"name":"Flux"}}`

ports
8883 MQTT over TLS, user `bblp`, password = access code | 990 FTPS | 6000 camera, closed while unplugged | 2021/udp discovery broadcast every 10 s

scripts
- `mqtt.py`/ status push, raw G-code, raw request | `python mqtt.py`, code + serial from `FLUX_CODE` `FLUX_SN`, else pass entry `Flux` line 1 + field `sn:` | `FLUX_GCODE=M115` | `FLUX_RAW='<json>'`
- `watch.py`/ knave ARP capture of Flux traffic, restores on exit | `scp` to knave, `sudo python3 watch.py 300` | not published
- `probe.py`/ spoofed-source ping, positive control for `watch.py` | failed its own test, no proof yet | not published
- `flux.sh`/ `slice <model> [process.json] [filament.json]` writes `<name>.gcode.3mf` in cwd | `send <X.gcode.3mf>` runs `spool.py`, then upload + start through the knave shim, `FLUX_SHIM` overrides `http://5.0.0.100:7126`, no confirm | vibration check, flow cali, AMS, timelapse off, bed leveling on | replies `success` even when a paused job blocks the start, read `gcode_state` and `subtask_name` after
- `upload.py`/ `<X.gcode.3mf>...` upload only, never starts a print | FTPS straight to Flux, works with knave down | checks each size after | no file lists the card
- `gcheck.py`/ `<X.gcode.3mf>...` no-purge and slow-motion check | fails on X below -6, filament change, travel over 200 mm/s or 2000 mm/s2, outside 180 mm | normal jobs fail it by design
- `flatten.py`/ `kind name out [overlay]` fetches upstream BBL json, flattens `inherits`, overlays a local preset | Orca CLI cannot read packed `.opc` system presets
- toolpath texture scripts `paths.py` `imgfill.py` `zwave.py` `forms.py` `outlines.py`/ `~/Projects/Code/toolpath`, shared with Solder, not published
- `FLUX_DUMP=1 mqtt.py`/ full `push_status` json
- `fluxlog.py`/ klippy-style log, polls the shim's `/server/flux/raw`, never MQTT | state, stage, layer timing, HMS, errors, stats every 60 s | job end pulls `.gcode.3mf`, cache `.bbl`, `job.json` into `archive/<name>/<sha12>/` | env `FLUX_SHIM` `BAMBU_HOST` `BAMBU_ACCESS_CODE`
- `spool.py`/ grams left on the loaded roll | reads the log and archive on knave, extrusion from the gcode, failed jobs up to the layer reached | writes `Left g` `As of` in `~/Projects/filament.md` | `spool.py <grams>` sets a weighed roll | `--since "<date> <time>"` lists only | `--test`
- `grab.py`/ one camera JPEG from port 6000 | `python3 grab.py out.jpg`, code as `mqtt.py` | camera unplugged, works only when refitted
- `resume.py`/ `<X.gcode.3mf> <layer> <out> [dz] [nozzle] [bed]` restarts a job at `M73 L<layer>` on the part still on the plate | no homing, no leveling, 15 mm purge at X20 Y20, dz added to every Z | trusts the XY and Z the stopped job left, paper-check the top and XY before send
- `plate-explode.py`/ `<X.3mf> <dir>` one OBJ per plate item + `items.json` names and bboxes
- `plate-render.py`/ Blender top view of that dir in the model preview style, `model/tools/preview.py` | `Blender -b --factory-startup -P plate-render.py -- <dir> <out> <tag>`, writes `<tag>--top.png`
- `plate-label.py`/ `<items.json> <top.png> <out.png> '<json name: [maker count, note]>'` letters every part, legend below | `?` marks parts outside the maker list
- `plate-add.py`/ `<in.3mf> <out.3mf> <objectid>:<x>,<y>...` copies objects to plate positions, layout kept for `FLUX_ARRANGE=0`

slicer
- Orca preset `~/Library/Application Support/OrcaSlicer/user/default/machine/Flux.json` + `Flux.info`
- inherits `Bambu Lab A1 mini 0.4 nozzle` | base_id `GM020`
- start G-code vibration check off: `M970.3`, `M974`, `M970`, `M974` commented | `M975 S1` kept
- always off: timelapse | camera recording | purge | vibration check | flow calibration | printer sounds | stays off unless sol asks
  - printer side, over MQTT: `ipcam_record_set` disable | `print_option` `sound_enable` false | check `FLUX_DUMP=1 mqtt.py`: `ipcam_record` and `timelapse` disable, `home_flag` bit 17 = 0
  - slicer side: no timelapse photos or tunes in start/end gcode of `m*.json` and GUI `Flux` | Orca send dialog flow calibration and timelapse off
  - kept: bed level, nozzle wipe, two front priming lines, plate check, runout, tangle and clog detection, step loss recovery
  - plate check `buildplate_marker_detector` probes with the toolhead sensor, no camera needed | leave on
  - camera: off for good, sol's call | live view on 6000 has no known MQTT off switch, camera unplugged, `ipcam_dev` 0 | XY checks by eye | plate clear = ask sol
- full calibration shakes the printer, only when sol asks | screen, or `FLUX_RAW='{"print":{"command":"calibration","sequence_id":"5","option":14}}' python3 mqtt.py` | 2 bed level + 4 vibration + 8 motor noise
- GUI `Flux` start, end and timelapse gcode = `slicer/m.json`, X Y capped 300 mm/s 3000 mm/s2 | purge version in `slicer/m-purge.json`
- downloaded project brings the stock printer, vibration check and purge moves back | pick geometry only, or reselect `Flux`
- `slicer/`/ flattened CLI presets | `m.json` Flux + Textured PEI
- `slicer/m.json` has no purge, the default, saves filament | no filament change, flow calibration or X-13.5 moves | rear brush and steel wipe kept, primes twice at front edge, Y-4 then Y-2.5 | capped 300 mm/s 3000 mm/s2 | single colour, external spool only
- `slicer/m-slow.json`/ same, capped 200 mm/s 2000 mm/s2 | `FLUX_M=$PWD/slicer/m-slow.json ./flux.sh slice ...`
- `slicer/m-purge.json`/ purge start, end and timelapse gcode, uncapped | only for multicolour, needs the purge arm | to use: copy over `m.json`, same three gcode keys into GUI `Flux`
- `slicer/*-overlay.json`/ local diffs `flatten.py` lays over upstream
- upstream main A1 mini resolves to X1 end/timelapse/filament-change gcode, `Y265` `Z250` past the 180 mm axes | `m.json` carries those three from a GUI-sliced job's `Metadata/project_settings.config` | re-flattening loses them, grep `Y265` before any send
- CLI `--export-3mf` takes a bare name, joined to `--outputdir` | Orca cwd is not the shell cwd, pass `--outputdir "$PWD"`
- GUI presets `user/default` | `Numakers PETG-HS Black @Flux` 230/65 fan 40-70 + `0.16mm PETG Clean @Flux` all walls 120 mm/s, even sheen | `Numakers PETG Translucent @Flux` 240/70 fan 20-40 flow 1.04 max vol 10 + `0.20mm PETG Clear @Flux` 6 walls, 5 top/bottom, 100% concentric, outer 40, scarf seam
- no PETG-CF on Flux, fitted nozzle is stainless | CF prints on Solder, `PETG-CF @Solder`
- CLI twins `slicer/f-num.json` `pclean.json` `pclean100.json` | `f-numtl.json` `pclear.json` | overlays `*-overlay.json`
- `slicer/pclear-spiral.json`/ `pclear` with archimedeanchords on all four fill patterns, 2 walls | no concentric seam line | `pclear-spiral-noarc.json` same, top only, arc fitting off, for `zwave.py` in `~/Projects/Code/toolpath`
- `slicer/pclear-sup.json`/ `pclear` + tree(auto) supports, outer brim 8 mm | load after `m.json`

model
- `model/`/ whole-printer model, stock A1 mini + fitted mods, STL per part, renders, `Flux.blend` | code here, meshes + renders local only | `model/README.md`

jobs
- `jobs/`/ one folder per print job, log in `jobs/README.md` | downloaded meshes, local only, not published

knave
- `/srv/flux/` | `compose.yml` project `flux` | `.env` mode 600 holds host, access code, serial | restart unless-stopped
- `flux-shim`/ bambu-moonraker-shim, the printer's only MQTT session | Fluidd `https://flux.knave` NPM host 22, `http://5.0.0.100:8095` | Moonraker API `:7126` | ports LAN only, tailnet through `flux.knave` | no login
- shim source `/srv/flux/shim`, upstream `justinh-rahb/bambu-moonraker-shim` `06d922d` + local commits | vibration check default off | `/server/flux/raw` merged `push_status` + firmware modules | TLS on FTPS data, Flux drops plain data channels
- shim OctoPrint API `/api/version` `/api/files/local` | Orca `Flux` preset: `bbl_use_printhost` 1, host type OctoPrint, `http://5.0.0.100:7126` | Upload and Print starts with `flux.sh send` defaults
- shim Fluidd theme `/srv/flux/fluidd-theme` mounted ro, served as `config/.fluidd-theme/` | `custom.css` copy of solder's | logo `flux.svg`, F as an extruded bead, spare `flux-emblem.svg` field lines in a ring | sources `~/Projects/Assets/icons/fluidd/` | UI settings in shim sqlite, namespace `fluidd` | accent `#F2F2F4`, the white A1 mini
- Fluidd build is solder's `/srv/klipper/fluidd-www` mounted ro, one version for both | shim answers websocket `access.oneshot_token`, Fluidd loads `custom.css` itself
- `flux-log`/ `fluxlog.py` in the shim image | log `/srv/flux/log/flux.log` | archive `/srv/flux/log/archive/`
- update the log: `scp fluxlog.py knave:/srv/flux/ && ssh knave 'cd /srv/flux && docker compose restart log'`
- rebuild the shim: `cd /srv/flux/shim && docker build -t flux-shim:<sha> .` | bump both `image:` lines | `docker compose up -d`
- `mqtt.py` opens its own short MQTT session | keep it to one-off reads and commands

firmware
- 01.04.00.00 runs here | no Developer Mode menu, none needed | MQTT and FTPS with access code
- offline downgrade 01.09.00.00 to 01.04.00.00 accepted | zip on SD root, Settings > Firmware on the screen
- 01.04 lacks the 01.09 power-loss recovery hang fix | 01.08.01, 01.09 external-spool fixes | 01.08 tangle-detection fix | later security fixes
- back up: offline 01.08.01.00 first, then 01.09 | garbled screen text after 01.04 to 01.08.01, rerun the update
- packages encrypted and signed per part | no patching, no mixing versions
- 01.05.00.00 adds Authorization Control | Developer Mode in LAN mode turns it off
- 01.08.00.00 checks nozzle size and hardness before a print | G-code prints default to external spool
- 01.09.00.00 blocks calibration during a print | local queue removed
- offline upgrade above 01.08.01.00 needs 01.08.01.00 first
- no Klipper or open firmware for the A1 mini | Klipper would need a full electronics swap and loses ABL, flow cali, clump detection | BIQU Panda Cyborg is P1P/P1S only

license mit

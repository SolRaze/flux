#!/bin/sh
# flux.sh slice <model> [process.json] [filament.json] | flux.sh send <X.gcode.3mf>
# send reads FLUX_CODE, else line 1 of pass entry Flux; prints start on Flux at once, no confirm.
# FLUX_ARRANGE=0 keeps the layout of a project 3mf.
# FLUX_M=slicer/m-slow.json 200 mm/s 2000 mm/s2 | slicer/m-purge.json only with a working purge arm.
set -eu
D=$(cd "$(dirname "$0")" && pwd)
case "$1" in
slice)
  m=$2; p=${3:-$D/slicer/pclean.json}; f=${4:-$D/slicer/f-num.json}; n=$(basename "${m%.*}")
  /Applications/OrcaSlicer.app/Contents/MacOS/OrcaSlicer --datadir "$HOME/Library/Application Support/OrcaSlicer" \
    --slice 0 --arrange "${FLUX_ARRANGE:-1}" --orient 0 --ensure-on-bed \
    --load-settings "${FLUX_M:-$D/slicer/m.json};$p" --load-filaments "$f" \
    --outputdir "$PWD" --export-3mf "$n.gcode.3mf" "$m" ;;
send)
  f=$(basename "$2")
  : "${FLUX_CODE:=$(pass show Flux | head -1)}"; export FLUX_CODE
  printf 'user = "bblp:%s"\n' "$FLUX_CODE" | curl -K - --ssl-reqd -k -T "$2" "ftps://5.0.0.11:990/$f"
  FLUX_RAW=$(printf '{"print":{"command":"project_file","sequence_id":"3","param":"Metadata/plate_1.gcode","url":"file:///sdcard/%s","subtask_name":"%s","md5":"","use_ams":false,"vibration_cali":false,"bed_leveling":true,"flow_cali":false,"timelapse":false,"layer_inspect":false}}' "$f" "${f%.gcode.3mf}") \
    python3 "$D/mqtt.py"
  # job history, the printer's own logger/ is encrypted: date, file, printer | process | filament
  unzip -p "$2" Metadata/project_settings.config | python3 -c 'import sys,json,time;d=json.load(sys.stdin);print(time.strftime("%Y-%m-%d %H:%M"),sys.argv[1],d.get("printer_settings_id"),d.get("print_settings_id"),",".join(d.get("filament_settings_id",[])),sep="\t")' "$f" >> "$D/jobs/sent.tsv" ;;
*) echo "usage: flux.sh slice <model> [process.json] [filament.json] | send <X.gcode.3mf>" >&2; exit 2 ;;
esac

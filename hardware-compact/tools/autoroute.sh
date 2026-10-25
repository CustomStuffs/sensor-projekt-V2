#!/usr/bin/env bash
# Full routing run: hand-routed MAINS/NODE_A -> Freerouting -> pours -> DRC.
# Run from the repo root:  hardware-compact/tools/autoroute.sh
# Java 25 + Freerouting 2.4.1 are cached in ~/.cache/sensor-hub-tools (not system-wide).
set -euo pipefail
C="${XDG_CACHE_HOME:-$HOME/.cache}/sensor-hub-tools"; W="$(mktemp -d)"; mkdir -p "$C"
if ! ls "$C"/jdk-25*/bin/java >/dev/null 2>&1; then
  curl -sL "https://api.adoptium.net/v3/binary/latest/25/ga/linux/x64/jre/hotspot/normal/eclipse" | tar xz -C "$C"
fi
[ -f "$C/freerouting-2.4.1.jar" ] || curl -sL -o "$C/freerouting-2.4.1.jar" \
  https://github.com/freerouting/freerouting/releases/download/v2.4.1/freerouting-2.4.1.jar
JAVA=$(ls "$C"/jdk-25*/bin/java | head -1)
T=hardware-compact/tools
step() {  # run a route_pcb.py stage; on failure show the error and stop
  python3 $T/route_pcb.py "$1" "$W/board.dsn" "$W/board.ses" > "$W/$1.log" 2>&1 \
    || { grep -v "PROPERTY_ENUM\|memory leak" "$W/$1.log" | tail -8; echo "route_pcb.py $1 failed (exit $?)"; exit 1; }
  grep -E "done|import|removed" "$W/$1.log"
}
B=hardware-compact/kicad/sensor_hub.kicad_pcb
SES_REF=hardware-compact/kicad/sensor_hub_routed.ses
unrouted() {  # DRC error count of unconnected items on the current board
  kicad-cli pcb drc --format json --severity-error -o "$W/drc.json" $B >/dev/null 2>&1 || true
  python3 -c "import json,sys; print(sum(len(v.get('items',[]))>0 for v in json.load(open(sys.argv[1])).get('unconnected_items',[])))" "$W/drc.json"
}
finish() {
  step post
  kicad-cli pcb drc --format json --severity-error -o "$W/drc.json" $B >/dev/null 2>&1 || true
  python3 $T/route_pcb.py fixclear "$W/drc.json" x 2>&1 | grep -E "fixclear|Error|Trace" || true
}
# Freerouting is deterministic per input, but on this dense board the result swings with the
# pass count and with the order of the footprints in the file (a place_pcb.py rerun changes
# it): try a few pass counts and keep the first run that leaves nothing unconnected.
OPEN=1
for MP in ${FR_PASSES:-100 120 80 150 60}; do
  step pre
  "$JAVA" -Djava.awt.headless=true -jar "$C/freerouting-2.4.1.jar" -de "$W/board.dsn" -do "$W/board.ses" \
    -mp $MP -mt 4 --gui.enabled=false > "$W/freerouting.log" 2>&1
  finish
  OPEN=$(unrouted); echo "Freerouting -mp $MP: $OPEN unconnected item(s)"
  [ "$OPEN" = 0 ] && break
done
# Fallback: the reviewed, DRC-clean session checked in next to the board (same hand-routed
# nets). Only valid for the current placement; NO_SES_FALLBACK=1 after moving parts.
if [ "$OPEN" != 0 ] && [ -f $SES_REF ] && [ "${NO_SES_FALLBACK:-0}" != 1 ]; then
  echo "using $SES_REF"
  step pre; cp $SES_REF "$W/board.ses"; finish
  echo "with $SES_REF: $(unrouted) unconnected item(s)"
fi
kicad-cli pcb drc --severity-error --severity-warning -o "$W/drc.rpt" $B >/dev/null 2>&1 || true
grep -oE "^\[[a-z_]+\]" "$W/drc.rpt" | sort | uniq -c | sort -rn
echo "logs + DRC report: $W"

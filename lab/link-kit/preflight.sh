#!/bin/bash
# NALP link preflight. Read-only: it changes nothing. Exit 0 = the machine side is ready for a session.
# It cannot check that the room is clear. That is the operator's call.
set -u
KIT="$(cd "$(dirname "$0")" && pwd)"
fail=0
ok(){ printf 'ok    %s\n' "$*"; }
bad(){ printf 'FAIL  %s\n' "$*"; fail=1; }
sum(){ shasum -a 256 "$1" 2>/dev/null | cut -c1-64; }
load=$(sysctl -n vm.loadavg | awk '{print $2}')
if awk -v l="$load" 'BEGIN{exit !(l<40)}'; then ok "local load1 $load"; else bad "local load1 $load (need under 40; audio input overflows under load and the run is invalid)"; fi
vol=$(osascript -e 'output volume of (get volume settings)')
if [ "$vol" = "13" ]; then ok "local volume 13"; else bad "local volume $vol (must be 13; do not change it yourself, ask the operator)"; fi
for f in echo30A.py batch44.py conv.py nmn.py nalp_hello.py; do
  if [ -n "$(sum "$KIT/$f")" ] && [ "$(sum "$KIT/$f")" = "$(sum "/private/tmp/nalp30-ctrl/$f")" ]; then ok "local $f pinned"; else bad "/private/tmp/nalp30-ctrl/$f missing or changed (run restore.sh)"; fi
done
if [ -x /private/tmp/echo22A.nalp23/env/bin/python ]; then ok "local python env"; else bad "local python env /private/tmp/echo22A.nalp23/env missing (see README, Rebuild)"; fi
r=$(ssh -o BatchMode=yes -o ConnectTimeout=10 gsd 'osascript -e "output volume of (get volume settings)"; shasum -a 256 /private/tmp/nalp23-ctrl/batch44.py | cut -c1-64; shasum -a 256 /private/tmp/nalp23-ctrl/echo30B.py | cut -c1-64; test -d "/private/tmp/nalp22-28ab7ohc/NALP Mic Probe.app" && echo app; test -d /private/tmp/echo21B.xO9bz1rm/env && echo env' 2>&1)
if [ $? -gt 1 ] && [ -z "$r" ]; then bad "ssh gsd failed (is Tailscale up on both Macs?)"; fi
set -- $r
if [ "${1:-}" = "13" ]; then ok "peer volume 13"; else bad "peer volume ${1:-unreadable} (must be 13)"; fi
if [ "${2:-}" = "$(sum "$KIT/batch44.py")" ]; then ok "peer batch44.py pinned"; else bad "peer batch44.py missing or changed (run restore.sh)"; fi
if [ "${3:-}" = "$(sum "$KIT/echo30B.py")" ]; then ok "peer echo30B.py pinned"; else bad "peer echo30B.py missing or changed (run restore.sh)"; fi
case " $r " in *app*) ok "peer frozen app";; *) bad "peer frozen app missing (peer side must rebuild it; do not do it from here)";; esac
case " $r " in *env*) ok "peer python env";; *) bad "peer python env missing";; esac
if [ $fail = 0 ]; then echo "READY (room-clear is still the operator's call)"; else echo "NOT READY"; fi
exit $fail

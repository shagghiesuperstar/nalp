#!/bin/bash
# Put the pinned control files back where the harness expects them. Never overwrites a file that differs.
set -eu
KIT="$(cd "$(dirname "$0")" && pwd)"
mkdir -p /private/tmp/nalp30-ctrl
for f in echo30A.py echo30B.py batch44.py conv.py nmn.py nalp_hello.py; do
  if [ ! -e "/private/tmp/nalp30-ctrl/$f" ]; then cp "$KIT/$f" "/private/tmp/nalp30-ctrl/$f"; echo "restored local $f"; fi
  [ "$(shasum -a 256 "$KIT/$f" | cut -c1-64)" = "$(shasum -a 256 "/private/tmp/nalp30-ctrl/$f" | cut -c1-64)" ] || { echo "STOP: local $f differs from the kit; not touching it"; exit 1; }
done
for f in echo30B.py batch44.py conv.py nmn.py nalp_hello.py; do
  if ! ssh -o BatchMode=yes -o ConnectTimeout=10 gsd "test -e /private/tmp/nalp23-ctrl/$f"; then scp -o BatchMode=yes "$KIT/$f" "gsd:/private/tmp/nalp23-ctrl/$f"; echo "restored peer $f"; fi
done
echo done

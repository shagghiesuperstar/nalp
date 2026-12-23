"""Frozen app bootstrap: run only a validated, pinned NALP B command file."""
import faulthandler
import hashlib
import json
import re
import runpy
import sys
from pathlib import Path

EXPECTED_BATCH = "82ad6d90217eb73e0c2ad547918423df5fc1dc4a975c14706262502a36d410a3"
PACKAGES = Path("/private/tmp/echo21B.xO9bz1rm/env/lib/python3.13/site-packages")
command_path = Path("/private/tmp/nalp23-ctrl/command.json")
command = json.loads(command_path.read_text())
batch = Path(command["batch"]).resolve()
action = command["action"]
peer = command.get("peer")
assert batch.parent.parent == Path("/private/tmp") and batch.name == "batch.py"
assert batch.is_file() and hashlib.sha256(batch.read_bytes()).hexdigest() == EXPECTED_BATCH
assert PACKAGES.is_dir(), "original experiment packages missing"
assert not command_path.is_symlink() and command_path.stat().st_mode & 0o077 == 0
if action == "ready":
    args = ["ready"]
else:
    assert action == "run" and re.fullmatch(r"A-[0-9]{10}-[0-9a-f]{12}", peer or "")
    args = ["run", peer]
# This exact one-shot command is explicit inside the frozen app context.
sys.argv = [str(batch), *args]
faulthandler.dump_traceback_later(700, exit=True)
sys.path.insert(0, str(PACKAGES))
try:
    runpy.run_path(str(batch), run_name="__main__")
finally:
    faulthandler.cancel_dump_traceback_later()

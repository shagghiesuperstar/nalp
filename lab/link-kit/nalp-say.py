"""Run one NALP 3.0 link session between Scooby (Mac A) and GSD (Mac B). Both sides send in the same session.

usage: nalp-say.py LABEL A_MSGS B_MSGS      fixed messages, decided before the session
       nalp-say.py LABEL conv [HEX,HEX..]   live conversation: the conv.py agents on both Macs take turns on air.
                                            With messages: hello, each message as one turn, the peer's reply to each,
                                            then a close. Without: the M6 test script (20 turns, a macro, a repair).
                                            The session ends by itself when both sides have closed.
  A_MSGS, B_MSGS   comma-separated hex messages, or "-" for nothing to send
  B_MSGS = "@"     send what the GSD agent queued in its own file on GSD:
                   ~/.hermes/nalp-link/from-gsd/outbox.txt  (one hex message per line, "#" lines ignored)
                   The same outbox content is never sent twice; GSD replaces the file to queue more.
Writes runs/nalp44-A-LABEL.json and runs/nalp44-B-LABEL.json. "inbox" = messages received over the air.
Read them with: nalp-read.py LABEL"""
import hashlib, os, re, shlex, subprocess, sys
from pathlib import Path
LABEL = sys.argv[1]
assert re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", LABEL), "label: lower-case letters, digits, dashes"
BATCH = "batch44.py"
RUNS = Path(__file__).resolve().parent / "runs"
RUNS.mkdir(exist_ok=True)
assert not (RUNS / f"nalp44-A-{LABEL}.json").exists(), "label already used; pick a new one"

def peer_outbox():
    path = os.environ.get("NALP_PEER_OUTBOX", ".hermes/nalp-link/from-gsd/outbox.txt")
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "gsd", "cat -- " + shlex.quote(path)],
                       capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        print("peer outbox: none (" + r.stderr.strip()[:80] + ")", flush=True)
        return []
    seen = RUNS / "peer-outbox-last.sha256"
    digest = hashlib.sha256(r.stdout.encode()).hexdigest()
    if seen.exists() and seen.read_text().strip() == digest:
        print("peer outbox: unchanged since the last session, not resent", flush=True)
        return []
    msgs = [x.strip().lower() for x in r.stdout.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    for x in msgs:
        assert re.fullmatch(r"(?:[0-9a-f]{2})+", x), "peer outbox has a line that is not hex; nothing sent"
    seen.write_text(digest + "\n")
    print(f"peer outbox: {len(msgs)} message(s)", flush=True)
    return msgs

def parse(arg):
    return [] if arg == "-" else [x.lower() for x in arg.split(",")]
CONV = None
if sys.argv[2] == "conv":
    CONV = {"script": "turns", "initiator": "A", "turns": parse(sys.argv[3])} if len(sys.argv) > 3 else {"script": "m6", "initiator": "A"}
OUT = {"A": [], "B": []} if CONV else {"A": parse(sys.argv[2]), "B": peer_outbox() if sys.argv[3] == "@" else parse(sys.argv[3])}
for side in OUT.values():
    for x in side: assert re.fullmatch(r"(?:[0-9a-f]{2})+", x), "messages are hex, at least one byte"
assert CONV or OUT["A"] or OUT["B"], "nothing to send"
NCH = {k: sum(-(-len(bytes.fromhex(x))//15) for x in v) for k, v in OUT.items()}
SLOTS = 200 if CONV else max(16, 2*max(NCH.values()) + 12)      # a conversation ends itself; 200 is only the ceiling
assert SLOTS <= 260, "too much for one session: at most 124 chunks (1860 bytes) per side"
print(f"session {LABEL}: {SLOTS} slots, {SLOTS*2} s on air, chunks A {NCH['A']} B {NCH['B']}", flush=True)
import concurrent.futures
import json
import re
import hashlib
import subprocess
import time
from pathlib import Path

APY = "/private/tmp/echo22A.nalp23/env/bin/python"
CTRL_A = "/private/tmp/nalp30-ctrl"
CTRL_B = "/private/tmp/nalp23-ctrl"
APP = "/private/tmp/nalp22-28ab7ohc/NALP Mic Probe.app"
BOOTSTRAP = CTRL_B + "/" + BATCH.replace("batch", "bootstrap")
COMMAND = CTRL_B + "/command.json"
KIT = Path(__file__).resolve().parent
SCRATCH = KIT / "runs"
SCRATCH.mkdir(exist_ok=True)

def sh(args, timeout=60):
    return subprocess.run(args, text=True, capture_output=True, timeout=timeout)

def remote(cmd, timeout=60):
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "gsd", cmd],
                          text=True, capture_output=True, timeout=timeout)

def token(text, role):
    m = re.findall(r"\b" + role + r"-[0-9]{10}-[0-9a-f]{12}\b", text)
    assert len(set(m)) == 1, (role, text[-1500:])
    return m[0]

def keep(text):
    m = re.search(r"(?m)^KEEP LOCAL: (/private/tmp/nalp2[0-9]-[A-Za-z0-9_]+)$", text)
    assert m, text[-800:]
    return m.group(1)

t0 = time.time()
ts = time.strftime("%H%M%S")

# B setup through the frozen app
bout = f"{CTRL_B}/b32-setup-{ts}.jsonl"
berr = f"{CTRL_B}/b32-setup-{ts}.err"
r = remote(f'open --wait-apps --stdout {bout} --stderr {berr} "{APP}" --args -I {CTRL_B}/{BATCH} setup', 90)
print("B setup rc", r.returncode, r.stderr[:300], flush=True)
bs = remote(f'cat {bout}', 20).stdout
print(bs, flush=True)
b_dir = keep(bs)
b_tok = token(bs, "B")

# A setup
r = sh([APY, "-I", CTRL_A + "/" + BATCH, "setup"], 40)
print("A setup:", r.stdout, r.stderr[:300], flush=True)
a_dir = keep(r.stdout)
a_tok = token(r.stdout, "A")
print("A_DIR", a_dir, "B_DIR", b_dir, flush=True)

# B command json (0600) + bootstrap upload
payload = json.dumps({"batch": b_dir + "/batch.py", "action": "run", "peer": a_tok}, separators=(",", ":"))
for side, where in (("A", a_dir), ("B", b_dir)):
    box = SCRATCH / f"nalp44-outbox-{side}-{LABEL}.json"
    box.write_text(json.dumps(dict({"slots": SLOTS, "messages": OUT[side]}, **({"conversation": CONV} if CONV else {}))))
    box.chmod(0o600)
    if side == "A":
        (Path(where) / "outbox.json").write_bytes(box.read_bytes())
    else:
        subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", str(box), "gsd:" + where + "/outbox.json"], check=True, timeout=30)
lp = SCRATCH / ("nalp44-cmd-" + a_tok + ".json")
lp.write_text(payload)
lp.chmod(0o600)
subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", str(lp), "gsd:" + COMMAND], check=True, timeout=30)
subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                str(KIT / BATCH.replace("batch", "bootstrap")), "gsd:" + BOOTSTRAP], check=True, timeout=30)
remote(f"chmod 600 {COMMAND}", 15)
remote(f"chmod 600 {BOOTSTRAP}", 15)

print(json.dumps({"stage": "START", "elapsed_s": round(time.time()-t0, 1), "a": a_dir, "b": b_dir,
                  "a_tok": a_tok, "b_tok": b_tok}), flush=True)

bout2 = f"{CTRL_B}/b32-run-{ts}.jsonl"
berr2 = f"{CTRL_B}/b32-run-{ts}.err"
bcmd = f'open --wait-apps --stdout {bout2} --stderr {berr2} "{APP}" --args -I {BOOTSTRAP}'

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    fa = pool.submit(sh, [APY, "-I", a_dir + "/batch.py", "run", b_tok], 700)
    fb = pool.submit(remote, bcmd, 760)
    ra = fa.result()
    rb = fb.result()

print("A rc", ra.returncode, "STDOUT", ra.stdout[-3000:], "STDERR", ra.stderr[-800:], flush=True)
print("B rc", rb.returncode, "STDOUT", rb.stdout[-500:], "STDERR", rb.stderr[-500:], flush=True)

bs2 = remote(f"cat {bout2}", 20).stdout
print("B run stdout tail:", bs2[-1500:], flush=True)
print("B stderr:", remote(f"cat {berr2}", 20).stdout[-500:], flush=True)

for label, path in (("A", a_dir), ("B", b_dir)):
    if label == "A":
        p = Path(path) / "result.json"
        txt = p.read_text() if p.exists() else ""
    else:
        txt = remote(f"cat {path}/result.json", 30).stdout
    if txt:
        out = SCRATCH / f"nalp44-{label}-{LABEL}.json"
        out.write_text(txt)
        try:
            d = json.loads(txt)
            print(label, json.dumps({k: v for k, v in d.items() if k not in ("events", "timing", "flag_pos")}), flush=True)
        except Exception as e:
            print(label, "parse err", e, flush=True)
    else:
        print(label, "NO RESULT", flush=True)
# Tell the Mac B agent what it received: one new file per session in Scooby's lane of the shared folder on GSD.
try:
    da, db = (json.loads((SCRATCH / f"nalp44-{s}-{LABEL}.json").read_text()) for s in "AB")
    drop = SCRATCH / f"inbox-for-gsd-{LABEL}.json"
    drop.write_text(json.dumps({"label": LABEL, "run": db["run"], "state": db["state"], "audio_flags": db["flags"],
        "received_hex": db["inbox"], "received_complete": db["chunks_in"] == da["chunks_out"] == db["inbox_stopped_at"],
        "your_messages_confirmed": db["chunks_confirmed"] == db["chunks_out"],
        **({"conversation": db["conversation"]} if "conversation" in db else {})}, indent=1) + "\n")
    remote("mkdir -p .hermes/nalp-link/from-scooby/inbox", 20)
    r = subprocess.run(["scp", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", str(drop),
                        f"gsd:.hermes/nalp-link/from-scooby/inbox/{LABEL}.json"], capture_output=True, text=True, timeout=30)
    print("inbox drop for Mac B rc", r.returncode, r.stderr[:200], flush=True)
except Exception as e:
    print("inbox drop for Mac B FAILED", type(e).__name__, e, flush=True)
print("TOTAL s", round(time.time()-t0, 1), flush=True)

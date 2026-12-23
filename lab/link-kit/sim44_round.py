"""Offline link session: batch44 Round both roles, 3-path channel, frame erasure.
usage: sim44_round.py ERASE SEED [conv [HEX,HEX..]]   conv = live conversation (M6 script, or the given turns)."""
import json, sys, types, importlib.util
from pathlib import Path
import numpy as np
C = Path("/private/tmp/nalp30-ctrl")
ERASE, SEED = float(sys.argv[1]), int(sys.argv[2])
spec = importlib.util.spec_from_file_location("b40", str(C/"batch44.py"))
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
def mod(p, name):
    m = types.ModuleType(name); m.__file__ = str(p)
    exec(compile(Path(p).read_bytes(), str(p), "exec"), m.__dict__)
    return m
A7, B7 = mod(C/"echo30A.py", "a7"), mod(C/"echo30B.py", "b7")
FS = 48000
rng = np.random.default_rng(SEED)
run = "0123456789abcdef"
OUT = {"A": [bytes.fromhex("4fe504212c45e9d1"), bytes.fromhex("4116d6d7"), bytes(rng.integers(0, 256, 47, dtype=np.uint8)), b"\x01"],
       "B": [bytes.fromhex("4fe504212c45e9d1"), bytes.fromhex("48e054"), bytes(rng.integers(0, 256, 15, dtype=np.uint8)), bytes(rng.integers(0, 256, 16, dtype=np.uint8))]}
CONV = sys.argv[3:4] == ["conv"]
if CONV:
    b.BASE = C
    spec = {"script": "m6", "initiator": "A"}
    if len(sys.argv) > 4: spec = {"script": "turns", "initiator": "A", "turns": sys.argv[4].split(",")}
    R = {"A": b.Round(A7, None, run, (), b.agent_for(spec, "A")), "B": b.Round(B7, None, run, (), b.agent_for(spec, "B"))}
    SLOTS = 200
else:
    R = {"A": b.Round(A7, None, run, OUT["A"]), "B": b.Round(B7, None, run, OUT["B"])}
    SLOTS = 2*max(R["A"].n, R["B"].n) + 24
WIN = int(2.45*FS)
def channel(y):
    out = np.concatenate([y, np.zeros(800)])
    return .93*out + 1.0*np.r_[np.zeros(390), out[:-390]] + .97*np.r_[np.zeros(650), out[:-650]]
pend = []; erased = 0
gone = {}                                       # role -> slot at which it ended its session
for i in range(SLOTS):
    for item in [p for p in pend if p[0] <= i]:
        pend.remove(item)
        if item[1].role not in gone: item[1].rx(item[2], item[3])
    for r in R.values():
        if r.role not in gone and r.finished(i): gone[r.role] = i
    if len(gone) == 2: break
    txi = next(r for r in R.values() if r.parity == i % 2)
    rxi = next(r for r in R.values() if r.parity != i % 2)
    x = rng.normal(0, 2e-4, WIN)
    y = txi.tx(i).astype(float) if txi.role not in gone else None
    if y is None or rng.random() < ERASE: erased += y is not None
    else:
        t = int(0.60*FS) + int(0.25*FS); z = channel(y)*0.35; n = min(len(z), WIN-t); x[t:t+n] += z[:n]
    pend.append((i+2, rxi, i, x))
for item in pend:
    if item[1].role not in gone: item[1].rx(item[2], item[3])
sa, sb = R["A"].summary(), R["B"].summary()
if CONV:
    ca, cb = sa["conversation"], sb["conversation"]
    print(json.dumps(dict(erase=ERASE, erased=int(erased), slots_used=gone, turns=ca["turns_sent"] + cb["turns_sent"],
        ok=bool(len(gone) == 2 and ca["transcript_sha256"] == cb["transcript_sha256"] and ca["ctx"] == cb["ctx"]
                and ca["turns_sent"] == cb["turns_sent"] and ca["closed"] and cb["closed"] and all(s["t"] is not None for s in ca["sent"] + cb["sent"])),
        A=sa, B=sb)))
    sys.exit(0)
ok = dict(A_got_B=[x.hex() for x in OUT["B"]] == sa["inbox"], B_got_A=[x.hex() for x in OUT["A"]] == sb["inbox"])
print(json.dumps(dict(erase=ERASE, erased=int(erased), slots=SLOTS, ok=ok, A=sa, B=sb)))

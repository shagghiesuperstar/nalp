"""Offline link session: batch40 Round both roles, real NMN-1 payloads, 3-path channel, frame erasure."""
import json, sys, types, importlib.util
from pathlib import Path
import numpy as np
C = Path("/private/tmp/nalp30-ctrl")
ERASE, SEED = float(sys.argv[1]), int(sys.argv[2])
spec = importlib.util.spec_from_file_location("b40", str(C/"batch42.py"))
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
R = {"A": b.Round(A7, None, run, OUT["A"]), "B": b.Round(B7, None, run, OUT["B"])}
SLOTS = 2*max(R["A"].n, R["B"].n) + 24
WIN = int(2.45*FS)
def channel(y):
    out = np.concatenate([y, np.zeros(800)])
    return .93*out + 1.0*np.r_[np.zeros(390), out[:-390]] + .97*np.r_[np.zeros(650), out[:-650]]
pend = []; erased = 0
for i in range(SLOTS):
    for item in [p for p in pend if p[0] <= i]:
        pend.remove(item); item[1].rx(item[2], item[3])
    txi = next(r for r in R.values() if r.parity == i % 2)
    rxi = next(r for r in R.values() if r.parity != i % 2)
    y = txi.tx(i).astype(float)
    x = rng.normal(0, 2e-4, WIN)
    if rng.random() < ERASE: erased += 1
    else:
        t = int(0.60*FS) + int(0.25*FS); z = channel(y)*0.35; n = min(len(z), WIN-t); x[t:t+n] += z[:n]
    pend.append((i+2, rxi, i, x))
for item in pend: item[1].rx(item[2], item[3])
sa, sb = R["A"].summary(), R["B"].summary()
ok = dict(A_got_B=[x.hex() for x in OUT["B"]] == sa["inbox"], B_got_A=[x.hex() for x in OUT["A"]] == sb["inbox"])
print(json.dumps(dict(erase=ERASE, erased=erased, slots=SLOTS, ok=ok, A=sa, B=sb)))

"""Offline M4 round: batch39 Round both roles, 3-path channel, random frame erasure, ack turn-around delay."""
import json, sys, types, importlib.util
from pathlib import Path
import numpy as np
C = Path("/private/tmp/nalp30-ctrl")
NAME, ERASE, SEED = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
spec = importlib.util.spec_from_file_location("b39", str(C/NAME))
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
def mod(p, name):
    m = types.ModuleType(name); m.__file__ = str(p)
    exec(compile(Path(p).read_bytes(), str(p), "exec"), m.__dict__)
    return m
A7, B7 = mod(C/"echo30A.py", "a7"), mod(C/"echo30B.py", "b7")
FS = 48000
rng = np.random.default_rng(SEED)
run = "0123456789abcdef"
R = {"A": b.Round(A7, None, run), "B": b.Round(B7, None, run)}
WIN = int(2.45*FS)
def channel(y):
    out = np.concatenate([y, np.zeros(800)])
    return .93*out + 1.0*np.r_[np.zeros(390), out[:-390]] + .97*np.r_[np.zeros(650), out[:-650]]
pend = []          # (ready_slot, receiver, slot, window): the live harness reads slot s only after tx(s+1)
erased = 0
for i in range(b.SLOTS):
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
print(json.dumps(dict(name=NAME, erase=ERASE, erased=erased, A=R["A"].summary(), B=R["B"].summary())))

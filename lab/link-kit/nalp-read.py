#!/usr/bin/env python3
"""Show what one link session delivered.  usage: nalp-read.py LABEL"""
import json, sys
from pathlib import Path
KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
import nmn
def text(h):
    try: return " ; ".join(nmn.to_text(n) for n in nmn.decode_all(bytes.fromhex(h)))
    except Exception: return "(not NMN-1: %d opaque bytes)" % (len(h)//2)
D = {s: json.loads((KIT/"runs"/f"nalp42-{s}-{sys.argv[1]}.json").read_text()) for s in "AB"}
bad = []
for s, o in (("A", "B"), ("B", "A")):
    d = D[s]
    if d["state"] != "MEASURED": bad.append(f"{s} state {d['state']} ({d.get('reason')})")
    if d["flags"]: bad.append(f"{s} audio flags {d['flags']}: run INVALID, re-run")
    if d["chunks_in"] != D[o]["chunks_out"] or d["inbox_stopped_at"] != D[o]["chunks_out"]:
        bad.append(f"{s} received {d['chunks_in']} of {D[o]['chunks_out']} chunks")
    print(f"{s} received {len(d['inbox'])} message(s); frames {d['rx_frames_exact']}/{d['rx']}; own resends {d['retransmits']}")
    for h in d["inbox"]: print(f"   {h}   {text(h)}")
print("VERDICT:", "DELIVERED BOTH WAYS" if not bad else "INCOMPLETE: " + "; ".join(bad))
sys.exit(1 if bad else 0)

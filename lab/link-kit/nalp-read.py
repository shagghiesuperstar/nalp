#!/usr/bin/env python3
"""Show what one link session delivered.  usage: nalp-read.py LABEL"""
import json, sys
from pathlib import Path
KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
import conv
def text(h): return conv.text(bytes.fromhex(h))
def path(s): return next(p for p in (KIT/"runs"/f"nalp{v}-{s}-{sys.argv[1]}.json" for v in (44, 43, 42, 41)) if p.exists())
D = {s: json.loads(path(s).read_text()) for s in "AB"}
bad = []
for s, o in (("A", "B"), ("B", "A")):
    d = D[s]
    if d["state"] != "MEASURED": bad.append(f"{s} state {d['state']} ({d.get('reason')})")
    if d["flags"]: bad.append(f"{s} audio flags {d['flags']}: run INVALID, re-run")
    lag = [t[2] - t[3] for t in d.get("timing", [])]
    if lag and max(lag) - min(lag) > 200: bad.append(f"{s} audio clock drifted {max(lag) - min(lag)} ms against the wall clock (limit 200): run INVALID, re-run")
    if d["chunks_in"] != D[o]["chunks_out"] or d["inbox_stopped_at"] != D[o]["chunks_out"]:
        bad.append(f"{s} received {d['chunks_in']} of {D[o]['chunks_out']} chunks")
    print(f"{s} received {len(d['inbox'])} message(s); frames {d['rx_frames_exact']}/{d['rx']}; own resends {d['retransmits']}")
    for h in d["inbox"]: print(f"   {h}   {text(h)}")
if "conversation" in D["A"]:
    ca, cb = D["A"]["conversation"], D["B"]["conversation"]
    rows = sorted([(x["queued_slot"], s, x) for s, c in (("A", ca), ("B", cb)) for x in c["sent"]], key=lambda z: z[:2])
    print("turn  slot  from  acks t/u/a      message")
    for k, (q, s, x) in enumerate(rows, 1):
        print(f"{k:>3}  {q:>5}   {s}    {'t' if x['t'] is not None else '-'} {x['u'] or '-':<6} {x['a'] or '-':<4}  {x['text']}")
    if not (ca["closed"] and cb["closed"] and ca["peer_closed"] and cb["peer_closed"]): bad.append("conversation not closed on both sides")
    if ca["transcript_sha256"] != cb["transcript_sha256"]: bad.append("transcripts differ")
    if ca["ctx"] != cb["ctx"]: bad.append("context hashes differ")
    if any(x["t"] is None for x in ca["sent"] + cb["sent"]): bad.append("a turn has no transport confirmation")
    print(f"{len(rows)} turns, {sum(x['bytes'] for _, _, x in rows)} bytes, {D['A'].get('slots_used')} slots = {2*D['A'].get('slots_used', 0)} s on air; macros {ca['macros']}")
    print("VERDICT:", "CONVERSATION COMPLETE, TRANSCRIPTS IDENTICAL" if not bad else "INCOMPLETE: " + "; ".join(bad))
    sys.exit(1 if bad else 0)
print("VERDICT:", "DELIVERED BOTH WAYS" if not bad else "INCOMPLETE: " + "; ".join(bad))
sys.exit(1 if bad else 0)

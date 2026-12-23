#!/usr/bin/env python3
"""Show what one link session delivered.  usage: nalp-read.py LABEL"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import conv, nalp_session
try: D = nalp_session.load(sys.argv[1])
except FileNotFoundError as e: sys.exit(str(e))
bad = nalp_session.problems(D)
for s in "AB":
    d = D[s]
    print(f"{s} received {len(d['inbox'])} message(s); frames {d['rx_frames_exact']}/{d['rx']}; own resends {d['retransmits']}")
    for h in d["inbox"]: print(f"   {h}   {conv.text(bytes.fromhex(h))}")
done = "DELIVERED BOTH WAYS"
if "conversation" in D["A"]:
    rows = nalp_session.turns(D)
    print("turn  slot  from  acks t/u/a      message")
    for k, (q, s, x) in enumerate(rows, 1):
        print(f"{k:>3}  {q:>5}   {s}    {'t' if x['t'] is not None else '-'} {x['u'] or '-':<6} {x['a'] or '-':<4}  {x['text']}")
    print(f"{len(rows)} turns, {sum(x['bytes'] for _, _, x in rows)} bytes, {D['A'].get('slots_used')} slots = {2*D['A'].get('slots_used', 0)} s on air; macros {D['A']['conversation']['macros']}")
    done = "CONVERSATION COMPLETE, TRANSCRIPTS IDENTICAL"
print("VERDICT:", done if not bad else "INCOMPLETE: " + "; ".join(bad))
sys.exit(1 if bad else 0)

"""Score the simulated comprehension/error runs. Expected reply per question is fixed before reading results."""
import json, glob, sys, collections
import os
O = os.path.dirname(os.path.abspath(__file__)) + "/"
Q = ["(? (+ 17 25))","(? (× 13 13))","(≔ #2 (× 7 8))","(? (+ #2 4))","(? (− (× 9 9) (+ 3 4)))","(? (÷ 144 12))","(? (+ #40 1))","(≔ #40 (− 50 8))","(? (+ #40 1))","(? (÷ 5 0))","(? (× (+ 1 2) (+ #2 #40)))","(? (− 3 10))"]
WANT = ["(⇐ 42)","(⇐ 169)","UND","(⇐ 60)","(⇐ 74)","(⚠ 7)","NUN","UND","(⇐ 43)","(⚠ 7)","(⇐ 294)","(⇐ -7)"]
agg = collections.defaultdict(list)
for f in sorted(glob.glob(O + "sim-e*-s1[1-4].json")):
    d = json.load(open(f)); a, b = d["A"]["conversation"], d["B"]["conversation"]
    right = wrong = asked = 0
    for i, w in enumerate(WANT):
        mine = [x for x in a["sent"] if x["text"].endswith(Q[i])]
        # the i-th question is A's turn i+1 when it was sent at all
        x = next((x for x in a["sent"] if x["n"] == i + 1 and x["text"].endswith(Q[i])), None)
        if x is None: continue
        asked += 1
        rep = next((y["text"] for y in b["sent"] if y["n"] == i + 1), None)
        got_a = next((h["text"] for h in a["heard"] if ("(UND %d)" % (i + 1)) in h["text"] or ("(NUN %d " % (i + 1)) in h["text"]), None)
        ok = got_a is not None and ((w == "UND" and got_a.strip() == "(UND %d)" % (i + 1)) or (w == "NUN" and got_a.startswith("(NUN %d 1" % (i + 1))) or (w.startswith("(") and got_a.endswith(w)))
        right += ok; wrong += (got_a is not None and not ok)
    slots = max(d["slots_used"].values()) if len(d["slots_used"]) == 2 else None
    att = [x.get("attempts") or 0 for x in a["sent"] + b["sent"]]
    row = dict(ok=d["ok"], asked=asked, right=right, wrong=wrong, erased=d["erased"], slots=slots, turns=d["turns"],
               resent_turns=sum(1 for t in att if t > 1), same=a["transcript_sha256"] == b["transcript_sha256"], closed=a["closed"] and b["closed"],
               bytes=sum(x["bytes"] for x in a["sent"] + b["sent"]))
    agg[d["erase"]].append(row)
    print(f.split("/")[-1], row)
print()
for e, rows in sorted(agg.items()):
    n = len(rows)
    print(f"erase {e:.1f}: completed {sum(r['ok'] for r in rows)}/{n}; questions answered right {sum(r['right'] for r in rows)}/{12*n}; wrong answers {sum(r['wrong'] for r in rows)}; "
          f"frames erased {sum(r['erased'] for r in rows)}; mean slots {sum((r['slots'] or 200) for r in rows)/n:.0f}; transcripts identical {sum(r['same'] for r in rows)}/{n}")

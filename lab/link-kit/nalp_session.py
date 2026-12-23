"""Load one link session's two result files and judge whether it counts. No audio, no writes.
One copy of the validity rule, used by nalp-read.py and by the Hermes plugin."""
import json
from pathlib import Path

KIT = Path(__file__).resolve().parent
HARNESSES = (44, 43, 42, 41)
DRIFT_LIMIT_MS = 200


def result_path(label, side):
    """The result file one side wrote for a session label. Raises FileNotFoundError when there is none."""
    for v in HARNESSES:
        p = KIT / "runs" / f"nalp{v}-{side}-{label}.json"
        if p.exists(): return p
    raise FileNotFoundError(f"no result file for side {side} of session {label!r} in {KIT / 'runs'}")


def load(label):
    """{"A": result, "B": result} for a session label."""
    return {side: json.loads(result_path(label, side).read_text()) for side in "AB"}


def drift_ms(result):
    """Spread of (wall clock - audio stream clock) over the session, or None when the result has no timing rows."""
    lag = [row[2] - row[3] for row in result.get("timing", [])]
    return max(lag) - min(lag) if lag else None


def turns(D):
    """Every conversation turn of both sides in the order it was queued: [(slot, side, turn), ...]."""
    return sorted(((x["queued_slot"], side, x) for side in "AB" for x in D[side].get("conversation", {}).get("sent", [])),
                  key=lambda row: row[:2])


def frames(D):
    """Per receiving side: frames the peer put on air while this side was listening, and the slots it failed to decode.
    A result's own rx count includes slots where the peer sent nothing, and a side stops listening when it leaves,
    so neither count alone gives the loss."""
    out = {}
    for s, o in (("A", "B"), ("B", "A")):
        listened = {e["slot"]: e["exact"] for e in D[s]["events"] if not e.get("tx")}
        sent = {e["slot"] for e in D[o]["events"] if e.get("tx")} & set(listened)
        out[s] = {"peer_sent": len(sent), "lost_slots": sorted(k for k in sent if not listened[k])}
    return out


def problems(D):
    """Reasons this session does not count. An empty list means it does."""
    bad = []
    for s, o in (("A", "B"), ("B", "A")):
        d = D[s]
        if d["state"] != "MEASURED": bad.append(f"{s} state {d['state']} ({d.get('reason')})")
        if d["flags"]: bad.append(f"{s} audio flags {d['flags']}: run INVALID, re-run")
        drift = drift_ms(d)
        if drift is None: bad.append(f"{s} has no timing rows, so its audio clock cannot be checked: run INVALID")
        elif drift > DRIFT_LIMIT_MS:
            bad.append(f"{s} audio clock drifted {drift} ms against the wall clock (limit {DRIFT_LIMIT_MS}): run INVALID, re-run")
        if d["chunks_in"] != D[o]["chunks_out"] or d["inbox_stopped_at"] != D[o]["chunks_out"]:
            bad.append(f"{s} received {d['chunks_in']} of {D[o]['chunks_out']} chunks")
    if "conversation" in D["A"]:
        ca, cb = D["A"]["conversation"], D["B"]["conversation"]
        if not (ca["closed"] and cb["closed"] and ca["peer_closed"] and cb["peer_closed"]): bad.append("conversation not closed on both sides")
        if ca["transcript_sha256"] != cb["transcript_sha256"]: bad.append("transcripts differ")
        if ca["ctx"] != cb["ctx"]: bad.append("context hashes differ")
        if any(x["t"] is None for x in ca["sent"] + cb["sent"]): bad.append("a turn has no transport confirmation")
    return bad

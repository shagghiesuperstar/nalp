"""nalp-link: Hermes tools for the NALP 3.0 acoustic link. All protocol code stays in the link kit; this file only
calls it. nalp_talk is the only tool with a side effect (audio on both Macs) and it needs room_clear true."""
import importlib.util, json, os, re, subprocess, sys, time
from pathlib import Path

_CFG = {"kit_dir": "~/.hermes/neura1337/link-kit", "python": "/private/tmp/echo22A.nalp23/env/bin/python"}


def _kit(): return Path(os.path.expanduser(_CFG["kit_dir"]))


def _conv():
    """The kit's own codec, loaded from the kit folder so there is one copy of the language."""
    kit = str(_kit())
    if kit not in sys.path: sys.path.insert(0, kit)
    spec = importlib.util.spec_from_file_location("nalp_kit_conv", str(_kit() / "conv.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _to_bytes(conv, item):
    item = item.strip()
    return bytes.fromhex(item) if re.fullmatch(r"(?:[0-9a-fA-F]{2})+", item) else conv.enc(conv.parse(item))


def _safe(fn):
    def handler(args, **kwargs):
        try: return json.dumps(fn(args or {}), ensure_ascii=False)
        except Exception as e: return json.dumps({"error": "%s: %s" % (type(e).__name__, str(e)[:300])}, ensure_ascii=False)
    return handler


def codec(args):
    conv = _conv()
    out = []
    for item in args.get("items") or []:
        b = _to_bytes(conv, item)
        out.append({"hex": b.hex(), "text": conv.text(b), "bytes": len(b), "link_frames": -(-len(b) // 15)})
    return {"items": out, "table_hash": conv.nmn.table_hash().hex()}


def status(args):
    kit = _kit()
    r = subprocess.run(["bash", str(kit / "preflight.sh")], capture_output=True, text=True, timeout=60)
    busy = subprocess.run(["pgrep", "-f", "nalp-say.py"], capture_output=True, text=True).stdout.split()
    runs = sorted((p for p in (kit / "runs").glob("nalp4?-A-*.json")), key=lambda p: p.stat().st_mtime)[-5:]
    return {"ready": r.returncode == 0 and not busy, "session_running": bool(busy), "checks": r.stdout.strip().splitlines(),
            "recent_sessions": [p.stem[9:] for p in runs],
            "note": "ready covers the machines only. Whether the room is clear is the operator's call."}


def _lag(d):
    t = [row[2] - row[3] for row in d.get("timing", [])]
    return max(t) - min(t) if t else None


def talk(args):
    conv, kit = _conv(), _kit()
    if args.get("room_clear") is not True:
        return {"error": "refused: nalp_talk plays audio on both Macs. Call it with room_clear true only after the operator has said the room is clear for this session."}
    selftest, msgs = bool(args.get("selftest")), args.get("messages") or []
    if selftest == bool(msgs): return {"error": "give either messages or selftest true"}
    turns = [_to_bytes(conv, m) for m in msgs]
    label = args.get("label") or "hp-" + time.strftime("%m%d-%H%M%S")
    st = status({})
    if not st["ready"]: return {"error": "not ready, no audio played", "status": st}
    cmd = [_CFG["python"], "-I", str(kit / "nalp-say.py"), label, "conv"] + ([",".join(b.hex() for b in turns)] if turns else [])
    t0 = time.time()
    with open(kit / "runs" / (label + "-out.txt"), "w") as log:
        rc = subprocess.run(cmd, cwd=str(kit), stdout=log, stderr=subprocess.STDOUT, timeout=900).returncode
    wall = time.time() - t0
    try: da, db = (json.loads((kit / "runs" / ("nalp44-%s-%s.json" % (s, label))).read_text()) for s in "AB")
    except Exception: return {"error": "session produced no result (coordinator rc %s). See runs/%s-out.txt in the kit." % (rc, label), "label": label}
    ca, cb = da.get("conversation", {}), db.get("conversation", {})
    rows = sorted([(x.get("queued_slot", 0), s, x) for s, c in (("A", ca), ("B", cb)) for x in c.get("sent", [])], key=lambda z: z[:2])
    lag = {"A": _lag(da), "B": _lag(db)}
    problems = []
    for s, d in (("A", da), ("B", db)):
        if d.get("state") != "MEASURED": problems.append("%s state %s (%s)" % (s, d.get("state"), d.get("reason")))
        if d.get("flags"): problems.append("%s audio flags %s" % (s, d["flags"]))
        if lag[s] is None or lag[s] > 200: problems.append("%s clock drift %s ms (limit 200)" % (s, lag[s]))
    if not (ca.get("closed") and cb.get("closed") and ca.get("peer_closed") and cb.get("peer_closed")): problems.append("conversation not closed on both sides")
    if ca.get("transcript_sha256") != cb.get("transcript_sha256"): problems.append("transcripts differ")
    if any(x.get("t") is None for _, _, x in rows): problems.append("a turn has no transport confirmation")
    nbytes = sum(x["bytes"] for _, _, x in rows)
    air = 2 * max(da.get("slots_used") or 0, db.get("slots_used") or 0)
    return {"label": label, "valid": not problems, "problems": problems,
            "replies": [{"to": i, "said": x["text"]} for i, x in enumerate(ca.get("heard", []))],
            "turns": [{"from": s, "text": x["text"], "hex": x["hex"], "bytes": x["bytes"], "t": x.get("t") is not None, "u": x.get("u"), "a": x.get("a")} for _, s, x in rows],
            "metrics": {"turns": len(rows), "payload_bytes": nbytes, "text_chars": sum(len(x["text"]) for _, _, x in rows),
                        "on_air_s": air, "wall_s": round(wall, 1), "setup_overhead_s": round(wall - air, 1),
                        "s_per_turn_on_air": round(air / len(rows), 2) if rows else None,
                        "payload_bytes_per_s_on_air": round(nbytes / air, 2) if air else None,
                        "resends": {"A": da.get("retransmits"), "B": db.get("retransmits")},
                        "frames_heard": {"A": [da.get("rx_frames_exact"), da.get("rx")], "B": [db.get("rx_frames_exact"), db.get("rx")]},
                        "clock_drift_ms": lag},
            "transcript_sha256": ca.get("transcript_sha256"), "evidence": ["runs/nalp44-A-%s.json" % label, "runs/nalp44-B-%s.json" % label]}


_ITEM = "NMN-1 text such as (? (× 6 7)) or (≔ #1 (+ 2 3)), or the same message as hex. ASCII * - / := are accepted for × − ÷ ≔."
SCHEMAS = {
    "nalp_codec": {"name": "nalp_codec", "description": "Convert NMN-1 (neuralese) messages between readable text and wire bytes. No audio, no side effects. Use it to compose or read a message for the NALP link and to see its size.",
                   "parameters": {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "string"}, "description": _ITEM}}, "required": ["items"]}},
    "nalp_status": {"name": "nalp_status", "description": "Read-only check that both Macs are ready for a NALP audio session (volume, pinned files, load, no session running). Changes nothing. It cannot tell whether the room is clear.",
                    "parameters": {"type": "object", "properties": {}}},
    "nalp_talk": {"name": "nalp_talk", "description": "Hold one live conversation with the neighbour Mac over the NALP 3.0 inaudible audio link. Sends each message as a turn, waits for the neighbour's reply on air, closes, and returns the replies, a per-turn record and speed figures. Plays 18-20 kHz audio on both Macs for about 1 to 7 minutes and blocks until done. Only call it after the operator has said the room is clear for this session.",
                  "parameters": {"type": "object", "properties": {
                      "messages": {"type": "array", "items": {"type": "string"}, "description": "Turns to send, in order, at most 40. Each: " + _ITEM},
                      "selftest": {"type": "boolean", "description": "Run the fixed 20-turn test conversation instead of messages."},
                      "room_clear": {"type": "boolean", "description": "true only if the operator has confirmed the room is clear for this session. Anything else refuses."},
                      "label": {"type": "string", "description": "Optional session name: lower-case letters, digits, dashes. Must be new."}},
                      "required": ["room_clear"]}},
}


def register(ctx):
    for key in _CFG:
        try: _CFG[key] = ctx.get_config(key) or _CFG[key]
        except Exception: pass
    for name, fn in (("nalp_codec", codec), ("nalp_status", status), ("nalp_talk", talk)):
        ctx.register_tool(name=name, toolset="nalp-link", schema=SCHEMAS[name], handler=_safe(fn))
    skill = Path(__file__).parent / "skills" / "nalp-link" / "SKILL.md"
    if skill.exists(): ctx.register_skill("nalp-link", skill)

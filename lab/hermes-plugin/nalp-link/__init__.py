"""nalp-link: Hermes tools for the NALP 3.0 acoustic link. All protocol code stays in the link kit; this file only
calls it. Role A (coordinator Mac) opens sessions: nalp_talk there is the only tool that plays audio, and it needs
room_clear true. Role B (answering Mac) plays nothing from here: it reads what arrived and queues what to send."""
import importlib.util, json, os, re, subprocess, sys, time
from pathlib import Path

_CFG = {"role": "", "kit_dir": "", "python": "/private/tmp/echo22A.nalp23/env/bin/python"}
_KITS = {"A": "~/.hermes/neura1337/link-kit", "B": "~/.hermes/nalp-link/from-scooby/kit"}
_LABEL = r"[a-z0-9][a-z0-9-]{0,30}"


def _role():
    """A where the coordinator script is installed, otherwise B. The role setting overrides."""
    return _CFG["role"] or ("A" if (Path(os.path.expanduser(_KITS["A"])) / "nalp-say.py").exists() else "B")


def _kit(): return Path(os.path.expanduser(_CFG["kit_dir"] or _KITS[_role()]))


def _shared():
    """The folder both agents use on Mac B: from-scooby/inbox holds what arrived, from-gsd/outbox.txt what to send."""
    return _kit().parent.parent


def _kit_module(name):
    """A module loaded from the kit folder, so the language and the validity rule each exist once."""
    kit = str(_kit())
    if kit not in sys.path: sys.path.insert(0, kit)
    spec = importlib.util.spec_from_file_location("nalp_kit_" + name, str(_kit() / (name + ".py")))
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
    conv = _kit_module("conv")
    out = []
    for item in args.get("items") or []:
        b = _to_bytes(conv, item)
        out.append({"hex": b.hex(), "text": conv.text(b), "bytes": len(b), "link_frames": -(-len(b) // 15)})
    return {"items": out, "table_hash": conv.nmn.table_hash().hex()}


def status(args):
    label = args.get("label")
    if label and not re.fullmatch(_LABEL, label): return {"error": "label: lower-case letters, digits, dashes"}
    if _role() == "B": return _status_b(label)
    kit = _kit()
    if label: return summary(label)
    r = subprocess.run(["bash", str(kit / "preflight.sh")], capture_output=True, text=True, timeout=60)
    busy = subprocess.run(["pgrep", "-f", "nalp-say.py"], capture_output=True, text=True).stdout.split()
    runs = sorted((kit / "runs").glob("nalp4?-A-*.json"), key=lambda p: p.stat().st_mtime)[-5:]
    return {"role": "A", "ready": r.returncode == 0 and not busy, "session_running": bool(busy), "checks": r.stdout.strip().splitlines(),
            "recent_sessions": [p.stem.split("-", 2)[2] for p in runs],
            "note": "ready covers the machines only. Whether the room is clear is the operator's call."}


LEGEND = ("UND n: understood your turn n. NUN n k x: did not understand turn n (k 1 unknown symbol x, 2 bad form, 3 context mismatch, 4 too long). "
          "(≔ #id body) defines a shorthand and is answered by a bare UND. ⇐ v: answer. ✓ n / ✗ n: answer n accepted / rejected. "
          "⚠ 7: understood but cannot do it. ⌘: hello with the code-table hash. At the close CTX must be equal on both sides; "
          "the 4 bytes after ■ hash every earlier turn, so the two sides' values differ.")


def _status_b(label):
    """Mac B: what arrived over the air (written by the coordinator after each session) and what is queued. Read-only."""
    conv, inbox, box = _kit_module("conv"), _shared() / "from-scooby" / "inbox", _shared() / "from-gsd" / "outbox.txt"
    if label:
        d = json.loads((inbox / (label + ".json")).read_text())
        return {"role": "B", "label": label, "state": d["state"], "audio_flags": d["audio_flags"], "received_complete": d["received_complete"],
                "heard": [conv.text(bytes.fromhex(h)) for h in d["received_hex"]],
                "said": [x["text"] for x in d.get("conversation", {}).get("sent", [])], "legend": LEGEND}
    queued = [x.strip() for x in box.read_text().splitlines() if x.strip() and not x.startswith("#")] if box.exists() else []
    return {"role": "B", "recent_sessions": [p.stem for p in sorted(inbox.glob("*.json"), key=lambda p: p.stat().st_mtime)[-5:]],
            "queued": [conv.text(bytes.fromhex(h)) for h in queued],
            "note": "This Mac answers. The coordinator Mac opens sessions and checks both machines. Pass a label to read a session."}


def summary(label, wall_s=None):
    """What a finished session delivered and whether it counts, read from the kit's result files. No audio."""
    session, conv = _kit_module("nalp_session"), _kit_module("conv")
    D = session.load(label)
    ca = D["A"].get("conversation", {})
    heard = [x["text"] for x in ca["heard"]] if ca else [conv.text(bytes.fromhex(h)) for h in D["A"]["inbox"]]
    timing = {"wall_s": round(wall_s, 1), "setup_overhead_s": round(wall_s - 2 * max(D[s].get("slots_used") or 0 for s in "AB"), 1)} if wall_s else {}
    rows = session.turns(D)
    problems = session.problems(D)
    nbytes = sum(x["bytes"] for _, _, x in rows)
    air = 2 * max(D[s].get("slots_used") or 0 for s in "AB")
    return {"label": label, "valid": not problems, "problems": problems,
            "replies": [{"to": i, "said": t} for i, t in enumerate(heard)],
            "turns": [{"from": s, "text": x["text"], "hex": x["hex"], "bytes": x["bytes"], "t": x.get("t") is not None, "u": x.get("u"), "a": x.get("a")} for _, s, x in rows],
            "metrics": {"turns": len(rows), "payload_bytes": nbytes, "text_chars": sum(len(x["text"]) for _, _, x in rows),
                        "on_air_s": air, **timing,
                        "s_per_turn_on_air": round(air / len(rows), 2) if rows else None,
                        "payload_bytes_per_s_on_air": round(nbytes / air, 2) if air else None,
                        "resends": {s: D[s].get("retransmits") for s in "AB"},
                        "frames": session.frames(D),
                        "clock_drift_ms": {s: session.drift_ms(D[s]) for s in "AB"}},
            "transcript_sha256": ca.get("transcript_sha256"),
            "evidence": ["runs/" + session.result_path(label, s).name for s in "AB"], "legend": LEGEND}


def talk(args):
    if _role() == "B": return _queue(args)
    if args.get("room_clear") is not True:
        return {"error": "refused: nalp_talk plays audio on both Macs. Call it with room_clear true only after the operator has said the room is clear for this session."}
    conv, kit = _kit_module("conv"), _kit()
    selftest, collect, msgs = bool(args.get("selftest")), bool(args.get("collect")), args.get("messages") or []
    if selftest + collect + bool(msgs) != 1: return {"error": "give exactly one of messages, selftest true, collect true"}
    turns = [_to_bytes(conv, m) for m in msgs]
    label = args.get("label") or "hp-" + time.strftime("%m%d-%H%M%S")
    st = status({})
    if not st["ready"]: return {"error": "not ready, no audio played", "status": st}
    mode = ["-", "@"] if collect else ["conv"] + ([",".join(b.hex() for b in turns)] if turns else [])
    t0 = time.time()
    with open(kit / "runs" / (label + "-out.txt"), "w") as log:
        rc = subprocess.run([_CFG["python"], "-I", str(kit / "nalp-say.py"), label] + mode, cwd=str(kit), stdout=log, stderr=subprocess.STDOUT, timeout=900).returncode
    try: return summary(label, time.time() - t0)
    except FileNotFoundError: return {"error": "session produced no result (coordinator rc %s). See runs/%s-out.txt in the kit." % (rc, label), "label": label}


def _queue(args):
    """Mac B: write the messages to this Mac's outbox. No audio. They go out in the coordinator's next collect session."""
    conv, box = _kit_module("conv"), _shared() / "from-gsd" / "outbox.txt"
    msgs = [_to_bytes(conv, m) for m in args.get("messages") or []]
    if not msgs or sum(-(-len(b) // 15) for b in msgs) > 40: return {"error": "give 1 or more messages, at most 600 bytes in total"}
    tmp = box.with_suffix(".tmp")
    tmp.write_text("".join(b.hex() + "\n" for b in msgs))
    os.replace(tmp, box)
    return {"role": "B", "queued": [{"hex": b.hex(), "text": conv.text(b), "bytes": len(b)} for b in msgs], "outbox": str(box),
            "note": "Nothing was played. The coordinator Mac sends these in its next collect session. Queueing again replaces them."}


_ITEM = "NMN-1 text such as (? (× 6 7)) or (≔ #1 (+ 2 3)), or the same message as hex. ASCII * - / := are accepted for × − ÷ ≔."
_LBL = {"type": "string", "description": "Session name: lower-case letters, digits, dashes."}
_MSGS = {"type": "array", "items": {"type": "string"}, "description": "Messages in order, at most 40. Each: " + _ITEM}
SCHEMAS = {
    "nalp_codec": {"name": "nalp_codec", "description": "Convert NMN-1 (neuralese) messages between readable text and wire bytes. No audio, no side effects. Use it to compose or read a message for the NALP link and to see its size.",
                   "parameters": {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "string"}, "description": _ITEM}}, "required": ["items"]}},
    "nalp_status": {"name": "nalp_status", "description": "Read-only. Without label: which role this Mac has on the NALP audio link, the recent sessions, and on the coordinator Mac whether both Macs are ready (it cannot tell whether the room is clear). With label: what that session delivered, decoded to text.",
                    "parameters": {"type": "object", "properties": {"label": _LBL}}},
}
_TALK = {
    "A": {"name": "nalp_talk", "description": "Hold one live session with the neighbour Mac over the NALP 3.0 inaudible audio link. PLAYS AUDIO on both Macs for 1 to 7 minutes; refuses unless room_clear is true. Give exactly one of: messages (a conversation: each message is a turn, the neighbour answers on air), selftest (the fixed 20-turn test), collect (fetch what the neighbour's agent queued). Returns the replies, a per-turn record, whether the session counts, and speed figures.",
          "parameters": {"type": "object", "properties": {
              "messages": _MSGS,
              "selftest": {"type": "boolean", "description": "Run the fixed 20-turn test conversation."},
              "collect": {"type": "boolean", "description": "Fetch the messages the neighbour's agent queued with its own nalp_talk."},
              "room_clear": {"type": "boolean", "description": "true only if the operator has confirmed the room is clear for this session. Anything else refuses."},
              "label": dict(_LBL, description=_LBL["description"] + " Optional. Must be new.")},
              "required": ["room_clear"]}},
    "B": {"name": "nalp_talk", "description": "Queue messages for the neighbour Mac on the NALP audio link. Plays nothing: this Mac answers, and the coordinator Mac sends the queue in its next collect session. Queueing again replaces what was queued.",
          "parameters": {"type": "object", "properties": {"messages": _MSGS}, "required": ["messages"]}},
}


def register(ctx):
    for key in _CFG:
        try: _CFG[key] = ctx.get_config(key) or _CFG[key]
        except Exception: pass
    schemas = dict(SCHEMAS, nalp_talk=_TALK[_role()])
    for name, fn in (("nalp_codec", codec), ("nalp_status", status), ("nalp_talk", talk)):
        ctx.register_tool(name=name, toolset="nalp-link", schema=schemas[name], handler=_safe(fn))
    skill = Path(__file__).parent / "skills" / "nalp-link" / "SKILL.md"
    if skill.exists(): ctx.register_skill("nalp-link", skill)

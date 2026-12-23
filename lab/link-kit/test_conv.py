"""Software test of the conversation layer. No audio.  usage: python3 test_conv.py"""
import conv, nmn

def talk(a, b, tamper=None):
    """Lossless in-order exchange. tamper(turn_index, bytes) may change a message in flight."""
    m, src, dst, k = a.start(), a, b, 0
    while m is not None:
        if tamper: m = tamper(k, m)
        m, src, dst, k = dst.on_message(m), dst, src, k + 1
    return k

a, b = conv.agent({"script": "m6", "initiator": "A"}, "A"), conv.agent({"script": "m6", "initiator": "A"}, "B")
assert talk(a, b) == 20
ra, rb = a.report(), b.report()
assert ra["turns_sent"] == rb["turns_sent"] == 10 and a.done() and b.done()
assert ra["transcript_sha256"] == rb["transcript_sha256"] and ra["ctx"] == rb["ctx"]
assert ra["macros"] == rb["macros"] == {"1": "(× 12 12)", "9": "(− 20 6)"}
assert ra["heard"][-1]["end_hash_match"] and ra["heard"][-1]["ctx_match"]
assert rb["heard"][-1]["end_hash_match"] and rb["heard"][-1]["ctx_match"]
assert [s["u"] for s in ra["sent"]] == ["UND", "UND", "UND", "UND", "NUN 1", "UND", "UND", "UND", "UND", "UND"]
assert ra["sent"][4]["nun_symbols"] == [9] and ra["sent"][4]["unknown_symbols_sent"] == [9]
assert ra["sent"][6]["unknown_symbols_sent"] == [] and ra["sent"][3]["unknown_symbols_sent"] == []
assert [s["a"] for s in ra["sent"]] == [None, "⇐", None, "⇐", None, None, "⇐", "⚠ 7", "⇐", None]
assert [s["a"] for s in rb["sent"] if s["needs_a"]] == ["✓", "✓", "✓", "✓"]
assert [h["text"] for h in ra["heard"]][1::2][:2] == ["(UND 1) ; (⇐ 42)", "(UND 3) ; (⇐ 145)"]
assert all(s["bytes"] <= 30 for s in ra["sent"] + rb["sent"])                    # at most 2 link chunks per turn
for r in (ra, rb):
    for s in r["sent"]: assert nmn.decode_all(bytes.fromhex(s["hex"]))            # every wire message is legal NMN-1
print("20 turns ok;", sum(s["bytes"] for s in ra["sent"]), "+", sum(s["bytes"] for s in rb["sent"]), "bytes; transcript", ra["transcript_sha256"][:16])
for i, (x, y) in enumerate(zip(ra["sent"], rb["sent"])): print("  A%d %-44s B%d %s" % (i, x["text"], i, y["text"]))

# A message changed in flight (as if the transport tag had failed to catch it): the hashes must disagree.
a, b = conv.agent({"script": "m6", "initiator": "A"}, "A"), conv.agent({"script": "m6", "initiator": "A"}, "B")
talk(a, b, lambda k, m: bytes.fromhex("48e055") if m.hex().endswith("48e054") else m)      # B's 42 becomes 43
assert a.report()["transcript_sha256"] != b.report()["transcript_sha256"]
assert "✗" in a.report()["sent"][2]["text"] and not b.report()["heard"][-1]["end_hash_match"]

# Reason codes: parse error, too long, context mismatch, table hash mismatch.
p = conv.Peer("B")
assert conv.text(p.on_message(bytes.fromhex("41"))) == "(NUN 0 2)"
assert conv.text(p.on_message(bytes([0xE5, 61]) + bytes(61))) == "(NUN 1 4)"
assert conv.text(p.on_message(conv.enc([(conv.CTX, b"\0\0\0\0"), ("?", 1)]))) == "(NUN 2 3)"
assert conv.text(p.on_message(nmn.encode(("⌘", b"\0\0\0\0", 1)))) == "(UND 3) ; (⚠ 3)"
assert p.on_message(conv.enc([(conv.UND, 0)])) is None                                   # a bare ack is not answered
print("negative cases ok")

# Text round trip, and a caller-supplied conversation.
for r in (ra, rb):
    for s in r["sent"]: assert conv.enc(conv.parse(s["text"])).hex() == s["hex"], s["text"]
assert conv.enc(conv.parse("(? (* 6 7))")).hex() == "4116d6d7" and conv.enc(conv.parse("(:= #1 (- 20 6))")) == conv.enc(conv.parse("(≔ #1 (− 20 6))"))
for bad in ("(? (× 6))", "(nope 1)", "(? (× 6 7)", "seven"):
    try: conv.parse(bad); raise SystemExit("parsed: " + bad)
    except ValueError: pass
spec = {"script": "turns", "initiator": "A", "turns": [conv.enc(conv.parse(x)).hex() for x in ("(? (+ 2 3))", "(≔ #5 (× 9 9))", "(? (− #5 1))", "(⊢ (= 1 1))")]}
a, b = conv.agent(spec, "A"), conv.agent(spec, "B")
assert talk(a, b) == 12 and a.done() and b.done() and a.report()["transcript_sha256"] == b.report()["transcript_sha256"]
assert [h["text"] for h in a.report()["heard"]][1:5] == ["(UND 1) ; (⇐ 5)", "(UND 2)", "(UND 3) ; (⇐ 80)", "(UND 4)"]
print("parse and custom turns ok")

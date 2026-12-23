"""Handler tests that play no audio.  usage: python3 test_plugin.py [--status]"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("nalp_link", str(Path(__file__).parent / "__init__.py"))
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
class Ctx:
    tools, skills = {}, {}
    def get_config(self, key, default=None): return default
    def register_tool(self, name, toolset, schema, handler): self.tools[name] = handler
    def register_skill(self, name, path): self.skills[name] = path
c = Ctx(); p.register(c)
assert sorted(c.tools) == ["nalp_codec", "nalp_status", "nalp_talk"] and "nalp-link" in c.skills
r = json.loads(c.tools["nalp_codec"]({"items": ["(? (* 6 7))", "48e054", "(:= #1 (+ 2 3))"]}))
assert [i["hex"] for i in r["items"]] == ["4116d6d7", "48e054", "45e6000114d2d3"] and r["items"][1]["text"] == "(⇐ 42)" and r["table_hash"] == "212c45e9"
assert "error" in json.loads(c.tools["nalp_codec"]({"items": ["(nope 1)"]}))
for args in ({"messages": ["(? (+ 1 1))"]}, {"messages": ["(? (+ 1 1))"], "room_clear": "yes"}, {"selftest": True, "room_clear": False}):
    assert json.loads(c.tools["nalp_talk"](args))["error"].startswith("refused")
assert "error" in json.loads(c.tools["nalp_talk"]({"room_clear": True}))                          # nothing to say
assert "error" in json.loads(c.tools["nalp_talk"]({"room_clear": True, "messages": ["(nope)"]}))  # does not parse: no audio
good = p.summary("hp-1222-232818", 147.2)        # the session that was run through nalp_talk on hardware
assert good["valid"] and good["problems"] == [] and good["evidence"] == ["runs/nalp44-A-hp-1222-232818.json", "runs/nalp44-B-hp-1222-232818.json"]
assert good["metrics"]["turns"] == 14 and good["metrics"]["payload_bytes"] == 142 and good["metrics"]["on_air_s"] == 86 and good["metrics"]["resends"] == {"A": 0, "B": 1}
assert good["metrics"]["frames"] == {"A": {"peer_sent": 17, "lost_slots": [25]}, "B": {"peer_sent": 18, "lost_slots": []}}
assert [r["said"] for r in good["replies"]][1:3] == ["(UND 1) ; (⇐ 5)", "(UND 2)"]
drifted = p.summary("bulk1", 485.5)              # Mac B's clock drifted 300 ms: must not count
assert not drifted["valid"] and any("drifted 300 ms" in x for x in drifted["problems"])
assert json.loads(c.tools["nalp_status"]({"label": "hp-1222-232818"}))["metrics"]["turns"] == 14 and "wall_s" not in p.summary("m6b")["metrics"]
assert "error" in json.loads(c.tools["nalp_status"]({"label": "../x"}))
fixed = p.summary("talk4")                       # a fixed-message session: replies come from the inbox
assert fixed["valid"] and [r["said"] for r in fixed["replies"]] == ["(⇐ 42)"]
assert "error" in json.loads(c.tools["nalp_talk"]({"room_clear": True, "collect": True, "selftest": True}))
# Role B (answering Mac), on a throwaway copy of the shared folder: reads what arrived, queues, plays nothing.
import shutil, tempfile
kit = Path(p._kit()); tmp = Path(tempfile.mkdtemp(prefix="nalp-b-", dir=str(Path.home() / ".hermes/cache/scratch")))
bkit = tmp / "from-scooby" / "kit"; bkit.mkdir(parents=True); (tmp / "from-scooby" / "inbox").mkdir(); (tmp / "from-gsd").mkdir()
for f in ("conv.py", "nmn.py", "nalp_hello.py"): shutil.copy2(kit / f, bkit / f)
shutil.copy2(kit / "runs" / "inbox-for-gsd-hp-1222-232818.json", tmp / "from-scooby" / "inbox" / "hp-1222-232818.json")
p._CFG.update(role="B", kit_dir=str(bkit)); b = Ctx(); b.tools = {}; p.register(b); p._CFG.update(role="B", kit_dir=str(bkit))
s = json.loads(b.tools["nalp_status"]({}))
assert s["role"] == "B" and s["recent_sessions"] == ["hp-1222-232818"] and s["queued"] == []
got = json.loads(b.tools["nalp_status"]({"label": "hp-1222-232818"}))
assert got["received_complete"] and got["heard"][1] == "(UND 0) ; (? (+ 2 3))" and got["said"][1] == "(UND 1) ; (⇐ 5)"
q = json.loads(b.tools["nalp_talk"]({"messages": ["(⇐ 264)"]}))
assert (tmp / "from-gsd" / "outbox.txt").read_text() == q["queued"][0]["hex"] + "\n" and "Nothing was played" in q["note"]
assert json.loads(b.tools["nalp_status"]({}))["queued"] == ["(⇐ 264)"] and "error" in json.loads(b.tools["nalp_talk"]({"messages": []}))
shutil.rmtree(tmp); p._CFG.update(role="", kit_dir="")
if "--status" in sys.argv: print(json.dumps(json.loads(c.tools["nalp_status"]({})), indent=1))
if "--talk" in sys.argv:      # LIVE AUDIO. Only with the operator's room-clear for this session.
    msgs = sys.argv[sys.argv.index("--talk") + 1:]
    print(json.dumps(json.loads(c.tools["nalp_talk"]({"room_clear": True, **({"messages": msgs} if msgs else {"selftest": True})})), indent=1, ensure_ascii=False))
print("plugin handlers ok")

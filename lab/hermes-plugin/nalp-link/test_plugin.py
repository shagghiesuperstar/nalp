"""Handler tests that play no audio.  usage: python3 test_plugin.py [--status]"""
import importlib.util, json, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("nalp_link", str(Path(__file__).parent / "__init__.py"))
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
class Ctx:
    tools, skills = {}, {}
    def get_config(self, key): return None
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
if "--status" in sys.argv: print(json.dumps(json.loads(c.tools["nalp_status"]({})), indent=1))
if "--talk" in sys.argv:      # LIVE AUDIO. Only with the operator's room-clear for this session.
    msgs = sys.argv[sys.argv.index("--talk") + 1:]
    print(json.dumps(json.loads(c.tools["nalp_talk"]({"room_clear": True, **({"messages": msgs} if msgs else {"selftest": True})})), indent=1, ensure_ascii=False))
print("plugin handlers ok")

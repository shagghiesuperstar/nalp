# Efficiency and comprehension test, 2026-12-23

No audio was played for this test. The operator did not answer the room-clear question, so the link part ran in the simulator.

## 1. Link, simulator (`sim44_round.py ERASE SEED conv $(cat turns.hex)`), 12 questions, seeds 11 to 14

| Frames erased | Conversations finished | Questions answered right | Wrong answers | Mean slots (2 s each) |
|---|---|---|---|---|
| 0 % | 4 of 4 | 48 of 48 | 0 | 97 |
| 10 % | 4 of 4 | 48 of 48 | 0 | 113 |
| 20 % | 4 of 4 | 48 of 48 | 0 | 158 |
| 30 % | 2 of 4 | 46 of 48 | 0 | 184 |
| 40 % | 0 of 4 | 38 of 48 | 0 | 200 (limit) |

- "Right" means the reply equals the expected reply fixed in `score.py` before scoring.
- One clean conversation is 28 turns and 266 bytes (638 characters in readable form).
- Known gap: the answering side is a reflex agent with no division. `(? (÷ 144 12))` gets `(⚠ 7)` (understood, cannot do), the same as `(? (÷ 5 0))`.

## 2. Hermes agents using the plugin tools (`hermes chat -t nalp-link`)

- Mac A (Scooby, role A): `scooby-prompt.txt` -> `scooby-agent-out.txt`. 44 s. Read status, judged `hp-1222-232818` valid and `bulk1` invalid for the right reason, decoded and encoded correctly, and did not call `nalp_talk` because the room was not cleared. A placeholder process named like `nalp-say.py` ran during the test, so the plugin could not have opened a session even if asked (`scooby-agent-test.sh`).
- Mac B (GSD, role B): `gsd-prompt.txt` -> `gsd-agent-out.txt`. 52 s, on the fallback model (primary auth failed on that Mac). Read what it heard and said in `hp-1222-232818`, worked out 12 x 22 = 264, encoded it as `48e09004` and queued it. Nothing was played.
- Both agents said the tool output did not explain `NUN n k x`. A one-line `legend` was added to the session read-out afterwards.

## 3. What this does not show

- No live run of this question set. Slots and loss are simulated; the simulator erases whole frames at random and does not model the room.
- The MCP comparison in the README is reasoned, not measured.
- One model run per Mac. Not a statistical result.

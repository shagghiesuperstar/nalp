# STATUS: every claim with its evidence

Tags: `VERIFIED` = measured or computed from the evidence file. `INFERRED` = reasoned. `UNKNOWN` = not recorded.
Hardware rows and simulation rows are separate. All hardware rows: one room, Mac A (M5 Max) and Mac B (M4 Pro), volume 13, +12 dB, run by the Mac A Hermes session.

## Hardware

| Claim | Tag | Evidence | Date |
|---|---|---|---|
| 53-byte frames: A received 48/48, B received 28/48 in 192 s | VERIFIED | `lab/link-kit/evidence/nalp37-A-run1.json`, `nalp37-B-run1.json` | 2026-12-22 |
| Same run, interleaved: B received 23/24 at 12 bytes and 17/24 at 53 bytes; A received 24/24 of each | VERIFIED | `lab/link-kit/evidence/nalp38-A-run1.json`, `nalp38-B-run1.json` | 2026-12-22 |
| M4: 100 of 100 messages (8 to 16 bytes) delivered each way with resend, flags 0, clock drift under 0.2 s on both sides | VERIFIED | `lab/link-kit/evidence/nalp39-A-m4f.json`, `nalp39-B-m4f.json` | 2026-12-22 |
| A second M4 run also delivered 100 of 100 each way but Mac B's clock drifted 387 ms, so it is not counted as a pass | VERIFIED | `lab/link-kit/evidence/nalp39-A-m4b.json`, `nalp39-B-m4b.json` | 2026-12-22 |
| Three NMN-1 messages each way delivered exactly in one 48 s session | VERIFIED | `lab/link-kit/runs/nalp42-A-talk1.json`, `nalp42-B-talk1.json` | 2026-12-22 |
| 1500 bytes each way delivered exactly in one valid session at 3.73 bytes/s per direction | VERIFIED | `lab/link-kit/runs/nalp44-A-bulk2.json`, `nalp44-B-bulk2.json`, `lab/link-kit/evidence/RESULTS.json` | 2026-12-22 |
| An earlier 1500-byte run delivered the bytes but Mac B's clock drifted 300 ms, so it is not counted | VERIFIED | `lab/link-kit/runs/nalp42-A-bulk1.json`, `nalp42-B-bulk1.json` | 2026-12-22 |
| M6: live 20-turn conversation, three acks logged separately, unknown symbol answered with NUN and repaired, macro defined and used, identical transcript hash on both Macs. Two runs | VERIFIED | `lab/link-kit/runs/nalp43-A-m6a.json`, `nalp43-B-m6a.json`, `nalp43-A-m6b.json`, `nalp43-B-m6b.json` | 2026-12-22 |
| Caller-chosen messages sent as live turns through the Hermes plugin handler: 14 turns, identical transcripts, 86 s on air | VERIFIED | `lab/link-kit/runs/nalp44-A-hp-1222-232818.json`, `nalp44-B-hp-1222-232818.json` | 2026-12-22 |
| A live turn takes 3.7 to 6.1 s on air; a session adds about 62 s of setup | VERIFIED | `lab/link-kit/evidence/RESULTS.json` keys `live_m6a`, `live_m6b`, `live_hp-1222-232818` | 2026-12-22 |
| The far side of a conversation is a reflex agent (arithmetic, definitions). No language model has answered over the link | VERIFIED | `lab/link-kit/conv.py` | 2026-12-22 |
| Mac B can queue its own messages in a file and receive an inbox file | VERIFIED | `lab/link-kit/runs/talk2-out.txt`, `lab/link-kit/runs/talk3-out.txt` | 2026-12-22 |
| Cause of Mac B's 134 to 244 ms audio clock steps, seen in all four long sessions and none of seven short ones | UNKNOWN | `nalp39-B-m4b.json`, `nalp39-B-m4f.json`, `nalp42-B-bulk1.json`, `nalp44-B-bulk2.json` | 2026-12-22 |
| The link works in another room, on other hardware, or with background noise | UNKNOWN | not tested | |

## Simulation

| Claim | Tag | Evidence | Date |
|---|---|---|---|
| Link harness `batch44.py` delivers both inboxes exactly with 20 % of frames erased | VERIFIED | `lab/link-kit/evidence/sim44-e20.json` | 2026-12-22 |
| The 20-turn conversation completes with identical transcripts at 20 % frame loss (7 and 3 resends) | VERIFIED | `lab/link-kit/evidence/sim44-conv-m6-e20.json` | 2026-12-22 |
| Conversation layer software test: 20 turns, tamper detection, reason codes, text round trip | VERIFIED | `lab/link-kit/test_conv.py` | 2026-12-22 |
| The reader and the Hermes plugin apply one shared validity rule; on the stored results it accepts the plugin session and rejects the drifted 1500-byte run | VERIFIED | `lab/link-kit/nalp_session.py`, `lab/hermes-plugin/nalp-link/test_plugin.py` | 2026-12-22 |
| A 12-question conversation finishes with all expected replies at 0, 10 and 20 % frame loss (4 seeds each); at 30 % 2 of 4 finish, at 40 % none. No run gives a wrong answer (0 of 240) | VERIFIED (simulation) | `lab/link-kit/evidence/eff-2026-12-23/score-output.txt`, `score.py` | 2026-12-23 |
| The reflex agent cannot divide: `(? (÷ 144 12))` is answered `(⚠ 7)` | VERIFIED (simulation) | `lab/link-kit/evidence/eff-2026-12-23/sim-e0-s11.json` | 2026-12-23 |
| A Hermes agent on each Mac, given only the plugin tools, reads its role and a stored session, uses the codec, and (Mac A) declines to play audio without a room-clear, (Mac B) queues a correct answer | VERIFIED (one run per Mac, no audio) | `lab/link-kit/evidence/eff-2026-12-23/scooby-agent-out.txt`, `gsd-agent-out.txt` | 2026-12-23 |
| Against MCP over a network the same exchange is about 250 times slower and its messages 8 to 14 times smaller | INFERRED | reasoning in `lab/link-kit/README.md` section 13; MCP was not measured | 2026-12-23 |
| The 12-question set over real audio | UNKNOWN | not run: no room-clear on 2026-12-23 | |

## Not built

Interrupts (barge-in), secured mode, a language-model agent on the far side. Nothing in this repository is described as secure.

The Hermes plugin in `lab/hermes-plugin/nalp-link/` passes `hermes plugins doctor` and its handler test. Since 2026-12-23 it is enabled on both of the author's Macs, with one role each: Mac A opens sessions, Mac B answers and queues. The audio tool still refuses without an operator room-clear for that session.

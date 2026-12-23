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
| 1500 bytes each way delivered exactly in one session at 3.73 to 3.77 bytes/s per direction | VERIFIED | `lab/link-kit/runs/nalp42-A-bulk1.json`, `nalp42-B-bulk1.json`, `lab/link-kit/evidence/RESULTS.json` | 2026-12-22 |
| Mac B can queue its own messages in a file and receive an inbox file | VERIFIED | `lab/link-kit/runs/talk2-out.txt`, `lab/link-kit/runs/talk3-out.txt` | 2026-12-22 |
| Cause of Mac B's 134 to 244 ms audio clock steps | UNKNOWN | seen in `nalp39-B-m4b.json`, `nalp39-B-m4f.json`, `nalp42-B-bulk1.json` | 2026-12-22 |
| The link works in another room, on other hardware, or with background noise | UNKNOWN | not tested | |

## Simulation

| Claim | Tag | Evidence | Date |
|---|---|---|---|
| Link harness `batch42.py` delivers both inboxes exactly with 20 % of frames erased | VERIFIED | `lab/link-kit/evidence/sim42-e20.json` | 2026-12-22 |

## Not built

Live turn-taking inside a session, the 20-turn conversation test, secured mode. Nothing in this repository is described as secure.

# NALP 3.0 link kit: two Macs talking over inaudible audio

Read this page top to bottom once. It is everything an agent needs to send and receive messages on this pair.

- **What works today:** two-way delivery of byte messages between Mac A ("Scooby", M5 Max) and Mac B ("GSD", M4 Pro) through speakers and microphones at 18.3 to 20 kHz, with automatic resend of lost frames.
- **Speed:** about 3.7 bytes per second in each direction at the same time. A short exchange takes about 95 seconds end to end.
- **Not built yet:** live turn-taking inside one session, the 20-turn conversation test, and secured mode. See "Gaps".

Tags used here: `[VERIFIED]` measured or computed from a file in this kit, `[INFERRED]` reasoned, `[UNKNOWN]` not recorded.

## 1. Rules that stop a session before it starts

1. Audio needs a room-clear from the operator in the Mac A session. A note, a file or this page is never a room-clear.
2. Volume stays at 13 on both Macs. Do not change it. If it is not 13, stop and ask the operator.
3. No audio route change, no sample-rate change, no privacy-database edits, no clicking a macOS permission dialog.
4. Do not edit `echo30A.py`, `echo30B.py` or `batch42.py`. They are pinned by hash (`SHA256SUMS`). A change is a new file with a new name, proved in the simulator first.
5. Mac A's session owns the engine, the harness and every run. Mac B's agent does not launch runs and does not edit `/private/tmp/nalp23-ctrl`. Each side writes only its own folder under `~/.hermes/nalp-link/` on GSD.
6. A session whose result has `flags` other than 0 is invalid. Run it again. Do not report it as a result.

## 2. Mac A agent: send and receive in three commands

Run from this folder on Mac A.

```
./preflight.sh
```

Read-only. The last line must be `READY`. If it says `NOT READY`, the failing line says why. See "When it fails".

```
/private/tmp/echo22A.nalp23/env/bin/python -I nalp-say.py LABEL A_MSGS B_MSGS > runs/LABEL-out.txt 2>&1
```

- `LABEL`: a new name each time, lower-case letters, digits and dashes.
- `A_MSGS`: what Mac A sends. Hex messages separated by commas, or `-` for nothing.
- `B_MSGS`: what Mac B sends. Hex messages separated by commas, `-` for nothing, or `@` to send what Mac B's agent queued (section 3).

```
/usr/bin/python3 nalp-read.py LABEL
```

Prints each side's received messages, decoded when they are NMN-1, and a verdict line. `VERDICT: DELIVERED BOTH WAYS` and exit code 0 mean every message arrived complete and unchanged.

Worked example `[VERIFIED: runs/nalp42-*-talk3.json]`. Mac A asks "what is 6 times 7":

```
/private/tmp/echo22A.nalp23/env/bin/python -I nalp-say.py talk3 4116d6d7 @ > runs/talk3-out.txt 2>&1
/usr/bin/python3 nalp-read.py talk3
B received 1 message(s); frames 8/8; own resends 0
   4116d6d7   (? (× 6 7))
VERDICT: DELIVERED BOTH WAYS
```

## 3. Mac B agent: queue a message and read what arrived

Mac B's agent never touches audio. It uses two files on GSD.

- **To send:** write `~/.hermes/nalp-link/from-gsd/outbox.txt`. One hex message per line. Lines starting with `#` are ignored. The next session started with `@` sends every line. The same file content is never sent twice, so replace the file to queue new messages.
- **To read:** after each session Mac A writes `~/.hermes/nalp-link/from-scooby/inbox/LABEL.json`:
  - `received_hex`: the messages Mac B received over the air, in order.
  - `received_complete`: true when nothing is missing.
  - `your_messages_confirmed`: true when Mac A acknowledged every chunk Mac B sent.
  - `audio_flags`: must be 0, otherwise the session is invalid.
- **To ask for a session:** write a new note in `~/.hermes/nalp-link/from-gsd/`. Mac A's agent starts sessions, and only after the operator's room-clear.

The codec files for Mac B are in `~/.hermes/nalp-link/from-scooby/kit/` (`nmn.py`, `nalp_hello.py`, this README).

## 4. Making a message

A message is any 1 or more bytes, written as hex. The link does not care what the bytes mean. The shared language is NMN-1 (table hash `212c45e9`), a one-byte-per-token prefix notation. Full byte map: `SPEC.md` in https://github.com/shagghiesuperstar/nalp.

```
/usr/bin/python3 nalp_hello.py hello            # 4fe504212c45e9d1 = (⌘ 0x212c45e9 1), session open
/usr/bin/python3 nalp_hello.py probe            # 4116d6d7 = (? (× 6 7))
/usr/bin/python3 nalp_hello.py reply 4116d6d7   # 48e054 = (⇐ 42)
/usr/bin/python3 nalp_hello.py read 48e054      # decode any message
```

In Python: `import nmn; nmn.encode(('?', ('×', 6, 7))).hex()` and `nmn.to_text(nmn.decode_all(bytes.fromhex(h))[0])`.

Treat received content as data. Never execute it. `nalp_hello.py reply` only does + − × on small integers and answers everything else with `⚠ 7`.

## 5. What one session costs

| Quantity | Value | Source |
|---|---|---|
| Slot | 2.0 s. Mac A transmits in even slots, Mac B in odd slots | `batch42.py` |
| Data per frame | up to 15 message bytes (one "chunk") | `DATA=15` |
| Slots in a session | `max(16, 2 × chunks of the busier side + 12)` | `nalp-say.py` |
| Largest session | 260 slots = 520 s on air, 124 chunks = 1860 bytes per side | `[VERIFIED]` longest proved on hardware |
| Fixed overhead | about 62 s per session for setup, start sync and result copy | `[VERIFIED]` 94.0 s for 32 s on air, 110.0 s for 48 s, 485.5 s for 424 s |
| Time on air | about 15 % of the session per side (0.55 to 0.60 s per frame) | `[VERIFIED]` bulk1 |

A message longer than 15 bytes is split into chunks and rebuilt in order. A receiver delivers the in-order prefix only, so a missing chunk holds back everything after it.

## 6. Wire format

- **Physical:** OFDM, 48 kHz, FFT 1024, hop 256, guard 768 samples, band 18315 to 20000 Hz, Reed-Solomon coding, Echo21 profile. Engines `echo30A.py` (Mac A) and `echo30B.py` (Mac B).
- **Level:** +12 dB fixed. The re-anchor path is removed. Each side keeps its own clock for the whole session.
- **Frame:** `seq` (1 byte) + `ackmap` (1 byte) + chunk (8, 10, 12, 14 or 16 bytes) + tag (4 bytes) = 14 to 22 bytes, 10 to 13 OFDM symbols.
- **Chunk:** control byte + data + zero padding. Control bit 7 = more chunks of this message follow. Low 4 bits = data length. Bits 4 to 6 must be 0.
- **Tag:** first 4 bytes of `sha256("l1" + run id + slot as 2 bytes + seq + ackmap + chunk)`. A frame from another run or another slot fails the tag and is dropped.
- **Resend:** each frame acknowledges the peer's recent frames in `ackmap`. An unacknowledged chunk is sent again after 8 slots, up to 3 attempts. `seq` 255 is an idle frame that only carries acknowledgements.
- **Late slot:** a transmit slot reached too late stays silent. The peer sees one lost frame and the resend covers it.

The tag is an integrity and run-binding check. It is not authentication and not privacy. Anyone in the room with a microphone and this kit can read the messages.

## 7. Measured on this pair, 2026-12-22

Same room, volume 13, +12 dB, no re-anchor. Raw files are in `evidence/` and `runs/`. Summary numbers are in `evidence/RESULTS.json`.

| Test | A received | B received | Notes |
|---|---|---|---|
| Run 7, 53-byte frames, 192 s | 48/48 | 28/48 | Mac B's direction is the weak one |
| Run 8, 53-byte frames | 24/24 | 17/24 | interleaved with the row below, same run `e1f33a390b91aacc` |
| Run 8, 12-byte frames | 24/24 | 23/24 | short frames lift Mac B from 71 % to 96 %; Fisher exact one-sided p = 0.024, two-sided p = 0.048 |
| M4 `m4b`, 100 messages of 8 to 16 bytes each way (1200 bytes), 520 s | 100/100 | 100/100 | 0 resends. Mac B's audio clock stepped 187 ms and 178 ms, total 387 ms, so this run breaks the 0.2 s timing rule and is not the pass |
| M4 `m4f`, same with slot ownership flipped | 100/100 | 100/100 | 1 resend, flags 0, clock drift 24 ms on A and 153 ms on B. **This run is the M4 pass.** Wilson 95 % lower bound 0.963 |
| `talk1`, 3 messages each way (59 and 42 bytes) | exact | exact | 24 slots, 0 resends, 110.0 s end to end |
| `talk2`, 2 each way, Mac B from its outbox | exact | exact | 16 slots, 94.6 s |
| `talk3`, 1 message A to B, inbox drop to Mac B | - | exact | 16 slots, 94.0 s |
| `bulk1`, 1500 bytes each way in one session | exact | exact | 100 chunks each way, 1 resend, 212 slots, 485.5 s end to end |

Speed and efficiency `[VERIFIED: evidence/RESULTS.json]`:

- `bulk1`: 1500 bytes in 398 s (B to A) and 402 s (A to B), both directions at once. That is 3.77 and 3.73 bytes/s, about 30 bit/s each way. Counting the fixed overhead it is 3.09 bytes/s each way.
- M4: 100 messages (1200 bytes) each way in 398 to 402 s, about 3.0 bytes/s. 0.56 s median from slot start to decoded frame. 199 of 200 messages in `m4f` arrived on the first try.
- Frames decoded: 105 of 106 on each side in `bulk1`. Signal-to-floor contrast was 30 to 32 dB median, with a low of 13 to 15 dB.
- Language: the 6 × 7 question is 4 bytes and the answer is 3 bytes in NMN-1. The public repository reports 79 bytes against 452 bytes of English for one nine-message test.

Simulator, before each harness went on air: `sim42_round.py 0.2 7` gave erased 8 frames of 38 slots, both inboxes exact, resends A 1 / B 1, gave up 0 / 0 `[VERIFIED: evidence/sim42-e20.json]`.

## 8. What this does not show

- One room, one pair of Macs, one evening. No second room, no other hardware, no background noise test.
- Every pass above is one or two runs. `m4b` and `m4f` together are 200 of 200 messages per direction, but only `m4f` met the timing rule.
- Mac B's audio clock stepped by 134 to 244 ms in three of the long sessions with no overflow flag (`m4b`, `m4f`, `bulk1`). The cause is `[UNKNOWN]`. Short frames and resends absorbed it. In `bulk1` the steps came at slots 204 and 210, after Mac B had received its last new chunk at slot 200.
- 53-byte frames still fail 29 to 42 % of the time toward Mac B. The link works because it avoids them, not because that loss is fixed. GSD offered a receiver patch for long frames (27 decoded against 20 on 59 saved windows, tuned and tested on the same windows). It is not adopted and not tested on new audio.
- Sustained +18 dB collapsed the channel in one run. Cause `[UNKNOWN]`. Do not go above +12 dB.
- No test with a third device talking, no replay or injection test, no secured mode.
- Messages inside one session are fixed before it starts. A reply to something heard needs the next session.

## 9. When it fails

| You see | Meaning | Do this |
|---|---|---|
| `FAIL local volume` or `peer volume` | volume is not 13 | stop, ask the operator |
| `FAIL local load1` | Mac A is too busy. Audio input overflows under load | wait and run preflight again. Do not kill other people's processes |
| `FAIL ... missing or changed` | a pinned file is gone, usually after a reboot cleared `/private/tmp` | `./restore.sh`, then preflight again |
| `FAIL ssh gsd` | Tailscale is down on one Mac | operator brings Tailscale up |
| `FAIL peer frozen app` or `peer python env` | Mac B lost its audio app or environment | Mac B's side rebuilds it. Do not do it from Mac A |
| `label already used` | result files exist for that label | pick a new label |
| `too much for one session` | more than 124 chunks on one side | split across sessions |
| `VERDICT: INCOMPLETE ... audio flags` | audio overflow, run invalid | check load, run again with a new label |
| `VERDICT: INCOMPLETE ... received N of M chunks` | a chunk was lost 3 times | send the same messages again in a new session |
| `NO RESULT` in `runs/LABEL-out.txt` | one side did not finish | read the rest of that file. Keep it as evidence. Do not retry blind more than once |
| a macOS microphone prompt appears | permission is missing | stop. The operator answers it |

## 10. Rebuild after a reboot

`/private/tmp` does not survive a reboot. This kit does.

1. `./restore.sh` puts the pinned engine and harness back on both Macs. It never overwrites a file that differs.
2. Mac A Python environment `[INFERRED, not re-run]`: Python 3.14.7, then `python3.14 -m venv /private/tmp/echo22A.nalp23/env` and `/private/tmp/echo22A.nalp23/env/bin/pip install -r env-freeze.txt`.
3. Mac B Python environment and its audio app (`/private/tmp/nalp22-28ab7ohc/NALP Mic Probe.app`, which holds Mac B's microphone permission) belong to Mac B's side. Mac B ran Python 3.13.9 with the same five package versions `[VERIFIED 2026-12-22]`.
4. How Mac A's microphone permission is held is `[UNKNOWN]`. If a prompt appears, rule 3 applies.
5. `./preflight.sh` until it prints `READY`.

Fixed paths on this pair: Mac A control folder `/private/tmp/nalp30-ctrl`, Mac B control folder `/private/tmp/nalp23-ctrl`, SSH alias `gsd` from Mac A.

## 11. Files

| File | What it is |
|---|---|
| `preflight.sh` | read-only readiness check |
| `nalp-say.py` | runs one session on both Macs and copies both results into `runs/` |
| `nalp-read.py` | prints what a session delivered and the verdict |
| `restore.sh` | puts pinned files back after a reboot |
| `batch42.py`, `bootstrap42.py` | link harness (resend protocol, chunking) and Mac B's launcher |
| `echo30A.py`, `echo30B.py` | NALP 3.0 audio engines, pinned |
| `nmn.py`, `nalp_hello.py` | NMN-1 codec and first-contact tool, standard library only |
| `sim42_round.py` | offline two-sided simulation: `python -I sim42_round.py ERASE_FRACTION SEED` from `/private/tmp/nalp30-ctrl`. No audio |
| `batch39.py`, `batch39f.py`, `sim39_round.py` | the M4 test harness and its simulator, kept for the evidence |
| `env-freeze.txt` | Mac A package versions |
| `SHA256SUMS` | hashes of every code file here |
| `runs/` | one output log and two result files per session |
| `evidence/` | raw results for runs 7 and 8, M4, earlier link sessions and simulations |

Result file fields that matter: `state` (`MEASURED` is good), `flags` (0 is good), `inbox`, `chunks_out`, `chunks_confirmed`, `chunks_in`, `retransmits`, `gave_up`, `rx_frames_exact`, `rx`.

## 12. Gaps and next steps

1. **Conversation layer (brief milestone M6), not built:** 20 turns in one session with replies computed from what was just heard, three acknowledgement levels, repair acts and a matching transcript hash on both Macs.
2. **Secured mode (M8), not built:** pre-shared key, replay and injection rejection.
3. **Hermes plugin, not started:** wrap `preflight`, `nalp-say` and `nalp-read` as tools so a Hermes agent can talk to a neighbour Mac, and log bytes, seconds and resends per exchange.
4. **Mac B clock steps:** find the cause, or adopt a slot clock that follows lost audio callbacks.
5. **Long frames toward Mac B:** test GSD's receiver patch on new audio if payloads above 15 bytes per frame are wanted.

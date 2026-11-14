# Build log: session 5, the dsh trial

PLAN session 5 asks for the trial's numbers (VISION 18): findings per review, briefs sent twice, and the share of the Claude window used. One row per build phase.

| Phase | Brief | dsh time | dsh tokens (in / out / cache read) | Tests | Review findings | Sent twice | Fixed by |
|---|---|---|---|---|---|---|---|
| B1 skeleton | `.ds/brief_b1.md` | 20 min | 74k / 185k / 13.6M | 74 pass | 3 | no | Opus, about 40 lines |
| B2 the day | `.ds/brief_b2.md` | 37 min | 584k / 291k / 69.5M | 150 pass (151 after review) | 2 | no | Opus, about 70 lines and 1 deck card |
| B3 the night | `.ds/brief_b3.md` | 25 min | 622k / 198k / 50.7M | 218 pass (219 after review) | 1 | no | Opus, about 60 lines |
| Core review | Opus xhigh subagent | 20 min (Claude) | 195k subagent tokens, 145 tool uses | 219 pass | 20: 1 blocker, 4 major, 9 minor, 6 nits | no | dsh `fixcore` (`.ds/brief_fixcore.md`, 16 min, 150k / 67k / 12.6M): 12 findings, 237 pass; Opus: 4 in contract wording; 5 carried to B4, 1 to B7 |
| B4a the world, part 1 | `.ds/brief_b4a.md` | 34 min | 566k / 195k / 57.3M | 287 pass | 0 to fix; 3 notes (below) | no | none |
| B4b the world, part 2 | `.ds/brief_b4b.md` | 38 min | 632k / 177k / 63.5M | 388 pass | 1 to fix (data, by Opus); 4 notes (below) | no | none |
| B5a the web layer (parallel with B4c) | `.ds/brief_b5a.md` | 21 min | 80k / 165k / 9.8M | 79 room tests (82 after review) | 3, all found by the live smoke: expired system root broke TLS, extractor dropped every Wikipedia page, short excerpts; plus connection errors not mapped to refusals | no | Opus, about 70 lines |
| B4c index, facts, projects, go | `.ds/brief_b4c.md` | 46 min + 8 min follow-up | 719k / 216k / 51.1M + 38k / 36k / 9.0M | 539 (541 after review) | 4: swapped observe ranges, belt flag name, 24 fragment index cards, replay dropped a recorded world.fact call | yes, once (follow-up 1, the index cards) | Opus, about 60 lines; dsh follow-up for the cards |
| B5b room answers, habituation, lookup, looper buy | `.ds/brief_b5b.md` | 24 min | 463k / 150k / 51.0M | 593 (594 after review) | 2 minor: motoring weighted with the Intellect books (7.10 puts it in the rest), the buy step clamped the tin at 0 instead of skipping the purchase | no | Opus, about 15 lines |
| B6 measures: probes, questionnaire, quiz, voice counter, canaries, d_lex, divergence, cold store | `.ds/brief_b6.md` | 25 min | 438k / 175k / 44.8M | 650 | 2 minor: judge purposes had max_tokens 16-32 with thinking on (would truncate if reasoning counts), B5b's `world.py` radio/shelf loading was never committed | no | Opus, config + contracts 8.3 |
| B7a idea pipeline: harvest, stimuli, banality filter, lens, baseline, blind sheet, near calibration | `.ds/brief_b7a.md` | 35 min | 160k / 145k / 27.5M | 683 (685 after review) | 2 minor: the stimulus code copies the room's radio/shelf pick with no test tying it to `sim/room`; 7 of 10 `near` calibration items were same-domain paraphrases, so the P1 S2 cases were missing | no | Opus: mirror test, 9 partner pitches rewritten, contracts 9 |
| B7b cycle runner: run.json lock (M4), meter refresh, P9 pause and `add-letter`, forks as `run-days` child processes, cycle report | `.ds/brief_b7b.md` | 45 min | 195k / 105k / 25.8M | 698 (699 after review) | 1 minor: the report's cost total read only this cycle's idea log, so a run with `calibrate-near` or a second cycle would print `match: NO` on a live run | no | Opus: report reads every call log + test, contracts 3.11, 7.9, 9.5 |

## B1 review findings (2026-11-14)

1. **Cost lost to rounding.** Canonical JSON rounds floats to 4 places, so the worker rounded each call's cost to 0.0001 USD. A Flash call costs about 0.0002 USD, so the meter lost up to a quarter of each call, or all of it. Fix: costs are integer nano-dollars (`cost_nusd`) in the log, the meter and `run.json`; `cost_usd` stays, rounded, for reading. Contracts 3.11 and 3.13 changed.
2. **`ping` ran on V4 Pro with thinking at max**, only to make the rounded cost non-zero. Fix: `ping` runs on `deepseek-flash`, thinking off.
3. **An unpriced model cost 0 in silence**, which defeats the budget cap. Fix: the adapter raises.

**Checked by Opus.** `py -3.11 -m unittest discover -s tests`: 74 pass. `new-run` plus `ping` on `runs/b1check2`: reply "ready", 11 tokens in and 1 out, 4,500 nano-dollars (11 × 300 + 1 × 1,200 per 1M), one `model_call` entry, `run.json` `cost_nusd` 4500. `grep -rl "sk-"` over the run, `sim`, `tests` and `config`: nothing.

**Not checked.** Python 3.12 is not installed on the laptop. Prices are DeepSeek's peak rates (an upper bound); off-peak is half.

**For B4.** The calendar's `items` copy the 7.2 table text, such as "results are world draws". That text is for the harness. B4 replaces it with card and agenda ids, so none of it reaches her model.

## Data d1: shelf, radio, noise, IPIP (2026-11-14)

| Data | Brief | dsh time | dsh tokens (in / out / cache read) | Check | Review findings | Sent twice |
|---|---|---|---|---|---|---|
| d1 | `.ds/brief_d1.md` | 33 min | 397k / 179k / 57.8M | `check_data.py`: 0 failures | 0 | no |

**Read by Opus.** 10 shelf items, 20 radio items, 5 IPIP items (seeded sample), and the 300 noise words whole. The shelf excerpts are plain and timeless: 248 from Project Gutenberg, 152 from Wikipedia. The radio items carry no news and no lyrics.

**Not checked.** The worker matched only part of the 300 song years against a web source (Wikipedia rate-limited it). A wrong year in a radio line costs nothing in the run.

## Data d2: the event deck (2026-11-14)

| Data | Brief | dsh time | dsh tokens (in / out / cache read) | Check | Review findings | Sent twice |
|---|---|---|---|---|---|---|
| d2 | `.ds/brief_d2.md` | 32 min | 170k / 152k / 37.1M | `check_deck.py`: 0 failures, 1,005 cards | 1 in the brief, 0 in the deck; 3 for B4 | no |

**Read by Opus.** 30 cards (seeded sample). They are concrete, in the second person, and name no feelings; the options read as plain acts.

**Brief error (Opus).** The brief named her "Dorota Wrona"; she is Dorota Gawlik. The worker followed the design files and kept her surname out of card text.

**For B4's selection.**
1. 32 routine cards name Szymon or Natalia with windows past day 2. A card whose `people` holds a pupil may only go into a block where that pupil is taught that day and is `active`.
2. 215 P, S and W cards have beat `wake`, `free` or `social`. Contracts 4.2: such a card shows inside its own beat through the `event` slot. Selection must offer them there, not only at the event beat.
3. Cards set 1,320 distinct flags, and `needs` read 6 of them. The flags meet I7 but mostly record that a card was shown. That is acceptable; the person never sees flags.

## B2 review findings (2026-11-14)

1. **A verdict call for every pupil without one.** The worker ran `referee.verdict` for each taught pupil with no notebook entry. The nine starting pupils have 2 to 52 hours, so that cost 4 referee calls a day for nothing. Contracts 4.2 says "after a pupil's first lesson". Fix: the call runs only when the pupil had 0 hours before the lesson; new test `tests/test_verdict_rule.py`.
2. **`feelings.txt` was thin (brief error, Opus).** The brief asked for the seed §9.1 words and their kin, and the worker gave 70 words. glad, upset, worried, nervous and frustrated were missing. Fix: 121 words. The deck checker then found one card (`r_julia_fri_mother_office_call`, "worries"); its sentence is rewritten.

**Also recorded.** Contracts 2 now states the step numbers for harness-side calls inside a beat (1000 and up), which B2 chose and B3 follows.

**Checked by Opus.** `py -3.11 -m unittest discover -s tests`: 151 pass. Done check on `runs/b2check1`: days 1 to 3 made 8, 12 and 10 fake calls; `replay-day` day 2 printed OK; the day-2 log has 8 `beat_output` entries. `check_deck.py`: 0 failures. Read in full: `ops.py`, `runner.py`, `plan.py`, the routine, event, social and free-time beats, the slot budgets and the I1/I2/I6/I10 tests.

**For B3 and later.**
- The night stub restores nothing, so energy falls each day and day 3 has no free time. B3's night fixes this.
- The Mirogoszcz block counts 1 hour per pupil; town §11 has it run to 16:00 or 17:00 (B4, with the exam days).
- No earnings per lesson yet (`earned_month` stays 0); B4 with money.
- The E3 closing step of free time is not hooked in; B5 adds it.
- `config/default.json` holds both `free_time` (B2) and `free_time_steps` plus `energy_per_step` (B1); the code reads `free_time` first. Merge them in B4.
- Tag damping counts each card once per 7 days (from `deck_use.last_day`), not each showing.

## B3 review findings (2026-11-14)

1. **Fragment refs were log seq numbers.** A live call that fails and is retried writes an `error` entry; replay skips those entries, so every later seq moved and a replayed day would give other refs and other bytes (I1). The worker had patched replay to mirror `model_call` entries into its in-memory log, which hid the problem when nothing failed. Fix: `Fragment.source.ref` is now the call id of the call that gave the text (the recombine call for a dream), the replay mirror is gone, and contracts 3.4 says so. New test `tests/test_replay_after_retry.py`: a fake day with one logged retry error replays to the same bytes. The test passes on the fix; it was not run against the old code (the reasoning above says it would fail).

**Checked by Opus.** `py -3.11 -m unittest discover -s tests`: 219 pass. Done check on `runs/b3check1` (seed 5eed0003): S days 1 to 7 made 11, 10, 12, 9, 9, 12 and 10 fake calls; `replay-day` S day 5 and A day 8 printed OK; the day-5 log has the `day_texts` note, 6 `fragment` entries and one call each for `fragmenter`, `dream.strip` and `dream.recombine`; `forks/A/fork.json` names parent S, day 7, diet A; S's day-7 snapshot and hash are byte-equal to A's copy and unchanged after A's day 8. Read in full: `night.py`, `fragments.py`, `recall.py`, the runner and parse diffs. Not read line by line: `dream.py`, `body.py`, `decay.py`, `forks.py`, the beats diff. The core review covers them.

**Worker's readings, accepted.** Letter fragments use the letter id as ref. Recall ops are logged inside the beat, after the request is built. The window cut uses the flag after Marek's (B4) hook. Morning energy is 0.55 on day 1 and about 0.61 after; no relationship exists yet without `world/people/`, so the hidden-tension sleep cut never fires in the real world until B4.

**For B4 and later.**
- `world_src/check_data.py` now reports 5 shelf excerpts with feeling words, since `feelings.txt` grew to 121 words. A shelf excerpt is what she reads, not harness text; B5 decides whether I14 exempts it (like a letter) or the excerpts are cut.
- Others' advance, their memory of her and Marek's nights at home are hooks (`sim/night/others.py`, `body.marek_home_tonight`).
- A-versus-B diets first differ on day 9 with seed 5eed0003 (diet A has P_EVENT 0.1).

## Core review findings (2026-11-14)

`design/core-review.md` holds the findings, the I1 to I15 table and the proof scripts' names. Triage:
- Fixed by dsh `fixcore`, reviewed by Opus (diff read for B1, M1, M2; suite 237 pass; replays of fixcore1 S5, S8, A8 print OK): B1 (a re-run day renames the aborted log; replay refuses a duplicate call id), M1 (the previous-day check recomputes harness, prompts, world and config hashes; n6 hashes the stub registry; an empty `ALLOWED_LATER_WORLD_ADDITIONS` hook for P9), M2 (`sim/night/keys.py: fragment_draw_id` strips the fork prefix from dream and recall tie keys; twin test with an echoing strip), M3 (the dream slot cuts and is never empty; caps 150 and 80 words), m3, m4 (`fork_settings` in the snapshot: diet, salt, twin_of checked), m8 (replay compares draws), m9, n1, n2, n5.
- Contract wording by Opus: m2 (3.4 span in the parsed text), m6 (5.1 today's 3 by salience, ties keyed without the fork prefix), m7 (dated money at day start), n4 (closeness drift from the 15th day).
- Carried to B4: m1 (identity bundle hash, recomputed), m5 (closed op causes, `formula:closeness_drift`), I7's constraint table, I3's atomic first fact write, the I12 and I13 scans.
- Carried to B7: M4 (run.json cost read-modify-write with no lock).
- Trial note: the core review cost about one B-phase of Claude time and found one blocker that no phase review had seen (the re-run day's log). Worth keeping as a phase.

## B4a review notes (2026-11-14)

Opus checked: diff stat inside the allowed files; 287 tests pass (rerun, 157 s); b4a1 replays S 6, S 14, A 14 print OK; `.ds/b4a_evidence.md` has 10 PASS and no FAIL; read `needs.py` (draw predicates) and the exam placement in `plan.py`.
- An exam's p comes from the owner's agenda item when one has the same `draw_key` (Teresa 0.20), else the pupil's `p_pass`. The exam placement and a card's `draw:` predicate use the same function and the same world key, so they agree. Teresa's `p_pass` (1/3) is unused.
- Constraints with no plan change (TEXT_ONLY): `back_bad`, `yard_closed`, `roadworks_poznanska`, `overlock_claimed`. Their text still reaches the `consequences` slot. `phone_broken` maps to `no_phone`.
- `fabis` is a card-only person (`CARD_ONLY_PEOPLE` in `sim/world/world.py`): she has no people file. The flag `zb_lecture_given` is read by a card and set by none, so that card logs `not_applicable`. Booked one-off lessons are never cancelled.

## B4b review notes (2026-11-14)

- **Fixed by Opus:** Weronika's tell `hour 18` (people.md §3) also matched the pupils slot's `(hour 18)` for Mr Banaś on day 6, so `sim scan` failed on S. The tell is now `at hour 18`; build-src rebuilt `world_src/people/weronika.json`. Fresh run b4b2 (seed 5eed0007, S 1-10, A from 7, 8-10): `sim scan` 0 hits on S and A; replays S 6, S 10, A 10 OK; 388 tests pass.
- I12 matches tells as whole words: as substrings, the identity card's "the other instructor" would contain "her instructor". Accepted.
- Prompt wording the worker added: the revealed-secret line "She knows this now." in `o_state` (I14 clean), and the letter slot names the weekday of delivery. `max_tokens` added for `other.<id>` 160, `referee.project` 20, `referee.buy` 10, `others.advance` 80; `dream.strip` 600 -> 80 (2 x limit_words).
- `forbidden.txt` (26 lines, read whole) and `triggers.json` (32 triggers, 34 alternatives, 0 unmapped, read whole) accepted. Their memory fragments use kind `said` (salience 2, stability 8). `KNOWN_I14_HITS` is empty.

## B5a review notes (2026-11-14)

- The worker's unit tests (79, all through fake resolvers and connectors) passed while the live path was broken twice. The one live smoke in the brief found both. Keep a live smoke in every brief that adds a network path, and read its output before accepting.
- The worker stopped at the TLS error and reported it instead of disabling verification, as the brief required. Good behaviour; the cause (an expired root in this laptop's Windows store) needed machine diagnosis.
- B4c and B5a ran at the same time in one checkout with disjoint file lists; it worked. The only cross-talk: `test_prompts_real` failed for B5a because Opus had edited `design/prompts.md` (librarian.local) without rebuilding `world_src/prompts.json`.
- For B5b: `resolve` returns None on an empty search and so drops the search's `fetch` log entry; B5b should return the fetch entries in that case too. A search that raises `FetchRefused` is not cached; B5b treats it as "connection down".

## B4c review notes (2026-11-14)

- The worker's own checks passed, yet all four findings were real. Two were data against the design (observe ranges, belt flag); the worker's tests encoded the swapped ranges, so "tests pass" proved nothing there.
- The index cards met the letter of the substring rule and still read badly: substrings cut mid-sentence. The rule now allows one edit (upper-case first letter) and a test demands upper-case sentence starts.
- The replay hole (world.fact) could not show in the evidence run: fake runs made no lookups before B5b. Review of replay paths must read code, not only run replays.
- 94 cards under the brief's 40 words: accepted. Minor people have few source facts; padding would break the substring rule.

## B5b review notes (2026-11-14)

- The cleanest phase yet: both findings were small and neither broke replay. Lookup, buy, delivery and cache modes matched P11-P13 on first read.
- The shelf weights test encoded the worker's reading of 7.10, as in B4c. A test written by the same worker is not evidence about the spec; read the spec line beside it.
- The tin clamp: apply_buy's floor hid a design gap (buying with too little money). The day now asks nobody when the tin is short; apply_buy keeps its floor as a guard.
- Habituation matches 8.4 (cosine of plain counts, last 5, levels 0.35/0.6, three steps running on one thing counts as 0.35; lookups 0.5, 120 words, neighbour 0.4).
- Evidence run b5b2 after the fixes: S 1-10, A/B 8-10, replays S5/S10/A10/B10 OK, scans 0 hits.

## B6 review notes (2026-11-14)

- Hand-checked against seed-person 6: journal digit tokens 16 vs word numbers 7, letter 6 vs 4, pupils 5 named and 3 with an hour count, one comparison ("as if"). The d_lex fixtures (1 + ln 3 and 1 + ln 1.5 idf) recomputed by hand. All match.
- I19 holds two ways: `run_probe` compares the snapshot bytes and hash sidecar before and after, and the evidence run's sha256sum diff printed `I19 OK`. Nothing in sim/day, night or room reads `probes/` or `measure/`.
- Found in review: B5b's committed `beats.py` reads `world.shelf`, but the `world.py` change that loads `radio.jsonl` and `shelf.jsonl` sat uncommitted since B5b. HEAD 0718b7b alone would fail at the first lookup. It goes in with B6.
- Judge purposes (thinking on) had `max_tokens` 16-32. Raised to 4000 so reasoning cannot cut the verdict; session 7 checks real usage and the parse format.
- Departures accepted: the cold store is lazy under `cold/` (contracts 8.3 updated); canary `dry_not_empty` stays None until a judge for it exists; the 25 planted questions live in `sim/measure/quiz_bank.py`.
- Open for B7: every live call already adds its cost to `run.json` (`ModelPort._add_run_cost`, probe and measure calls included), but with no lock (M4), and each process seeds its meter once at start, so parallel forks lose updates and overspend the cap. (Corrected 2026-11-14 at the B7 brief: an earlier note here said nothing wrote the spend back.)
- Cost note for B7: one probe is about 80 calls (10 questionnaire + 35 quiz answers + 35 quiz judges, plus re-asks).
- Evidence rerun by Opus on a fresh id (b6r): replays OK x4 + S7 after probes, scans 0 x3, probes S0 (125 answers) and S7 (135), `I19 OK`, measure wrote 17 voice entries, 9 canary rows, 3 curve days, 2 checkpoints. Suite 650 OK.

## B7a review notes (2026-11-14)

- Read harvest, filter, baseline and sheet against the brief. Quote check is an exact substring of a cited text; the pair rule (one fragment from this week, 2 days apart, no shared person, place or non-none feeling) and the `harvest:<week>:pair:<n>` life draws match decision 3. Filter takes the max P and S per pitch over the forward and reversed runs. Baseline count excludes E2; padding stops before the memory that passes the mean. The sheet file holds n, title, pitch and loop only; labels are in the key.
- `sim/ideas` imports no `sim.room`, socket, ssl, http or urllib (grep). The cost: `sources.py` rebuilds the radio/shelf item from logged draws by copying the room's pick. `tests/test_ideas_room_mirror.py` (2 tests) now compares the copy with `sim.room.answers` over many draws and dial settings. The habituation level used to tell half from full is still a copy without a mirror test; flat needs none (no draw is logged).
- Calibration fixture relabelled by hand: every verdict-level label was right (paraphrase and near -> near, far -> not near). But np08, 11, 14, 17, 23, 26 and 29 were the same premise in the same domain (P2), so the near class tested nothing hard. Their partners now carry the same structure on another subject. The np22 and np28 paraphrase partners were loose and now move the premise cleanly. Each item carries a `relabel` field. Jakub checks 10 before the live run.
- On the fake, calibration scores 0.400 agreement and 0 flips: the fake judge does not read labels. Only the live `judge.near` run counts.
- Evidence: 72 sparks (6 in life, 30 harvested, 36 baseline), 37 shortest_path, 35 lensed, sheet 20 rows (10/10), 467 calls, second `ideas` run 0 calls, replays OK.

## B7b review notes (2026-11-14)

- Diff stays inside the allowed files, plus one line in `sim/core/schema.py` (the optional `later_world` field on Run), which P9 needs. No MUST NOT TOUCH file changed.
- Lock: `run.lock` by `O_CREAT|O_EXCL`, retried every 15 ms to 30 s, never stolen; `PermissionError` on the create also counts as held (Windows pending delete). `update_run` reads, changes and writes under it and retries the rename; `read_run` retries a denied open. `fork`, status changes, `add-letter` and `add_cost` all use it. The lock test runs 4 processes x 200 additions and gets exactly 800,000,000 nusd.
- Meter: `ModelPort` sets `meter.spent_nusd` from `run.json` before each live call (replay never reads it) and from `add_cost`'s returned total after it. The priced-fake cap test shows the overshoot is at most one call per process.
- P9: `cycle` exits 4 with `paused_for_letter` after the shared week; `fork` and `run-days` refuse while the letter is missing or changed (`check_later_world`); `add-letter` writes with `open("xb")` and rolls the file back if the run.json update fails. `later_world` is outside `world_hash`.
- Runner: S's week, cold store and S probes in the parent before any child; forks A-E and E2 from S at the split, checked against an existing record on rerun; children write to `report/cycle-NN/logs/<fork>.txt`; a budget exit stops new launches and lets running children reach their own cap. Second `cycle` run: 0 new calls.
- I15: parallel A and A run alone give equal snapshots; day logs equal after blanking `wall_time`/`wall_ms`. Wall time for the six forks on the fake: 2.65 s parallel vs 5.75 s one at a time.
- Finding fixed by Opus: the report summed only `ideas/cycle-NN/calls.log.jsonl`, but `run.json` holds the whole run's spend. It now reads every cycle's idea log and `ideas/near_calibration.log.jsonl`; `ReportCostLogsTest` covers it. On the fake every cost is 0, so this only showed on paper.
- Note: `tests/fixtures/letters/day-20.md` is a fixture letter (not canon). Because it sits beside `day-06.md`, `new-run --letters-dir tests/fixtures/letters` freezes it at creation and the pause does not happen; the evidence script stages `day-06.md` alone to show the pause.

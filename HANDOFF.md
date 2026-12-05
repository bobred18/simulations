# Handoff

## During session 9 (phase 1 cycle 1), 2026-11-19 00:50, Opus 5.5 high

**Run `runs/c1`** (seed `5eed1001`, budget $5, harness 94dae40). Letters: `letters/day-06.md`, `letters/day-20.md` (Jakub's, whitespace normalised, committed 444a8c7). Reading file for the week: `design/c1-week.md`.
- S days 1-7, letter pause, add-letter, forks A-E + E2 days 8-28, probes, measures: DONE. Cost $2.03 at 00:45.
- **Run every `sim` command for c1 from the pinned worktree `C:\dev\simulations-c1`** (detached at 94dae40 plus two uncommitted fixes below), with `--run C:/dev/simulations/runs/c1`. harness_version = git HEAD, so running from master (HEAD moved) gives VersionMismatch. My letter commit at 22:39 caused exactly that mid-run (fork days 9+ failed, restarted from the worktree; no data lost).
- **Fix 1 (master, uncommitted; patch `.ds/s9_logfix.patch` applied in the worktree):** `sim/core/log.py` accepts draw `u` in [0, 1]: canon rounds to 4 decimals, so a draw in [0.99995, 1) reads back as 1.0 (E2 day 14, recall tie 0.9999978). Test `test_draw_near_one_reads_back` in `tests/test_log_blobs.py`. E2 day 14 replays OK with `.ds/s9_replay_nover.py` (version check off, worktree on PYTHONPATH).
- **Fix 2 (master, uncommitted; `.ds/s9_distfix.patch` in the worktree):** `sim/measure/distance.py` caches corpus df and terms (lru_cache). Same numbers as 94dae40 (`.ds/s9_distance_check.py`: 4/4 pairs equal, terms equal on 40 texts), 0.71 s -> 0.03 s per d_lex. Before it, measures ran 45 min at 100% CPU.
- Replays: all 6 forks days 8/14/20/28 OK (`.ds/s9_forks2.txt`); S days 1-7 OK. Scans: I12 hits in B (1), C (28), E (1), E2 (4): Rysiek's manual secret told in a scene but referee.social did not pick `secret_told:manual`, so revealed_day stays null (E2 day 8 traced). Finding, not fixed.
- **Ideas step STOPPED (01:00).** Fix 3 needed: judge.near (thinking on) hit `max_tokens` 4000 in reasoning and returned `''` (21/27 parse fails; 4 of 8 filtered sparks had no scores and "survived" by default). Broken filter+lens files of S-w01-l01/03/04/05/06/10 moved to `ideas/cycle-01/_judge4000/`, those sparks reset to `new`.
- **Judge test** (`.ds/s9_judge_test.py 16000` -> `.ds/s9_judge_test.txt`, cap raised in memory only, so `world/config.json` and config_hash are unchanged): 5/5 sparks scored 30/30 both orders, 0 parse fails; reasoning used 3.0k-13.8k tokens (13.8k is near 16k, so use 24000); ~197 s and ~$0.021 per spark; S-w01-l01 judged near (shortest_path), 4 lensed. For the real run: same in-memory override (never edit the run's config.json); on master set `config/default.json` judge.near max_tokens 24000 for future runs.
- **Jakub chose the sample; running overnight since ~01:30** (`.ds/s9_sample.py` -> `.ds/s9_sample.txt`, background, from the worktree): life S 10 + A-E 8 each (lowest sha256(root_seed|sample|id) per fork; the rest `unsampled`, list in `ideas/cycle-01/sample.json`), baseline 50, filter+lens with judge.near 24000 in memory, sheet, run status done, `write_report`. Meter cap raised in memory to $6 (run.json budget_usd still 5; spend was $2.18 at start, sample ~$2-2.7). Dry run on a copy with `--fake`: OK end to end (20-row sheet, report written). No repo code changed for this (driver script only). Keep-awake: app hold + `hold_awake.py` in the scratchpad.
- **DONE 06:20** (270 min, $2.51; run total $4.69, status done). Life 37/50 lensed, 13 shortest_path; baseline 49/50 shortest_path, 1 lensed -> sheet 11 rows (10 life, 1 baseline, shortfall noted). Diets: fork mean d_lex ~0.92 vs twin E2/E 0.905 (no lexical separation). Lookups all mode "none" (not checked why). Lens loop lines cut mid-sentence. `report/cycle-01/summary.md` + `c1_summary_and_report.md` written; **sent to Jakub via send_file.sh at ~06:35 (both files: "sent ... bytes")**. Waiting on his ratings; offered a balanced second sheet (lens the baseline without the filter, ~$0.02).
- (Old plan) When it ends: read the report's Idea funnel section, write a short summary on top of report.md into a new .md, send it and the blind sheet .md via `send_file.sh` (helper checked against jbot's code, first live send = this delivery). Then: master `config/default.json` judge.near max_tokens 24000 + full suite + commit fixes 1-3.
- **Deliver to Jakub when all is finished:** the cycle report (+ summary) and the blind sheet as two .md files via `bash /c/apps/page/send_file.sh <file> "<caption>"` (new helper, untested; uses jbot's send_document). Never send `blind_key.json`.
- Still to do after: commit fixes 1-2 (+ tests: full suite), HANDOFF, PLAN status row 9, remove the worktree after the run is closed (`git worktree remove`; no junctions). Note for the design: harness_version = HEAD makes any commit break replay of older runs; consider hashing sim/ + config/ instead.

## After session 8b (three fixes before phase 1), 2026-11-16, Opus 5.5 high

Jakub chose "Fix them first" for open items 1-3 of `design/phase0-rerun.md`. Details and evidence: that file, section "Session 8b".

**Done.**
1. An empty routine block gets no beat (`plan._drop_empty_blocks`; its `left` records go to `plan["freed"]`). The block before it says "No more lessons today: <who> passed/cancelled ..." (`slots._freed_line`). A first wording, "Nobody is in the car from 13:00 to 19:00", made her write the whole afternoon inside the morning block (p0d), so it was changed.
2. `referee.verdict` counts a decision she keeps to herself or will write later, and reads only the part about the named pupil.
3. `person.routine` cap 800 to 1,200.

**Verified.**
- Live runs `p0d` and `p0e` (seed `5eed0006`, S, days 1-3): 3 replays OK and 0 scan hits each. Cost $0.0245 and $0.0233, side checks $0.0115.
- Day 2 has no 13:00 beat. In 3 samples of the day 2 routine with the final wording, no clock time after 12:00 (old wording: 3 of 3).
- Referee on p0c's held-back calls: Alicja `second`, Michał `first` (old rule: `none`, `none`). On p0d's text, where she made no call: `none`, `none`.
- `p0e` day 3 writes both first-lesson verdicts (Alicja `first`, Michał `second`); both match her text.
- Teresa's lesson reaches her `others.advance` request live ("Your driving lesson with her at 11:00.").
- Tests: `py -3.11 -m unittest discover -s tests` ran 721 tests, OK (`.ds/s8b_suite.txt`).

**Assumed.** One seed, few samples.

**Still open** (none blocks phase 1): ~~long routine prose (470-930 words); free-time format slips (ACTION missing, LOOK UP after ACTION); the gas man (5 hits per run); MOOD flat at `0`.~~ **Closed in T33 (2026-12-05, branch `t33-phase0-text`):** routine prose tightened (201-296 total words / 177-256 prose words in `p0h` vs 518-747 in `p0e`; cap back to 800); `person.free` prompt reordered + closing `ACTION:` cue + `parse_free`/`_free_fallback` tolerate `ACTION:` before `LOOK UP:`/`NOTES:`/`WRITE` (0 slips, 0 parse fails in `p0h`); fridge note dropped from `{voice}` and gas man removed from `frame` (5 → 0 hits); `others.advance` MOOD rubric balanced + `fit_contact` fixes >300-word contact drop (confirmed on `p0h` + 12-case `c1` A/B check). Details and table in `design/phase0-rerun.md` ("Closure T33").

**Next.** Jakub decides whether phase 0 is done. If yes, session 9 (phase 1 cycle) starts with `new-run --letters-dir letters`.

## After session 8 (revise and re-run), 2026-11-16, Opus 5.5 high

**Done.**
- Part E.3 of `design/prompts.md` is in the harness. Opus wrote contracts 6.4 (the new slot orders). The executor (Sonnet, brief `.ds/brief_s8.md`, report `.ds/s8_report.md`) did rows 1-9:
  - the block splitter in `parse.py`;
  - the three forms of `earlier_today`, `last_try_line`, the new `pupils` and `today` wordings, and the step records in `slots.py` and `beats.py`;
  - the `others.advance` nothing-line;
  - the 25-word cut in `dream.strip`;
  - holidays without a routine block, freed entries, cue variants and `person_where` in `plan.py`;
  - `called` and `pronoun` in the world data;
  - `build-src`.
- Opus reviewed the diff and fixed 4 things (listed in `design/phase0-rerun.md`, "Fixes made in this session"):
  - Teresa's agenda text;
  - the lookup step's full stop;
  - the event filter. My brief had it wrong: it dropped Weronika, Teresa and Bogusia cards and all church cards. Now it drops only places shut for the whole day;
  - a lesson with a main person now counts as contact for `others.advance`. Before, Teresa's lesson day read "Nothing. You did not see her today".
- Live re-run `p0c`: S, days 1-3, seed `5eed0006`. The comparison with `p0b` is in `design/phase0-rerun.md`.
  - Fixed: journal copies (26 near copies to 1), "nine months" (12 to 1), `bad_writes` (4 to 0), the missing pupil, the event in the event beat, invented contact in `others.advance`.
  - Better: free-time defaults (4/12 to 2/10). She now takes up the bench results.
  - Fewer: voice-sample leaks. The gas man and the can come up in 3 beats on days 1-2, against 6 beats in p0b. None on day 3.
  - Not fixed: first-lesson verdicts (0 of 2), MOOD spread (now flat at `0`), the empty 13:00 block (she tells the morning again with other facts).
  - New: day 3 routine 0 reached its 800-token cap.

**Verified.**
- `p0c` run, replay and scan: 3 days, 3 replays OK, 0 scan hits (`.ds/p0c_run.txt`). Cost $0.0288 (p0b: $0.0262).
- Fake run `s8fake2` after the fixes: 3 days, 3 replays OK, 0 scan hits (`.ds/s8_fake_run2.txt`).
- `py -3.11 -m unittest tests.test_s8_slots tests.test_social_exam_s6 tests.test_placement tests.test_plan_day tests.test_others_advance`: OK.
- Full suite: `py -3.11 -m unittest discover -s tests` ran 719 tests with 1 failure (`.ds/s8_suite2.txt`). The failure was `test_places_slot`: it expected a routine call on day 1, which is the holiday and has no block since session 8. The test now uses day 2's Sulmierz block, and `tests.test_places_slot` passes alone (11 OK).

**Assumed.** One seed, three days, temperature 0.7. The differences can partly be noise.

**Open for Jakub** (`design/phase0-rerun.md`, "Open"):
1. The empty routine block gets no beat?
2. Where a first-lesson verdict counts.
3. The routine cap (800 to 1,200 tokens).
4. The gas man in the voice slot.
5. MOOD (watch only).

**Next.** Letter 1 is written and committed (`letters/day-06.md`, Jakub's text, 193 words; session 9 passes `--letters-dir letters`). Jakub decides whether phase 0 is done; Opus recommends fixing open items 1-3 before session 9 (see the end of the session 8 conversation).

## After session 7 (read the three days), 2026-11-16, Fable 5.2 high

**Done.** Fable read the pack, the three days, Jakub's five notes and the logged requests of run p0b (what her model was really shown). Only `design/prompts.md` changed. Part E.2 of that file lists the 13 changes, each with its reason and evidence. Part E.3 lists the harness work they need. Part E.4 lists what was left alone and why. Part E.5 lists what to count in the re-run, with the p0b numbers.

**Where the days went bland, in one line each.**
- The voice sample was read as today: the gas man, the can, "Kuba's letter, not answered" on every day; the day 3 journal follows the sample's page.
- The journal copied the day, because it got the whole day word for word, markers included, as the last thing it read.
- Free time looped, because the bench's results never came back: `last_try_line` was "" and `overlock.md` never grew, while her own last step lay in front of her as a pattern.
- Her `WRITE` and `NOTES:` blocks were lost at parsing (4 of 5 notebook blocks), stayed in the prose and were copied again.
- An empty stretch still asked "who is in the car", so she filled the car (the invented exam of day 2). A stretch of 3 pupils did not fit 200 words, so the new pupil of day 3 never appeared and got no verdict.
- The event beat ignored the event, because the morning's text stood last in the message.
- `others.advance` got no line on days without contact and made contact up.

**Verified.** `py -3.11 .ds/s7_check.py` (untracked; the session's notes are `.ds/s7_findings.md`): `design/prompts.md` has LF endings and balanced fences; `build_src.prompts_from_design` compiles it to the same 40 purposes; every `person.*` template starts `{identity}{voice}` + `<<frame>>`; every span holds one slot; the feeling list and the idea words give 0 hits in the frame, the person and other templates and Part B.1 to B.7. `py -3.11 -m unittest tests.test_prompts_real tests.test_i14`: 25 tests, 1 failure, `test_committed_file_is_the_rebuild`. That failure is meant: `world_src/prompts.json` is still the first version, and it stays so until session 8 does Part E.3.

**Assumed, not checked.** Every new wording is a guess until the re-run. No model has read the new prompts. The full suite was not run.

**Open.**
- The slot order in prompts.md now differs from contracts 6.4 for routine, event, free and letter (E.3, row 2).
- Jakub's note 3 stands: nothing holds her to the plan's people. An invented exam result is still possible. Change 9 removes the empty stretch that caused the one in p0b. If one comes back, Jakub decides (E.4).
- Jakub's note 2 stands: she may name the overlock's fault. The re-run should count her statements of the cause against the referee's records (E.4).
- World data: E.3, row 9 (a holiday with a routine beat; the day-2 clash between lessons and exams; a scene line with two places; two pupils with one cue), and pack section 6.

**Next: session 8 (Opus high), revise and re-run.** Do Part E.3 of `design/prompts.md` (parse rules, slot fillers, contracts 6.4, `build-src`), then run the same three days with the same seed and compare with Part E.5.

## After session 6 (phase 0 run), 2026-11-16, Opus 5.5 high

**Done.** One person, three days, live Flash. Run p0a found 8 harness defects; Opus fixed them and re-ran the same seed as p0b. The excerpt pack for session 7 is `design/phase0-pack.md` (findings, canaries, cost) with the full text in `design/phase0-days.md`.

**Fixes (all small, by Opus):** social availability (`availability.social` in people.md 3 and world_src/people, read by `sim/world/select.py`; before, no social beat could ever happen); the exam line in the `pupils` slot (`sim/day/slots.py`; before, exam results never reached her); cue punctuation; config `dream.strip` max_tokens 80 -> 400, `person.routine` 500 -> 800, `dream.recombine` temperature 1.5 -> 1.0 (word salad at 1.5; contracts 5.3 and 11, decisions-5 C edited); voice drift floor 1.0 for per-1000 rates (`sim/measure/voice.py`); verdicts answered `none` no longer count (`sim/measure/sources.py`). Tests: `tests/test_social_exam_s6.py`, a rate-floor test in `tests/test_measure_voice.py`.

**Verified.** p0b: `run-day` S 1-3 exit 0; `replay-day` 1-3 OK; `scan` 0 hits; 0 failed parses, 0 fallbacks (`.ds/p0b_run.txt`). Cost $0.026 for 69 calls, about 35 s a day; a cycle's days project to about $1.20 (VISION estimated $3-8 a cycle). Canaries via `.ds/p0_canaries.py runs/p0b`. Suite: full run 702 tests (35 min), 4 failures, all tests that encoded the old values (the cue capital, two max_tokens, the recombine temperature); fixed, and `test_i14`, `test_prompts_real`, `test_measure_voice`, `test_measure_canaries`, `test_social_exam_s6` rerun OK. The full suite was not rerun after those fixes.

**Assumed, not checked.** Probes, ideas and the cycle runner have not run live. The exam line's wording is Opus's placeholder. Marek's `shift` rule (away only on weekdays of an afternoons week) is Opus's reading of contracts 7.8.

**Open.**
- Jakub reads the three days and adds notes at the end of `design/phase0-pack.md` (PLAN: what only you do).
- World data (pack section 6): event cards are not checked against place hours or the person's availability (library at 16:40 on a Thursday).
- Pack section 4 items 3 and 4 (her prose decides project outcomes; Marek's shift is in no slot) may need harness slots as well as prompt wording; session 8 decides.

**Next: session 7 (Fable high).** Starter prompt in PLAN.md; it reads `design/phase0-pack.md` and `design/phase0-days.md`.

## After session 5 (build orchestration), 2026-11-14, Opus 5.5 high

**B1 to B7 are built, reviewed and committed.** The build log (`design/build-log.md`) has a row per phase with time, tokens, findings and briefs sent twice. A fake cycle runs end to end: `cycle --split 2 --end 4 --fake` pauses for the letter, resumes after `add-letter`, runs S, A-E and E2, measures, ideas and the report; a rerun makes no call (`.ds/b7b_run.txt`).

**How to run a cycle.**
```
py -3.11 -m sim new-run --runs-dir runs --seed <hex> --budget <usd> --run-id <id> --letters-dir <dir with day-06.md>
py -3.11 -m sim cycle --run runs/<id> --cycle 1 --split 7 --end 28      # stops with exit 4 after day 7
py -3.11 -m sim add-letter --run runs/<id> --file <day-20.md>
py -3.11 -m sim cycle --run runs/<id> --cycle 1 --split 7 --end 28      # forks, measures, ideas, report
```
Without `--fake` the calls are live DeepSeek Flash. Before the first live cycle: `calibrate-near` runs live and must pass (agreement >= 0.8, flips <= 0.1).

**Near rule accepted (Jakub, 2026-11-16).** He read 10 fixture items and agreed that a cold pitch with the same structure on another subject kills her spark (near = `shortest_path`). The labels in `calibration/near_pairs.json` stand. Open for later: if the surviving pitches look bad, tighten (only `far` survives) or loosen (`near` survives too). Fable judges this on the 3-day test output, not now.

**Next: session 6 of PLAN.md (phase 0 run, Opus high), in a fresh session.** One person, three days, live calls (`run-day` for S days 1-3), the cost against the estimate, and the excerpt pack for Fable. Starter prompt in `PLAN.md`.

## During session 5 (build orchestration), 2026-11-14, Opus 5.5 high

**B1 done** (commit 9a88851). dsh built `sim/core`, `sim/model`, `sim/cli` (`new-run`, `ping`), `config/default.json`, `world_src/README.md` and 74 unit tests from `.ds/brief_b1.md`. Opus reviewed it and fixed 3 findings; `design/build-log.md` has them and the trial numbers.

**Verified.** `py -3.11 -m unittest discover -s tests`: 74 pass. `py -3.11 -m sim new-run --runs-dir runs --seed 5eed0001 --budget 1 --run-id b1check2`, then `py -3.11 -m sim ping --run runs/b1check2`: one live Flash call logged, 4,500 nano-dollars, the key in no file.

**State after the B2 review (2026-11-14).**
- d1 data (10631c6) and the d2 deck (fc66766) are committed, with build-log rows.
- B2 (the day) is reviewed and committed with `design/decisions-5.md` and the contracts edits. Opus fixed 2 findings (the verdict rule, the thin `feelings.txt`); `design/build-log.md` has the row and the notes for B3 to B5. 151 tests pass.
- B3 (the night) is reviewed and committed: 1 finding fixed by Opus (fragment refs are call ids, not log seqs; contracts 3.4 edited). 219 tests pass. `design/build-log.md` has the row, the finding and the notes for B4 and B5.
- Core review done (Opus xhigh subagent, 20 min, 195k tokens, 145 tool uses): `design/core-review.md`, 1 blocker, 4 major, 9 minor, 6 nits; tests 219 pass; runs corecheck1/2 (seed 5eed0004). Triage by Opus:
  - Sent to dsh worker `fixcore` (`.ds/brief_fixcore.md`, launched 2026-11-14, event stream `.ds/fixcore.jsonl`): B1 (re-run day: aborted log renamed, replay raises on a duplicate call id), M1 (real version check; n6 stub prompts hash; hook for P9's day-20 letter), M2 (fork id out of life-draw keys; twin test with an echoing strip), M3 (dream cut, never empty; caps 150/80 words), m3, m4 (diet/salt/twin_of checked), m8 (replay checks draws), m9 (people cap 3), n1, n2, n5. When it ends: check `git diff --stat` (sim/ and tests/ only), rerun the suite and the fixcore1 replays, read the M1, M2 and B1 diffs, then commit with `design/core-review.md` and the contracts edits.
  - Contract wording done by Opus (uncommitted): m2 (3.4 span is in the parsed text), m6 (5.1 picks today's 3 by salience), m7 (dated money at day start, not a night tick), n4 (closeness drift starts on the 15th day).
  - Carried to the B4 brief: m1 (identity_hash over the bundle {identity, voice, seed memories, dials}, recomputed in the previous-day check); m5 (validate op causes in `make_op` against a closed list; add `formula:closeness_drift`, fix `sim/night/night.py:78`); I7's constraint → block map (`plan.py` acts only on `ill` and `no_lessons`; `no_rio` must change the plan); I3's fact store needs an atomic first write (`O_EXCL`); I12 and I13 scan tests over request blobs; real prompts and deck through the I14 scan.
  - Carried to the B7 brief: M4 (run.json cost is a read-modify-write with no lock: per-fork cost files summed, or an O_EXCL lock file).
  - Build-log: add the "Core review" row (20 min, 195k subagent tokens, 1/4/9/6 findings, fixed by dsh fixcore) and a findings section after fixcore is reviewed.
- P10 done (2026-11-14): the identity card in `design/prompts.md` (slot: identity) is 854 words, with the body, the cannot-dos and the two beliefs back in seed §3's words; the nine planted facts of seed §3 are in it and the feeling scan finds none. B4 loads that card in place of the stub in `sim/day/stub_templates.py`.
- B4 is split in three briefs. **B4a written** (`.ds/brief_b4a.md`, not launched): build-src (cards_people.jsonl, people/*.json from design), deck loader + validation, the `needs` grammar (P6, P8), placement of dated/scheduled/variation/arrival cards, exams, hour-before (P4), agenda moves (P5), cancellations, the constraint → plan table (I7), the `other`/`social now` effects, closed op causes (m5). Fixcore committed (3e9b9de, 237 tests); **B4a launched** 2026-11-14 (event stream `.ds/b4a.jsonl`). When it ends: diff stat against its allowed files, rerun the suite, read `.ds/b4a_evidence.md` and the needs/placement/causes diffs, replays of b4a1. **B4a committed** (47e1d9c, 287 tests; build-log row and notes). **B4b launched** 2026-11-14 (`.ds/brief_b4b.md`, event stream `.ds/b4b.jsonl`); when it ends: diff stat, suite, `.ds/b4b_evidence.md`, b4b1 replays S 6, S 10, A 10, `sim scan` on S and A, read `world_src/forbidden.txt` and `triggers.json` whole, KNOWN_I14_HITS; then note the `.` in referee.social ids in decisions-5 P3. B4b scope: real prompts compiled from prompts.md (E7-E10) + identity bundle (m1), others' calls (`other.<id>`, `others.advance`, gate, triggers P3), letters, Marek home tonight, I12/I13 scans. **B4b committed** (388 tests; Opus narrowed Weronika's tell `hour 18` -> `at hour 18`; clean run b4b2; build-log row and notes; decisions-5 P3 notes the `.` in ids). **B4c launched** 2026-11-14 (background task bgbfx1dvy, event stream `.ds/b4c.jsonl`). B4c review: diff stat vs allowed files; suite; `.ds/b4c_evidence.md`; read `world_src/index.json` (sample 20 cards; P2 rule test) and `world_src/projects.json` whole against people.md 6.1/6.5; `sim/world/facts.py` (BEGIN IMMEDIATE, replay read-only); the project step in `beats.py`; b4c1 replays S 5, S 10, A 10, B 10; `sim scan` S, A, B; then edit contracts 3.10 (ProjectRecord `marks`; draw key with step), commit, build-log row. Side session `gemini-trial` (local_c529ddd9) tests Gemini Hydrogen in Antigravity as executor; its report goes to `C:pps\gemini-setup\executor_trial_2026-11-14.md`. **B4c brief written** (`.ds/brief_b4c.md`, not launched; launch after B4b is committed): hand-written `world_src/index.json` (cards checked by the P2 substring rule) and `projects.json` (effect kinds fix/harm/unharm/count/find/learn/reveal/observe), places/people slots, `facts.sqlite` with `town_fact()` (unique key + INSERT OR IGNORE in BEGIN IMMEDIATE; replay read-only), projects in free time with `referee.project` (queue → `jadzia_lucznik` + `singer_treadle`), `go:<place>` with `world.render`. At B4c review Opus edits contracts 3.10 (ProjectRecord `marks`; draw key `proj:{id}:{day}:{step}:{action}:…`). **Open design point for B5:** how a LOCAL question becomes `(entity, attribute)` for `town_fact`; no Jadzia late-phone card exists (people.md §6.5).
- **B7 done (2026-11-14).** B7a committed 4c07290 (`sim/ideas/`, CLI `ideas` and `calibrate-near`; contracts 9.1-9.4). B7b committed with this HANDOFF (worker 45 min, not sent twice): `sim/cycle/` (runner, run-days helpers, report), CLI `cycle`, `run-days`, `add-letter`; the run.json lock and `add_cost` in `sim/core/run.py` (M4 closed); `ModelPort` refreshes its meter from run.json before each live call; P9 `paused_for_letter` (exit 4), `later_world` sha256 in run.json. Opus fixed 1 finding: the report's cost total now reads every cycle's idea log and the near-calibration log. Contracts 3.11, 7.9, 9.5 describe it. Suite 699 OK. Open: the habituation half/full rebuild in `sim/ideas/sources.py` has no mirror test; ~~Jakub checks 10 items~~ done 2026-11-16 (see the near-rule note above).
- **B6 committed (2026-11-14).** Worker 25 min, 438k / 175k / 44.8M, not sent twice. `sim/measure/` (distance, voice, questionnaire, quiz_bank, probe, cold, canaries, divergence, integrity, sources) and CLI `probe` and `measure`. Opus review: seed 6 counts and d_lex fixtures checked by hand; I19 holds (byte compare in run_probe, sha256 diff in the evidence run). Fixes: judge purposes max_tokens 16-32 -> 4000 (thinking on); B5b's uncommitted `world.py` radio/shelf loading committed with B6. Contracts 8.3 now names the lazy cold store `runs/<id>/cold/`. Evidence run b6r: replays OK, scans 0, probes S0/S7, `I19 OK`, measure OK; suite 650 OK. Open for B7: each live call adds its cost to run.json (`ModelPort._add_run_cost`) with no lock (M4), and each process seeds its meter once; one probe is about 80 calls. Next: B7 per PLAN.md.
- **B5b committed (2026-11-14, 0718b7b).** Worker 24 min, 463k / 150k / 51.0M, not sent twice. Opus review findings, both fixed: (1) shelf weights put motoring in the Intellect group; now how_things_work/history/trades share 0.1+0.6*I and motoring and everyday split the rest (7.10); (2) the buy step clamped the tin at 0; it now skips referee.buy when the tin is below the price. Habituation matches 8.4. Evidence run b5b2: S 1-10, A/B 8-10, replays S5/S10/A10/B10 OK, scans S/A/B 0 hits; suite 594 OK. Next: B6 per PLAN.md (write `.ds/brief_b6.md`).
- **B4c committed (2026-11-14).** Worker 46 min, 719k / 216k / 51.1M, plus follow-up 1 (index cards) 8 min, 38k / 36k / 9.0M. Opus review findings, all fixed: (1) projects.json thick-strip ranges swapped vs people.md 6.1 (tests encoded the swap; corrected); (2) deck card p_drive_belt_40 set singer_belt_bought, projects read belt_bought (card now sets belt_bought); (3) 24 index cards held mid-sentence fragments and the bedroom card held her body (follow-up 1: the rule allows only an upper-cased first letter; every card sentence starts upper-case; 26 cards rewritten); (4) facts.town_fact in replay skipped the recorded world.fact call, so replay-day's hash list would differ on any day that created a fact (Opus fixed: ReplayBackend.consume_recorded; test in test_fact_store). Contracts 3.10 now describes the built ProjectRecord/Action and the proj: draw key. Evidence run b4c2: S 1-10, A/B 8-10, replays S5/S10/A10/B10 OK, scans S/A/B 0 hits; suite 541 OK. Next: B5b (`.ds/brief_b5b.md`).
- **B5a committed** (184d9fc, build-log c0ac667): Opus fixed TLS (expired system root), the extractor's class rule, short passages, connection errors; live Wikipedia smoke passes. The design edits (decisions-5 P11-P13, prompts.md librarian.local, contracts) are still uncommitted: commit them with B4c after `build-src` rebuilds `world_src/prompts.json` (test_prompts_real fails until then).
- **B5 is split in two.** B5a (the web layer: `sim/room/` fetcher, Wikipedia + shelf search adapters, web cache, extractor, passages, `resolve`; I16) **launched 2026-11-14 in parallel with B4c** (background task bssybn57m, `.ds/brief_b5a.md`, event stream `.ds/b5a.jsonl`); its files do not overlap B4c's. B5a review: diff stat (sim/room/**, tests/test_room_*, tests/fixtures/web/**, tests/test_imports.py only), its 5 test modules, the I16 tests one by one, `cache.py` first-write-wins, the live smoke output in `.ds/b5a_evidence.md`. Opus settled B5b's design (uncommitted, 2026-11-14): decisions-5 P11 (LOCAL -> `librarian.local` -> `town_fact`, closed attribute list), P12 (search = English Wikipedia API; shelf for fake runs), P13 (looper offer in the `read` slot, `referee.buy`, `looper_due_day`, `looper_bought` at day start); prompts.md gained `## librarian.local` and the B.3 LOCAL and offer wordings; contracts 6.4 row, 7.10 and the purposes list name `librarian.local`. B5b (after B4c is committed): room answers (radio, shelf by dial weights, tv, window, computer), habituation (8.4), the lookup with `librarian.query`/`librarian.local`, the `read` slot, the looper buy, WEB_DEFAULTS into config, replay through the cache with NoNetwork. Deck note for B4c review: card `p_drive_belt_40` sets `singer_belt_bought`, while `p_garage_treadle_belt` and projects.json read `belt_bought`.
- Done: dsh worker `b4inv` (`.ds/brief_b4inv.md`, 10 min, 188k/89k/18.8M) wrote `.ds/b4_inventory.md` (558 lines), a read-only inventory of B4's hooks, stubs, data formats and config, for writing the B4 brief. Surprises: all 116 deck `needs` are strings but `needs_hold` reads only dicts (`sim/world/select.py:22-48`); `select_event` reads no card `date` and needs beat `event`, so fixed/probe cards are never placed; a fresh run has no `world/people/`, `world/letters/` or `world/prompts.json`. B4 may be split in two briefs (deck and pupils first, then the others, letters, facts, projects and real prompts).

**Finished workers (2026-11-14).** Three dsh workers ran in the background, launched from the repo root:
- `b2` (`.ds/brief_b2.md`): B2, the day. Review it against contracts 4 and 6 and I1, I2, I6, I10, I14, then commit, then a build-log row.
- `d1` (`.ds/brief_d1.md`): `world_src/shelf.jsonl`, `radio.jsonl`, `noise.txt`, `ipip_bfas.json`, `check_data.py`. Read 30 items and the noise list whole.
- `d2` (`.ds/brief_d2.md`): `world_src/deck.jsonl` (about 1,000 cards), `ids.json`, `pupils_arrivals.json`, `check_deck.py`. Read 30 cards.
Each one's event stream is in `.ds/<tag>.jsonl`; follow up with `ds.py --name <tag> --session-id <id>`.
- `design/decisions-5.md` settles prompts Part E (1, 3-5, 7-11), people.md P1-P10, and the model and thinking per purpose. Contracts got three edits from it: the I14 scope, the two new effect forms in 7.1 (in the forms `cards-people.md` uses), and the `tags` field in 7.1.

**Facts for the next briefs.**
- Code layout: `sim/<package>/`, tests in `tests/` (unittest), run `py -3.11 -m sim <cmd>`. State is plain JSON dicts; `sim/core/schema.py` validates every section-3 record.
- Costs are integer nano-dollars (`cost_nusd`); contracts 3.11 and 3.13 say so.
- The DeepSeek key comes from env, else `~/.dsh/.credentials.yaml` refs. `/models` lists `deepseek-flash` and `deepseek-v4-pro`; use Flash (CLAUDE.md: Pro is not stronger).
- Recursive delete is blocked by the deny rules: use a new run id instead of deleting `runs/<id>`.
- B2 needs from the design: contracts 4, 6, 3 and 10 (I1, I2, I6, I10, I14); the day-0 state from seed §7; the timetable in town §11; stub templates that carry every slot of 6.4.

## After session 4 (the other people), 2026-11-14, Opus 5.5 high

**Done.**
- `design/people.md` (design file 5). It holds:
  - what each of the six tests (1) and her day-0 records of them (2);
  - the six OtherFiles in the contracts 3.8 schema, as ```json blocks for B4 (3): Marek, Weronika, Zbigniew, Bogusia, Rysiek, Teresa, with 10 secrets, their tells, readiness and triggers;
  - when each secret can come out with no trigger (4);
  - the letters (5): day 6 and day 20 stand; how a letter reaches every fork (a delivery card in the `event` slot, then the letter beat that evening). This settles prompts Part E point 2;
  - the drafts from contracts §13 (6): the overlock's truth kept, with 13 actions written out; the hour-before table kept; the transfer pupil written (Sebastian Wawrzyniak, from day 6, exam day 14); the roadworks on day 6 kept; the two queue machines written; Weronika's tension split kept (section 2);
  - where the identity card's cut facts go (7): a table of fact to card. This settles prompts Part E point 13, except the facts that fit no card (J3);
  - the flat check (8): Marek and Teresa are marked "at risk" for Fable in session 7, not polished;
  - open points (9) and what was checked (10).
- `design/cards-people.md`: 38 authored cards. 15 fixed cards (with the two letter-delivery cards), 7 probe cards (p1 to p6 and p2_result), 16 want cards for the 13 wants that have a card (Weronika's has none on purpose). The header gives the defaults, a grammar for `needs` and two new effect forms.
- `PLAN.md`: session 4 marked done.

**Verified** (script `check_people.py`, run with `py -3.11` from the session scratchpad; last run 0 fails; people.md §10 has the full list):
- all JSON blocks parse; the person files have every 3.8 field;
- `life` 234 to 286 words, `talk` 115 to 145 with 4 or 5 sample lines;
- every card text 40 to 120 words, at least one effect, exactly one default option;
- 85 date mentions match their weekdays; every dated card's `from_day` matches its date;
- the readiness table equals `readiness0 + growth × day`;
- no feeling word (85-word list) and no idea word in any person or card string;
- no tell in a card before its reveal, and none in seed §3 to §6, town MODEL READS or prompts Part B;
- LF endings.
The first run found 7 fails: 3 short cards, 3 tells that collided with MODEL READS text ("Hanover" is in the town's distance table, "31 March" in the hospital line, "the buyer" in the overlock buyer's card), and one script false positive. One feeling word ("glad") was in Bogusia's `life`. All are fixed.

**Assumed, not checked.**
- The word lists are the script's own. B4 runs I12 and I14 again with `world/feelings.txt`, `world/forbidden.txt` and the whole deck.
- The overlock and the queue machines were not played through. Whether a fork can solve the overlock before 1 December is untested.
- No model has spoken as any of the six. The flat check is one reader's judgment.
- The `needs` grammar was not parsed by any code.

**Open.**
- Jakub answered on 2026-11-14 (people.md §9, VISION decision log): J1 keep the last week as it is; J2 yes, he writes letter 2 after reading reply 1, so the run stops after day 7 (people.md §5, contracts 7.9); J3 yes, the identity card may grow to 1,000 words (contracts 6.2).
- Session 5 (people.md §9): P1 the dream rule and Weronika's hidden tension; P2 the card builder's substring rule for seed §3 in the second person; P3 trigger kinds and `asked_about:` ids for `referee.social`; P4 the hour-before override for the transfer pupil; P5 Teresa's exam day moves Damian's block; P6 a card that reads a world draw; P7 two new effect forms; P8 parse the `needs` grammar; P9 the day-7 pause for letter 2; P10 grow the identity card with the facts that fit no card, then re-run the planted-facts check.
- Session 7: Fable reads Marek and Teresa first (people.md §8). The fix, if needed, is in their `talk`.

**Next: session 5 (Opus high, build orchestration).** Starter prompt in `PLAN.md`. It needs contracts, prompts, people and cards-people.

## After session 3 (prompts), 2026-11-13, Fable 5.2

**Done.**
- `design/prompts.md` (about 11,500 words). It holds:
  - Part A: how a template is written and compiled (slots, `[[ ]]` spans that vanish with an empty slot, `<<block>>` includes, the `@@@` split into system and user message);
  - Part B: the identity card (699 words), the voice slot's assembly, the shared `frame`, `referee` and `judge` blocks, the wording of every person slot, the preoccupation texts in the second person, what-she-read framing, the world's answers, the nothing lines, the gate lines, the re-ask lines, the 25 quiz questions and the trap readings;
  - Part C: 39 purposes, each with template, output (parse regex) and limits: the seven `person.*`, `other.<id>`, six `referee.*`, `fragmenter`, `dream.strip`, `dream.recombine`, `librarian.query`, `world.fact`, `world.render`, `others.advance`, `skill.ladder`, `probe.questionnaire`, `probe.quiz`, `judge.quiz`, `judge.near`, six `judge.voice.*`, `judge.explained`, `harvest.scan`, `harvest.collide`, `cold.ideas`, `lens.games`, `baseline.spark`, `cold.diary`;
  - Part D: twelve reasons behind the wording, each tied to a failure mode;
  - Part E: 13 points where the file read the contracts one way, and what session 7 reads first.
- `PLAN.md`: session 3 marked done.

**Verified** (script `check_prompts.py`, run with `py -3.11` from the session scratchpad):
- the identity card has 699 words and holds the nine planted facts of seed §3 (quiz items 1 to 5, 20, 21, 22, 24);
- the voice pieces plus two separators are 559 words, inside the slot's 560;
- every `person.*` template begins `{identity}{voice}`; `other.<id>` begins `{o_life}{o_talk}`;
- the slot order of all eight matches contracts 6.4;
- no idea word (6.1 rule 4) and no word from a 60-word feeling list in the person and other templates or in the Part B wordings;
- no template holds "at least one"; every span has exactly one slot; all 39 purposes have their three parts; the file has LF endings.

**Assumed, not checked.**
- `world/feelings.txt` and `world/forbidden.txt` do not exist yet. The script used its own word lists. Run I14 and I12 again when B4 builds the real lists.
- No model has read a single prompt. Every wording is a first guess for session 7.
- The regexes in the `output` sections were written by hand and not run against sample outputs. B2 and B4 test them.

**Open, for other sessions** (the table in prompts Part E has the details).
- Session 4: the delivery cards for the letters (point 2); the facts cut from the identity card belong on person and place cards (point 13).
- Session 5: I14's scope (point 1); the answer to the last free-time step never reaches her (point 3); the new compile rules (point 7); `judge.explained` and the six `judge.voice.*` names (points 5, 11).
- Jakub: the web's language, English for now (point 6); the lens's domain brief, a three-line draft (point 12); whether the identity card may grow to about 1,000 words (point 13).

**Next: session 4 (Opus high, the other people), then session 5.** Starter prompts in `PLAN.md`.

## After session 2 (contracts), 2026-11-13, Opus 5.5

**Done.**
- `design/contracts.md` (14 sections, about 13,800 words). It holds:
  - the program shape, ports and run directory (1);
  - keyed draws, recorded model calls, replay and forks (2);
  - every state record (3);
  - the day, the beats, the referee and the room (4);
  - the night in 9 steps (5);
  - the context slots with budgets, recall rules and slot tables per purpose (6);
  - the world: cards, diets, fixed and probe events, facts, the others, letters, the librarian and fetcher, projects (7);
  - probes and measurements, with the Q4 proposal (8);
  - harvester, filter, lens and baseline (9);
  - 19 invariants, each with a test (10);
  - the constants (11);
  - B1 to B7 with done checks, and the data to mine (12);
  - open items (13);
  - the context pack for session 3 (14).
- `VISION.md`: section 16 Q4 marked proposed, pointing to contracts 8.4. Section 18 lists the contracts file.
- `PLAN.md`: session 2 marked done.
- Jakub accepted the three proposals in chat the same day: Q4, the distance measure (8.4); the twin fork E′ (8.3); baseline matching (9.4). They are in VISION's decision log; Q4 left section 16. PLAN session 9 now names the twin fork.

**Verified.**
- A script (`py -3.11`, scratchpad `check_contracts.py`) recomputed the hand numbers in the file:
  - strength e^-1 = 0.3679;
  - the tension half-life is 60 days at Compassion 38 and 7 days at 70, so 0.7 falls to 0.35 in 60 days;
  - morning energy is 0.55; routine variations 1.2 a lesson day; the social beat p 0.62; free-time steps 4; shelf weights 0.17 and 0.51.
- The same script checked every day-to-date pair in 7.2 and 7.4 against the 2026 calendar.
- It found 2 wrong invariant references and one wrong number (5 dream noise words, not 4). All three are fixed.
- The file has LF endings.

**Assumed, not checked.**
- The IPIP BFAS item count (100) is from memory. B6 checks it.
- Whether DeepSeek offers embeddings is unconfirmed. The design does not depend on it.
- Every *tune* number in section 11 is a first guess for the phase 0 read.

**Open.**
- Drafts for session 4 to keep or change: the overlock's truth (3.10), the hour-before table (3.9), Weronika's tension split (3.5), the transfer pupil (7.4), the roadworks start day (7.2), the queue machines, the want cards (7.1).
- Parked: identity revision, the search provider and Q2, the model and thinking per purpose, a second model family, the prior-art check.

**Next: sessions 3 (Fable, prompts) and 4 (Opus high, the other people), in parallel.** Starter prompts in `PLAN.md`. Session 3 reads only the pack in contracts section 14.

## After session 1 (decisions), 2026-11-13, Opus 5.5 high

**Done.**
- `design/decisions-1.md`: a one-page digest of the town points and open questions Q1, Q3, Q5, Q6, Q7, each with a recommendation.
- Jakub answered in chat and took every recommendation:
  - Town (Q8): northern Wielkopolska; day 1 is Wednesday 11 November 2026 on the real calendar; the sample line "It is the 10th. The transfer went this morning." stands; the rest of `design/town.md` is accepted as written. That includes letters on days 6 and 20, dice for the day-2 exams, and Zofia Grzelak's death on day 7 as a seed event.
  - Q1: a report of about 15 minutes and a blind sheet of about 20 ideas per cycle.
  - Q3: phase 1 forks get diets A to E.
  - Q5: the lens works outside the life.
  - Q6: up to two web lookups a day for Dorota; web off is compared in the repeat cycle, not in cycle 1.
  - Q7: relationship tension decays at a rate set by Compassion.
- Written into `VISION.md`: principle 7, sections 4, 4.1, 5.2 and 12, section 16 (only Q2 and Q4 remain), the decision log, section 18. `design/town.md` status line says accepted. `PLAN.md` marks session 1 done.
- Git: `git init`, first commit of the design files as they were, second commit with the decisions. `.gitattributes` keeps LF.

**Verified.** `git log --oneline` shows both commits. The seed sheet already carries the town's changes (Mirogoszcz, the new sample line, Sybiraków in M14), checked by grep.

**Open, for later sessions.**
- Q4 (distance measure): session 2.
- Q2 (API route on the VPS): session 5, before session 9.
- Jakub may still send notes on town details; they go to session 4.

**Next: session 2, contracts (Opus xhigh).** Starter prompt in `PLAN.md`.

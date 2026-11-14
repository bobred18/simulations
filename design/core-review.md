# Core review: B1 to B3 against contracts 2 to 6 and I1 to I15

- **Date:** 2026-11-14.
- **Commit reviewed:** `73d6010`. Its `sim/`, `config/` and `tests/` are byte-equal to B3 `88a3025` (`git diff --stat 88a3025 73d6010` touches only HANDOFF.md and design/prompts.md).
- **Tests:** `py -3.11 -m unittest discover -s tests`: 219 tests, OK, 43.6 s.
- **Runs (seed `5eed0004`, all `--fake`):**
  - `runs/corecheck1`: `new-run`; `run-day --fork S --day 1..8`; `fork --parent S --at-day 7 --child A --diet A`; `run-day --fork A --day 8`; `replay-day --fork S --day 5`, `--fork A --day 8`, `--fork S --day 8`. All three replays print OK.
  - `runs/corecheck2`: S days 1 to 7; `fork ... --child E --diet E` and `--child E2 --diet E --twin-of E`; E and E2 days 8 to 14, interleaved. Used for the twin check (finding M2).
- **Evidence scripts:** `.ds/scratch_core/` (not committed): `rerun_append.py` (B1), `twins.py` (M2), `cost_race.py` (M5), `people_cap.py` (m9), `audit.py` (I6 rebuild of every fork-day, draw-key listing), `spans.py` (I11 spans). The version proof (M3) ran on a copy of corecheck1 in the session scratchpad.
- **Scope note:** build-log.md findings and the settled readings in the brief are not repeated.

## Counts

| Severity | Count |
|---|---|
| Blocker | 1 |
| Major | 4 |
| Minor | 9 |
| Nit | 6 |

---

## Blocker

### B1. A day that stops part-way and is run again cannot be replayed (I1)

- **Where:** `sim/core/log.py:145-149` (the `LogWriter` opens an existing day log and continues its `seq`); `sim/day/runner.py:62-63` (`run_day` opens that writer with no check); `sim/model/replay.py:45` (`by_call_id.setdefault`: the first entry for a call id wins); `sim/cli/run_day.py:47-51` (a budget stop or a crash returns before the snapshot and leaves the partial log).
- **Clause:** I1; 2.3 ("Only the final success is a `model_call` entry"); I17 (a budget stop is a designed path).
- **Failure:** day 2 stops at the night (budget cap, network failure, Ctrl-C, a bug). Jakub raises the budget and runs day 2 again. The new attempt appends to the same log. The log now holds two `plan` entries and two `model_call` entries for each call id that both attempts made. Replay takes the first attempt's responses, so it rebuilds a different day from the snapshot that the second attempt wrote. `replay-day` reports a mismatch on a day that ran correctly.
- **Status:** PROVEN. `rerun_append.py`: the first attempt changes the wake text and stops at the fragmenter (85 log entries). The re-run brings the log to 236 entries, 11 duplicate call ids and 2 plan entries. `replay_day` then returns bytes that differ from the stored snapshot. The I6 op rebuild of the same log still matches, so only I1 breaks.
- **Why blocker:** the path is reachable now (any exception inside a day). It becomes routine in the first live run, because I17 stops runs on purpose.
- **Fix:**
  ```python
  # runner.run_day, before opening the LogWriter (not in replay):
  path = run.day_log_path(fork_path, day)
  if path.exists() and path.stat().st_size:
      path.rename(path.with_name(f"{path.stem}.aborted-{len(list(path.parent.glob(path.stem + '.aborted-*')))}.jsonl"))
  # replay.py: raise ValueError on a second model_call with the same call id instead of setdefault
  ```

---

## Major

### M1. The version check compares two copies of the same record (2.6)

- **Where:** `sim/day/runner.py:52` (`run.check_versions(record["versions"], prev["versions"])`); `sim/cli/new_run.py:77-82` (the only place the four versions are computed); `sim/core/run.py:65-73`.
- **Clause:** 2.6: "Replay refuses a mismatch in any of them."
- **Failure:** `run.json` and every snapshot carry the versions computed once at `new-run`. Nothing recomputes them from the current code, `world/` or `world/config.json`. So a code change, a hand edit of `world/noise.txt` or a config change between day 8 and day 9 is never refused. Replay after a code change gives a byte or hash mismatch at best, and the run silently mixes harness versions at worst. The test `test_each_replay_version_must_match` tests the function, not its input.
- **Status:** PROVEN. On a copy of corecheck1, I appended a word to `world/noise.txt` and set `dream_kept.max_fraction` to 0.9 in `world/config.json`. Then `run-day --fork S --day 9 --fake` wrote day 9 (exit 0), and `replay-day --fork S --day 8` printed OK. Run and snapshot versions were unchanged. Also, `prompts_hash` is `sha256("")` (`e3b0c442…`) in both runs, because there is no `world/prompts.json` yet. The stub templates are guarded only by `harness_version`, which is never rechecked.
- **Fix:**
  ```python
  # runner._check_prev, after reading the run record:
  now = run.Versions(harness_version=run.harness_version(), prompts_hash=run.prompts_hash(root / "world"),
                     world_hash=run.world_hash(root / "world"),
                     config_hash=config_module.load_run_config(root)[1])
  run.check_versions(now, prev["versions"])   # and replay_day goes through the same path
  ```

### M2. Life-draw keys carry the fork id, so E and E′ do not share their draws (2.2, 8.3)

- **Where:** `sim/night/dream.py:37` (`dream:{day}:today:{fragment['id']}`); `sim/night/recall.py:98` (`recall:{day}:{beat}:{step}:tie:{fragment['id']}`). Fragment ids start with the fork id (`E-09-02` and `E2-09-02`).
- **Clause:** 2.2: "The twin fork E′ has the same salt and diet as E, so only model sampling separates them." 8.3 (the noise floor). The same applies to forks A to E in the same state (common random numbers).
- **Failure:** the tie order of today's fragments differs between E and E′. So the numbered list sent to `dream.strip` differs, and with a live model the stripped text, the dream and the dream fragment differ too. Recall ties can pick different fragments for person calls in the same way. The twin floor then measures harness noise as well as sampling noise, and the floor is inflated.
- **Status:** PROVEN. In corecheck2, E and E2 make 76 calls each with the same call ids. Every `dream.strip` request differs (7 of 7 nights); every other purpose is equal. The draw listing shows the keys `dream:N:today:E-…` and `dream:N:today:E2-…`. The normalised snapshots are still equal, but only because the fake `dream.strip` ignores its input. `tests/test_fork.py:116` passes for the same reason.
- **Fix:**
  ```python
  def draw_id(fragment):   # in dream.py and recall.py
      fid = str(fragment["id"])
      return fid.split("-", 1)[1] if "-" in fid else fid   # "E-09-02" -> "09-02"; "M01" stays
  # and use draw_id(fragment) in both keys; inherited S fragments keep days <= at_day, so ids stay unique
  ```
  Add a twin test with a fake strip that echoes its input.

### M3. A remembered dream over about 54 words renders as an empty slot (6.1 rules 6 and 7)

- **Where:** `sim/day/slots.py:389-393` (`fit_items` drops the only item when it is over the 60-word budget); `sim/night/dream.py:203-240` (no harness cap on the recombine output or on the kept text).
- **Clause:** 6.1 rule 6 ("never cut in mid-sentence, except the dream"); rule 7 (the dream slot is never empty: "You do not remember your dreams."); 3.4 (a fragment holds at most 80 words); 5 step 5.3 (at most 150 words).
- **Failure:** a live recombine of 150 words, degraded to 50%, keeps about 75 words. With the 6-word heading that is over 60. The wake slot then holds nothing: no dream, and not the "do not remember" line. A long recombine (the model ignores the 150-word limit) can also make a dream fragment over 80 words.
- **Status:** PROVEN. `slots.dream` with a 55-word dream returns `''`; with 20 words it returns the dream.
- **Fix:**
  ```python
  # slots.dream: cut instead of drop (the dream is the allowed exception)
  kept = " ".join(str(text).split()[:BUDGET["dream"] - 6])
  return "What is left of the dream:\n" + kept
  # dream._recombine: full = " ".join(full.split()[:150]); dream._degrade: cap the kept text at 80 words
  ```

### M4. `run.json` cost is a read-modify-write with no lock (I17, 2.5; hits the B7 parallel forks)

- **Where:** `sim/model/port.py:222-231` (`_add_run_cost`); `sim/cli/run_day.py:38-39` (each process seeds its meter from `run.json` once, at start).
- **Clause:** I17 (costs sum to the meter; the cap stops a run); 2.5 (forks share only the run-wide stores); B7 "parallel forks".
- **Failure:** six forks run as parallel processes. Each one reads `run.json`, adds its cost and writes it back. Updates are lost, so `cost_usd` is low and the cap is late. Each process also checks the cap against its own meter, which saw only the cost at its start, so the run can overspend by up to the number of forks. On Windows the atomic rename can also raise `PermissionError` after the `model_call` is logged. That crashes the day after its log entry, which leads straight into B1.
- **Status:** PROVEN with two threads (`cost_race.py`): 600 additions of 1000 nusd gave 277,000, not 600,000, and 163 `PermissionError`s. The multi-process case is SUSPECTED by the same code path.
- **Fix:** write each fork's cost to its own file (`forks/<id>/cost.json`), let the meter read the sum of all forks before each call, and keep `run.json` cost as a derived total written by the runner. Or take a lock file with `os.open(..., O_CREAT | O_EXCL)` around the read-modify-write.

---

## Minor

| # | Where | Clause | What and why it matters | Status | Fix |
|---|---|---|---|---|---|
| m1 | `sim/world/day0.py:287` | 3.2, I10 | `identity_hash` hashes the identity card only, not "identity card, voice sample, seed memories as written, dials". It is computed once at day 0 and copied, so "the same in every snapshot" is true by construction and guards nothing. | PROVEN (read) | Hash the canonical bundle `{identity, voice, seed_memories, dials}`; in `_check_prev`, recompute it from `world` and compare with `prev`. |
| m2 | `sim/night/fragments.py:148-157`; `sim/day/beats.py:89,103` | 3.4, I11 | The span counts from the stripped, parsed text, but `source.ref` names the call whose `response_text` is raw. A live reply that starts with a newline or spaces shifts every span. A reader that resolves ref → response → span (the harvester) gets the wrong slice. I11 as tested (against `day_texts`) still holds. | SUSPECTED (live); PROVEN equal on the fake (`spans.py`, 64 of 64) | Store the offset of the parsed text inside the response, or define the span as "in the parsed text" in 3.4. |
| m3 | `sim/world/world.py:72-76` | 2.4 (frozen world) | When `world/config.json` is missing, `World.load` reads the repo's live `config/default.json`. A run can then change behaviour between days with no refusal. `new-run` always writes the file, so this needs a damaged run. | PROVEN (read) | Raise `FileNotFoundError` instead of falling back. |
| m4 | `sim/world/world.py:212-216` | 2.5, 7.3 | `World.fork` returns a default record (`diet` "S", salt "") when `fork.json` is missing. A missing file silently runs fork A on diet S. `fork.json` is in no version hash, so a later edit of `diet` or `salt` is not refused either. | PROVEN (read) | Raise when `fork.json` is missing; put `diet`, `salt` and `twin_of` into the snapshot or check them in `_check_prev`. |
| m5 | `sim/core/ops.py` (no cause check) | 4.6, I5 | Causes are free strings. Seen in corecheck1/2: bare card ids (`p_cust_teenager`), `card:option`, `dated:*`, and the formulas `file_write`, `fragmenter`, `recall`, `dream`, `energy_per_step`, which the 3.13 list does not name. Closeness drift is logged as `formula:decay_tension` (`sim/night/night.py:78`). The I5 clause "every cause is a card, an option, a dated item or a formula" has no test. | PROVEN (log scan) | Validate in `make_op`: `cause` matches `card:<id>`, `option:<card>:<id>`, `dated:<name>` or `formula:<name>` from a closed list; add `formula:closeness_drift`. |
| m6 | `sim/night/dream.py:73` | 5 step 5.1 | "The 3 strongest fragments made today" is ranked by salience. Every fragment made today has strength 1.0, so salience is the working reading. The contract text should say so. | PROVEN (read) | Change 5.1 to "the 3 with the highest salience". |
| m7 | `sim/day/runner.py:76-79` | 5 step 8, 4.6 | Dated money is added at day start. The contract puts dated money in the night ticks. The deposit is visible to the day's beats (a free-time purchase) one day earlier than the contract says. | PROVEN (read) | Move the money ops into `_ticks`, or change step 8 to say the day start. |
| m8 | `sim/day/runner.py:107-118` | 2.1 | Replay compares snapshot bytes and request hashes only. 2.1 says harness draws are recomputed "and checked against the log". A changed draw that does not change state goes unseen. | PROVEN (read) | In `replay_day`, compare the sink's `draw` entries (scope, key, u) with the logged ones. |
| m9 | `sim/day/slots.py:313-319` | 6.2 (`people`: at most 3) | The loop appends before it checks `len(seen) > 3`, so 4 people render when a card or scene names 4 or more. | PROVEN (`people_cap.py`: 4 lines) | Check `if len(seen) == 3: break` at the top of the loop. |

## Nits

| # | Where | What | Fix |
|---|---|---|---|
| n1 | `sim/night/night.py:66-74` | Tension decays from the rounded value, so anything at 0.0001 stays at 0.0001 for ever (0.0001 × 0.9885 rounds back up). No threshold is affected. | Set values under 0.0005 to 0. |
| n2 | `sim/night/dream.py:20` | The degrade splits sentences on `.` and `?` only; a sentence that ends in `!` joins the next one. | `(?<=[.?!])\s+`. |
| n3 | `sim/world/day0.py:356` | The day-0 snapshot is dated `world.date(1)` (11 Nov), not 10 Nov. Nothing reads it before day 1 sets the date. | Use the day-0 date, or note it in 3.1. |
| n4 | `sim/night/night.py:77` | Closeness drift starts when `day − last > 14`, so the first drift is on the 15th day after contact. That is one reading of "after 14 days". | Note the reading in 5 step 3. |
| n5 | `sim/night/body.py:33` | `window_open` is read from the flag and then always overwritten. | Delete the read. |
| n6 | `sim/core/run.py:130-134` | `prompts_hash` of a run with no `world/prompts.json` is the hash of the empty string, the same for every stub run. Folded into M1. | Hash the rendered stub registry when the file is absent. |

---

## Invariants I1 to I15

| # | Status | The test that proves it | Gaps |
|---|---|---|---|
| I1 | partial | `test_day_i1_i2_i6_i10.py:42` (3 days, bytes and hashes) and `:56` (a changed response changes the snapshot); `test_fork.py:162`; `test_replay_after_retry.py`; corecheck1 S5, A8 and S8 replay OK | Fails on a day that is run again after a stop (B1). Draws are not checked in replay (m8). |
| I2 | holds | `test_day_i1_i2_i6_i10.py:76` (socket patched), `:82` (missing call id raises) | None found. |
| I3 | partial | No dedicated test. World-draw keys hold no fork id (`cancel:<pupil>:<date>:<time>`); S and A day-8 world draws in corecheck1 are equal (4 of 4). The calendar is frozen in `world/`. | **Not built:** the fact store, weather lines, letters, and the "days 1 to 28 from two fork states" test. **Later blocker:** the fact store's "first stored answer wins" is a run-wide write; it needs an atomic create (`O_EXCL`), or it repeats M4's race under parallel forks. |
| I4 | holds | `test_model_port.py` (refuses `tools`, `tool_choice`, `functions`), `test_imports.py` (2 tests), `test_i14.py:89` (no idea word in stub person and other templates) | Real B4 templates must pass the same scan. |
| I5 | partial | `test_referee.py:54` (ids, numbers, unknown ids, prose → default); `test_referee.py:95` | **Not built:** exam and project results as draws. Causes are not validated (m5). No design found that blocks it. |
| I6 | holds | `test_day_i1_i2_i6_i10.py:97`; `audit.py` rebuilds every fork-day of corecheck1 (S1-8, A8) and corecheck2 (S1-7, E8-14, E2 8-14); the re-run log of B1 also rebuilds | None found. `after` is authoritative and rounded, so the rebuild holds by construction. |
| I7 | partial | `test_effects_ops.py:83-104` (a `no_rio` consequence is written as ops); the night removes consequences at `end_day` (`night.py`, `_ticks`) | **Not built:** the probe-4 card, deck validation of "a card with no effect". **Later blocker:** `plan_day` acts only on the constraints `ill` and `no_lessons` (`plan.py:16, 51`). Any other constraint, such as `no_rio`, is active but changes nothing, and there is no Rio block in the plan yet. B4 needs a constraint → block map, or I7 fails silently. |
| I8 | holds | `test_draws.py:39` (200 draws in shuffled order), `:47` (a new key moves no old draw) | M2 is a key-content problem, not an order problem. |
| I9 | partial | `parse_wake` accepts a reply with no NOTES; no stub template holds "at least one" (grep) | **Not built:** the harvester and its 0-spark run. No test pins the wake-without-notes case. No blocking design found. |
| I10 | partial | `test_day_i1_i2_i6_i10.py:108` (hash stable; every person request starts with the identity + voice prefix) | The hash covers the card only and is never recomputed (m1). |
| I11 | holds | `test_night_fragments.py:234`, `:99` (a non-verbatim quote is dropped and logged); `spans.py` on corecheck1: 64 of 64 spans match | The span frame (m2). Seed and dream fragments are exempt by the clause. |
| I12 | not built | None. `forbidden.txt` and the secrets' tells are in `world_missing`. | Secrets sit in `state.others` with gate fields and are not rendered by any B3 slot. Request blobs hold the full messages, so the scan can run over `blobs/`. No blocking design found. |
| I13 | partial | No test. Scan of all 238 request blobs in corecheck1/2: no aspect name at all, and no aspect name next to a number. Slots never render `dials`. | **Not built:** the scan test. Dials are read only by harness code (plan, select, body, dream), which is allowed. |
| I14 | partial | `test_i14.py` (8 tests: stub fixed text, headings, nothing-lines, referee labels, fixture cards, cues), scoped by decisions-5 E1 | **Not built:** real prompts and the B4 deck. Each must pass the same scan. |
| I15 | holds | `test_fork.py:129` (A's bytes are the same with B interleaved), `:148` (editing A leaves the parent's snapshot and hash alone) | The twin's common random numbers are broken (M2). `run.json` is a shared write with no lock (M4). |

---

## Read in full

- `design/contracts.md` sections 2 to 6, 10 and 11; `design/decisions-5.md`.
- `sim/night/dream.py`, `sim/night/recall.py`, `sim/night/body.py`, `sim/night/decay.py`, `sim/night/night.py`, `sim/night/fragments.py`.
- `sim/core/forks.py`, `sim/core/run.py`, `sim/core/log.py`.
- `sim/day/runner.py`, `sim/day/parse.py`, `sim/day/referee.py`, `sim/day/stub_templates.py`.
- `sim/model/replay.py`, `sim/model/port.py`.
- `sim/world/world.py`, `sim/world/plan.py`, `sim/world/select.py`, `sim/world/day0.py`.
- `sim/cli/run_day.py`.
- `config/default.json`.
- `tests/test_fork.py`, `tests/test_day_i1_i2_i6_i10.py`.

**Read in part:** `sim/day/slots.py` (lines 1-135, 236-345, 383-396), `sim/day/beats.py` (85-124, 280-290, 330-372, 620-640), `sim/cli/new_run.py` (60-100), `sim/model/fake.py` (1-40), `sim/model/fake_day.py` (the registry), `tests/support.py`. Test names only for the other test files.

**Not read:** `sim/day/effects.py` and `sim/day/templates.py` line by line (grep only, for in-place state writes and causes; none found outside `StateRecorder`), `sim/core/schema.py`, `sim/model/deepseek.py`, `sim/model/meter.py`.

**Not checked:** I16 to I19 (out of scope); the live adapter (no live calls); the M4 race across real processes (threads only); `rerun_append.py` uses a changed wake reply to stand in for live sampling.

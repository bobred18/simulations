[DELEGATED] Build phase B1 (the skeleton) of the simulation harness in C:\dev\simulations: the `core` and `model` packages and `cli new-run`, with unit tests, as specified in design/contracts.md.

## FACTS

- The spec is `design/contracts.md`. Read these sections in full before writing code: 1 (program shape, packages, run directory), 2 (draws, replay, forks, versions, canonical form), 3 (every state record), 3.13 (log entry), 7.2 (fixed events table), 7.7 (calendar), 10 (invariants I4, I8, I17 are yours), 11 (constants), 12 (B1 row and the fake-model paragraph). Section numbers below refer to that file.
- Weather source for the calendar is `design/town.md` lines 410-416 (section 11, "Weather table for the run"): day high 2 to 9 °C, night -4 to +4 °C; sunrise about 6:55 on day 1 and 7:45 on day 28; sunset about 16:05 on day 1 and 15:40 on day 28; fog one morning in three; rain or drizzle one day in two; frost on the windscreen one morning in three after 20 November; first sleet or snow on one day, most likely 22 November to 5 December (days 12 to 25).
- The repo has no code yet. Python, standard library only, must run on 3.11 and 3.12. Run everything with `py -3.11` (not `python`). Tests use `unittest` (no pytest).
- Day 1 = Wednesday 2026-11-11; a run has 28 days (to Tuesday 2026-12-08).
- The DeepSeek API key: read env `DEEPSEEK_API_KEY` first; if unset, read the line `DEEPSEEK_API_KEY: <value>` under `refs:` in `~/.dsh/.credentials.yaml` (a simple line parse, no yaml library). Your shell has the env var stripped, so the file fallback is what you will use. NEVER print, log, write to a file, or put the key in a blob or exception message. The request blob stores model, params and messages only, never headers.
- DeepSeek's API is OpenAI-compatible (`POST https://api.deepseek.com/chat/completions`, Bearer auth; `GET https://api.deepseek.com/models` lists model ids). Do not trust model names or prices from memory: call `/models` once and read the official pricing page (api-docs.deepseek.com, "Models & Pricing") with your web tools. Put each model id's prices per 1M tokens (input cache hit, input cache miss, output) into `config/default.json` under `"models"`, with `"price_source"` (URL) and `"price_checked": "2026-11-14"`. The usage object reports cache hits as `prompt_cache_hit_tokens` / `prompt_cache_miss_tokens`; price with those when present.
- Design choices already made (do not change them):
  1. **State is plain JSON dicts**, not dataclasses. `sim/core/schema.py` describes every record of section 3 (ForkState, Person, Mood, Lingering, Body, Fragment, Relationship, Skill, Preoccupation, Verdict, Money, Consequence, OtherFile, OtherState, Pupil, PupilState, ProjectRecord, Action, Run, Fork, LogEntry) as field -> type spec, with `validate(kind, obj) -> list[str]` (empty list = valid; reports missing fields, unknown fields, wrong types, enum values out of range) and `new(kind, **fields)` that fills defaults. TownFact (7.6) is in too.
  2. Package root is `sim/` with subpackages `sim/core`, `sim/model`, `sim/cli` (later phases add `day`, `night`, `world`, `room`, `measure`, `ideas`). Entry point `py -3.11 -m sim <command>`.
  3. Constants live in `config/default.json`: every row of section 11 as a named key (formulas as their numbers and a `"_note"` string where a value is a formula of dials), the P_EVENT and kind-weight table of 7.3, plus `"models"` (prices, above) and `"purposes"`: a map purpose -> `{"model": <id>, "params": {...}}` with one entry `"default"` and one `"ping"`. `config_hash` = sha256 of the canonical bytes of the config.
  4. The world source folder in the repo is `world_src/` (create it with a README.md that says what goes in it: the frozen files listed in section 1's run directory). `new-run` copies every file that exists under `world_src/` and `config/default.json` (as `world/config.json`) into `runs/<run_id>/world/`, then writes `world/calendar.json`. `world_hash` = sha256 over the sorted list of `(relative_path, sha256 of file bytes)` of `world/`, excluding `config.json` (it has its own hash) and including `calendar.json`. `run.json` lists the expected world files that are missing, under `"world_missing"`.
  5. `prompts_hash` = sha256 of `world/prompts.json` bytes, or of the empty string if missing. `harness_version` = `git rev-parse HEAD`, with suffix `+dirty` when `git status --porcelain` lists changes under `sim/` or `config/`.
  6. Budget: `CostMeter(cap_usd)` adds each call's cost; before every model call the client calls `meter.check()`, which raises `BudgetExceeded` when spent >= cap. The day runner (later phase) catches it and keeps the last complete day. For I17 in B1, write a test-only stub runner in the test file: it runs fake "days", each making several priced-fake calls and writing a snapshot at the day's end; with a $0.01 cap it must stop on the day that hits the cap, leave the previous day's snapshot intact, and write no snapshot for the partial day.

## DO

1. `sim/core/canon.py`: canonical JSON per 2.7 (`dumps` -> bytes with one final LF, floats rounded to 4 places recursively, NaN/inf rejected with an error), `sha256_hex(bytes)`, `canonical_hash(obj)`.
2. `sim/core/draws.py`: `draw(root_seed, scope, key) -> float` exactly as the formula in 2.2; `choose(candidates: dict[id, weight], u)` (sort by id, inverse cumulative); `shuffle(ids, root_seed, scope, key)`. Scope must be `world` or `life:<salt>`; reject anything else.
3. `sim/core/schema.py`: as fact 1. Include a fixture builder `fixture_fork_state()` that returns a small valid ForkState (2 fragments, 1 relationship, 1 other, 1 pupil, 1 project) for tests.
4. `sim/core/log.py`: `LogWriter(path)` appends canonical LogEntry lines (seq from 0 per fork-day, `wall_time` filled from the clock and never read back), `read_log(path) -> list[dict]`, validation of the payload fields for kinds `model_call`, `draw`, `state_op`, `fetch`, `fact` (3.13). `sim/core/blobs.py`: content-addressed `put(run_dir, obj) -> sha` writing `blobs/<sha>.json`, `get(run_dir, sha)`.
5. `sim/core/run.py`: run directory paths (section 1), `write_snapshot(fork_dir, day, state)` writing `day-NN.state.json` and `day-NN.state.sha256` atomically (write temp then rename), `read_snapshot(fork_dir, day)` that verifies the sha and raises on mismatch, `Versions` dict (harness_version, prompts_hash, world_hash, config_hash), `check_versions(a, b)` raising on any mismatch in the first four. Run and Fork records (3.11) in `run.json` / `forks/<id>/fork.json`.
6. `sim/core/config.py`: load `world/config.json` of a run (or `config/default.json`), return the dict and its hash.
7. `sim/model/port.py`: `ModelPort` with one method `complete(call_id, purpose, messages, params=None) -> str`. It looks up the purpose in config `purposes` (falls back to `default`), merges params, refuses any of the keys `tools`, `tool_choice`, `functions` in params or messages (raise `ToolsRefused`), builds `request = {model, params, messages}`, computes `request_hash = canonical_hash(request)`, stores the request blob, and logs one `model_call` entry with every payload field of 3.13 (`usage {in, out, cache_hit}`, `cost_usd`, `wall_ms`). `call_id` format is 2.3's. Three backends behind it:
   - `LiveBackend` (`sim/model/deepseek.py`, the ONLY module that imports `urllib`/`http`/`ssl`/`socket`): POST with a 120 s timeout; up to 3 retries with backoff 2, 4, 8 s on network errors, 429 and 5xx; each failure logs an `error` entry (no key in it); only the final success is a `model_call`. Returns content text; if the response has `reasoning_content`, put it in the payload as `reasoning_text`.
   - `ReplayBackend`: built from a fork-day log. Rebuild the request, hash it, find the entry by call_id; raise `ReplayMismatch` if the hash differs, `ReplayMissing` if the call_id is absent. Never touches the network. It does not call `meter.check()` and costs 0 (it logs nothing new; replay compares only).
   - `FakeBackend`: deterministic; a registry purpose -> function(messages) -> text, default returns `"FAKE:" + purpose + ":" + first 8 hex of request_hash`. Usage = word counts of input and output (`in` = words of all message contents, `out` = words of the reply, `cache_hit` = 0). Costs 0 by default; `priced=True` prices usage with the config's `default` model prices, so the I17 test can hit a cap.
   - `CostMeter` (`sim/model/meter.py`) as fact 6. The port adds every call's cost to the meter and to `run.json`'s `cost_usd` when a run dir is given.
8. `sim/cli/__main__.py` (`py -3.11 -m sim`), commands:
   - `new-run --runs-dir runs --seed <hex> --budget <usd> [--run-id <id>]`: creates `runs/<run_id>/` (run_id default `r` + UTC date + `-` + first 6 of seed), the folders of section 1, freezes `world/` per fact 4, writes `world/calendar.json`, `run.json` (3.11, status `new`, forks `["S"]`), `forks/S/fork.json` (parent null, at_day 0, diet `S`, salt `""`). Refuses an existing run dir.
   - `ping --run <run_dir>`: one live call, purpose `ping`, `call_id` `S/00/ping/0/0`, messages `[{"role":"user","content":"Reply with the single word: ready"}]`, logged to `forks/S/day-00.log.jsonl`; prints the reply, tokens and cost (never the key).
   - Calendar (7.7), written once by `new-run` from world draws with key prefix `weather:<day>:`: per day `{day, date, weekday, high, low, fog, rain, frost, snow, sunrise, sunset, items}`. Rules: `high = 2 + 7u` (u from key `weather:<d>:high`), `low = -4 + 8u`, then `low = min(low, high - 2)`; `fog = u < 1/3`; `rain = u < 1/2`; `frost = date >= 2026-11-20 and u < 1/3`, and if frost then `low = min(low, -0.5)`; first snow on exactly one day in 12..25 chosen uniformly by key `weather:first_snow`, and after it `snow = u < 0.1 and high <= 3`; sunrise and sunset linear between the day-1 and day-28 values, as `HH:MM`; one decimal for temperatures; `items` = the 7.2 rows that fall on that day, as short strings (the 12-to-25 snow row is represented by the snow flag, not an item). Also a `line` per day built from the template in 7.7 ("Fog until 9. 4 degrees. Rain after 14.") using only facts in the record; the rain hour is a draw (`weather:<d>:rain_hour`, between 9 and 18).
9. `.gitignore` at repo root: `runs/`, `__pycache__/`, `*.pyc`. Leave `.ds/` alone.
10. Tests in `tests/` (`py -3.11 -m unittest discover -s tests -v`), at least:
   - canon: key order, float rounding, NaN rejected, final LF, non-ASCII kept;
   - draws: the formula against a hand-computed value written into the test (compute it once with hashlib in the test file's comment and assert the literal); **I8**: compute 200 draws for day 9 in sorted and in shuffled order, equal values; adding a new key changes no other value; choose and shuffle are stable;
   - schema: the fixture validates; each kind of error is reported;
   - log and blobs round-trip; snapshot write/read and the sha check (corrupt one byte -> raises);
   - versions: a mismatch raises;
   - model port with the fake: logged entry has every 3.13 field; request_hash stable across runs; **I4 client part**: `tools`, `tool_choice`, `functions` refused; **import scan**: walk `sim/`, parse each file with `ast`, only `sim/model/deepseek.py` imports `socket`, `ssl`, `http`, `urllib` (or submodules);
   - replay: record 3 fake calls, replay returns the same texts; changed message -> `ReplayMismatch`; unknown call_id -> `ReplayMissing`; replay with `socket.socket` patched to raise still passes;
   - **I17**: in a fake run the count of `model_call` entries equals the backend's call count and their `cost_usd` sum equals the meter; the stub-runner cap test of fact 6;
   - live backend with a fake HTTP opener (inject the opener; no network in unit tests): a 500 then 200 gives one `error` entry and one `model_call`; the key never appears in any log line or blob (assert on bytes);
   - new-run: the run dir layout exists; `calendar.json` has 28 days, dates and weekdays right (day 1 Wednesday 2026-11-11, day 28 Tuesday 2026-12-08), exactly one first-snow day in 12..25, no frost before day 10; two new-runs with the same seed give identical `calendar.json` bytes and world_hash; a different seed gives a different calendar.
11. Write `sim/README.md` (under 60 lines): how to run the tests, `new-run` and `ping`, and where each section of contracts.md lives in code.

Use subagents only if you want; the work is sequential enough for one worker.

## FILES YOU MAY TOUCH
- Create/edit: `sim/**`, `tests/**`, `config/default.json`, `world_src/README.md`, `.gitignore`.
- Run dirs under `runs/` (scratch; it is git-ignored).

## MUST NOT TOUCH
- `design/**`, `PLAN.md`, `HANDOFF.md`, `VISION.md`, `.gitattributes`, anything under `~/.dsh` or `~/.claude`. No git commits. Write files with LF endings (open with `newline=""` or write bytes).

## DONE CHECK
Run from `C:\dev\simulations`:
1. `py -3.11 -m unittest discover -s tests -v` -> all tests pass, 0 failures, 0 errors.
2. `py -3.11 -m sim new-run --runs-dir runs --seed 5eed0001 --budget 1 --run-id b1check` -> creates `runs/b1check/` (delete `runs/b1check` first if it exists).
3. `py -3.11 -m sim ping --run runs/b1check` -> prints the reply, token counts and a cost > 0; `runs/b1check/forks/S/day-00.log.jsonl` holds exactly one `model_call` entry with usage and cost_usd; `run.json` cost_usd equals it.
4. `grep -rl "sk-" runs/b1check sim tests config` -> no output (the key leaked nowhere).
5. If Python 3.12 is installed (`py -3.12 --version`), run step 1 with it too; say if it is not installed.

## REPORT (<= 300 words)
- Files created, with line counts (`wc -l`).
- The done-check output: test count and result, the ping line (reply, tokens, cost), the grep result.
- The DeepSeek model ids `/models` returned and the prices you put in config, with the source URL.
- Every place you deviated from this brief or from contracts.md, and why.
- Anything in contracts.md you found ambiguous and how you resolved it.

# sim: the B3 day and night

Python 3.11/3.12, standard library only. The design source is
`design/contracts.md`; this package implements the B1, B2 and B3 rows of its
section 12. B3 adds the night: seed memories, the fragmenter with the verbatim
check, memory decay, recall, mood, relationships, the dream, the body, the
ticks, and the `fork` command.

## Tests

From the repository root:

```
py -3.11 -m unittest discover -s tests -v
```

The suite uses no network. The live backend is tested with an injected HTTP
opener; replay is tested with `socket.socket` patched to raise. The tests cover
I1, I2, I6, I10, I11, I14 and I15, plus decay, recall, the dream, the body,
salience, the fragmenter, forks, templates, slots, parsing, the referee,
effects, plan_day and day-0 state.

## Commands

```
py -3.11 -m sim new-run --runs-dir runs --seed 5eed0003 --budget 1 --run-id b3fake
py -3.11 -m sim run-day --run runs/b3fake --fork S --day 1 --fake
py -3.11 -m sim replay-day --run runs/b3fake --fork S --day 5
py -3.11 -m sim fork --run runs/b3fake --parent S --at-day 7 --child A --diet A
py -3.11 -m sim run-day --run runs/b3fake --fork A --day 8 --fake
py -3.11 -m sim replay-day --run runs/b3fake --fork A --day 8
py -3.11 -m sim ping --run runs/<run_id>
```

`new-run` copies `world_src/` and `config/default.json` into `runs/<id>/world/`,
writes the 28-day calendar, `run.json`, `forks/S/fork.json` and the day-0
snapshot `forks/S/day-00.state.json`. The day-0 state holds the fifteen seed
memories of seed sheet section 4.

`run-day` reads the previous snapshot, plans the day, runs the seven beats, runs
the night steps 1 to 8 of contracts 5, validates and writes
`day-NN.state.json` (step 9). `--fake` uses `model/fake_day.py`; without it the
live DeepSeek backend uses the run's budget. A `BudgetExceeded` leaves the day
snapshot unwritten.

`replay-day` rebuilds every request from the stored day log with
`ReplayBackend`, writes nothing to disk, compares the canonical bytes with the
stored snapshot and prints `OK`, or the first difference and exit code 1.
Fragments carry the log seq of the text they quote, so the in-memory replay log
mirrors the stored `model_call` entries as well.

`fork` copies the parent's day-`at-day` snapshot and hash byte for byte into
`forks/<child>/`, writes `fork.json` and adds the child to `run.json`. The child
starts at day `at-day + 1`; its fragment ids carry its own fork id. `run-day`
sets `/fork_id` with cause `dated:fork_start`.

`ping` makes one live DeepSeek call (purpose `ping`, call id
`S/00/ping/0/0`). The key is read from `DEEPSEEK_API_KEY`, falling back to the
`DEEPSEEK_API_KEY:` line under `refs:` in `~/.dsh/.credentials.yaml`. It is
never written to a log, blob or exception message.

## Where the contract lives

- Section 1 layout and 3.11 records: `core/run.py`; `cli/new_run.py`;
  forks: `core/forks.py`, `cli/fork.py`.
- Section 2.2 draws: `core/draws.py`; logged draws: `world/world.py` (`Draws`).
- Section 2.4 the day as a function, 2.6 versions: `day/runner.py`, `core/run.py`.
- Section 2.7 canonical form: `core/canon.py`.
- Section 3 records: `core/schema.py`; day-0 state and seed memories:
  `world/day0.py`, `world_src/seed_memories.json`.
- Section 3.13 log, state ops and causes: `core/log.py`, `core/ops.py`.
- Section 4.1 plan_day: `world/plan.py`; plan file written there.
- Section 4.2 beats: `day/beats.py`; 4.3 parsing and re-ask: `day/parse.py`;
  4.4 referee: `day/referee.py`; 4.5 free time and the room: `day/beats.py`
  (feeds are B5); 4.6 the four sources of ops: `day/effects.py`, `day/beats.py`.
- Section 5 the night, steps 1 to 8: `night/night.py`; fragments and the
  verbatim check: `night/fragments.py`; decay and the lingering clocks:
  `night/decay.py`; the dream: `night/dream.py`; the body: `night/body.py`;
  the others' advance (B4 hook): `night/others.py`.
- Section 6.1 rules and 6.2/6.4 slots: `day/templates.py`, `day/slots.py`,
  `day/stub_templates.py`. The stub templates carry every 6.4 slot plus the
  harness-side `fragmenter`, `dream.strip` and `dream.recombine`; B4 swaps in
  the compiled `world/prompts.json`.
- Section 6.3 recall: `night/recall.py`, called by `day/slots.py`
  (`recall_for_beat`, `render_recall`); the beats build each situation.
- Section 7.1 card and option effects: `day/effects.py`; 7.3 selection:
  `world/select.py`; 7.8 social cast and outcomes: `world/select.py`,
  `day/beats.py`, `config/default.json`; 7.9 letters: `day/beats.py`
  (delivery is B4); 7.10 feeds/lookups are B5. The decisions-5 P7 `social`
  effect is logged as deferred (B4 opens the scene); its `other.revealed`
  form sets `revealed_day`.
- Section 8.4 recall is B3 (see 6.3 above).
- Section 10 invariants: `tests/test_day_i1_i2_i6_i10.py`,
  `tests/test_i14.py`, `tests/test_night_decay.py`,
  `tests/test_night_fragments.py`, `tests/test_night_recall.py`,
  `tests/test_night_dream.py`, `tests/test_night_body.py`,
  `tests/test_fork.py`.
- Section 11 constants: `config/default.json` (the B3 additions under `night`);
  `core/config.py`.
- Fake model: `model/fake.py`, `model/fake_day.py`. The fake answers the
  fragmenter, the strip and the recombine too.

Only `model/deepseek.py` imports `urllib`; every other package is offline by
construction. Tests in `test_imports.py` enforce that boundary, including
`day`, `world` and every `night` module.

## B4 hooks left clean

- `night/others.py:advance_others` does nothing.
- `night/body.py:marek_home_tonight` returns False.
- `day/effects.py` logs the P7 `social` card effect as deferred.
- The real prompts, people files, letters and the day-20 fork pause are B4/B7.

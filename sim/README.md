# sim: the B2 day

Python 3.11/3.12, standard library only. The design source is
`design/contracts.md`; this package implements the B1 and B2 rows of its
section 12. B2 adds the day, the world loader, day-0 state, the stub templates
and the fake day model. The night is a stand-in (`night/stub.py`); B3 replaces
it.

## Tests

From the repository root:

```
py -3.11 -m unittest discover -s tests -v
```

The suite uses no network. The live backend is tested with an injected HTTP
opener; replay is tested with `socket.socket` patched to raise. The B2 tests
cover I1, I2, I6, I10 and I14, plus templates, slots, parsing, the referee,
effects, plan_day and day-0 state.

## Commands

```
py -3.11 -m sim new-run --runs-dir runs --seed 5eed0002 --budget 1 --run-id b2fake
py -3.11 -m sim run-day --run runs/b2fake --fork S --day 1 --fake
py -3.11 -m sim replay-day --run runs/b2fake --fork S --day 2
py -3.11 -m sim ping --run runs/<run_id>
```

`new-run` copies `world_src/` and `config/default.json` into `runs/<id>/world/`,
writes the 28-day calendar, `run.json`, `forks/S/fork.json` and the day-0
snapshot `forks/S/day-00.state.json`.

`run-day` reads the day-1 snapshot, plans the day, runs the seven beats, calls
the B2 night stub and writes `day-NN.state.json`. `--fake` uses
`model/fake_day.py`; without it the live DeepSeek backend uses the run's budget.
A `BudgetExceeded` leaves the day snapshot unwritten.

`replay-day` rebuilds every request from the stored day log with
`ReplayBackend`, writes nothing to the run, compares the canonical bytes with
the stored snapshot and prints `OK`, or the first difference and exit code 1.

`ping` makes one live DeepSeek call (purpose `ping`, call id
`S/00/ping/0/0`). The key is read from `DEEPSEEK_API_KEY`, falling back to the
`DEEPSEEK_API_KEY:` line under `refs:` in `~/.dsh/.credentials.yaml`. It is
never written to a log, blob or exception message.

## Where the contract lives

- Section 1 layout and 3.11 records: `core/run.py`; `cli/new_run.py`.
- Section 2.2 draws: `core/draws.py`; logged draws: `world/world.py` (`Draws`).
- Section 2.4 the day as a function, 2.6 versions: `day/runner.py`, `core/run.py`.
- Section 2.7 canonical form: `core/canon.py`.
- Section 3 records: `core/schema.py`; day-0 state: `world/day0.py`.
- Section 3.13 log, state ops and causes: `core/log.py`, `core/ops.py`.
- Section 4.1 plan_day: `world/plan.py`; plan file written there.
- Section 4.2 beats: `day/beats.py`; 4.3 parsing and re-ask: `day/parse.py`;
  4.4 referee: `day/referee.py`; 4.5 free time and the room: `day/beats.py`
  (feeds are B5); 4.6 the four sources of ops: `day/effects.py`, `day/beats.py`.
- Section 6.1 rules and 6.2/6.4 slots: `day/templates.py`, `day/slots.py`,
  `day/stub_templates.py`. The stub templates carry every 6.4 slot; B4 swaps in
  the compiled `world/prompts.json`.
- Section 7.1 card and option effects: `day/effects.py`; 7.3 selection:
  `world/select.py`; 7.8 social cast and outcomes: `world/select.py`,
  `day/beats.py`, `config/default.json`; 7.9 letters: `day/beats.py`
  (delivery is B4); 7.10 feeds/lookups are B5. The decisions-5 P7 `social`
  effect is logged as deferred (B4 opens the scene); its `other.revealed`
  form sets `revealed_day`.
- Section 8.4 recall is B3; `day/slots.py:recall_for_beat` returns nothing.
- Section 10 invariants: `tests/test_day_i1_i2_i6_i10.py`,
  `tests/test_i14.py`.
- Section 11 constants: `config/default.json`; `core/config.py`.
- Fake model: `model/fake.py`, `model/fake_day.py`. Night stand-in:
  `night/stub.py`.

Only `model/deepseek.py` imports `urllib`; every other package is offline by
construction. Tests in `test_imports.py` enforce that boundary, including
`day`, `world` and `night`.

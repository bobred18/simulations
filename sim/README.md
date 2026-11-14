# sim: the B1 skeleton

Python 3.11/3.12, standard library only. The design source is
`design/contracts.md`; this package implements the B1 row of its section 12.

## Tests

From the repository root:

```
py -3.11 -m unittest discover -s tests -v
```

The suite uses no network. The live backend is tested with an injected HTTP
opener; replay is tested with `socket.socket` patched to raise.

## Commands

```
py -3.11 -m sim new-run --runs-dir runs --seed 5eed0001 --budget 1
py -3.11 -m sim ping --run runs/<run_id>
```

`new-run` refuses an existing run directory, copies every file under
`world_src/` plus `config/default.json` into `runs/<id>/world/`, writes
`world/calendar.json`, `run.json` and `forks/S/fork.json`.

`ping` makes one live DeepSeek call (purpose `ping`, call id
`S/00/ping/0/0`). The key is read from `DEEPSEEK_API_KEY`, falling back to the
`DEEPSEEK_API_KEY:` line under `refs:` in `~/.dsh/.credentials.yaml`. It is
never written to a log, blob or exception message.

## Where the contract lives

- Section 1 layout and 3.11 records: `core/run.py`; `cli/new_run.py`.
- Section 2.2 draws: `core/draws.py`.
- Section 2.6 versions: `core/run.py` (`Versions`, `check_versions`).
- Section 2.7 canonical form: `core/canon.py`.
- Section 3 records: `core/schema.py`; `fixture_fork_state()` is the test state.
- Section 3.13 log and blobs: `core/log.py`, `core/blobs.py`.
- Model port, fake, replay, live adapter, meter: `model/`.
- Section 7.2 dated items and 7.7 weather: `core/calendar.py`.
- Section 11 config and prices: `config/default.json`; `core/config.py`.
- I4/I8/I17 tests: `tests/test_imports.py`, `test_draws.py`,
  `test_model_port.py`, `test_live_backend.py`, `test_budget_i17.py`.

Only `model/deepseek.py` imports `urllib`; every other package is offline by
construction. Tests in `test_imports.py` enforce that boundary.

# simulations

A research harness that simulates a life day by day — routine, mood, memory decay, dreams, other people, and constrained web lookups — to test whether long, specific lived context pushes an LLM further from its default answers than a one-shot prompt with the same token budget.

Python 3.11/3.12, standard library only (zero third-party dependencies).

## Core bet & design principles

- **Entropy comes from outside the model.** Left to invent events, models converge on the same clichés. Surprise comes from a curated event deck built from real small-town news, deterministic harness draws, separate NPC calls, real web excerpts, and human-written letters (`letters/`).
- **State lives in the harness.** Mood, body, energy, money, memory strength, relationships, and project progress are computed by deterministic code. The model reads their consequences; it does not write its own feelings into existence.
- **The person does not know they are an idea engine.** The simulated life has no deliverable. Sparks are harvested, filtered against a cold baseline, and passed through an external domain lens (starting with small-team game concepts) only afterwards.
- **A day is a pure function.** Given a saved snapshot, seed, and log, `replay-day` rebuilds every request offline and verifies the resulting state snapshot byte for byte (`sha256`).
- **Strict network boundary.** Only `sim/model/deepseek.py` (LLM API) and `sim/room/fetch.py` (GET-only, SSRF-hardened web fetcher with run-local caching) may touch the network. `tests/test_imports.py` enforces that `day`, `world`, `night`, and the rest of `room` remain offline by construction.

## First experiment: Dorota Gawlik in Sulmierz

All forks start from one hand-authored seed person so differences across outcomes can be traced to lived experience:

- **Seed person:** Dorota Gawlik, 48, a blunt driving instructor in the invented Polish town of Sulmierz who repairs sewing machines in her garage (`design/seed-person.md`). Placed deliberately far from the assistant default on Big Five aspects (low politeness, low compassion, high orderliness) so persona drift is measurable via automated canaries, voice counters, personality probes, and a 25-fact memory quiz.
- **World data (`world_src/`):** 1,005 event cards (`deck.jsonl`), 400 reading-shelf excerpts (`shelf.jsonl`), 600 radio items (`radio.jsonl`), 6 recurring NPCs with their own off-screen lives and secrets (`people/`), and two human-written letters (`letters/day-06.md`, `letters/day-20.md`) delivered identically across forks.
- **Counterfactual cycles:** A 28-day cycle runs a shared 7-day trunk (`S`), then splits into counterfactual event diets (`A`–`E`, plus twin `E2`) for days 8–28, followed by non-intrusive copy probes, lexical divergence measurements, idea harvesting, and a blind evaluation sheet against a cold baseline.

## Repository layout

```text
sim/
  core/       Canonical JSON, seeded draws, schema validation, append-only logs, snapshots, forks
  world/      Day-0 state, daily planner, event selection, constraints, town-fact store, projects
  day/        Daily beats (wake, routine, event, social, free time, letter, journal), parser, referee
  night/      Verbatim fragment extraction, Ebbinghaus decay, recall, mood, noun-stripped dreams, body
  room/       Librarian lookups, cached web fetch/extract, shelf, radio, habituation
  measure/    Canaries, voice drift, memory quiz, Big Five probe, cold reference, lexical distance
  ideas/      Harvester, collision pairs, banality filter, game lens, cold baseline, blind sheet
  cycle/      End-to-end 28-day cycle runner (shared week, parallel forks, probes, report)
  model/      DeepSeek API adapter, cost metering, deterministic fake, offline replay backend
  cli/        CLI entry points (`python -m sim <command>`)
world_src/    Frozen world inputs copied into each new run
config/       Default constants, diet weights, model pricing, and per-purpose call params
letters/      External letters injected on days 6 and 20
design/       Specification, contracts, world/character sheets, prompts, and run notes
tests/        78 unittest modules (all offline, no network calls)
```

## Quickstart

### Run offline with the deterministic fake backend

```bash
# Create a frozen run (copies world_src/, config/default.json, and letters/)
python -m sim new-run --runs-dir runs --seed 5eed0001 --budget 1 --run-id demo --letters-dir letters

# Simulate a day and verify byte-exact offline replay from the log
python -m sim run-day --run runs/demo --fork S --day 1 --fake
python -m sim replay-day --run runs/demo --fork S --day 1

# Fork from day 1 into a counterfactual diet and run the next day
python -m sim fork --run runs/demo --parent S --at-day 1 --child A --diet A
python -m sim run-day --run runs/demo --fork A --day 2 --fake
python -m sim replay-day --run runs/demo --fork A --day 2
```

To run a short multi-fork cycle offline:

```bash
python -m sim new-run --runs-dir runs --seed 5eed0002 --budget 1 --run-id cycle-demo --letters-dir letters
python -m sim cycle --run runs/cycle-demo --cycle 1 --split 2 --end 4 --fake
```

### Run live against DeepSeek

Set `DEEPSEEK_API_KEY` in your environment, check connectivity with `ping`, then omit `--fake`:

```bash
export DEEPSEEK_API_KEY="your-key"
python -m sim new-run --runs-dir runs --seed 5eed1001 --budget 5 --run-id live-1 --letters-dir letters
python -m sim ping --run runs/live-1
python -m sim run-day --run runs/live-1 --fork S --day 1
```

Every call is metered against `--budget`; exceeding the cap halts cleanly without writing a partial snapshot.

### Run tests

All tests run offline using `unittest`:

```bash
# Fast core subset
python -m unittest tests.test_imports tests.test_day0 tests.test_canon tests.test_letters tests.test_night_integration -v

# Full suite (78 test modules)
python -m unittest discover -s tests
```

## Design documents

- [`VISION.md`](VISION.md) — hypothesis, principles, and experiment structure
- [`design/contracts.md`](design/contracts.md) — state schemas, pure-function day/night contracts, and invariants
- [`design/seed-person.md`](design/seed-person.md) — Dorota Gawlik's sheet, dials, planted facts, and canaries
- [`design/town.md`](design/town.md) — Sulmierz, Mirogoszcz, calendar, and geography
- [`design/prompts.md`](design/prompts.md) — prompt templates and slot rules
- [`design/people.md`](design/people.md) — recurring NPCs, agendas, and hidden facts

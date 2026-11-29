# Session plan: from design to the first cycle

Written 2026-11-13 by Opus 5.5 at Jakub's request. It turns the role split (VISION section 18, changed the same day) into sessions that run in order.

## The split

| Who | Does | Why |
|---|---|---|
| **Fable 5.2, effort high** | Text the model reads: the prompts. It also reads the first three simulated days once. | Taste in that text decides whether the lives go bland. The work is short and bounded, so it costs few turns. |
| **Opus 5.5, effort xhigh** | The contracts file, and one review of the harness core. | A wrong invariant (replay, forking, seeds, the same town facts in every fork) breaks every phase after it. |
| **Opus 5.5, effort high** | Orchestration: the build briefs, the phase reviews, cost tracking, people files, digests, runs, reading results. | This work takes many turns of routine judgment. Fable would burn the quota here. |
| **dsh (DeepSeek V4.1 Flash, max effort)** | All the code, plus the bulk data: the event deck, the shelf and the radio feed. | Jakub's trial (VISION 18). |

**Who writes code.** Opus does not write the harness. It writes briefs, dsh writes the code, and Opus reviews it against the contracts. Opus edits code itself only when a fix is about 30 lines or one file, or when a brief would be as long as the code.

**How big the code is (an estimate, not measured).** About 4,000 to 7,000 lines of Python using only the standard library:
- core (state, day loop, model client, log, replay and fork): 1,500 to 2,500;
- night (memory, forgetting, recall, dream, mood): 600 to 1,000;
- world (events, town facts, the others): 700 to 1,000;
- room and librarian (fetcher, cache, habituation): 800 to 1,000;
- probes, measurements, harvester, filter, lens and reports: 1,000 to 1,500.

That is too much for one brief, so the build goes in seven dsh phases (session 5).

**Effort and model in each session.** You set them in the picker before you send the first message. A session cannot change its own effort.

**Fable sessions and your CLAUDE.md.** The model check stops any session that is not Opus. So each Fable starter prompt below begins with "Continue on Fable 5.2 for this task." That line is your permission in chat.

## The sessions, in order

Each session reads `PLAN.md` and `HANDOFF.md` first. Before it ends, it updates the status column below and writes `HANDOFF.md`: what it did, what is verified, what is open.

| # | Model, effort | Session | Needs | Status |
|---|---|---|---|---|
| 1 | Opus high | Decisions | — | done 2026-11-13 |
| 2 | Opus **xhigh** | Contracts | 1 | done 2026-11-13 |
| 3 | Fable high | Prompts | 2 | done 2026-11-13 |
| 4 | Opus high | The other people | 2 (runs in parallel with 3) | done 2026-11-14 |
| 5 | Opus high | Build orchestration (can split into 5a and 5b) | 2; 3 and 4 by build phase B4 | done 2026-11-14 (B1-B7) |
| 6 | Opus high | Phase 0 run | 5 | done 2026-11-16 (pack: design/phase0-pack.md) |
| 7 | Fable high | Read the three days | 6 | done 2026-11-16 (changes: design/prompts.md Part E.2; harness list for session 8: Part E.3) |
| 8 | Opus high | Revise and re-run | 7 | done 2026-11-16, with 8b fixes (`design/phase0-rerun.md`); Jakub decides whether phase 0 is done |
| 9 | Opus high | Phase 1 cycle | 8, your letters | done 2026-11-19 (run c1); waiting on the blind rating |
| 10 | Opus high | Results and the kill test | 9, your blind rating | not started |

### 1. Decisions (Opus high, short)

- Turn `design/town.md` into a one-page digest of the points that need your yes or no. Open question 8: the region, day 1, and the changed sample line.
- Put the other open questions in section 16 to you as choices with a recommendation: Q1 reading load, Q3 fork diets, Q5 the lens outside the life, Q6 web lookups, Q7 tension decay.
- Leave Q4 (distance measure) to session 2. Leave Q2 (the API route on the VPS) to session 5.
- Write your answers into VISION: the sections and the decision log.
- Run `git init` and make a first commit of the design files.

Starter prompt: `Session 1 of PLAN.md: decisions. Read PLAN.md, VISION.md and design/town.md.`

### 2. Contracts (Opus xhigh, no code)

Writes `design/contracts.md`, the hand-over in VISION 18. It holds:
- the steps of a day and of the night, as pure functions: inputs, outputs and the order of calls;
- the shape of every piece of state: the person, mood, body, memory fragment, relationship record, project, the others' state, event card, town-fact store, run, fork, seed and log entry;
- the invariants from VISION section 2, each with a test that proves it. For example: replaying a day from its log gives the same state byte for byte; a town fact is the same in every fork; the person's model holds no tool;
- the **context slots** each beat receives: the name, the source in state, and the word budget. The text inside them is session 3's job;
- the event selection rules and the fork diets (from session 1);
- the probes and the measurements, with Q4 answered: the divergence curve, habituation distance and the banality filter's distance;
- the build phases B1 to B7 below, with a done check for each;
- a context pack for session 3: the parts of VISION, the seed sheet and the town digest that Fable needs, and nothing more.

Starter prompt: `Session 2 of PLAN.md: contracts. Read PLAN.md, HANDOFF.md, VISION.md, design/seed-person.md, design/town.md.`

### 3. Prompts (Fable high)

Writes `design/prompts.md`. It contains every prompt the model reads, filled into the slots that session 2 defined:
- the beats of the day: wake, notebook, routine, event, social beat, free time, journal;
- the night: the dream steps and noun-stripping;
- the call that plays one of the others;
- the librarian's framing of "what you read";
- the harvester, the banality filter and the lens;
- the probe questionnaire and the memory quiz.

It reads only the context pack. One deliverable, then the session ends.

Starter prompt: `Continue on Fable 5.2 for this task. Session 3 of PLAN.md: prompts. Read PLAN.md, HANDOFF.md, design/contracts.md and the context pack it names. Write design/prompts.md and nothing else.`

### 4. The other people (Opus high, in parallel with 3)

- Writes the files for Marek, Weronika, Zbigniew, Bogusia, Rysiek and Teresa in the schema from session 2.
- Each file covers wants, an off-screen life, what they hide, their memory of Dorota, and how they talk.
- It also sets the mechanics of your letters: which days they arrive, and how the same letter reaches every fork.
- The risk to check: "everyone is nice". If one file reads flat, mark it for Fable in session 7 instead of polishing it here.

Starter prompt: `Session 4 of PLAN.md: the other people. Read PLAN.md, HANDOFF.md, design/contracts.md, design/seed-person.md section 8, design/town.md section 9.`

### 5. Build orchestration (Opus high; dsh writes the code)

For each phase, Opus writes a brief with the `deepseek` skill's contract, dsh builds, and Opus reviews against the contracts before the next phase starts.

| Phase | What dsh builds | Done check (details in the contracts) |
|---|---|---|
| B1 | Skeleton: the model client (DeepSeek), a fake model for tests, the log, seeds, state read and write, cost metering | Tests pass with the fake model; every call is logged with its cost |
| B2 | The day loop and the beats, with stub prompts | One fake day runs; replay from the log gives the same state |
| B3 | The night: fragments, forgetting, recall, mood, dream | Recall and decay tests; a fork splits cleanly from a saved day |
| **Core review** | Opus **xhigh**, run as a subagent from this session | Every invariant in the contracts holds in the code |
| B4 | World: the event engine, the town-fact store, the others' calls, letters | One fact asked in two forks gives one stored answer |
| B5 | The room: the librarian, the GET-only fetcher and its cache, habituation, radio and shelf | The fetcher refuses private addresses; a replay reads the cache and makes no network call |
| B6 | Probes and measurements: canary counts, memory quiz, questionnaire, divergence | Measured on a fixture journal with known numbers |
| B7 | Harvester, filter, lens, the baseline arm, the fork runner, the cycle report | A fake cycle of five forks over two days runs end to end |

- In parallel, dsh mines the event deck (about 1,000 cards, from real small-town news with names swapped), the shelf and the radio feed. Schema checks and counts prove the data. Opus reads samples.
- The real prompts from session 3 replace the stubs at B4. The people files from session 4 load at B4.
- The first runs are on the laptop. The route to the API on the VPS (Q2) is decided before session 9, not before.
- Compact at each phase boundary. If the session grows long, end it after the core review and start 5b for B4 to B7.
- Record the trial's numbers (VISION 18): findings per review, briefs sent twice, and the share of the Claude window used.

Starter prompt: `Session 5 of PLAN.md: build orchestration. Read PLAN.md, HANDOFF.md, design/contracts.md. Load the deepseek skill. Start with B1.`

### 6. Phase 0 run (Opus high)

- Run one person, one world, three days, with real DeepSeek calls.
- Check the cost against the estimate.
- Prepare an excerpt pack for Fable: the journals, the notebook, the social beats and the dreams. Add the canary counts and the places where text looks generic, and keep it short.
- You read the three days too.

Starter prompt: `Session 6 of PLAN.md: phase 0 run. Read PLAN.md, HANDOFF.md.`

### 7. Read the three days (Fable high)

Reads the excerpt pack and your notes. It marks where the days go bland and why, and writes the prompt changes into `design/prompts.md`. One session.

Starter prompt: `Continue on Fable 5.2 for this task. Session 7 of PLAN.md: read the three days. Read PLAN.md, HANDOFF.md, design/phase0-pack.md and design/phase0-days.md. Change only design/prompts.md, and list each change with its reason.`

### 8. Revise and re-run (Opus high)

Loads the revised prompts, re-runs the same three days with the same seeds, and compares the canary counts and the excerpts before and after. You decide whether phase 0 is done.

### 9. Phase 1 cycle (Opus high)

- You write letter 1 before the run. The run stops after day 7; you read her reply and write letter 2, the same text for every fork (decided 2026-11-14).
- The run is the shared week, then five forks and the twin fork E′ for three weeks, plus the baseline arm.
- Opus builds the blind sheet: shuffled, without labels.

### 10. Results and the kill test (Opus high)

Reads your blind ratings, the divergence curve and the persona-integrity scores, and applies the kill test in VISION 12. Ask Fable only if the result is unclear and the question is about the text.

## What only you do

- Session 1: answer the questions.
- Read the three days (session 6).
- Write the letters before session 9.
- Do the blind rating after session 9.

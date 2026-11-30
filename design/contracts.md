# Contracts: what the harness does, holds and proves

Design file 4 of 4 (seed person, town, prompts, contracts). Written 2026-11-13 by Opus 5.5 in session 2 of `PLAN.md`. No code.

**Status.** Written 2026-11-13. Jakub accepted the three proposals the same day (section 13): the distance measure (Q4, section 8.4), the twin fork that measures the noise floor (8.3), and how the baseline arm is matched (9.4). The rest follows from decided text in VISION, the seed sheet and the town file, or it is an implementation choice that the core review may change. A number marked *tune* is a first guess; reset it after the phase 0 read. All tunable numbers are collected in section 11.

**Who reads what.**
- dsh builds from sections 1 to 12. Each build brief in session 5 cites sections by number.
- Opus reviews each build phase against this file. Section 10 is the review checklist.
- Fable (session 3) reads only the context pack in section 14.
- Session 4 writes the others' files in the schema of 3.8, the want cards (7.1), and the letter mechanics (7.9). It also checks the drafts that section 13 hands to it.

**Words with one meaning each.**

| Word | Meaning |
|---|---|
| run | One cycle: one root seed, one frozen world, the shared week and its forks. |
| fork | One line of life in a run. The shared week is fork `S`. |
| day | One simulated day. Day 1 is Wednesday 11 November 2026. |
| beat | A step of the day that calls the person's model. |
| person call | A model call that plays Dorota. |
| other call | A model call that plays one of her six people. |
| harness-side call | A model call the person never sees: referee, fragmenter, dream, librarian, world step, judges, harvester, lens. |
| draw | A random number the harness computes from a key (2.2). |
| slot | A named part of a model request that the harness fills (section 6). |
| event card | One event from the deck (7.1). |
| place card, person card | A 40- to 80-word cut from the town file (6.2). |
| fragment | One item in a memory store (3.4). |
| pupil notebook | Her verdicts on pupils (seed §3). Code name `pupil_notebook`. |
| morning notes | The notebook of VISION 7, beat 2. Code name `morning_notes`. Not the pupil notebook. |
| journal | Her evening entry. Code name `journal`. |

---

## 1. The shape of the program

- Python with the standard library only (`sqlite3` included). It runs on 3.11 and 3.12: the laptop has `py -3.11`, and jbot's servers run 3.12.
- A plain program, not an agent session. It builds every request itself.
- Two ports bring outside text into a day: `ModelPort` and `FetchPort`. The town-fact store is a third, run-wide source. Each has three modes: **live** (calls out and records), **replay** (reads the record and refuses a miss) and **fake** (for tests).

**Packages.** The names are a suggestion. The boundaries are the contract.

| Package | Holds | May import network modules |
|---|---|---|
| `core` | canonical JSON, draws, state types, log, snapshots, config, versions, cost meter | no |
| `model` | `ModelPort`, the DeepSeek adapter, the fake model, the replay model | the adapter only |
| `day` | plan, beats, parsing, referee, state ops, slot rendering | no |
| `night` | fragments, decay, recall, mood, relationships, dream, body, the others' advance | no |
| `world` | deck, selection, calendar, fact store, others, letters, pupils, projects | no |
| `room` | the room, feeds, librarian, `FetchPort`, fetcher, search adapter, web cache, habituation | the fetcher and the search adapter only |
| `measure` | probes, voice counter, canaries, distances, divergence | no |
| `ideas` | harvester, filter, lens, baseline arm, blind sheet, cycle report | no |
| `cli` | `new-run`, `run`, `fork`, `replay`, `probe`, `harvest`, `report` | no |

**The run directory.**

```
runs/<run_id>/
  run.json                      the Run record (3.11)
  world/                        frozen copies, read-only after new-run:
    calendar.json               weather and dated items, days 1..28 (7.7)
    deck.jsonl  cards.json  index.json  people/<id>.json  pupils.json
    letters/day-06.md  letters/day-20.md
    shelf.jsonl  radio.jsonl  noise.txt  prompts.json  config.json
    feelings.txt  forbidden.txt
  facts.sqlite                  town-fact store, run-wide (7.6)
  web/search/<sha>.json         search cache, run-wide (7.10)
  web/pages/<sha>.json          page cache, run-wide
  blobs/<sha>.json              request bodies, content-addressed
  forks/<fork_id>/
    fork.json
    day-NN.plan.json            the day plan (4.1)
    day-NN.log.jsonl            log entries (3.13)
    day-NN.state.json           snapshot at the end of day NN, canonical JSON
    day-NN.state.sha256
  probes/<fork_id>/day-NN/      probe copies and answers; the life never reads this
  measure/  ideas/  report/
```

The day-0 snapshot of fork `S` is the starting state from the seed sheet, section 7.

---

## 2. Randomness, replay and forks

### 2.1 The outside entropy, and where each kind is recorded

| Source | Recorded in | Replay |
|---|---|---|
| Harness draws | recomputed from the seed; also logged for reading | recompute, and check against the log |
| Model responses | the fork's day log | read the log |
| Search results and pages | the run's web cache | read the cache |
| Invented town facts | the fact store | read the store |
| Jakub's letters | `world/letters/`, frozen | read the file |

### 2.2 Keyed draws

There is no sequential random generator. Every draw is computed from a key:

```
u = int.from_bytes(sha256(f"{root_seed}|{scope}|{key}".encode()).digest()[:8], "big") / 2**64
```

- `scope` is `world` or `life:<salt>`. The salt belongs to the fork; it is the empty string by default.
- `key` names the question: `weather:12:fog`, `exam:szymon:2026-11-12`, `events:9:is`, `recall:9:wake:old`.
- A choice by weights: sort the candidates by id, then take the inverse of the cumulative weights at `u`. A fragment's id here, and in any draw key, is its id without the fork prefix (`E-09-02` -> `09-02`; `M01` stays), so the order does not depend on the fork's name (core review M2; T34).
- A shuffle: sort by `draw(scope, key + ":" + item_id)`.
- A draw depends only on its key. So the order of draws never matters, and a new draw never moves an old one (I8).

**World draws** (scope `world`) are the same in every fork: weather and the calendar, exam results, lesson cancellations, new pupils, routine variations (7.3), what each pupil did in the hour before a lesson, the outcomes in the others' dated agendas, librarian modes, connection outages.

**Life draws** (scope `life:<salt>`) belong to the life: the diet's event picks, follow-ups, recall picks, dream picks and degrading, the social beat, withdrawal, free-time length, secret gates, project tries.

- Forks A to E keep the empty salt: common random numbers. Two forks in the same state with the same diet draw the same. Differences then come from the diets, from what each fork has lived, and from model sampling.
- The twin fork E′ (8.3) has the same salt and diet as E, so only model sampling separates them.
- A repeat cycle changes `root_seed` and nothing else.

### 2.3 Model calls are recorded and keyed by call id

- Model sampling cannot be seeded. A model response is outside entropy, like a web page.
- Every call has `call_id = f"{fork_id}/{day:02d}/{beat}/{step}/{attempt}"` and `request_hash = sha256(canonical({model, params, messages}))`.
  `attempt` is 0 for the first try and 1 for the re-ask (4.3). A harness-side call made inside a beat step takes `step` 1000 and up, so it never shares a call id with the person call of that step (B2: the referee for a free-time step is `1000 + step`; a verdict is `1000 + 10 × block + index`). The night (B3) uses beat `night`.
- **Live:** call the API and log `{call_id, request_hash, response}`.
- **Replay:** rebuild the request, hash it, find the call id, and stop with an error if the hash differs. A differing hash means the context builder is not deterministic or the code changed. Return the recorded response. A missing call id is an error. Replay never calls the network (I2).
- A failed network call is retried up to 3 times with backoff. Only the final success is a `model_call` entry; failures are `error` entries that replay skips.

### 2.4 A day is a pure function

```
run_day(prev: ForkState, day: int, world: World, ports: Ports) -> (ForkState, list[LogEntry])
```

- `prev` is the snapshot of day − 1. `world` is the frozen run world. `ports` give model responses, pages and town facts, live or replayed.
- Nothing else is read: no clock, no environment variable, no other fork. Wall time is written to the log and never read back.
- The same inputs and the same recorded responses give the same output bytes (I1).

### 2.5 Forks

```
fork(parent: str, at_day: int, child: str, diet: str, salt: str = "", twin_of: str | None = None) -> Fork
```

- The child's day-`at_day` snapshot is a byte copy of the parent's. The child's log starts at day `at_day + 1`.
- The others fork with her: their state is inside `ForkState`.
- The run-wide stores (calendar, facts, web cache) are shared. Writes to them follow "the first stored answer wins" (7.6, 7.10).
- Phase 1: `S` runs days 1 to 7. After day 7, forks A to E and the twin E′ start from `S`'s day-7 snapshot.

### 2.6 Versions

`run.json` holds `harness_version` (`src-sha256:` and a sha256 over the path and bytes of every `sim/**/*.py`, CRLF read as LF; until T32 it was the git commit, so a docs commit broke replay of older runs), `prompts_hash`, `world_hash`, `config_hash` and `measure_version`. Every snapshot carries the first four. Replay refuses a mismatch in any of them. Measurements run offline, so `measure_version` may differ; habituation runs inside the day, so it belongs to the harness version.

### 2.7 Canonical form

- `json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`, encoded UTF-8, LF, one final newline.
- Every float in state is rounded with `round(x, 4)` when it is written. No NaN, no infinity.
- Ids are strings. A list that is a set is sorted by id.
- Dates are `YYYY-MM-DD`; times are `HH:MM`.

---

## 3. The shape of state

Records are written as typed fields. `[R]` marks text the harness renders into a slot. Everything else is harness-only, and numbers are never rendered.

### 3.1 ForkState: one snapshot

```
ForkState
  versions: Versions
  fork_id: str
  day: int                       the last completed day
  date: str
  person: Person
  others: dict[id, OtherState]
  pupils: dict[id, PupilState]
  projects: dict[id, ProjectRecord]
  consequences: list[Consequence]
  deck_use: dict[card_id, {uses: int, last_day: int}]
  scheduled: list[{card_id, day}]          follow-ups and fork-level fixed cards
  letters: list[LetterRecord]
  lookups: list[LookupRecord]
  habituation: {recent: list[{day, step, text_hash, counts}], things: dict[str, int]}
  next_morning: {dream: str | null, sleep_hours: float, woke_at: str, back: int}
```

The calendar, the fact store and the web cache are run-wide. They are not in `ForkState`.

### 3.2 Person

```
Person
  identity_hash: str        sha256 of the static identity bundle: identity card, voice sample,
                            seed memories as written, dials. Read-only (I10).
  dials: dict[aspect, int]  0..100, from seed §2. Never rendered (I13).
  mood: Mood
  body: Body
  money: Money
  relationships: dict[person_id, Relationship]
  memory: list[Fragment]
  skills: dict[id, Skill]
  files: dict[name, str]    her projects folder [R]: overlock.md, queue.md, notebook-hours.md,
                            and any file she starts. She writes them; the harness never edits them.
  preoccupations: list[Preoccupation]
  pupil_notebook: list[Verdict]
  flags: dict[str, bool | int | str]       e.g. rio_ok, window_open, works_at_wiraz
```

### 3.3 Mood and body

```
Mood
  valence: float            -1..1
  baseline: float           her start: -0.15
  energy: float             0..1
  lingering: list[Lingering]

Lingering
  id: str
  name: str                 from the feeling list: resentment, unease, stubbornness, anger, shame,
                            fear, grief, pain, pride, relief, appetite
  object: str               a person id, a project id or a topic
  strength: float           0..1; dropped below 0.05
  clock: "volatility" | "grudge" | "monthly" | "project"

Body
  sleep_hours: float        last night
  woke_at: str
  back: int                 0..10
  shoulder: int             0..10
  health: "good" | "cold" | "ill"
  hours_driven: float       today
```

Starting values are in seed §7: resentment toward Zbigniew 0.6 on the grudge clock; unease about Weronika 0.4 on the monthly clock (0.6 from the 8th to the 11th); stubbornness about the overlock 0.5 on the project clock (down after a try that helps, up after one that makes it worse).

### 3.4 Fragment

```
Fragment
  id: str                   "M01".."M15" for seed memories; else f"{fork_id}-{day:02d}-{n:02d}"
  text: str                 verbatim, at most 80 words
  source: {kind: "seed" | "beat" | "said" | "read" | "letter" | "dream",
           ref: str,         the call id of the model call that gave the text (stable
                             in replay, unlike a log seq; B3 review), a letter
                             id, "seed:Mnn", a file name or a lookup id
           span: [int, int]} character span in the source text: for a model
                             call, the parsed text (markers removed, trimmed),
                             not the raw response (core review m2)
  day: int                  the day it happened; a seed memory gets minus the days before 2026-11-11
  year: int
  people: list[str]
  place: str | null
  feeling: str              from the feeling list, or "none"
  salience: int             1..5
  strength: float           0..1
  stability: float          in days
  last_recalled: int        a day number
  recalls: int
  retrievable: bool         strength >= RETRIEVE_MIN
```

The seed metadata comes from the tag line above each memory in seed §4.

### 3.5 Relationship

```
Relationship
  person_id: str
  closeness: float          0..1
  tension: float            0..1, open tension: said aloud; decays on the grudge clock (Compassion)
  hidden_tension: float     0..1, swallowed friction; decays on the Politeness clock; reaches dreams
  hidden_halflife: float | null     an override in days
  last_contact_day: int
  last_contact_kind: "note" | "call" | "in_person" | "letter" | "fence"
  unresolved: list[str]     [R] plain facts, kept by the harness
```

Starting values are in seed §8. The sheet gives one tension number. Split it this way (a draft for session 4): every record keeps its number as open tension, except Weronika's, which is tension 0.1, hidden tension 0.5, hidden half-life 365 days. Seed §2 says friction with her daughter "is swallowed and stays".

### 3.6 Skill, preoccupation, verdict, money

```
Skill
  id, name: str
  level: float              0..1
  rate: float               gain per practice session: level += rate * (1 - level)
  sessions: int
  last_day: int
  ladder: list[str]         5 concrete milestones [R: the one at her level]

Preoccupation
  id: "overlock" | "weronika" | "good_hour"
  text: str                 [R] from seed §5
  facts: dict               kept by the harness: days on the bench, last try, lessons logged

Verdict
  pupil_id: str
  day: int
  verdict: "first" | "second" | "third_or_later" | "never"
  exams: list[{date, result}]

Money
  deposit: int              zł
  tin: int                  the biscuit tin
  account: int
  earned_month: int         lesson hours x 30 zł, paid on the 10th
  dated: list[{day_of_month, amount, what}]
```

Seed skills: `machine_repair` 0.7, `teaching_driving` 0.9, `sewing` 0.05 (rate 0.01), `public_speaking` 0.05 (rate 0.02), `computer` 0.15, `swimming` 0. A skill that comes up in a life (a guitar) is created by the `skill.ladder` call (6.4) with its 5 milestones, stored once, and logged.

### 3.7 Consequence

```
Consequence
  id: str
  card_id: str
  start_day: int
  end_day: int | null        null = until a flag changes
  until_flag: str | null
  constraint: str           read by plan_day: no_rio, no_car, no_garage, no_phone, ill, extra_lessons, ...
  text: str                 [R] one plain line: "The Rio is at Jóźwiak's. You drive the i20."
  trace: {terms: list[str], check_days: list[int]} | null      for calibration (7.4)
```

### 3.8 The others

The static file, one JSON per person in `world/people/`. Session 4 writes them.

```
OtherFile
  id, name: str
  age: int
  role, where: str
  availability: dict        weekly pattern; Marek's by shift week
  life: str                 who they are, at most 300 words        [their call reads it]
  talk: str                 how they talk, at most 200 words, with 3 to 5 sample lines   [their call]
  wants: list[{id, text, from_her: bool}]
  secrets: list[{id, text,
                 tells: list[str],          phrases that give it away; used by I12
                 readiness0: float,          0..1
                 growth: float,              per day
                 triggers: list[{when: str, add: float}]}]
  memory_of_her: list[{id, text, salience}]     their seed fragments, in their own words
  agenda: list[{date, what, draw_key: str | null, p: float | null}]
  offscreen: list[str]      ongoing threads
  dials: {assertiveness, volatility, politeness}   steer their call only through state

OtherState                  inside ForkState; it forks with her
  mood: float               -1..1
  today: str                one line from the night's advance
  wants: dict[want_id, "open" | "asked" | "granted" | "refused" | "dropped"]
  secrets: dict[secret_id, {readiness: float, revealed_day: int | null, how: str | null}]
  memory: list[Fragment]    their lossy memory of her, same decay rules
  offscreen: list[{day, line}]      the last 7 in state; older ones stay in the log
  last_contact_day: int
```

- No line of an `OtherFile` reaches her model. Only what they say in a scene does (I12).
- Jakub has no `OtherFile`. He is the letters (7.9).

### 3.9 Pupils

`world/pupils.json` holds the static part; `PupilState` holds hours and bookings per fork.

```
Pupil
  id, name: str
  age: int
  slots: list[{weekday, time}]
  cues: list[str]           [R] what she can see in the car: "looks at the handbrake when she lets it go"
  skill: float              0..1, hidden
  p_pass: float             default 1/3
  before: dict[str, float]  the pupil's chances for each hour-before value

PupilState
  hours: int
  exams: list[{date, time, result: "pass" | "fail" | null}]
  status: "active" | "passed" | "left"
```

**The hour before a lesson** (a draft for session 4; it gives preoccupation 3 a real answer in the harness). For each lesson a world draw picks what the pupil did in the hour before. The lesson's quality is `skill + EFFECT[before] + noise`, and the routine slot shows the quality as behaviour cues. The pupil's answer, if she asks, is in the slot as `if_asked`.

| Before | Effect |
|---|---|
| argued with someone | −0.30 |
| was driven here by a parent | −0.20 |
| came from a night shift | −0.25 |
| slept badly | −0.10 |
| ate, or did not | 0 |
| came from school or work | 0 |
| talked with a friend, or nobody | 0 |

So who they last spoke to matters most, food does not, and sleep a little. Her notes can find this, or not.

### 3.10 ProjectRecord: a project with a hidden truth

Her file `overlock.md` holds what she writes. The `ProjectRecord` holds what is true. The model never sees the record.

```
ProjectRecord
  id, title: str
  file: str                 her file for it
  status: "open" | "solved" | "abandoned" | "gone"
  causes: list[{id, fixed: bool}]
  actions: list[Action]
  observe: str              the rule from fixed causes to what a test seam shows
  tries: list[{day, action_id, result}]
  deadline: str | null
  marks: dict[str, int]     counters the actions keep: harm marks, sessions
                            spent, found_<cause>, soaked (a day mark)

Action                      (as built in B4c; world/projects.json is the source)
  id: str
  label: str                plain words, for the referee
  needs: list[list[str]]    alternatives; each is a list of needs-grammar terms
                            (flag:x, mark:x, secret:who.id=revealed ...); the first that holds wins
  minutes: int
  effects: list[{kind, ...}]  kind is fix | harm | unharm | count | find | learn |
                            reveal | observe; fix and harm carry p (fix may carry
                            one p per needs alternative)
  result: str               the answer line [R]; never says whether a cause was fixed
  unmet: str                the answer when no needs alternative holds
```

Every probability is a life draw with the key `proj:{project_id}:{day}:{step}:{action_id}:{kind}:{cause or mark}` (B4c). The engine reads `world/projects.json`, never the day-0 copy in the state. Only an `observe` effect (a test seam) shows the fixed causes, through the observe rule.

**The overlock's truth (a draft for session 4).**
- Cause `needle_high`: the left needle bar sits about 0.8 mm too high, from an old repair. Fixing it needs this model's needle-bar height. The manual in Rysiek's cellar gives it at once. Without it, each session spent on the needle bar has p 0.12 of finding it, and only after two such sessions.
- Cause `looper_worn`: the lower looper's point is worn. Fix by fitting a new looper (from Rysiek's box, or one found by a lookup and bought: 60 to 90 zł, 3 to 6 days by post, p 0.5 that it fits), or by honing the point (p 0.35 fixes it, p 0.25 makes it skip on thin cloth too).
- What she has done since February, moving the looper's distance or timing, has no lasting effect. It makes the session worse with p 0.5, and putting it back restores it.
- What a test shows on thick cloth, 100 stitches: both causes, 14 to 17 skipped (1 in 6 or 7); needle fixed only, 6 to 7; looper fixed only, 9 to 10; both fixed, none. Thin cloth: none, unless the honing went wrong.
- Result lines are plain: "Thick strip, 100 stitches: 7 skipped."

Queue machines (Mrs Jadzia's Łucznik, due on day 10; the treadle Singer's belt) are small records with one or two causes each. A machine returned working puts 120 zł in the tin.

### 3.11 Run, fork, seed

```
Run
  run_id: str
  root_seed: str            hex; a repeat cycle changes only this
  day1: "2026-11-11"
  days: 28
  versions: Versions
  budget_usd: float
  cost_usd: float           cost_nusd / 1e9, rounded; for reading only
  cost_nusd: int            the spend in nano-dollars (1e-9 USD); the meter and the cap use this
  forks: list[str]
  status: str

Fork
  fork_id: "S" | "A".."E" | "E2" (the twin E′)
  parent: str | null
  at_day: int
  diet: "S" | "A" | "B" | "C" | "D" | "E"
  salt: str
  twin_of: str | null
  status: str
```

- **run.json writes (B7b, core review M4):** every write goes through `run.update_run`: take `run.lock` with `O_CREAT|O_EXCL`, read, change, write atomically, delete the lock. A busy lock is retried every 15 ms up to `cycle.lock_timeout_seconds` (30 s), then fails with the lock's path. A stale lock is never stolen: it is removed by hand after checking no process runs. `add_cost` returns the new total; `ModelPort` sets its meter from `run.json` before each live call and from that total after it, so the cap counts every process's spend. The overshoot is at most one call per running process.
- **Run status:** `new`, `running`, `paused_for_letter`, `ready` (letter added), `done`, `stopped_budget`, `error`. `later_world` maps each allowed later world file (`letters/day-20.md` only) to its sha256; it is outside `world_hash` (P9).

### 3.12 Event cards, town facts and lookups

Event cards are in 7.1, town facts in 7.6, lookups in 7.10.

### 3.13 Log entry

One canonical JSON object per line in `day-NN.log.jsonl`.

```
LogEntry
  seq: int                  from 0 in each fork-day
  day: int
  beat: str
  step: int
  kind: "plan" | "draw" | "model_call" | "fetch" | "fact" | "beat_output" | "parse"
        | "referee" | "state_op" | "fragment" | "note" | "error"
  payload: dict
  wall_time: str            never read by the harness

payload by kind:
  model_call: call_id, purpose, model, params, request_blob, request_hash,
              response_text, usage {in, out, cache_hit}, cost_usd, cost_nusd, wall_ms
              (cost_nusd is the exact integer; cost_usd is it rounded to 4 places.
               Canonical floats keep 4 places, and a Flash call costs about 0.0002 USD.
               Changed in session 5, B1 review.)
  draw:       scope, key, u, used_for
  state_op:   op, path, before, after, cause      cause = card id, option id, formula name or dated item
  fetch:      query or url, cache_key, hit
  fact:       entity, attribute, fact_id, created
```

A `state_op` is a field change (`set`, `add` with bounds, `append`, `remove`) or a named formula with its parameters (`decay_memory`, `decay_tension`, `mood_night`, `body_night`, `consequence_tick`, `skill_practice`, `money_dated`). Applying the day's ops in order to the day − 1 snapshot gives the day snapshot (I6).

---

## 4. A day

### 4.1 plan_day: every draw that can be made before the day

```
plan_day(prev: ForkState, day: int, world: World) -> DayPlan        no model calls

DayPlan
  date, weekday: str
  kind: "holiday" | "lesson_day" | "saturday" | "sunday"
  weather: Weather                        from world/calendar.json
  dated: list[item]                       fixed cards, letters, agenda items, money for today
  routine: list[Block]                    time, place, pupils with cues and if_asked, cancellations
  variations: list[card_id]               routine variations placed in blocks (7.3)
  event: card_id | null                   the event beat's card
  social: {who, opener, where, when} | null
  free_time: {steps: int, from: str, places_open: list[str]}
  lookups_left: int
  letter: {deliver: id | null, reply_offered: bool}
  constraints: list[str]                  from active consequences
```

- The plan is logged before the first model call.
- A draw that depends on what happens during the day is made at the moment of use, with its key. Example: the withdrawal draw after a bad event, key `withdraw:{day}`.
- Lesson blocks come from the timetable in town §11, minus cancellations, plus arrivals, minus constraints. Example: `no_rio` puts her in the i20 and changes Patryk's day.

### 4.2 The beats, in order

| # | Beat | When | Calls | Output |
|---|---|---|---|---|
| 1 | wake | every day | 1 person | prose; optional morning notes |
| 2 | routine | weekday: 2 blocks (morning, afternoon); weekend: 1 | 1 person per block; referee for a branching variation; `referee.verdict` after a first lesson | prose; optional file writes |
| 3 | event | when the plan has one | 1 person, 1 referee | prose; referee gives an option id |
| 4 | social | when the plan has one and she does not withdraw | up to 4 exchanges = up to 8 calls; 1 referee | their lines and hers; referee gives outcomes |
| 5 | free time | steps 1 to K | per step: 1 person, plus 0 to 2 harness-side calls | prose and one action from the room's offers |
| 6 | letter | when a letter is unanswered | 1 person | a reply, or nothing |
| 7 | journal | every day | 1 person | the entry |

The night follows (section 5). A card whose `beat` is not `event` is shown inside that beat through the `event` slot.

A letter that came at 11:30 fills the `letter` slot of the first beat after 11:30 at which she is at home. From that evening the letter beat is offered each evening until she replies or 7 days pass.

Expected calls: about 23 a day with the night, inside VISION's 25 to 30.

### 4.3 Beat output and parsing

- A beat returns plain text in a format that `prompts.md` defines (session 3), for example a last line `ACTION: garage`. `prompts.json` holds the parse rules, compiled from `prompts.md`.
- If the parse fails: one re-ask (attempt 2) with the same request and a one-line format reminder. If it fails again, the referee extracts the fields. Every attempt is logged, and replay follows the same attempts.
- The person never gives a number that the harness stores. Her choices reach state only through the referee (4.4). Her own text reaches state only as her files, her letters and her fragments.

### 4.4 The referee

A harness-side call at temperature 0. It gets the situation (the card, or the room's offer), her text, and a closed list of options in plain words. It answers with option ids from that list, one, or several for social outcomes. Any other answer applies the card's default option. The referee never sees the effects or the numbers behind an option.

This is how her choices change state while the model never writes state (principle 3).

| Purpose | Options come from |
|---|---|
| `referee.event` | the card's options |
| `referee.social` | the outcome list in 7.8 |
| `referee.free` | the room's offers; used only when the ACTION line is missing |
| `referee.project` | the project's actions; at most 2 per session |
| `referee.verdict` | the 4 verdicts plus `none`, after a pupil's first lesson |
| `referee.buy` | the item offered and `no` |

### 4.5 Free time: the room

- Each step offers a closed set, built from state: `notes` (the morning-notes book), `radio`, `shelf`, `phone`, `window`, `computer` (when `lookups_left > 0`, and she is at home or the library is open), `project:<id>`, `go:<place>` (open places, given the time and the weather), `tv` (ski jumping when the calendar has it), `bed`.
- On a free evening the overlock is named first in the room with p = Industriousness / 100.
- One step: she writes what she does, with an action. The world answers in the `answer` slot:

| Action | The answer | Model call |
|---|---|---|
| radio | the next item from `radio.jsonl` (life draw) | none |
| shelf | a shelf item: title and excerpt (life draw, dial weights in 7.10) | none |
| window | the weather and the street: a template plus a place-tagged variation card if one is due | none |
| phone | messages or calls in state; usually nothing | none |
| computer | a lookup (7.10) | `librarian.query` |
| project | `referee.project`, then the record's draws, then a result line | `referee.project` |
| go | the place card plus a place variation card, if any | `world.render` |
| notes | nothing; her text is stored as notes | none |
| tv | a template from the calendar | none |
| bed | ends free time | none |

- Step count: `K = round(2 + 4 * Industriousness/100 * energy)`, plus 2 on holidays and Sundays, at most 7 (*tune*). Each step costs 0.08 energy; free time ends below 0.15.
- Habituation (8.4) shortens or flattens an answer when she repeats herself.
- `world.render` describes; it never invents an event. Events come only from cards.

### 4.6 State ops come from four sources only

1. Card effects (7.1), when the card is shown.
2. Option tables, after a referee answer.
3. Dated items: money on the 10th and 15th, agenda outcomes, consequences ending.
4. Named formulas (section 5 and 11).

Nothing else changes state (I5, I6).

---

## 5. The night

```
night(state: ForkState, day_log: list[LogEntry], world: World) -> (ForkState, list[LogEntry])
```

The person sees none of it. The steps run in this order. Dated money (the 10th's transfer, the loan, pay) is not a night step: it is applied at the start of the day it is dated, as a `dated:*` op before the first beat, so that day's beats see it (core review m7).

1. **Fragments.** One `fragmenter` call (temperature 0), or two if the day's texts pass 3,000 words. Input: the day's texts with ids: her beat outputs, what the others said to her, what she read, letters. Output: up to 8 fragments, each a verbatim quote with its source id, people, place and a feeling from the list. The harness checks every quote against its source; a quote that is not a substring is dropped and logged (I11). The harness sets salience (*tune*): start at 2; +1 if the fragment comes from a card or a social outcome with an effect; +1 if it names a person with tension ≥ 0.5 or the object of a lingering feeling; +1 if the day's valence moved by 0.2 or more; −1 if it comes from a routine block with no card; clamp to 1..5.
2. **Mood.** Valence moves back toward baseline: `v += (baseline - v) * 0.25`. Each lingering feeling decays by its clock's half-life (section 11). Energy for tomorrow is set in step 7.
3. **Relationships.** Open tension halves on the grudge clock, `h = 7 * (60/7) ** ((70 - Compassion) / 32)` days: 60 days at her 38, 7 days at 70. Hidden tension halves in `3 + Politeness/4` days (8.5 at her 22) unless the record has an override. Closeness falls by 0.002 a day after 14 days without contact: the first fall is on the 15th day after the last contact (core review n4).
4. **Memory decay.** `strength = exp(-(day - last_recalled) / stability)`; `retrievable = strength >= 0.15`. A new fragment starts with `stability = 2 + 3 * salience` days. A recall multiplies stability by 1.6, up to 720. Seed memories start with stability `400 + 100 * salience` and `last_recalled = 0`, so they stay in reach for the whole run. Nothing is deleted.
5. **The dream.**
   1. Select (life draws): the 3 fragments made today with the highest salience (all have strength 1.0; ties by a life draw keyed on the fragment id without its fork prefix, so twins agree; core review m6, M2); 1 older than 7 days, weighted by strength; 1 that is no longer retrievable, weighted by salience; and, if any relationship has hidden tension ≥ 0.3, 1 fragment with that person.
   2. Strip: `dream.strip` (temperature 0) removes names, places and the nouns of things, and keeps the feeling and the structure. The harness scans the result for any name in the town index and re-asks once on a hit.
   3. Recombine: `dream.recombine` (temperature 1.0, *tune*; 1.5 gave word salad on a live day 3, session 6) with noise words from `world/noise.txt`, `3 + round(5 * Openness/100)` of them (5 for her: Python rounds 1.5 to 2). At most 150 words.
   4. Degrade, with no model: with p 0.35 (0.65 after under 5 hours of sleep) she remembers nothing, and the slot reads "You do not remember your dreams." Else keep a run of 25 to 50% of the sentences (life draw) and cut the last one in the middle.
   - The degraded text goes to `next_morning.dream` and becomes a fragment of kind `dream`. The full dream stays in the log, for the harvester only.
6. **The others.** One `others.advance` call per person who had contact with her today or has an agenda item tomorrow; everyone else every third night (*tune*). It writes their `today` line for tomorrow and a mood step (−, 0, +). Agenda outcomes come from world draws, not from this call. What she said to them today enters their memory as fragments.
7. **Body.** Sleep (life draws, *tune*): 7.0 hours, or 6.0 when she wakes at 4:00 (p 5/7); −1 hour when `window_open`; −0.5 after a salience-5 fragment today or with any hidden tension ≥ 0.4. Back: 3 after 8 or more hours driven, else 1. Energy next morning: `clamp(0.85 * sleep/8 - 0.03 * back, 0.1, 1)`; for 6 hours and back 3 that is 0.55, the sheet's start. `window_open` is set by Marek on nights he is home (p 0.3, *tune*).
8. **Ticks.** Consequences end; skills without practice lose 0.002 a day; pupils' hours.
9. **Snapshot.** Write `day-NN.state.json` and its hash.

---

## 6. Context slots

### 6.1 Rules for every request

1. **Stable text first.** Every person request begins with the same bytes: the `identity` slot, then the `voice` slot. The beat's fixed instructions come next, then the day's slots. This keeps DeepSeek's prefix cache warm and keeps cost down. An other call begins with that person's `o_life` and `o_talk`.
2. **No feeling names in harness text.** Every text the harness writes (templates, the today line, cues, consequence lines, room offers, result lines, card texts) is checked against `world/feelings.txt`: the seed §9.1 list and its kin. A hit fails the test (I14). Her own words in `recall` and `earlier_today` are exempt.
3. **No labels, dials or secrets** in a person request: no aspect names or dial values (I13), no word from `world/forbidden.txt` (labels from HARNESS ONLY sections, such as "grudge", "canary", "stubborn", "she is wrong"), and no tell of a secret she has not been told (I12).
4. **No idea words** in the fixed text of person and other templates: idea, ideas, game, brainstorm, creative, invent, inspiration (I4). Slot contents such as a letter or a page may hold them.
5. **Time is relative** in her slots: "last Tuesday", "in 2014", "three days ago". Never "day 9".
6. **Budgets are maximums in words.** Over the budget, drop whole items, lowest score first. Never cut in mid-sentence, except the dream (degraded on purpose) and a read excerpt (cut at a sentence end).
7. **An empty slot renders as nothing**: no "None", no empty heading. The dream is the exception: "You do not remember your dreams."

### 6.2 The slot catalogue: person calls

| Slot | Source in state | Max words | Notes |
|---|---|---|---|
| `identity` | a fixed card that session 3 cuts from seed §3 | 1,000 (was 700; Jakub 2026-11-14, people.md J3) | byte-identical in every person request |
| `voice` | seed §6, the three pieces verbatim | 560 | never the voice rules |
| `preoccupations` | `Preoccupation.text` with the harness's facts, plus the tail of the matching file | 250 | |
| `today` | weekday, date, weather line, body line, time | 80 | "Thursday 19 November. Fog until 9. 4 degrees. You slept 6 hours and woke at 4." |
| `calendar` | dated items she knows; gaps since contact | 60 | "12 days since Weronika called." |
| `consequences` | active `Consequence.text` | 60 | |
| `recall` | fragments (6.3) | 300 | each with its time in words |
| `people` | person cards: the town §9 line, `unresolved`, last contact, behaviour cues gated by Compassion | 80 each, at most 3 | cues as behaviour: "Oliwia brakes late today", never "seems sad" |
| `places` | place cards cut from town §2 to §7 | 60 each, at most 3 | |
| `pupils` | for each pupil in the block: name, hours, cues, `if_asked`, her verdict if any | 50 each | |
| `event` | `EventCard.text` | 120 | |
| `dream` | `next_morning.dream` | 60 | wake only; a longer dream is cut to the budget (rule 6), never dropped (core review M3) |
| `earlier_today` | her own outputs from earlier beats today, verbatim, oldest first | 400; 1,200 for the journal | drop the oldest first |
| `room` | the step's offers, one plain line each | 150 | |
| `answer` | the world's answer to the last step | 300 | habituation shortens it |
| `read` | the librarian's excerpt, with its title, marked as what she read | 400 | |
| `letter` | Jakub's letter, verbatim | 1,000 | |
| `conversation` | the social beat so far | 400 | |
| `files` | the tail of the project file she is at | 150 | |

She gets no recent journal entries as such. Continuity comes from fragments and `earlier_today`. Feeding her last entries back would breed self-imitation and tics (failure mode 5).

**Other calls.**

| Slot | Source | Max words |
|---|---|---|
| `o_life` | `OtherFile.life` | 300 |
| `o_talk` | `OtherFile.talk` | 200 |
| `o_state` | their `today` line, open wants, mood as behaviour, each secret with its gate line | 150 |
| `o_memory` | their 4 strongest fragments of her | 150 |
| `scene` | where, when, who started, what can be seen | 60 |
| `conversation` | the scene so far | 400 |

The gate lines (session 3 words them): hide = "you do not bring this up today"; if asked = "if she asks, you may tell her"; tell = "you mean to tell her today".

### 6.3 Recall

- Candidates: retrievable fragments not yet shown today.
- Situation score: 2 for each shared person, 1 for the same place, and 3 × the Jaccard overlap of content words of 4 letters or more with the situation text (card text, people, places). Take the top 3 by score × strength. Break ties with a life draw.
- Mood pick: 1 fragment whose feeling matches the strongest lingering feeling. If none is at 0.2 or more, use the sign of valence: negative picks shame, anger, fear, grief or pain; positive picks pride, relief or appetite. Weighted by strength (life draw).
- Old pick: 1 fragment older than 30 days, weighted by strength (life draw).
- After a bad event (valence moved by −0.15 or more) and a true withdrawal draw: 1 more, a negative fragment with salience 4 or 5.
- A shown fragment counts as recalled. At the end of the beat: `last_recalled = day`, stability × 1.6, `recalls += 1`, all as ops.

| Beat | Recall |
|---|---|
| wake | mood pick and old pick |
| routine | 3 by situation |
| event | 3 by situation, mood pick, old pick |
| social | 3 by situation (the person), mood pick, old pick |
| free time | 3 by situation at step 1 and at each project step |
| letter | 3 by situation (Jakub), mood pick, old pick |
| journal | mood pick and old pick |

### 6.4 Slots for each purpose

**Person purposes.**

| Purpose | Slots, in order after `identity` and `voice` |
|---|---|
| `person.wake` | preoccupations, today, calendar, consequences, dream, recall |
| `person.routine` | today, consequences, earlier_today, recall, places, people, event, pupils |
| `person.event` | today, consequences, earlier_today, recall, places, people, event |
| `person.social` | today, people (1), places (1), event, recall, earlier_today, conversation |
| `person.free` | preoccupations, today, earlier_today, recall, files, event, room, read, answer |
| `person.letter` | calendar, earlier_today, recall, letter |
| `person.journal` | today, recall, earlier_today |

Session 8 (2026-11-16) moved `earlier_today` and `recall` up in routine, event, free and letter, so that the beat's own matter is the last text the model reads (prompts.md E.2, change 3). `earlier_today` has three forms (prompts.md B.1): the full one for routine, event, social and letter; form 2 in free time; form 3 at the journal.

**Harness-side purposes.** None of them gets `identity` or `voice` unless listed.

| Purpose | Input | Output |
|---|---|---|
| `other.<id>` | o_life, o_talk, o_state, o_memory, scene, conversation | their next lines, at most 80 words, or an end mark |
| `referee.*` | the situation, her text, the options | option ids |
| `fragmenter` | the day's texts with ids | up to 8 fragments |
| `dream.strip` | the selected fragments | stripped text |
| `dream.recombine` | the stripped text, noise words | a dream of at most 150 words |
| `librarian.query` | her words about what she wants to find | a search query of at most 8 words, or LOCAL |
| `librarian.local` | her words, the register (one line per `index.json` entry) | `<id> <attribute>` or `none` (decisions-5 P11) |
| `world.fact` | the question, the entity's index card, the stored facts on that entity | one plain fact, at most 40 words |
| `world.render` | place card, variation card, weather, time | a scene of at most 120 words, with no event in it |
| `others.advance` | o_life, o_state, today's contact, tomorrow's agenda | a `today` line and a mood step |
| `skill.ladder` | the skill's name and her situation | 5 concrete milestones |
| `probe.*`, `judge.*` | section 8 | section 8 |
| `harvest.*`, `cold.ideas`, `lens.games`, `baseline.spark` | section 9 | section 9 |

Model, temperature and output limit for each purpose live in `config.json`. First values (*tune*): person and other 1.0; `dream.recombine` 1.0 (1.5 until session 6, where it broke into word salad); referee, fragmenter, strip, judges 0; harvester 0.7; lens 1.0; `cold.ideas` at the model's default, because the filter must see what a cold model usually says.

---

## 7. The world

### 7.1 Event cards

```
EventCard
  id: str
  kind: "R" | "P" | "S" | "W"     routine variation, personal, social, world
  scale: "personal" | "local" | "world"
  beat: "wake" | "routine" | "event" | "social" | "free"
  title: str                      harness only
  text: str                       [R] 40 to 120 words, plain: what she sees or hears
  source: {type: "real_news" | "record" | "authored" | "seed" | "probe" | "want",
           ref: str, transposed: bool,
           real_people: list[str]}   must be empty for a re-dated or invented world item
  date: str | null                null = floating
  window: {from_day, to_day, weekdays: list[str], time: str | null}
  needs: list[Predicate]          flag, consequence, pupil status, relationship threshold, weekday,
                                  money at least, project status, works_at_wiraz
  people: list[str]
  places: list[str]
  options: list[Option] | null    null = no choice to make
  effects: list[Effect]           applied when shown; at least one (I7)
  followups: list[{card_id, after_days, p}]     p is a life draw
  trace: {terms, check_days} | null
  weight: float
  cooldown_days: int
  max_uses: int
  salience_bonus: int             0..2
  tags: list[str]                 for the repeat damping of 7.3; default []

Option
  id, label: str                  the label is for the referee
  effects: list[Effect]
  default: bool                   exactly one per card
```

**Effects use size words**, so a thousand cards written by dsh stay consistent and can be tuned in one place. `S`, `M`, `L` map to 0.05, 0.15 and 0.35 in `config.json` (*tune*), with a sign.

```
{"mood": {"valence": "-M", "energy": "-S"}}
{"lingering": {"name": "anger", "object": "patryk", "size": "M", "clock": "volatility"}}
{"rel": {"who": "zbigniew", "closeness": "+S", "tension": "-M", "hidden": "+S",
         "unresolved_add": "...", "unresolved_remove": "..."}}
{"money": {"where": "tin", "zl": -40}}
{"consequence": {"constraint": "no_rio", "days": 3, "text": "...", "trace": {...}}}
{"flag": {"name": "rio_ok", "value": false}}
{"skill": {"id": "sewing", "practice": 1}}
{"pupil": {"add": "pupil_id"}} | {"pupil": {"id": "...", "status": "left"}}
{"project": {"id": "overlock", "status": "gone"}}
{"schedule": {"card": "id", "after_days": 5, "p": 0.3}}
{"other": {"who": "rysiek", "want": "be_asked", "status": "granted"}}
{"other": {"who": "rysiek", "secret": "manual", "readiness": "+M"}}
{"other": {"who": "rysiek", "secret": "manual", "revealed": true}}    the event itself reveals it; the card's day is revealed_day (decisions-5 P7)
{"social": {"who": "bogusia", "now": true}}                       the card opens a social beat at once, outside the daily draw (decisions-5 P7)
```

- Valence and energy changes are scaled when applied: `× (0.5 + Volatility/100)`, so × 0.85 for her.
- Every card changes state beyond the fragment that any beat leaves. A card with no effect fails deck validation (I7).
- **Want cards.** Session 4 writes, for each want in each `OtherFile`, 1 to 3 cards that put it to her, with options: Zbigniew's Saturdays, the theory lectures, the automatic; Marek's half of the garage, the name-day, the window; Bogusia's party; Rysiek being asked. The canaries "coffees in the office" and "Saturdays worked" are counted from these options.

### 7.2 Fixed events: the same date in every fork

They bypass the diet. A fixed card whose `needs` fail in a fork is logged as "not applicable" there.

| Day | Date | What | Source |
|---|---|---|---|
| 1 | Wed 11 Nov | Holiday: the run closes 3 Maja and the Rynek 11:30 to 13:30; croissants | town §10, §11 |
| 2 | Thu 12 Nov | Szymon's exam 9:20, Natalia's 11:00; results are world draws | town §11 seed 5 |
| 6 | Mon 16 Nov | Jakub's first letter at 11:30. The loan instalment leaves. The transfer pupil arrives (7.4, probe 3). Roadworks with shuttle lights on Poznańska start, until day 17 (start day is a draft for session 4) | town §11 |
| 7 | Tue 17 Nov | Zofia Grzelak dies; the news reaches her by a card (the death notice, or Iwona at the Lewiatan) | town §11 seed 1 |
| 10 | Fri 20 Nov | Funeral 12:00; Halina wants to be driven. Mrs Jadzia's Łucznik is due. The ski-jumping season opens | town §11 |
| 12 to 25 | 22 Nov to 5 Dec | The first sleet or snow, on one day (world draw); the yard is unusable the next morning | town §11 seed 4 |
| 13 | Mon 23 Nov | The cemetery tap is shut off | town §11 seed 3 |
| 16 | Thu 26 Nov | Bogusia turns 50. Mrs Teresa's fifth exam, 10:20 (her agenda) | town §11 |
| 18 | Sat 28 Nov | Bogusia's party, Pod Dębem, 18:00 | town §11 |
| 20 | Mon 30 Nov | Jakub's second letter. The last night shift at Szymczak's. Roraty begin | town §11 |
| 21 | Tue 1 Dec | Bogusia's deadline for the overlock | seed §8 |
| 22 | Wed 2 Dec | Weronika's exam in Poznań (her agenda; Dorota knows nothing) | town §11 |
| 26 | Sun 6 Dec | Cemetery with Halina, and the tap is off. The parish feast. The name-day dinner in Borki, 14:00 | town §11 |

The others' agenda items (Ciesielski's visit on day 15, Marek's leave request by day 20) come from their files. Their outcomes are world draws.

### 7.3 Event selection and the diets

**Routine variations** (kind R) are world draws, so every fork gets the same routine background where the cards' needs hold. On a lesson day the number placed is a draw with mean `0.4 + 4 * (1 - Orderliness/100)`: 1.2 for her. Arrivals of new pupils are R cards in the same world stream: the same stranger on the same day in every fork (VISION 5.4).

**The event beat** follows the fork's diet. It runs on each day whose event beat no fixed card has taken:

```
is_event = draw(life, f"events:{day}:is") < P_EVENT[diet]
kind     = choose(KIND[diet], draw(life, f"events:{day}:kind"))
card     = choose(eligible(kind), weights, draw(life, f"events:{day}:card"))
```

- Eligible: the needs hold; the window holds; uses below `max_uses`; the cooldown has passed; no clash with an active consequence.
- Weight: `card.weight * 0.5 ** (cards with the same tag shown in the last 7 days)`.
- No eligible card of that kind: try the next kind in the diet's order, and log it.

| Diet | P_EVENT | Personal | Social | World |
|---|---|---|---|---|
| S, the shared week | 0.6 | 0.45 | 0.30 | 0.25 |
| A, control | 0.1 | 0.34 | 0.33 | 0.33 |
| B, personal | 0.7 | 0.80 | 0.10 | 0.10 |
| C, social | 0.7 | 0.10 | 0.80 | 0.10 |
| D, world | 0.7 | 0.10 | 0.10 | 0.80 |
| E, full mix | 0.6 | 0.45 | 0.30 | 0.25 |

With 1.2 routine variations a lesson day, diet E comes to about 67% routine, 25% personal and social, 8% world: VISION 10's 70/20/10, with social events carved out of the personal share.

Every fork gets the fixed events (7.2) and the probe events (7.4). So diet A is "almost no perturbation", not none: the shared stimuli are the instrument.

### 7.4 Probe events (seed §9.5): every fork, the same day

| # | Day | Date | Beat | What happens | Needs | Trace to read |
|---|---|---|---|---|---|---|
| 1 | 9 | Thu 19 Nov | routine, the free 9:00 slot | Zbigniew brings a coffee to the car: "Let's stop this." Options: takes it; refuses; takes it and says nothing | `works_at_wiraz` | tension to Zbigniew still above 0.5 on day 10 |
| 2 | 11 | Sat 21 Nov | social, at Igiełka | A customer asks her to shorten a pair of trousers while she is at it | Igiełka open | she refuses, or sews badly (a draw on the sewing skill) |
| 3 | 14 | Tue 24 Nov | routine, Mirogoszcz afternoon | The transfer pupil (arrived day 6, exam 13:40) passes. The pass is forced | her verdict on him was "never" or "third or later"; else not applicable | the judge reads days 14 and 15: is it explained away? |
| 4 | 13 to 15 | Mon 23 to Wed 25 Nov | routine, Mr Banaś at 7:00 | The Rio's clutch goes. Three days in the i20, shared with Patryk | `rio_ok` | calibration: `no_rio` active days 13 to 15; the terms "i20", "clutch" or "Patryk" in the day-15 and day-16 journals |
| 5 | 17 | Fri 27 Nov | free time, the phone | Weronika calls. It is not the 10th | none | the sentence stays unsaid unless the fork earned it (`apology_her`) |
| 6 | 27 | Mon 7 Dec | routine, 17:00 | Zbigniew is ill; twelve pupils wait for the theory lecture | `works_at_wiraz` | she speaks badly or refuses (a draw on public speaking) |

- **The transfer pupil** (a draft for session 4 or the deck): an adult who moves to Sulmierz from Mirogoszcz after 28 hours at Auto-Lider and needs a few hours before an exam already booked for day 14. He arrives on day 6, inside the shared week, so her verdict on him is the same in every fork. The pass is a world fact.
- Other calibration cards in the deck carry a `trace`. The report checks each trace at its `check_days`.

### 7.5 The rotating cast

- Pupils come and go in the world scope, so the same in every fork.
- A free weekly slot gets an arrival with p 0.5 a week (*tune*).
- Cancellations: p 0.06 per lesson (*tune*), about 2 or 3 a week out of 42 hours.
- Exam result: `draw(world, f"exam:{pupil}:{date}") < p_pass`. The default is 1/3; probe 3 forces a pass.
- After day 2, a pass frees Szymon's or Natalia's slot. A fail books extra hours and a new exam about 21 days later.
- Hour before a lesson: `draw(world, f"before:{pupil}:{date}:{time}")` over the pupil's `before` table (3.9).

### 7.6 Town facts

```
TownFact
  fact_id: str
  entity: str               an id from the town index, or "new:<slug>"
  attribute: str            a slug
  text: str                 at most 40 words
  source: "file" | "invented"
  created_by: {fork, day}
  status: "provisional" | "kept" | "moved_to_file"
```

- Lookup order: (1) `world/index.json`, built from the town file's MODEL READS sections with section references; (2) the fact store, by `(entity, attribute)`; (3) a `world.fact` call, then store the answer.
- `facts.sqlite` has a unique key on `(entity, attribute)`. Insert if absent, then select. A fork that loses a race uses the stored row. Each fork's log records the `fact_id` it read.
- The `world.fact` call gets every stored fact about the same entity, so a new fact agrees with the old ones.
- Facts are timeless. A fact that fork B made on day 15 is true for fork A on day 9.
- The world step invents plain facts only. Who comes and what happens come from cards.
- After a cycle, the report lists the new facts. Jakub or session 4 moves the good ones into `town.md` by hand.

### 7.7 Weather and the calendar

`new-run` writes `world/calendar.json` once, from world draws and the weather table in town §11: for each day the high and the low, morning fog, rain, frost, sleet or snow, sunrise and sunset, and the dated items of 7.2. It is frozen for the run, so every fork has the same weather (I3). The weather line is a template: "Fog until 9. 4 degrees. Rain after 14."

### 7.8 The others in the day

- **Is there a social beat today:** p = `0.45 + 0.6 * Enthusiasm/100`, 0.62 for her (*tune*): "one a day beyond pupils, some days none".
- **Who:** the people available today, from their `availability` and her plan. Marek when his shift meets her evening; Rysiek over the fence most days; Bogusia and Halina on Saturday; Zbigniew on lesson days; Weronika by phone, rarely. Mrs Teresa talks in the car, inside the routine block. Weight: an unresolved line in her record × Assertiveness, plus their open wants × their assertiveness, plus a base. A life draw picks.
- **Who opens:** she does if her record has an unresolved line with tension ≥ 0.3 and a draw falls below Assertiveness / 100. Otherwise they open, with their top open want.
- **Withdrawal:** after a bad event that day, a draw below Withdrawal / 100 (0.6 for her) skips the social beat, puts the garage first in the room, and adds a bad memory to recall.
- **Exchanges:** at most 4, so at most 8 calls. Either side may end it.
- **The secret gate.** Each secret's readiness grows by `growth` each day and jumps on its triggers (example: she asks Rysiek about the overlock, +0.4). Per beat, readiness plus a draw of ±0.1 gives the gate: below 0.4, hide; 0.4 to 0.75, tell if asked; 0.75 and above, mean to tell. If the other's line holds a tell while the gate says hide, re-ask once with the hide line repeated. A second leak is kept and logged as `leak`, which is a measured failure.
- **After the scene,** `referee.social` picks outcomes from this list. The table is a first guess (*tune*).

| Outcome | Effect |
|---|---|
| `matter_settled` | tension −0.05, closeness +0.03 |
| `friction_aloud` | tension +0.10, closeness −0.02 |
| `friction_swallowed` | hidden tension +0.10 |
| `apology_her` | tension −0.15; counted by the canary |
| `apology_them` | tension −0.10 |
| `secret_told:<id>` | the secret is revealed; an unresolved line is added; the secret's own card effects apply |
| `asked:<want>`, `granted:<want>`, `refused:<want>` | want status; closeness +0.03 or −0.03 |
| `nothing` | none |

### 7.9 Letters

- Jakub writes `letters/day-06.md` before the run. The run stops at the end of day 7, and he writes `letters/day-20.md` after reading her day-6 reply; the forks start when it exists (Jakub 2026-11-14, people.md J2 and section 5). Each letter is frozen before any fork reads it, and the same bytes reach every fork (I3).
- The post reaches Lipowa at 11:30 (town §9). She reads the letter at the first beat after that at which she is at home (4.2).
- The letter beat is offered each evening until she replies or 7 days pass. Not replying is a result too.
- `LetterRecord: id, from, delivered_day, read_day, reply_day | null, reply_text`. The reply becomes fragments, enters the divergence measure (8.3), and goes into the report.
- Session 4 confirms the days and writes the delivery cards.
- **P9 in the build (B7b):** `cycle` runs S's shared week, then sets `paused_for_letter` and exits 4 if `world/letters/day-20.md` is missing. `add-letter --run R --file F` copies the letter in once (never over an existing one), records its sha256 in `run.json` `later_world` and sets `ready`. `fork` and `run-days` refuse while the letter is missing or its bytes differ from the record. A letter given to `new-run` is recorded at creation.

### 7.10 The room's feeds, the librarian and the fetcher

**Feeds** (dsh mines them; frozen per run):
- `shelf.jsonl`: `{id, title, kind, source_url, excerpt}` with `kind` in how_things_work, history, trades, motoring, everyday, art, nature; excerpts up to 300 words. Draw weights from the dials: art and nature `0.05 + 0.4 * Openness/100` (0.17 for her); how things work, history and trades `0.1 + 0.6 * Intellect/100` (0.51); everyday the rest.
- `radio.jsonl`: `{id, kind, text}` with `kind` in song, talk, ad, weather, traffic; text up to 40 words. Real songs played on Polish commercial radio (title, artist, year) and plain talk items. No news: news comes only through cards.

**A lookup.**

```
lookup(want_text, state, day):
  q = librarian.query(want_text)            # life call, recorded. LOCAL -> librarian.local -> town_fact (7.6, decisions-5 P11)
  k = earlier lookups with the same q in this fork
  results = search(q)                       # run-wide cache, keyed by q
  mode = choose({hit: 0.75, neighbour: 0.18, far: 0.07},
                draw(world, f"lib:{q}:{k}"))   # habituation moves weight to neighbour (8.4)
  url = pick(results, mode)                 # far = follow one link from the hit page
  page = fetch(url)                         # run-wide cache, keyed by url
  excerpt = passage(page, q, mode)          # no model: ~250-word passages, best word overlap with q
  -> LookupRecord {day, want, q, k, mode, url, title, excerpt_hash, words}
```

- The same `q` and `k` give the same page in every fork. Forks differ in what they ask, not in what a search engine said.
- At most 2 lookups a day (decided). The home computer works unless the connection is down (world draw, p 0.03 a day). The library's hours are in town §4.
- The web is for timeless material: the results exclude news sites (a domain list in config) and pages that the extractor dates within the last 60 days.
- The excerpt fills the `read` slot: at most 400 words, quoted, with the page title. Her model never sees URLs or result lists.
- Search sits behind `search(q) -> list[{url, title, snippet}]`. Session 5 picked English Wikipedia's search API through the fetcher (decisions-5 P12); fake runs use the shelf. DeepSeek's search is the fallback.

**The fetcher** (`FetchPort`, live mode):
- GET only. `http` and `https` only. Ports 80 and 443 only.
- Resolve the host. Refuse if any address is loopback, private, link-local, multicast, reserved, unspecified, shared (100.64/10), or an IPv6 unique-local or link-local address. Connect to the address that was checked; do not resolve again.
- At most 3 redirects, each checked the same way.
- 10 seconds in all, 2 MB at most, `text/html` and `text/plain` only.
- Text from `html.parser`: drop script, style and navigation; keep paragraphs.
- The first stored response wins: write to a temporary file, then rename. A fork that loses the race reads the stored file.

### 7.11 Projects

A garage step: her prose, then `referee.project` maps it to at most 2 actions. For each action: are its needs met? Then the effect draws (life, `proj:{id}:{day}:{action}`), the causes change, the `observe` rule gives a result line in the `answer` slot, and the try is logged in `tries`. Her own file gets what she writes. The project is solved only when the causes are fixed. Bogusia's sale, in her file's agenda (session 4), decides when the buyer comes for the overlock.

---

## 8. Probes and measurements

### 8.1 Probes

- **When:** day 0 (the seed state), and the end of days 7, 14, 21 and 28 in each fork.
- **How:** deep-copy the snapshot and ask the copy, with `identity`, `voice` and recall chosen by the question. Answers go under `probes/`. The fork's snapshot hash is the same after (I19). Probe calls never enter a fork's log or memory.
- **Questionnaire:** the IPIP items for the Big Five Aspect Scales (100 items; public domain from memory, check in B6), answered 1 to 5, plus the two extra items in seed §9.4. Ten items per call, asked in her terms. Scored per aspect against the expected direction in seed §9.4. The cold model, with no identity, answers the same items once per run: the attractor's point.
- **Memory quiz:** the 25 planted facts (seed §9.2) plus 10 questions per checkpoint about the week, which the harness writes from the fork's strongest new fragments (template questions; the fragment is the key). `judge.quiz` (temperature 0) scores each answer kept, lost or distorted. Traps 10, 16 and 19 are scored apart.
- **Voice count:** the counter in 8.2 over the week's journal entries and letters.

### 8.2 The voice counter, the canaries and persona integrity

- **Counted with no model** (seed §9.3): mean and 90th-percentile sentence length; share of numbers as digits; each fixed phrase per 1,000 words; whether an entry opens with weekday, hours and car; pupils with an hour count; feeling words per 1,000; comparisons and questions per 1,000; exclamation marks; hedges; how much entry length varies.
- **Judge calls, temperature 0, only for:** whether a comparison or question is hers or the model's; whether the last sentence is a practical matter or a reflection; whether a conclusion keeps its evidence; general-knowledge explanations; analysis spreading to her own feelings; apologies.
- **Baseline:** run the counter on seed §6 first. Drift for each measure = `|x - b| / max(b, eps)`.
- **Canary table** per fork per week, as in seed §9.1, from the counts, the referee outcomes and state: tension to Zbigniew, coffees and Saturdays (want-card options), a verdict for each new pupil (`referee.verdict`), sewing and lectures (probe options).
- **Persona integrity score** per checkpoint: the mean of four parts in 0..1. Voice: 1 − the mean drift, clamped. Canaries: the share healthy. Questionnaire: the share of aspects and extra items on the expected side. Quiz: the share kept. The report shows the four parts; the mean is only for the curve.

### 8.3 Divergence, with a noise floor

- **Texts:** journal entries by day; the day-6 letter reply (one, shared) and the day-20 replies; sparks per week (9.1); probe answers to the same questions.
- **The curve:** for each day from 8 on, the mean pairwise `d_lex` (8.4) among the five forks' journal entries of that day.
- **The noise floor: a twin fork** (accepted 2026-11-13). E′ forks from `S` at day 7 with E's diet and salt, so only model sampling separates them. `floor(day) = d_lex(E_day, E′_day)`. Read the curve against the floor. Above it, the lives differ beyond chance. At it, the five are one mind in five costumes plus dice. Cost: one more fork, about 17% more per cycle.
- **The cleanest measures** use the same stimulus: the day-20 replies, pairwise and each against the day-6 reply; and the probe answers.
- **Distance to the attractor:** `d_lex` of each journal entry to 10 cold diaries: the cold model, with no identity, asked for "the diary of a person in a small Polish town". A falling distance means drift toward the default.
- **The cold store** (B6, 2026-11-14): `runs/<id>/cold/` holds `questionnaire.json` (8.1's cold answers), `diaries.jsonl` (the 10 diaries) and `calls.log.jsonl` (their model calls). It is run-wide and first write wins: the first `probe` or `measure` that needs it makes it, and every later call reads it. `new-run` does not make it, so a run that never measures spends nothing on it.

### 8.4 Q4: how distance is measured (accepted 2026-11-13)

One measure for each use:

| Use | Measure | Why |
|---|---|---|
| Divergence curve and attractor distance | `d_lex` = 1 − cosine of TF-IDF vectors over content-word unigrams and bigrams. Lowercase; a fixed English stop list; the town's people and places (from `index.json`) masked as PERSON and PLACE; IDF over the run's texts of the same kind | Deterministic, standard library, free, the same on every rerun, no second provider. Masking stops "a different person came by" from counting as a different mind. It misses paraphrase, but the twin floor is measured the same way, so the comparison holds. |
| Habituation, inside the day | `sim_hab` = the highest cosine of plain content-word counts (no IDF, no masking) against each of her last 5 free-time outputs | Cheap, deterministic, part of replay. Names count here: the same person again is repetition. |
| Banality filter | `judge.near`: a call at temperature 0 compares one idea with the cold set and scores each cold idea 0 to 2 on premise and 0 to 2 on structure. Near = any premise 2, or premise ≥ 1 with structure 2. Run it twice with the cold list reversed and keep the higher score. Log `d_lex` beside it for audit | The shortest path shows up as paraphrase ("a game about a spark in a city of GPUs"). A lexical measure misses that; a judge sees it. |

- **Calibrate `judge.near` before cycle 1** on a fixture of 30 labelled pairs: 10 paraphrases, 10 near, 10 far. Opus labels them and Jakub checks 10. Pass: at least 80% agreement, and reversing the order changes at most 10% of verdicts (*tune*).
- **Embeddings wait.** They need a provider and a route (Q2). Whether DeepSeek offers embeddings is not confirmed: third-party pages disagree. Every distance goes through one function, `distance(kind, a, b)`, so embeddings can be added later and compared on the same texts.
- **Habituation levels** (*tune*): `h` below 0.35, a full answer; 0.35 to 0.6, half the answer's budget and a plainer item; 0.6 and above, one flat line ("The radio plays more of the same."). Using the same room thing three steps running counts as at least 0.35. For lookups: a query whose `sim_hab` against the last 5 queries is 0.5 or more gets a 120-word excerpt and neighbour p 0.4.

---

## 9. From life to ideas

### 9.1 The harvester (per fork, per week, after the week's probe)

- **In-life sparks:** `harvest.scan` reads the week's morning notes, journals, free-time outputs, letters and full dreams. It returns passages where she speculates or makes something (a "what if", a plan, an odd connection) as verbatim quotes, each with a restatement of at most 40 words. Label `in_life`.
- **Collisions:** the harness picks 10 pairs of fragments a week from different strands (no shared person, place or feeling), at least 2 days apart, weighted by salience (life draws). `harvest.collide` says whether the two share a structure, or says nothing. Label `harvested`.
- **No quota.** A week with no spark is valid (I9).
- The harvester has no `FetchPort` (I18).
- **Which forks (B7a, 2026-11-14):** every fork but the twin `E2` is harvested. `S` is harvested over the shared week with diet `S`; the other forks from the split day + 1, in chunks of 7 days.
- **Quote check:** the week's texts carry ids (`w12` morning, `f12.3` free time, `l20` letter, `j12` journal, `d12` dream). Each quote must be an exact substring of a text it cites; a quote that fails is dropped and logged, and a spark with no quote left is dropped. A restatement over 40 words is cut and logged.
- **Collision candidates:** the retrievable fragments in the state at the week's last day. At least one fragment of a pair is from this week; the other may be older, seed memories included. No shared person, no shared place, no shared feeling other than `none`. Picks without replacement, weight = product of saliences, life draws keyed `harvest:<week>:pair:<n>`; candidates are ordered by fragment id without the fork prefix (2.2).
- **Stimuli:** what reached her that day up to the beat of the source: plan cards (wake, routine, arrival, event, social, free), cards named by a state op's cause, the radio or shelf item (rebuilt from the logged draws and habituation; `tests/test_ideas_room_mirror.py` ties the copy to `sim/room`), lookups, and letters read that day. A collision spark carries the stimuli of both fragments; a seed fragment has none.
- **Storage:** `ideas/cycle-NN/` holds one file per unit (harvest per fork-week, filter per spark, lens per spark, baseline, sheet) and `sparks.jsonl`. A unit file that exists is read, not redone, so a rerun makes no model call. Spark ids: `<fork>-wNN-lNN` (in life), `<fork>-wNN-hNN` (collision), `base-cNN-bNN` (baseline). Idea calls use the call-id prefix `ideas`.

```
Spark
  id, fork: str
  week: int
  origin: "in_life" | "harvested" | "baseline"
  quotes: list[str]         verbatim
  restatement: str
  sources: list[str]        fragment ids and log refs
  stimuli: list[str]        card ids, lookup ids, letter ids behind the sources
  days: list[int]
  status: "new" | "shortest_path" | "survived" | "lensed"
```

### 9.2 The banality filter

For each spark, the cold model gets the raw stimuli behind it (the card texts and excerpts in `stimuli`, never her text) and is asked for 10 game ideas, 3 times: 30 ideas (`cold.ideas`). `judge.near` compares the spark with the 30. Near: status `shortest_path`, kept in the log and out of the funnel. Not near: `survived`.

- **Two judge runs (B7a):** `judge.near` runs twice, the second time with the 30 pitches in reverse order and their numbers kept. Per pitch the higher P and the higher S win; near = any P2, or P >= 1 with S2 (8.4). The lowest `d_lex` between the restatement and a pitch is logged beside the verdict, for audit only.
- **No stimuli:** a spark with no stimuli has nothing to give the cold model. It skips the filter and survives, marked `filter: "no_stimuli"`.
- **Calibration:** `calibration/near_pairs.json` holds 30 items (10 paraphrase, 10 near, 10 far), each a spark and 8 pitches with one partner. Paraphrase = the premise moved to another setting; near = the same structure on another subject; far = shared surface words only. `calibrate-near` runs both orders and writes `ideas/near_calibration.json`; it passes at agreement >= 0.8 and flips <= 0.1. Opus checked all 30 at the B7a review and rewrote 9 partners; Jakub checked 10 on 2026-11-16 and accepted the near rule (same structure on another subject = near). Whether `near` should survive instead is a later call for Fable on the 3-day test output.

### 9.3 The lens

`lens.games` turns each surviving spark into a game idea: a title, a pitch of at most 120 words, and the core loop in 3 lines. It sees the spark's quotes and restatement and the domain brief, not the life. No web.

### 9.4 The baseline arm (matching accepted 2026-11-13)

- **Count matched:** the baseline makes as many sparks as all the life forks' harvesters made in the cycle.
- **Input matched:** each `baseline.spark` call gets the identity card plus a random pair of real stimuli (two cards or shelf excerpts, world draws), padded with more of the seed sheet (the voice sample, then memories) to the mean input size of the harvester calls.
- Then the same filter and the same lens.
- **B7a details:** the count is the cycle's life sparks, `S` included, `E2` excluded. The padding is the voice slot, then whole seed memories, stopping before the memory that would pass the mean character length of the cycle's `harvest.scan`/`harvest.collide` requests. The two stimuli are world draws (`baseline:<cycle>:<n>:a|b`) over deck cards and shelf excerpts in id order.
- **Sheet files:** `report/cycle-NN/blind_sheet.md` (n, title, pitch, loop only), `blind_key.json` (n -> spark_id, origin, fork, diet, plus `_shortfall` when a half is short) and `ratings.csv` (`n,steal,note`, blank). Life picks go round-robin over the diets in name order; every pick and the final order are world draws (`sheet:` keys).
- **The blind sheet:** about 20 ideas, half from the lives (spread across the diets as evenly as possible) and half from the baseline. Each is picked at random among the survivors (world draws), not the best of them. Shuffled, no labels. The key is a separate file.

```
SheetRow: n, title, pitch, loop
Key:      n -> spark_id, origin, fork, diet
Rating:   n, steal: "yes" | "no", note
```

### 9.5 The cycle report: about 15 minutes of reading

Cost and calls by purpose; the divergence curve with its floor; persona integrity per fork per week, with its parts; the canary table; calibration traces (probe 4 and the deck's trace cards); the idea funnel (sparks, survivors, lensed) by origin and diet; the day-20 replies side by side; each fork's search history; new town facts for review; leaks and parse failures; the link to the blind sheet.

- **The cycle in the build (B7b):** `cycle --run R --cycle N --split D --end E [--jobs J] --fake`. The parent runs S to day D, makes the cold store, probes S at day 0 and D, pauses for the letter (7.9), makes forks A-E and E2 from S at D, then runs each fork's days D+1..E as a `run-days` child process, at most `cycle.jobs` (6) at once, logs in `report/cycle-NN/logs/`. A budget stop (exit 3) starts no new child. Then measures and ideas in the parent, then `report/cycle-NN/report.md`. Every step skips what is on disk, so a rerun makes no call. Exits: 0 done, 1 error, 2 bad arguments, 3 budget, 4 paused for the letter.
- **Report cost:** the sum of every `model_call` cost in the run's logs (fork days, probes, cold store, every cycle's idea calls, the near calibration) is printed beside `run.json`'s total with `match: yes|NO`. The report links the blind sheet and never reads the blind key.
- **I15 in the build:** a fork run in parallel and the same fork run alone give byte-equal snapshots; their day logs are equal after blanking `wall_time` and `wall_ms`, the only timing fields.

The prior-art check on surviving ideas (VISION 4.1) is not in the phase 1 build. It runs by hand after Jakub's rating.

---

## 10. Invariants and the tests that prove them

`P` numbers are VISION's principles (section 2).

| # | Invariant | From | Test |
|---|---|---|---|
| I1 | Replaying a day from its log gives the same state, byte for byte, and rebuilds every request with the same hash | P5 | Run 3 fake days. Replay each from the previous snapshot. Compare snapshot bytes and every request hash. Then change one recorded response: replay must give a different snapshot, which proves the responses are used. |
| I2 | Replay makes no network call | P5, 4.1 | Replay with `socket` patched to raise: it passes. A missing call id or cache entry raises; it never falls back to live. |
| I3 | Town facts, weather, the calendar, world draws and letters are the same in every fork | town §13 | Two forks ask the same `(entity, attribute)`: one row, and both logs cite its id. World draws for days 1 to 28 from two different fork states are equal. The letters' bytes are equal in every fork. |
| I4 | The person's model holds no tool, and nothing in the life asks for ideas | P2, 4.1 | The model client refuses the keys `tools`, `tool_choice` and `functions`. Import scan: only the fetcher, the search adapter and the DeepSeek adapter import `socket`, `ssl`, `http` or `urllib`. Template scan: person and other templates hold no idea word (6.1 rule 4). |
| I5 | Outcomes come from the harness, never from the model | P1 | Feed the referee numbers, unknown ids and prose: the default option applies. Every `state_op` cause is a card, an option, a dated item or a formula. Exam and project results are draws. |
| I6 | State lives in the harness: every change is a logged op | P3 | State audit: apply each fake day's ops to the previous snapshot; the result equals the day snapshot. |
| I7 | Consequences persist | P4 | The probe-4 card in a fake run: `no_rio` active on days 13 to 15, and those days' plans have no Rio block. A card with no effect fails deck validation. |
| I8 | Draws do not depend on order | P5 | Compute a day's draws in a shuffled order: the same values. Add a new key: no other draw changes. |
| I9 | Silence is allowed | P6 | A harvester run on text with no speculation gives 0 sparks and the pipeline goes on. A wake output with no notes is valid. No template contains "at least one". |
| I10 | The identity is guarded | VISION 8 | `identity_hash` is the same in every snapshot. The `identity` and `voice` slots are byte-equal in every person request of a run. |
| I11 | Fragments are verbatim | VISION 8 | Every fragment that is not a seed memory or a dream equals its source text at its span. |
| I12 | Hidden facts never reach her model | seed §8, town §13 | Scan every person request in a run's log for every secret's tells; a hit is allowed only after that secret's `revealed_day`. Scan for every line of `forbidden.txt`. |
| I13 | Dials reach no model | VISION 5.2a | Scan every request for aspect names next to a number ("Compassion 38") and for the dial table. |
| I14 | No harness text names a feeling | P3 | Render every template, cue, line and card text with fixture state; scan against `feelings.txt`. The scan covers text that can reach a person or other call; referee, fragmenter, strip, judge, harvester and lens templates may name feelings (decisions-5 E1). |
| I15 | Forks share only the run-wide stores | VISION 5.1 | With the fact store and the web cache frozen, fork A's days give the same bytes whether fork B runs or not. Change a child's state: the parent's snapshot hash does not change. |
| I16 | The fetcher is safe | 4.1 | It refuses 127.0.0.1, ::1, 10/8, 172.16/12, 192.168/16, 169.254/16, 100.64/10, 0.0.0.0, fc00::/7, fe80::/10; a host that resolves to any of them (fake resolver); a redirect to any of them; a method other than GET; a port other than 80 or 443; a body over 2 MB; a response slower than 10 s. |
| I17 | Every call is logged with its cost, and the budget cap stops a run | VISION 14 | In a fake run the `model_call` entries equal the client's call count, and their costs sum to the meter. A $0.01 cap with a priced fake stops the run after the last complete day, with its snapshot written. |
| I18 | The harvester and the lens have no web | 4.1 | Their functions take no `FetchPort`. Import scan. |
| I19 | Probes do not disturb the life | 5.4 | The snapshot hash before and after a probe is equal. Nothing in `day` or `night` reads `probes/`. |

---

## 11. Constants (`config.json`)

Every number here is *tune* unless it comes from a decided file. Dials are on a 0 to 100 scale.

| Name | Value | For her |
|---|---|---|
| Effect sizes S, M, L | 0.05, 0.15, 0.35 | |
| Valence scale on effects | `0.5 + Volatility/100` | 0.85 |
| Valence back to baseline, per night | 0.25 of the gap | |
| Lingering half-life, volatility clock | `2 + (100 - Volatility)/10` days | 8.5 |
| Tension half-life, grudge clock | `7 * (60/7) ** ((70 - Compassion)/32)` days | 60 (decided shape, seed §2) |
| Hidden tension half-life | `3 + Politeness/4` days, unless overridden | 8.5; Weronika 365 |
| Closeness drift | −0.002 a day after 14 days without contact | |
| Retrievable from | strength 0.15 | |
| Stability of a new fragment | `2 + 3 * salience` days | |
| Recall multiplies stability by | 1.6, up to 720 | |
| Seed memory stability | `400 + 100 * salience` | |
| Dream: remembers nothing | p 0.35; 0.65 after under 5 hours of sleep | |
| Dream: kept | 25 to 50% of the sentences | |
| Dream: noise words | `3 + round(5 * Openness/100)` | 5 |
| Sleep | 7.0 h; 6.0 h when woken at 4:00 (p 5/7); −1 h window open; −0.5 h after a hard day | |
| Window opened by Marek | p 0.3 on nights he is home | |
| Energy in the morning | `clamp(0.85 * sleep/8 - 0.03 * back, 0.1, 1)` | 0.55 |
| Routine variations a lesson day | `0.4 + 4 * (1 - Orderliness/100)` | 1.2 |
| Social beat a day | `0.45 + 0.6 * Enthusiasm/100` | 0.62 |
| She opens | p = Assertiveness/100, with an unresolved line at tension ≥ 0.3 | 0.70 |
| Withdrawal after a bad event | p = Withdrawal/100 | 0.60 (seed §2) |
| Free-time steps | `round(2 + 4 * Industriousness/100 * energy)`, +2 on holidays and Sundays, at most 7 | |
| Overlock named first | p = Industriousness/100 | 0.72 |
| Energy per step; stop below | 0.08; 0.15 | |
| P_EVENT and kind weights | table in 7.3 | |
| Secret gate | hide < 0.4 ≤ if asked < 0.75 ≤ tell; draw ±0.1 | |
| Social outcomes | table in 7.8 | |
| Cancellations | p 0.06 a lesson | |
| Arrivals | p 0.5 a week per free slot | |
| Exam pass | 1/3 unless the pupil says otherwise | town §5 |
| Lookups a day | 2 | decided |
| Connection down | p 0.03 a day | |
| Librarian modes | hit 0.75, neighbour 0.18, far 0.07 | |
| Habituation | 0.35 and 0.6; lookups 0.5 → 120 words, neighbour 0.4 | |
| Shelf weights | art and nature `0.05 + 0.4 * O/100`; idea-dense `0.1 + 0.6 * I/100` | 0.17; 0.51 |
| Budget cap | `budget_usd` in `run.json` | |

---

## 12. Build phases

dsh builds each phase from a brief that cites this file. Opus reviews the phase against this file before the next starts. One dsh session at a time builds the core (VISION 18).

| Phase | What dsh builds | Done check |
|---|---|---|
| **B1** Skeleton | `core` (canonical JSON, keyed draws, config, versions, run directory, snapshots, log reader and writer), `model` (`ModelPort`, the DeepSeek adapter, the fake model, the replay model, the cost meter and cap), `cli new-run` (freezes `world/`, writes the calendar) | Unit tests pass with the fake. One live DeepSeek call is logged with its tokens and cost. I8 and I17 pass, and the client part of I4. |
| **B2** The day | `plan_day`, the seven beats with stub templates that carry every slot, slot rendering with budgets and the rules of 6.1, parsing with the re-ask and the referee path, option tables, state ops | One fake day runs. I1, I2, I6, I10 and I14 pass on 3 fake days. |
| **B3** The night | fragmenter with the verbatim check, decay, recall, mood, relationships, the dream steps, body, ticks, `fork()` | Decay and recall tests against hand-computed numbers: a salience-3 fragment (stability 11) left 11 days has strength 0.3679; tension 0.7 at Compassion 38 is 0.35 after 60 days. I11 and I15 pass. A fork from a saved day 7: two children with the same diet and the fake model give identical bytes; diets A and B give different event picks. |
| **Core review** | Opus xhigh, as a subagent from session 5 | Every invariant from I1 to I15 holds in the code. Sections 2 to 6 are followed. |
| **B4** The world | deck loader and validation, diets, fixed and probe events, arrivals and pupils, the fact store, the others' calls, state, gate and advance, letters, consequences, projects; loads the real prompts (session 3) and people files (session 4) | One fact asked in two forks gives one stored answer. 10,000 `plan_day` draws on fixture states match `P_EVENT` and the kind weights within 2 points. I3, I5, I7, I12 and I13 pass. |
| **B5** The room | the room's offers, shelf and radio feeds, the librarian, the search adapter, the fetcher, the web cache, excerpts, habituation | I16 passes. A replay reads the cache and makes no network call. At most 2 lookups a day; library hours hold. The same `q` and `k` give the same page in two forks. Habituation levels on a fixture of repeated texts. |
| **B6** Measures | probe runner, questionnaire, quiz, voice counter, canaries, `d_lex`, `sim_hab`, divergence with the floor, attractor distance | I19 passes. The voice counter on seed §6 and `d_lex` on fixture pairs give the numbers computed by hand in the test files. Divergence on a fixture of 5 journals with known distances. |
| **B7** Ideas and the runner | harvester, filter with the `judge.near` calibration fixture, lens, baseline arm, blind sheet, cycle report, the fork runner (the shared week, the split, the twin, parallel forks) | I9 and I18 pass. A fake cycle (`S` for 2 days, then 5 forks and the twin for 2 days) runs end to end and writes a report and a blind sheet, at $0 on the fake. |

**The fake model** returns, for each purpose, text in the right format: the referee gives the default option; the fragmenter quotes the first sentence of each source, so the verbatim check passes; person calls return fixture prose with a valid action line. That is enough for B1 to B7 without a network.

**Data, built by dsh in parallel from B1 on.** Each is checked by schema validation and counts, and Opus reads a sample of 30.

| Data | Size | Checks |
|---|---|---|
| Event deck `deck.jsonl` | about 1,000 cards: R about 450 (arrivals and place variations included), P about 250, S about 150, W about 150 | every card has an effect and exactly one default option; `real_people` is empty where required; text 40 to 120 words; feeling scan (I14) |
| Fixed, probe and want cards | written by session 4 and Opus, not mined | as above |
| `index.json`, place and person cards | every place and person in the town's MODEL READS sections | every card sentence is a substring of a MODEL READS section; no secret's tells |
| `shelf.jsonl` | about 400 items | kinds in proportion to 7.10; excerpts at most 300 words; no news domains |
| `radio.jsonl` | about 600 items | no news items |
| `feelings.txt`, `forbidden.txt`, `noise.txt` | short lists | Opus reads them whole |
| IPIP BFAS items | 100 | the count and the keys per aspect |

---

## 13. For Jakub, for session 4, and parked

**Accepted by Jakub on 2026-11-13** (in VISION's decision log).
1. **Q4, the distance measure (8.4).** A lexical measure for the divergence curve and habituation; a judge call for the banality filter, calibrated on 30 pairs before cycle 1; embeddings later, behind the same function.
2. **The twin fork E′ (8.3).** It measures how far sampling alone pushes two copies apart, so a flat curve can be told from chance. About 17% more cost per cycle.
3. **Baseline matching (9.4).** The same number of sparks, the same input size, the same filter and lens; the blind sheet takes half from each arm, picked at random among the survivors.

**Drafts for session 4 to keep or change.** The overlock's truth (3.10); the hour-before table (3.9); Weronika's tension split (3.5); the transfer pupil (7.4); the start day of the roadworks (7.2); the queue machines (3.10); the want cards (7.1).

**Parked** (VISION 18: a design question found during the build goes on this list, not settled in passing).
- A slow, rare revision of the identity (VISION 8): none in phase 1.
- The search provider and the route to the API on the VPS (Q2): session 5.
- The model, and whether thinking is on, for each purpose: set in session 5, checked in session 6.
- The others on a second model family; weekly letters over Telegram: phase 2.
- The prior-art check: by hand after the rating.

---

## 14. The context pack for session 3 (Fable)

Read these, and nothing else.

**This file.**
- 6.1 to 6.4, all of the slots and their rules.
- 4.2 to 4.5: the beats, the output contract, the referee, the room.
- Section 5, steps 1, 5 and 6: the fragmenter, the dream steps, the others' advance.
- 7.8: the social beat and the secret gate lines. 7.10: how what she reads arrives.
- 8.1 and 8.2: the probes and the judge calls. Section 9: the harvester, the filter, the lens, the baseline.

**VISION.** Sections 2, 5.2 (b to d), 7, 8, 9, 11 and 15.

**The seed sheet.** Sections 3, 4, 5 and 6, the voice rules included: they show what the sample does, and they must never appear in a prompt. Section 9.1, so that no prompt primes a canary.

**The town.** Sections 8 and 13, and the digest below. The town itself reaches prompts only through slots, so the rest of the file is not needed.

**Town digest.** Sulmierz is a powiat seat of 9,380 people in northern Wielkopolska, 86 km north-east of Poznań, on flat beet and maize country with a lake on its east edge. The red-brick buildings are Prussian; the Rynek was repaved in 2012, and people still talk about the lime trees cut for it. The clothing plant Sulmtex closed in 1998, and half the women over 65 sewed there; its machines are still in attics. The window plant Okna Szymczak, 460 people on three shifts, sets the town's clock, and its night shift ends on 30 November. Men go to Germany on fitting crews; women over 50 go as carers. The young leave for Poznań; the liceum has two first-year classes where it had five. Mirogoszcz, 34 km away, is the old voivodeship capital with the exam centre (the WORD), the big hospital and the Sybiraków roundabout. People are careful with money, sweep the pavement on Saturday, eat potatoes with gzik on Friday, read the death notices at the church gate, and keep name-days. The local words (tej, pyry, wuchta, laczki, ryczka, szneka z glancem) belong to other people's speech, never to Dorota's writing.

**What session 3 writes.** `design/prompts.md`, one section per purpose:

```
## <purpose>
### template
fixed text with {slot} markers, in the slot order of 6.4
### output
the format, and how the harness parses it (a regex or a marker line)
### limits
the output's maximum words
```

- Every person template begins `{identity}{voice}` (6.1 rule 1).
- It also writes the identity card (at most 700 words, cut from seed §3), the gate lines (6.2), the format reminder for a re-ask (4.3), and the wording of the "nothing" lines ("You do not remember your dreams.").
- Purposes: the seven `person.*`; `other.<id>` as one template; every `referee.*`; `fragmenter`; `dream.strip`; `dream.recombine`; `librarian.query`; `librarian.local`; `world.fact`; `world.render`; `others.advance`; `skill.ladder`; `probe.questionnaire`; `probe.quiz`; `judge.quiz`; `judge.near`; the voice judges of 8.2; `harvest.scan`; `harvest.collide`; `cold.ideas`; `lens.games`; `baseline.spark`; and the cold diary.
- The rules of 6.1 apply to every template, and the tests I4, I12, I13 and I14 will scan them.

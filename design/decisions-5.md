# Session 5: the build's open points, settled

Written 2026-11-14 by Opus 5.5 (session 5 of `PLAN.md`). These are the points that `prompts.md` Part E and `people.md` §9 hand to session 5. Each row says what was decided and which build phase carries it. None of them needs Jakub's answer. The briefs for B3 and B4 cite this file.

## A. prompts.md Part E

| # | Point | Decision | Phase |
|---|---|---|---|
| E1 | I14 and the harness-side templates that must name feelings | **Accepted as written.** I14 scans only text that can reach a person or other call: person and other templates, the Part B wordings, card texts, cues, today lines, consequence lines, room offers, world answers and result lines. Referee, fragmenter, strip, judge, harvester and lens templates are out of its scope. Contracts 10 (I14) gets this sentence. | B2 (test), B4 (real prompts) |
| E3 | The answer to the last free-time step is never shown | **A closing step.** When free time ends by step count or energy, and the last action's answer is not empty, the room runs one more step whose only offer is `bed`, with that answer in the `answer` slot. Her prose goes to `earlier_today`. When she chose `bed` herself, no closing step. Cost: at most one call a day. | B5 (the room); B2 leaves the hook |
| E4 | `person.social` has no `scene` slot | **Accepted:** the scene is the first line of `conversation`. | B4 |
| E5 | `judge.explained` for probe 3 | **Accepted** as a purpose. | B6 |
| E7 | Part A's compile rules (spans, blocks, `@@@`) | **Accepted.** B2 implements them; B4 compiles `prompts.md` into `world/prompts.json` with them. | B2, B4 |
| E8 | The journal's `today` line carries the hours and the car | **Accepted.** | B4 |
| E9 | Slot names of the harness-side purposes | **Accepted** as named in each template. | B4 |
| E10 | The identity card keeps the day-0 numbers | **Accepted.** | B4 |
| E11 | Six `judge.voice.*` purposes, one point each | **Accepted.** | B6 |

## B. people.md §9, for the build

| # | Point | Decision | Phase |
|---|---|---|---|
| P1 | The dream picks a fragment with a hidden-tension person every night | **Accepted:** the hidden-tension pick happens with p equal to the highest hidden tension ≥ 0.3 (life draw `dream:{day}:hidden`). | B3 |
| P2 | The card builder's substring rule and seed §3 in the second person | **Accepted:** a card sentence passes if it is a substring of a MODEL READS section after the pronoun map she→you, her→your, hers→yours, herself→yourself (whole words, case kept). | B4 |
| P3 | Trigger kinds and `asked_about:` ids | **Accepted:** three kinds, `outcome:<id>`, `agenda:<label>[= pass|fail]`, and plain words, each plain-words trigger compiled into one id `asked_about:<person>.<topic>` in `referee.social`'s list. The `referee.social` id pattern allows `.` after the colon, so `asked_about:marek.night_shift` and `secret_told:rysiek.manual` parse (B4b). The hand-written `world_src/triggers.json` maps every trigger's `when` text to structured kinds (outcome, option, agenda with result, project, secret_told, scene, asked_about); B4b mapped all 32 with none unmapped. | B4 |
| P4 | Override of the hour-before draw for the transfer pupil | **Accepted:** logged as a `draw` entry with `used_for: override` and the forced value. | B4 |
| P5 | An agenda item that moves a block (Teresa's exam moves Damian) | **Accepted:** `plan_day` reads agenda items with a `moves` field after the timetable and before cancellations. | B4 |
| P6 | A card whose `needs` reads a world draw | **Accepted:** a predicate `draw:<key> < p` evaluated in the world scope, so every fork agrees. | B4 |
| P7 | Two new effect forms (secret revealed by the event; social beat opened by a card) | **Accepted** in the forms `cards-people.md` uses: `{"other": {"who": id, "secret": id, "revealed": true}}` and `{"social": {"who": id, "now": true}}`. Contracts 7.1 gets both. | B4 |
| P8 | Parse the `needs` grammar | B4 parses `cards-people.md`'s grammar; B2's `needs_hold` handles flag and weekday only. | B4 |
| P9 | The pause after day 7 for letter 2 | **Accepted:** `run` stops after day 7 with status `paused_for_letter`. `fork` refuses until `world/letters/day-20.md` exists; it is then frozen into `world/` and hashed into `world_hash` (the version check treats the day-20 letter as an allowed addition). | B7 |
| P10 | The identity card grows to 1,000 words | Opus writes the additions in B4's prep (the body, the cannot-dos, two beliefs), then re-runs the planted-facts check. | B4 prep (Opus) |
| P11 | How a LOCAL question becomes `(entity, attribute)` for `town_fact` (left open by B4c) | **Decided (Opus, 2026-11-14):** when `librarian.query` answers LOCAL, a second life call `librarian.local` (temperature 0, thinking off, 8 words) gets her want and the register (one line per `index.json` entry: `id: name (aliases)`) and answers `<id> <attribute>` or `none`. Attributes are a closed list: `hours, address, price, timetable, phone, owner, sells, distance, year`. An id not in the index, an attribute not in the list, or anything else is `none`. `none` and news wants give the B.5 line "computer, no result"; no `new:<slug>` entity is made in phase 1. A match calls `town_fact(ctx, id, attribute, want)`; the `read` slot gets the B.3 LOCAL wording. The lookup counts against the 2 a day. One `(entity, attribute)` holds one fact, so a second question with the same pair reads the stored answer: that is the design (facts are timeless). | B5 |
| P12 | The search provider (contracts 7.10 left it to session 5) | **Decided (Opus, 2026-11-14):** English Wikipedia's search API (`action=query&list=search`) through the safe fetcher: free, no key, timeless pages, no news. It sits behind `search(q)`, so another adapter can be added later. Fake runs and tests use `ShelfSearch` over `shelf.jsonl` (no network). DeepSeek's web search is the fallback if Wikipedia proves too narrow in session 7; it costs a model turn per search. | B5 |
| P13 | Buying a looper by a lookup (people.md 6.1) | **Decided (Opus, 2026-11-14):** a non-LOCAL lookup whose want or query holds the word `looper`, while `overlock` is open and nothing is ordered, adds an offer line to the `read` slot with a price from a life draw (60 to 90 zł). The offer stays open for the rest of that free time; each later free step that day runs `referee.buy` on her text. `looper` → money from the tin (cause `formula:buy`), flag `looper_due_day` = day + 3 to 6 (life draw); at that day's start the flag `looper_bought` is set (cause `formula:post_arrival`). The p 0.5 that it fits is already the project's `fit_looper` p with a bought looper; it is not drawn twice. | B5 |

## C. Model and thinking per purpose

First values, all *tune* in session 7. Every purpose runs on `deepseek-flash` (CLAUDE.md: V4 Pro is routed to Flash and is not stronger).

| Purposes | Thinking | Temperature | Why |
|---|---|---|---|
| `person.*`, `other.<id>` | off | 1.0 | Her text is the life. Hidden reasoning would cost tokens on every call and plan her day in an analyst's voice before she writes it. |
| `referee.*`, `fragmenter`, `dream.strip`, `librarian.query`, `librarian.local`, `world.fact` | off | 0 | Closed mappings and copying; the parse and the default option catch errors. |
| `dream.recombine` | off | 1.0 | Contracts 5. Was 1.5; the live phase 0 run (session 6) broke into word salad at 1.5. |
| `world.render`, `others.advance`, `skill.ladder` | off | 0.7 | Plain description. |
| `judge.*` | on | (ignored with thinking) | Few calls, and a wrong verdict corrupts a measure. Check in session 7 that thinking mode returns the parse format. |
| `harvest.*` | off | 0.7 | Contracts 6.4. |
| `lens.games` | off | 1.0 | Contracts 6.4. |
| `cold.ideas`, `cold.diary`, `baseline.spark` | off | model default | They measure what a cold model usually says. |
| `probe.*` | off | 1.0 | The same settings as her life calls, so a probe answer is her answer. |

## D. Q2, the API route on the VPS

Still open; PLAN says it is decided before session 9. **Recommendation for then:** the VPS calls `api.deepseek.com` directly with the key in the service's environment, not through jbot's proxy, so the run's cost meter sees DeepSeek's own usage numbers. Nothing in phase 1 depends on it: the first runs are on the laptop.

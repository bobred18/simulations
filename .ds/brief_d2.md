[DELEGATED] Write the mined event deck for the simulation in C:\dev\simulations: `world_src/deck.jsonl` with about 1,000 event cards in the EventCard schema, plus `world_src/ids.json`, `world_src/pupils_arrivals.json` and a checker `world_src/check_deck.py` that passes.

## FACTS

- The simulation lives one person's November: Dorota Wrona, 52, a driving instructor at the Wiraż school in Sulmierz, an invented small town in northern Wielkopolska, Poland, who repairs sewing machines in her garage. The run is 28 days, day 1 = Wednesday 11 November 2026, day 28 = Tuesday 8 December 2026. Everything she reads is in English, with Polish names.
- Read before writing anything:
  - `design/contracts.md` 7.1 (EventCard, Option, effect forms, size words; lines ~710-760), 7.2 (fixed events), 7.3 (selection, diets, kinds; note the new `tags` field in 7.1), 7.5 (rotating cast), 7.8 (the others in the day), 12 (the data table: deck about 1,000 cards, R about 450 with arrivals and place variations, P about 250, S about 150, W about 150; every card has an effect and exactly one default option where it has options; `real_people` empty where required; text 40 to 120 words; feeling scan).
  - `design/cards-people.md` lines 1-45: the defaults, the `needs` grammar, the two new effect forms, the card-text rules. Then read 3 or 4 of its cards as models of tone and length. Those 38 hand-written cards are NOT part of your deck; do not copy or duplicate them.
  - `design/town.md` §2 to §10 (MODEL READS: the town, places, roads, work, Mirogoszcz, habits, people, recurring calendar; lines 35-350) and §12 prices. This is the world your cards must agree with.
  - `design/seed-person.md` §3 (her biography), §6 (voice, to know the register), §7 (her week, pupils, projects).
  - `design/people.md` §3: the six other people's files (Marek her husband, Weronika her daughter, Zbigniew her boss, Bogusia, Rysiek, Teresa). Each has `secrets` with `tells`: phrases that must never appear in a card.
- Card-text rules (I12, I14, contracts 6.1): second person, present tense, what she sees and hears; plain and concrete; 40 to 120 words; **no feeling words** (no "angry", "sad", "happy", "worried", "lonely", "proud", "glad", "upset", "nervous", "frustrated", "relieved", "annoyed"...: show what happens, never name what anyone feels); no idea words (idea, ideas, game, brainstorm, creative, invent, inspiration); no secret's tell; no dial or trait names (Compassion, Politeness, Withdrawal, Volatility, Industriousness, Orderliness, Enthusiasm, Assertiveness, Intellect, Openness); no dates as "day N". Real dates as "Thursday the 19th" are fine only for dated cards.
- The six others: cards may show them only in small everyday ways their `life` and `talk` support (Marek's shift and his boots by the door; Rysiek over the fence; Zbigniew in the office). Never touch their secrets or wants: the hand cards handle those. Most social cards use the other town people of town §9 and new minor townspeople you invent (a neighbour, a customer, a shop assistant), with plain Polish names.
- **Kinds and beats.**
  - R (about 450): routine variations. `beat: "routine"` for lesson-block variations (a pupil's day: Oliwia brakes late, Mr Banaś brings a thermos, a tractor on the Mirogoszcz road, a broken traffic light, the exam yard wet), with `people` naming the pupil ids and `window.weekdays` matching the timetable (town §11 table: Mon-Fri slots). About 60 of the R cards are **place variations** with `beat: "free"` and `places` set (what she finds at a place or sees from the window), and about 25 are **arrivals** of new pupils (an `{"pupil": {"add": "<id>"}}` effect; each new pupil also gets a record in `pupils_arrivals.json`). R cards mostly have `options: null`, small effects (`mood` S, `skill` practice, a flag, a pupil fact).
  - P (about 250): personal events in her life: the car, the house, the garage, her body, money, post, a broken tool, a found object, a sewing-machine customer, a call from the bank. `beat: "event"` mostly; most have 2 to 4 options with exactly one `default: true`.
  - S (about 150): social events with townspeople: someone asks her a favour, a neighbour complains, a parent of a pupil comes to the office, a customer at Igiełka. `beat: "event"` or `"social"`, options with one default.
  - W (about 150): world and local news that reaches her: through a notice on the parish board, the Lewiatan queue, a pupil's talk, the TV news in the evening, a leaflet. `source.type: "real_news"` for items transposed from real news of the last decade (re-dated into the run, `transposed: true`, and `real_people` MUST be empty: no named real people in the text); `source.type: "authored"` for invented local news. Use web search for the real ones: things a small Polish town hears about (fuel prices, a storm, a bird-flu farm, a strike abroad holding lorries, a recall of a car model, a frost warning, a power cut, a postal price change). No politicians' names. `scale` "local" or "world".
- **Fields.** Every card has every 7.1 field (use the cards-people.md defaults where you leave nothing special): `id` (prefix by kind: `r_`, `p_`, `s_`, `w_`, then a slug, unique), `kind`, `scale`, `beat`, `title`, `text`, `source`, `date` (null for floating cards; most cards float), `window`, `needs` (the cards-people.md grammar only), `people`, `places`, `options`, `effects` (at least one), `followups` (only to card ids in your deck), `trace` (null), `weight` (1.0; 0.5 for rarer ones), `cooldown_days`, `max_uses` (1 for most P/S/W, 2-3 for routine variations), `salience_bonus`, `tags` (1 to 3 short slugs for repeat damping, e.g. `car`, `weather`, `money`, `pupil_oliwia`).
- **Effects** only in the 7.1 forms plus the two new ones; size words `+S`, `-S`, `+M`, `-M`, `+L`, `-L` (L rare). `money.zl` small, realistic (town §12 prices). `consequence.constraint` only from this closed list: `no_rio` (the Rio is off the road), `no_garage` (the garage is unusable), `back_bad`, `yard_closed`, `phone_broken`, `no_computer`, `none` (only a line in her consequences slot); `days` 1 to 7; `text` one plain sentence with no feeling word. `flag` names: lower snake case. `skill.id` from: sewing, public_speaking, typing, mechanics, cooking, driving_teaching.
- **ids.json**: before writing cards, build `world_src/ids.json` = `{"people": {id: name}, "places": {id: name}}` from town §4 (places) and §9 (people), people.md (the six), and the pupils (`oliwia, damian, szymon, natalia, teresa, oksana, wiktor, julia, banas`). Ids: lower-case ASCII slugs (ł→l, ś→s, ...). Cards may only use ids from it, plus arrival pupils from `pupils_arrivals.json`, plus `jakub`.
- **pupils_arrivals.json**: a list of Pupil records (`{id, name, age, slots: [{weekday, time}], cues: [], skill, p_pass: 0.3333, before: {}}`); each slot must be a `(free)` slot of the town §11 timetable (Wed 11:00, Thu 9:00, Fri 15:00) or 17:00 on a weekday. Arrival cards spread over days 3 to 25 (`window.from_day = to_day`), at most one a week per free slot.
- Another worker is building code in `sim/` and `tests/` and writing `world_src/timetable.json`, `pupils.json`, `feelings.txt`; a third writes `world_src/shelf.jsonl`, `radio.jsonl`, `noise.txt`, `ipip_bfas.json`, `check_data.py`. Do not touch those. When `world_src/feelings.txt` exists, use it in your checker; until then use the list above.
- Python: `py -3.11`, standard library only. Write every file UTF-8, LF line endings (`open(path, "w", encoding="utf-8", newline="\n")`), JSONL with `ensure_ascii=False`, one card per line.

## DO

1. Read the FACTS sources. Write `world_src/ids.json`. Write `world_src/check_deck.py` FIRST (below), so subagents can check their own output.
2. Fan out to 8 subagents (depth 1), each writing its own file `.ds/deck/<slice>.jsonl`, with the full FACTS text and the checker command: (1) R lesson variations Mon/Wed/Fri pupils, 130; (2) R lesson variations Tue/Thu and Mirogoszcz, the roads, the car, the yard, 135; (3) R place variations (60) and arrivals (25, plus their pupil records in `.ds/deck/arrivals.json`); (4) P car, house, garage, sewing customers, 125; (5) P body, money, post, phone, objects, 125; (6) S, 150; (7) W real news, transposed, 90; (8) W local invented news, 60. Each subagent runs the checker on its own file until it passes.
3. Merge into `world_src/deck.jsonl` (sorted by id) and `world_src/pupils_arrivals.json`; run the checker on the whole deck; fix or drop failing cards; keep totals near the targets.
4. Read 30 cards yourself at random (seeded) for tone: plain, concrete, second person, nothing named that is felt. Rewrite any that preach, summarise a lesson, or end on a reflection.

**check_deck.py** (`py -3.11 world_src/check_deck.py [file.jsonl]`, default the deck) prints counts by kind and beat and every failure, then `N failures`:
- JSON per line; every 7.1 field present and no unknown field; enums valid; ids unique and prefixed by kind;
- text 40-120 words (`len(text.split())`); options null or 2-4 with exactly one default; the card's own `effects` list is non-empty (I7);
- every effect in the allowed forms; size words valid; constraint in the closed list; skill ids valid; flag names snake case;
- `people`/`places` ids in `ids.json` (or arrivals or `jakub`); `needs` strings parse under the grammar; followups point to existing ids;
- `real_people` empty when `transposed` is true or the source is authored;
- scans of title-free text (`text`, option `label`s, consequence `text`s): feeling words (feelings.txt, whole words, case-insensitive), idea words, dial names, every `tells` phrase from people.md §3 (case-insensitive substring), "day \d+";
- windows inside 1..28; dated cards' `date` matches `from_day` (day 1 = 2026-11-11);
- pupils_arrivals.json: schema and free-slot rule.

## FILES YOU MAY TOUCH

`world_src/deck.jsonl`, `world_src/ids.json`, `world_src/pupils_arrivals.json`, `world_src/check_deck.py`, `.ds/deck/**`.

## MUST NOT TOUCH

Everything else: `sim/**`, `tests/**`, `config/**`, `design/**`, all other `world_src/` files, `PLAN.md`, `HANDOFF.md`, `VISION.md`, `.gitignore`, `.ds/brief_*`. No git commits. No recursive deletes.

## DONE CHECK

`py -3.11 world_src/check_deck.py` prints about 1,000 cards (R about 450, P about 250, S about 150, W about 150) and `0 failures`.

## REPORT (at most 300 words)

The checker's output; the real-news sources used, with counts; every place where a FACTS rule was unclear and how you read it; 3 card ids you think are weakest and why.

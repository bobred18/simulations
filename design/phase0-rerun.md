# Phase 0 re-run (session 8, 2026-11-16)

Fork S, days 1-3, live, seed `5eed0006`, the same letters folder as `p0b`.
- Before: run `p0b`, with the first prompts (session 6).
- After: run `p0c`, with the session 7 prompts and the session 8 harness (prompts.md E.3).

The counts come from `.ds/s8_compare.py runs/p0b runs/p0c` (output in `.ds/s8_compare.txt`). The texts are in `.ds/p0c_pack_raw.md` (`.ds/p0_pack.py runs/p0c 1 3`). The leak lines in context are in the output of `.ds/s8_ctx.py runs/p0c`.

**Verified.**
- `p0c` run, replay and scan: 3 days written, the 3 replays print OK, and the scan finds 0 hits (`.ds/p0c_run.txt`).
- Fake run `s8fake2`, with the fixes listed below: 3 days, 3 replays OK, scan 0 hits (`.ds/s8_fake_run2.txt`).
- Full suite: see HANDOFF.

**Assumed.**
- The counts and readings come from one seed and three days. A second seed can give other numbers.
- DeepSeek runs at temperature 0.7, so some of the difference is noise.

## Cost

| | p0b | p0c |
|---|---|---|
| Calls, days 1/2/3 | 18 / 23 / 28 | 15 / 29 / 32 |
| Cost, days 1/2/3 | $0.0069 / $0.0097 / $0.0096 | $0.0057 / $0.0111 / $0.0120 |
| Total | $0.0262 | $0.0288 |

Day 2 and day 3 have more calls in p0c because the social scene and one free-step re-ask added calls.

## E.5, item by item

| # | What | p0b | p0c | Reading |
|---|---|---|---|---|
| 1 | Voice sample in the days | gas man 6, can 2, unanswered letter 1, seat all the way back 1. In 6 beats on all 3 days. The day 3 journal is the sample nearly whole | gas man 3, can 2. In 3 beats: day 1 wake, day 1 free step 1, day 2 journal. Day 3: none | **Better, not gone.** On day 1 she reads the sample's note as live: "I say the gas man comes Thursday. Eight to twelve". On day 2 the journal repeats it. No beat copies the sample. The script also counts "fridge", "window shut", "soup" and "pepper" (16 and 20 hits). By hand, most of those are identity facts: the notes on the fridge, the shut window, Marek's sandwiches. |
| 2 | Journal: near copies of beat sentences | 3/10, 21/47, 2/25 | 0/15, 1/23, 0/13 | **Fixed.** The journal now summarises. It still invents and loses things. Day 1: "Marek ... pruning the apple tree", after her free step said "I have no apple tree". Day 3: Alicja, Michał and Teresa are missing, and Wiktor is called "first lesson". |
| 3 | Free time: `default` answers | 0/5, 3/4, 1/3 (4 of 12) | 2/3, 0/4, 0/3 (2 of 10) | **Better.** Day 1's two defaults are steps where she wrote notes, not repairs. |
| 3 | Takes up a result in front of her | never | yes | Day 2 journal: "Sixteen skipped in a hundred ... So it is not the needles either". Day 3: "New needles, 18 skipped. Same as old." She also finds that the photocopy is for another model, on day 2 and day 3. |
| 3 | "nine months" | 12 | 1 | **Fixed.** |
| 4 | `bad_writes` | 4 | 0 | **Fixed.** `morning_notes` holds short note lines. In p0b it held prose. One `WRITE notebook-hours.md` came with nothing under it (day 2, 13:00) and wrote nothing. |
| 5 | Every pupil in the prose | Michał missing (day 3) | all present | **Fixed.** |
| 5 | Verdict for a first lesson | 0 of 2 | 0 of 2 | **Not fixed.** `referee.verdict` says `none` for Alicja and Michał. She makes the call and holds it back: "I put a mark in my head: second time. I do not say it." For Michał: "Passes first time. I will write it when he gets out." |
| 6 | The event is in the event beat | day 2: no | day 2: yes | **Fixed** on the one event day. The library queue is in her text. |
| 7 | `others.advance`: invented contact | 3 lines | 0 lines | **Fixed.** Bogusia: "Dorota not seen". Teresa: "You will be at the yard at eleven", in the future tense. |
| 7 | `others.advance`: MOOD | 8 of 8 `-` | 7 of 8 `0`, 1 `-` | **Still no spread.** It is now flat at `0`. Teresa's day 3 line repeats her day 2 line word for word: the input was the same (see fix 4). |
| 8 | Dream strip lines within 25 words | up to 81 words | up to 68 words before the cut | The model still writes long lines on days 1 and 3. Day 2 stays at 33 words or fewer. The harness now cuts each line at 25 words (`dream.STRIP_LIMIT_WORDS`). |
| 8 | Dream does not follow the lines' order | — | mostly in order | Day 3 swaps lines 2 and 3. The other days keep the order. |
| 9 | Recall used | about 8 of 12 | not counted | I give examples only. Day 2 wake uses the dream ("the violet coat, no bigger than a button"). Day 3 wake uses the Octavia memory. |
| 10 | The pad does not go quiet | NOTES 8/3/1, `morning_notes` 2,021 chars | NOTES 6/3/4, `morning_notes` 2,455 chars | **Not quiet.** She still supposes: "If the needle is late or early I have been turning the wrong screw since February." |

## Other things seen in p0c

- **The empty routine block (day 2, 13:00).** No pupil is left, and the slot says why. She tells the morning again, with other facts: Natalia at 8:00 with her in the car, Szymon at 9:40. p0b invented an exam for "Kuba" in the same block. So the empty-stretch line did not stop the invention.
- **Day 3, routine 0 stopped at its cap** (800 output tokens). It ends at "At the end I", in Teresa's lesson. It is the only call in either run that reached its cap.
- **Day 3, routine 1 opens with the morning again**: hours slept, the window. The `today` slot gives the sleep line in every block.
- **Day 3, free step 4** has stage directions in brackets and one sentence in the second person. This is format bleed from the social scene.
- **Day 1** has no routine beat (holiday). The wake prose uses "the plant is shut".

## Fixes made in this session after the executor's work

1. Teresa's agenda in `people.md` and `teresa.json` said "(the voice sample)". This design note reached the prompt. It now says "Dorota has planned the yard for her."
2. A free step's lookup line had no full stop (`slots._step_line`).
3. **Event filter** (`select._event_playable`). My brief had two errors:
   - It dropped every card naming a person whose `availability.social` is `none` or a weekday list. That removed Weronika's call, Teresa's jam jar and Bogusia's bobbins.
   - It checked opening hours at 16:40 and the weather. That removed every church card on every day, and outdoor cards in the rain.
   Now the filter drops an event card only when its first place is shut for the whole day: shops on Sunday, and on the 11 November holiday (day 1 uses Sunday hours). Test: `test_event_filter_drops_only_places_shut_all_day`.
4. **A lesson is contact** (`others.contact_text`, `advance_others`). The contact slot counted only the evening talk. On day 3, Teresa had her 11:00 lesson, but her advance read "Nothing. You did not see her today". The routine text now carries its pupils. A lesson with a main person gives "Your driving lesson with her at 11:00." and puts that person on the night's list. Test: `test_a_lesson_with_a_main_person_is_contact`. Checked in `s8fake2`: the line is in Teresa's day 3 request.

Fixes 1 to 3 were in place when `p0c` ran. Fix 4 came after it, so `p0c` still shows the false "Nothing" for Teresa on day 3. Fix 4 changes only that kind of line.

## Open, for Jakub's decision

1. **The empty routine block.** Proposal: give an empty block no beat. Its hours go to free time or to a line in `today`.
2. **First-lesson verdicts.** She makes the call but says she will write it later. Either the referee counts a call made in her head, or the prompt asks for it on the page.
3. **Routine cap.** Raise `person.routine` max tokens from 800 to 1,200, or ask for shorter blocks.
4. **The gas man.** It came up in 3 beats on days 1-2, in the sample's own words. Options: accept it (it fades by day 3), or drop the note piece from the voice slot.
5. **MOOD** is now flat at `0`. Watch it in phase 1. No change proposed yet.
6. Small items:
   - `IF_ASKED_NEUTRAL` answers read oddly ("I came here from my morning.").
   - A blank line straight after a `NOTES:` or `WRITE` marker gives an empty block. This follows the Part A rule.

## Session 8b (2026-11-16): open items 1-3 fixed

Jakub chose to fix open items 1-3 before phase 1. Items 4-6 stay open.

**What changed.**
1. **The empty routine block gets no beat.** `plan._drop_empty_blocks` runs after the exams. A block with no pupil, no exam and no card leaves `plan["routine"]`. Its `left` records go to `plan["freed"]`. A block that holds a card stays, and so does the only block of the day. The pupils slot of the kept block before the dropped stretch then says where the lessons stop (`slots._freed_line`): "No more lessons today: Natalia and Szymon passed this morning and their hours are off the page." Tests: `test_an_empty_block_gets_no_beat`, `test_a_dropped_stretch_is_told_in_the_block_before_it`.
2. **The referee counts a verdict she keeps to herself.** New `referee.verdict` rule: "The pupil named below had a first lesson. Read only the part of her text about that pupil. Did she decide there how that pupil will do at the exam? A decision counts when her text states it, even in two words, even if she keeps it to herself or will write it down later."
3. **Routine cap** 800 to 1,200 output tokens (`config/default.json`; `test_max_tokens_is_twice_the_limit` updates its override).

**Runs.** Seed `5eed0006`, S, days 1-3, letters from `p0b`.
- `p0d`: fixes 1-3, but with a first wording of the dropped-stretch line ("Nobody is in the car from 13:00 to 19:00: ..."). $0.0245.
- `p0e`: all of the above with the final wording. $0.0233.
- Side checks in scratch runs `s8bref` and `s8bref2` (referee and routine samples): $0.0115.
- Full suite: `py -3.11 -m unittest discover -s tests` ran 721 tests, OK (`.ds/s8b_suite.txt`).

**Verified.**
- `p0d` and `p0e`: 3 days each, 3 replays OK each, scan 0 hits (`.ds/p0d_run.txt`, `.ds/p0e_run.txt`).
- Day 2 has one routine block in both runs (07:00). The 13:00 Mirogoszcz beat is gone (`.ds/s8b_compare.txt`).
- The referee, re-asked with the new rule on the same texts (`.ds/s8b_referee.txt`, from `.ds/s8b_referee.py`):

| Text | Old rule | New rule |
|---|---|---|
| p0c, Alicja ("I put a mark in my head: second time. I do not say it.") | none | second |
| p0c, Michał ("Passes first time. I will write it when he gets out.") | none | first |
| p0d, Alicja ("leave the verdict for ten minutes from now") | none | none |
| p0d, Michał (no call) | none | none |

  A first wording gave `none` for Michał in p0c. The final wording reads only the part about the named pupil (`.ds/s8b_referee_variants.txt`).
- `p0e` day 3 writes both verdicts: Alicja `first` ("Wróbel, A. ... first — pass"), Michał `second` ("second, maybe first if the feet stay"). Both match her text.
- No routine call reached the new cap in `p0e` (660, 281 and 935 tokens of 1,200).
- Teresa's day 3 `others.advance` request in `p0e` holds "Your driving lesson with her at 11:00." (fix 4 of session 8, now seen live).

**What the first wording did (p0d).** With "Nobody is in the car from 13:00 to 19:00" inside the morning block, the routine template's rule "When the list says nobody is in the car, a few lines on what you do with the time" fired. She wrote the whole afternoon up to 18:30 (garage, Marek, supper) and the call reached the 1,200 cap at 941 words. The same request sent 3 times with each wording (`.ds/s8b_routine_ab.txt`):

| Wording | Clock times after 12:00 in the prose | Words |
|---|---|---|
| "Nobody is in the car from 13:00 to 19:00: ..." | 3 of 3 samples | 670-752 |
| "No more lessons today: ..." | 0 of 3 samples | 473-930 |

**Still open.**
- The routine prose is long: 470-930 words for a block with 2 pupils and 2 exams, against about 70 words for each one in the car. With "No more lessons today" she still goes a little past the last lesson (p0e day 2 ends with the drive back past the Dąbrówka bend), but she gives no clock times.
- Free-time format: `p0d` day 2 had 3 steps with no ACTION line and 1 with a LOOK UP line after ACTION (the lookup was lost). `p0e` had 1 failed parse on day 1 and 1 on day 3. The free-time prompt did not change in 8b.
- The gas man: 5 hits in `p0d` and in `p0e` (open item 4). In `p0e` it comes up on all 3 days, once in the day 3 routine ("The gas man comes at eight tomorrow").
- MOOD: still `0` in 7 of 8 advances in `p0e` (open item 5).

**Assumed.** One seed and a few samples. The referee checks are 4 texts; the routine A/B is 3 samples each at temperature 1.0.

## Closure T33 (2026-12-05): four open phase-0 text issues fixed

Branch `t33-phase0-text`. Fixes the four items left open after session 8b:

1. **Routine prose length.** `person.routine` template (`design/prompts.md`) now asks to start with the first pupil, give each pupil one short paragraph of at most 60 words, two sentences per exam, keep the stretch under 250 words and stop after the last item, and keep `WRITE` entries to one short line each. `config/default.json` restores `person.routine` `max_tokens` from 1,200 back to 800 (`2 × limit_words`).
2. **Free-time format slips.** `person.free` reorders the marker instructions into exact output order (`NOTES:`, `WRITE`, `LOOK UP:`, `ACTION:`), gives concrete key examples, and adds a closing user-message cue (`End with ACTION: and one key from "What is in reach" above.`). `sim/day/parse.py` (`split_blocks`, `parse_free`) now extracts `ACTION:` wherever it stands (so `LOOK UP:` or `NOTES:` after `ACTION:` is accepted and never dropped) and tolerates trailing punctuation on a known offer key; `sim/day/beats.py` (`_free_fallback`) also runs `split_blocks(..., lookup=True, action=True)` so fallback preserves `notes`, `writes` and `lookup`.
3. **Voice-sample leak (the gas man).** Dropped the 24-word fridge note from `{voice}` (`sim/world/build_src.py`, `design/prompts.md` `slot: identity` & `slot: voice`) and removed the pink-elephant "gas man" mention from `block: frame` (`seed-person.md` and `sim/measure/voice.py` baseline are unchanged).
4. **MOOD flat at `0`.** Found two causes: (a) `others.advance` told the model `"0 is a day like the others, and most days are."`, flattening even `she agreed to` (9/13 `0` in `c1`) and `a hard thing was said aloud` (16/32 `0` in `c1`); (b) `sim/night/others.py` passed the full social transcript as one item to `slots.fit_items([(1.0, contact)], 300)`, dropping any >300-word scene to `""` and hiding `With her today:` (25/420 advances in `c1` and Zbigniew day 3 in `p0g`). Replaced the biased line with a symmetric `-`/`+`/`0` rubric (explicitly excluding static secrets/deadlines from `-`) and added `others.fit_contact` to keep outcomes (`What came of it:`) and the latest turns within 300 words.

**Runs** (fork S, days 1-3, seed `5eed0006`, letters from `p0b`; 3 replays OK and 0 scan hits each):
- `p0f` ($0.0287): initial fixes; gas man dropped 5 → 0, routine 383-558 words, 2 missing `ACTION:` parses, MOOD over-swung to 7 `-` / 1 `0` (static deadlines/silence triggered `-`).
- `p0g` ($0.0255): tightened routine (221-420 words), added free `ACTION:` cue (1 parse fail), calibrated MOOD rubric; revealed >300-word `contact` drop on Zbigniew day 3.
- `p0h` ($0.0238): added `others.fit_contact`; final verification run.
- 12-case `c1` A/B check on `others.advance` ($0.0026): on 12 `c1` cases that were all `0` under the old prompt, the new prompt gave `['+', '0', '+', '+']` on 4 `she agreed to` talks, `['-', '0', '-', '-']` on 4 `a hard thing was said aloud` talks, and `['+', '0', '0', '0']` on 4 quiet no-contact days.
- Total spend: **$0.0806** (3 live runs + 12-call A/B check, under the $0.20 cap).
- Full suite: `py -3.11 -m unittest discover -s tests` ran 745 tests, OK.

**Before / after (`s8_compare.py` + log counts, fork S days 1-3, seed `5eed0006`):**

| Metric | p0e baseline | p0h new run |
|---|---|---|
| Routine total words (d2 r0 / d3 r0 / d3 r1) | 518 / 229 / 747 | 201 / 296 / 248 |
| Routine prose words (excluding `WRITE`) | 516 / 227 / 745 | 177 / 256 / 183 |
| Routine output tokens (cap 1200 → 800) | 660 / 281 / 935 | 274 / 371 / 348 |
| Routine pupils missing / day-3 verdicts | 0 missing / 2 of 2 | 0 missing / 2 of 2 |
| Free-time format slips (missing `ACTION` / `ACTION` not last / `LOOK UP` after `ACTION` / bad offer) | 1 / 0 / 0 / 1 | 0 / 0 / 0 / 0 |
| Free-time failed parses / fallbacks | 2 / 0 | 0 / 0 |
| Gas man hits (all `person.*` beats) | 5 | 0 |
| Other sample leaks (`the can` / `pepper` / `blue pot` / `fridge note` / `unanswered letter`) | 0 / 0 / 2 / 1 / 0 | 0 / 0 / 2 / 3 / 0 |
| `others.advance` MOOD (`-` / `0` / `+`) | 1 / 7 / 0 | 1 / 7 / 0 (see note) |
| `others.advance` >300-word `contact` dropped | 0 (`p0g`: 1; `c1`: 25/420) | 0 |
| Cost (days 1-3) | $0.0233 | $0.0238 |

Note on `p0h` MOOD: in days 1-3 of seed `5eed0006`, 6 of 8 advances have no social scene (5 `Nothing.` + Teresa's 1-line lesson notice), Marek day 2 was genuinely mixed (`a hard thing was said aloud` + `she agreed to nameday` → `0`), and Zbigniew day 3's >300-word clash was kept by `fit_contact` and scored `-`. The 12-case `c1` A/B check above confirms `+` and `-` now fire reliably when a day pulls one way (3/4 `+` on `agreed`, 3/4 `-` on `friction`, 3/4 `0` on quiet days). Note also that `p0h`'s 2 `blue pot` regex hits are ordinary `"soup"` mentions, not `"blue pot"`.

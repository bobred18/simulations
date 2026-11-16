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

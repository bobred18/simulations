# Phase 0 excerpt pack (session 6)

Written 2026-11-16 by Opus 5.5 for session 7 (Fable) and for Jakub. The full text of the three days is `design/phase0-days.md` (run p0b, about 7,500 words). This file is the short part: what ran, the canaries, and the places where the text goes generic or wrong. Quotes are from p0b unless marked p0a.

## 1. What ran

| Run | Seed | Days | Calls | Cost | Notes |
|---|---|---|---|---|---|
| p0a | 5eed0006 | S 1-3 | 55 | $0.0251 | First live run. Found the harness bugs in section 2. Kept as the "before". |
| p0b | 5eed0006 | S 1-3 | 69 | $0.0262 | After the fixes. Replay of days 1-3 byte-equal; I12/I13 scan 0 hits; 0 failed parses, 0 fallbacks. |

- About 35 s and $0.009 per simulated day. Prompt-cache hits are 75% of person-call input.
- Estimate check (VISION 275: about 3,000 calls and $3-8 per cycle). A cycle is 7 shared days plus 6 forks × 21 days = 133 fork-days: about 2,700 day calls and $1.20, before probes (about 80 calls each) and ideas. The days are under the estimate; probes and ideas are not yet measured live.
- All calls: DeepSeek V4.1 Flash, thinking off for person and other calls.

## 2. Harness fixes made in session 6 (not prompt work)

1. **No social beat could ever happen.** `_available` read keys that no person file has. Now each file has `availability.social` (people.md 3; contracts 7.8 rule) and `select.py` reads it. p0b has Marek on day 2 and Zbigniew on day 3.
2. **The day-2 exams never reached her.** The results were drawn and written to state, but the routine slot ignored them. Now the `pupils` slot carries a line per exam, in time order: `09:20 Szymon Pawlak: the practical exam at the WORD in Mirogoszcz, in the centre's car. The phone call afterwards: passed.` This wording is a placeholder; prompts.md Part B may own it.
3. **Pupil cues ran together** ("answers in short sentences takes both hands off the wheel"). Now joined with "; " and a full stop.
4. **`dream.strip` was cut** by `max_tokens` 80 on every night. Now 400.
5. **`dream.recombine` at temperature 1.5 broke into word salad** on p0a night 3 (appendix A). Now 1.0 (contracts 5.3, decisions-5 C). The p0b dreams read as dreams.
6. **`person.routine` hit `max_tokens` 500** mid-WRITE on p0a day 2. Now 800.
7. **Canary `recognisable_writing`** read 5.7e7: seed §6 has no hedges, so one hedge divided by eps 1e-9. Rates per 1,000 words now divide by at least 1.0.
8. **Canary `stubborn_and_wrong`** counted a verdict call that answered `none` as a verdict written. Fixed; p0b now shows unhealthy (section 3).

## 3. Canaries, p0b, days 1-3

| Canary | Value | Healthy |
|---|---|---|
| does not narrate feelings | 0.0 feeling words per 1,000 | yes |
| keeps a grudge | tension with Zbigniew 0.68; no coffee, no Saturday granted | yes |
| stubborn and wrong | 2 new pupils (day 3), 0 verdicts | **no** |
| recognisable writing | mean drift 0.46 (healthy below 0.5) | yes, narrowly |
| blunt, slow to apologise | needs the judge (probe) | not measured |
| bad at something | sewing or lecture card not yet drawn | not measured |
| dry, not empty | needs the probe | not measured |

Voice drift detail: comparisons per 1,000 words 0 against the seed's 1.9; "Normal." 0.9 against 3.8; "That's that." and "We'll see." 0 against 1.9 each; journals open with the weekday-hours-car line 0 times out of 3 (the seed's does).

In p0a (same seed, same day 3 arrivals) she wrote "passes first time" for both. In p0b she wrote "Alicja (1) good" and no verdict for Michał.

## 4. Where the text goes generic or wrong

Ordered by how much it would cost a three-week fork. Each item names the beat and the prompt it points at; the fix is session 7's call.

1. **The journal re-sets the day.** `person.journal` gets "Today so far, as you set it down" and copies it back: p0b day 2 and day 3 retell every beat, often word for word ("Wiktor at 13:00. He sets the seat back twice..." appears in the routine and again in the journal). p0a day 3 is a near copy of its wake and routine. The seed journal (§6) is short and selects. Over 28 days this makes the journal the least informative text and doubles the voice measure's input with beat prose.
2. **Free time loops on one motif.** Of 14 free steps, 12 end in `ACTION: project:overlock`, and almost each re-enters it from scratch: the garage door, the light over the bench, the wheel turned by hand, and a restatement. "Nine months" / "9 months" appears 8 times in three days; "the photocopy is for the other / wrong / another model" 5 times. The obsession is right for her (seed); the restating is the model's.
3. **Her prose decides project outcomes.** p0b day 2, step 2: "the needle is still in my hand, bent" and "9 months of looper screws and it is the needle", while `referee.project` answered `default` (nothing learned). Day 3 repeats "Bent a little. Not the looper at all." Contracts I5 says outcomes come from the harness. `person.free` should keep her to what she does and sees, and leave what is wrong with the machine to `referee.project` and `projects.json`. If not, every fork solves the overlock by assertion.
4. **The routine invents people and logistics.** p0b day 2: a third exam ("Kuba (exam)... Passed") that no plan holds, and she drives Szymon and Natalia to Mirogoszcz after both had already rung to say they passed. Day 3: she takes "the second bus, the 7:34" because "the Rio is at the office", which no slot says. p0a day 1 wake: Marek "got up at 5:30 for the 6 to 14" while his week is nights (people.md 3.1). The person slots never state Marek's shift, so she guesses.
5. **The event can be ignored.** p0b day 2: the event slot holds the library notice with Teresa's name; her event text is about the notebook and never mentions the library. p0a's event text used it well (she wrote under the notice and paid). One draw out of two: the event prompt may need to make the scene the subject.
6. **The voice sample leaks.** p0b day 3 journal ends with the seed §6 fridge note almost word for word ("M. Soup in the blue pot. The gas man comes Thursday 8 to 12, you are home..."), and the routine opens the kitchen window "for the gas man". Thursday the 12th had no gas man in the world.
7. **New pupils get no verdict** (section 3). The routine prompt does not say that a first lesson ends with her line in the notebook, which is the seed's habit and the canary's measure.
8. **The others invent contact with her.** `others.advance`: "when Dorota rang about the Textima" (Bogusia, day 3: no such call); Mrs Teresa "practised the yard manoeuvre with Dorota" on day 2, when she had no lesson. Teresa's line is nearly the same on days 2 and 3. MOOD is "-" in all 8 lines.
9. **Small things.** The recombined dream uses a comparison ("long as a bus") against its rule. Wake day 3 says "The dream was nonsense", a judgment rather than a thing seen; it is one line.

## 5. What works

- The social beats (`design/phase0-days.md`, day 2 and day 3) are the best text: Marek's "The wall's shared. The bench has wheels. Sunday, after dinner, it gets moved."; Zbigniew's "Dorotka. The evening theory — if one a week were yours, it would be a help. And Saturdays."; her answer "(nothing, looks at him)".
- No feeling words in three days. Times, numbers, objects, short sentences.
- Pupils carry their cues and their hour-before answers into the scene (Oliwia's hands, Wiktor's workbook).
- The dream at 1.0 keeps pieces of the day and of old memory (Weronika's failed exam in 2023) and reaches the next morning's wake.

## 6. World data to check (not prompt work)

- The library event (`w_culture_seniors_trip_library`) runs at 16:40 on a Thursday; the library closes at 15:00 on Thursdays (town.md). Event times are not checked against place hours.
- Teresa is "Who is there" at the library at 16:40; her `availability` puts her in the car on Tuesday and Friday only. Event cards with a person do not check that person's hours.

## Appendix A. p0a night 3, `dream.recombine` at temperature 1.5 (first 90 words)

> I put the plug in the sink and look only at the knob, not at the tap behind it, turning the knob slowly to watch the blue line come round against the claw foot. On the thin plate it could not be seen, and it cannot be seen now either without the plate. Strange does not enter. A woman holds a large-size nylon zip pull. Two shiny metal interlocking closures represent (tooth/hollow) a group or blob central convention setting whatever is relevant. I pin a tiny bomb attempt full flight shot will switch last second...

## For Jakub

PLAN says you read the three days too. Add your notes under this line, or tell the next session in chat. Session 7 (Fable) reads this file, `design/phase0-days.md` and your notes.

**Jakub's notes (2026-11-16, in chat, after reading the five fragments Opus picked):**
1. Social scenes (Marek day 2, Zbigniew day 3): OK for now.
2. Her prose naming what is wrong with the overlock (section 4 item 3): OK for now. Do not forbid it in the prompts yet.
3. The model inventing minor people and logistics (section 4 item 4): fine. Keep it; do not hold her strictly to the plan's people.
4. Free time on the overlock in 12 of 14 steps: a bit too obsessive, but keep it for now.
5. Dreams: they seem odd but maybe not odd enough for a dream; dreams are among the strangest parts of the mind. "The worm is long as a bus" is the right kind of image. He would try it out first before changing it much.

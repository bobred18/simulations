# Build log: session 5, the dsh trial

PLAN session 5 asks for the trial's numbers (VISION 18): findings per review, briefs sent twice, and the share of the Claude window used. One row per build phase.

| Phase | Brief | dsh time | dsh tokens (in / out / cache read) | Tests | Review findings | Sent twice | Fixed by |
|---|---|---|---|---|---|---|---|
| B1 skeleton | `.ds/brief_b1.md` | 20 min | 74k / 185k / 13.6M | 74 pass | 3 | no | Opus, about 40 lines |

## B1 review findings (2026-11-14)

1. **Cost lost to rounding.** Canonical JSON rounds floats to 4 places, so the worker rounded each call's cost to 0.0001 USD. A Flash call costs about 0.0002 USD, so the meter lost up to a quarter of each call, or all of it. Fix: costs are integer nano-dollars (`cost_nusd`) in the log, the meter and `run.json`; `cost_usd` stays, rounded, for reading. Contracts 3.11 and 3.13 changed.
2. **`ping` ran on V4 Pro with thinking at max**, only to make the rounded cost non-zero. Fix: `ping` runs on `deepseek-flash`, thinking off.
3. **An unpriced model cost 0 in silence**, which defeats the budget cap. Fix: the adapter raises.

**Checked by Opus.** `py -3.11 -m unittest discover -s tests`: 74 pass. `new-run` plus `ping` on `runs/b1check2`: reply "ready", 11 tokens in and 1 out, 4,500 nano-dollars (11 × 300 + 1 × 1,200 per 1M), one `model_call` entry, `run.json` `cost_nusd` 4500. `grep -rl "sk-"` over the run, `sim`, `tests` and `config`: nothing.

**Not checked.** Python 3.12 is not installed on the laptop. Prices are DeepSeek's peak rates (an upper bound); off-peak is half.

**For B4.** The calendar's `items` copy the 7.2 table text, such as "results are world draws". That text is for the harness. B4 replaces it with card and agenda ids, so none of it reaches her model.

## Data d1: shelf, radio, noise, IPIP (2026-11-14)

| Data | Brief | dsh time | dsh tokens (in / out / cache read) | Check | Review findings | Sent twice |
|---|---|---|---|---|---|---|
| d1 | `.ds/brief_d1.md` | 33 min | 397k / 179k / 57.8M | `check_data.py`: 0 failures | 0 | no |

**Read by Opus.** 10 shelf items, 20 radio items, 5 IPIP items (seeded sample), and the 300 noise words whole. The shelf excerpts are plain and timeless: 248 from Project Gutenberg, 152 from Wikipedia. The radio items carry no news and no lyrics.

**Not checked.** The worker matched only part of the 300 song years against a web source (Wikipedia rate-limited it). A wrong year in a radio line costs nothing in the run.

## Data d2: the event deck (2026-11-14)

| Data | Brief | dsh time | dsh tokens (in / out / cache read) | Check | Review findings | Sent twice |
|---|---|---|---|---|---|---|
| d2 | `.ds/brief_d2.md` | 32 min | 170k / 152k / 37.1M | `check_deck.py`: 0 failures, 1,005 cards | 1 in the brief, 0 in the deck; 3 for B4 | no |

**Read by Opus.** 30 cards (seeded sample). They are concrete, in the second person, and name no feelings; the options read as plain acts.

**Brief error (Opus).** The brief named her "Dorota Wrona"; she is Dorota Gawlik. The worker followed the design files and kept her surname out of card text.

**For B4's selection.**
1. 32 routine cards name Szymon or Natalia with windows past day 2. A card whose `people` holds a pupil may only go into a block where that pupil is taught that day and is `active`.
2. 215 P, S and W cards have beat `wake`, `free` or `social`. Contracts 4.2: such a card shows inside its own beat through the `event` slot. Selection must offer them there, not only at the event beat.
3. Cards set 1,320 distinct flags, and `needs` read 6 of them. The flags meet I7 but mostly record that a card was shown. That is acceptable; the person never sees flags.

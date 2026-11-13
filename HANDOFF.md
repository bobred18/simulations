# Handoff

## After session 2 (contracts), 2026-11-13, Opus 5.5

**Done.**
- `design/contracts.md` (14 sections, about 13,800 words). It holds:
  - the program shape, ports and run directory (1);
  - keyed draws, recorded model calls, replay and forks (2);
  - every state record (3);
  - the day, the beats, the referee and the room (4);
  - the night in 9 steps (5);
  - the context slots with budgets, recall rules and slot tables per purpose (6);
  - the world: cards, diets, fixed and probe events, facts, the others, letters, the librarian and fetcher, projects (7);
  - probes and measurements, with the Q4 proposal (8);
  - harvester, filter, lens and baseline (9);
  - 19 invariants, each with a test (10);
  - the constants (11);
  - B1 to B7 with done checks, and the data to mine (12);
  - open items (13);
  - the context pack for session 3 (14).
- `VISION.md`: section 16 Q4 marked proposed, pointing to contracts 8.4. Section 18 lists the contracts file.
- `PLAN.md`: session 2 marked done.

**Verified.**
- A script (`py -3.11`, scratchpad `check_contracts.py`) recomputed the hand numbers in the file:
  - strength e^-1 = 0.3679;
  - the tension half-life is 60 days at Compassion 38 and 7 days at 70, so 0.7 falls to 0.35 in 60 days;
  - morning energy is 0.55; routine variations 1.2 a lesson day; the social beat p 0.62; free-time steps 4; shelf weights 0.17 and 0.51.
- The same script checked every day-to-date pair in 7.2 and 7.4 against the 2026 calendar.
- It found 2 wrong invariant references and one wrong number (5 dream noise words, not 4). All three are fixed.
- The file has LF endings.

**Assumed, not checked.**
- The IPIP BFAS item count (100) is from memory. B6 checks it.
- Whether DeepSeek offers embeddings is unconfirmed. The design does not depend on it.
- Every *tune* number in section 11 is a first guess for the phase 0 read.

**Open.**
- Jakub's yes or no on three proposals (contracts 13): Q4, the distance measure (8.4); the twin fork E′ for a noise floor, about 17% more cost (8.3); baseline matching (9.4). Write the answers into VISION's decision log and section 16.
- Drafts for session 4 to keep or change: the overlock's truth (3.10), the hour-before table (3.9), Weronika's tension split (3.5), the transfer pupil (7.4), the roadworks start day (7.2), the queue machines, the want cards (7.1).
- Parked: identity revision, the search provider and Q2, the model and thinking per purpose, a second model family, the prior-art check.

**Next: sessions 3 (Fable, prompts) and 4 (Opus high, the other people), in parallel.** Starter prompts in `PLAN.md`. Session 3 reads only the pack in contracts section 14.

## After session 1 (decisions), 2026-11-13, Opus 5.5 high

**Done.**
- `design/decisions-1.md`: a one-page digest of the town points and open questions Q1, Q3, Q5, Q6, Q7, each with a recommendation.
- Jakub answered in chat and took every recommendation:
  - Town (Q8): northern Wielkopolska; day 1 is Wednesday 11 November 2026 on the real calendar; the sample line "It is the 10th. The transfer went this morning." stands; the rest of `design/town.md` is accepted as written. That includes letters on days 6 and 20, dice for the day-2 exams, and Zofia Grzelak's death on day 7 as a seed event.
  - Q1: a report of about 15 minutes and a blind sheet of about 20 ideas per cycle.
  - Q3: phase 1 forks get diets A to E.
  - Q5: the lens works outside the life.
  - Q6: up to two web lookups a day for Dorota; web off is compared in the repeat cycle, not in cycle 1.
  - Q7: relationship tension decays at a rate set by Compassion.
- Written into `VISION.md`: principle 7, sections 4, 4.1, 5.2 and 12, section 16 (only Q2 and Q4 remain), the decision log, section 18. `design/town.md` status line says accepted. `PLAN.md` marks session 1 done.
- Git: `git init`, first commit of the design files as they were, second commit with the decisions. `.gitattributes` keeps LF.

**Verified.** `git log --oneline` shows both commits. The seed sheet already carries the town's changes (Mirogoszcz, the new sample line, Sybiraków in M14), checked by grep.

**Open, for later sessions.**
- Q4 (distance measure): session 2.
- Q2 (API route on the VPS): session 5, before session 9.
- Jakub may still send notes on town details; they go to session 4.

**Next: session 2, contracts (Opus xhigh).** Starter prompt in `PLAN.md`.

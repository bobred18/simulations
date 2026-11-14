# Simulations: a life engine for ideas

Written 2026-11-12 from the first design conversation (Jakub + Claude). Nothing is built yet.
Each section says whether it is **decided** (Jakub said yes) or **proposed** (Claude's recommendation, waiting for his yes). The decision log is at the end.

## 1. The bet

People get ideas by living: routine, emotion, other people, and now and then something new. An idea is a crystallization of what piled up underneath.

An LLM's "unconscious" is its weights, and those are the same for every agent on every day. The only thing we can vary is context. So this project is **a machine that manufactures idiosyncratic context nobody would write by hand**: a simulated life, lived day by day, with memory, mood, other people and chance.

**Hypothesis:** a long, specific, lived history pushes a model further from its default answers than a clever one-shot prompt with the same token budget.

The end goal is an ideation engine. The first use is game ideas; later the same lives feed other domains (film, apps, anything).

## 2. Principles

1. **Entropy comes from outside the model.** A model cannot surprise itself: left to invent events, every world gets "you find a mysterious old letter". Surprise comes from real data, harness dice, other models and Jakub.
2. **The person does not know they are an idea engine.** The life loop has no deliverable. Ideas are picked up afterwards by a separate process.
3. **State lives in the harness.** Mood, body, memory strength and relationships are variables the harness computes. The model reads their consequences; it does not write its own feelings into existence.
4. **Consequences persist.** A stolen bike means two weeks of walking and different streets. An event that changes no state is a random prompt seed with extra steps.
5. **A day is a pure function.** State + seed + events in, new state + log out. That gives replay, forking and fast-forward.
6. **Silence is allowed.** No idea quota. Most days produce nothing.
7. **Nobody in the life asks for ideas; the lens is the domain.** The first seed person works outside any idea domain and has a hands-on craft, so a spark that appears is owed to the life and not to the job. Turning what a life produced into ideas for a given domain is the job of a lens outside the life, and other lenses can reuse the same lives later. (decided 2026-11-13)

## 3. Time (decided)

Simulation time, not real time. Four weeks of life should run in about four hours. The person feels time through context only: day number, weekday, season, "three days since you spoke to Ines", payday, market day. Nothing is tied to the real calendar.

## 4. The world (decided: an invented town with real texture)

- **An invented town in present-day Poland (country decided).** Jakub knows Polish life and can judge whether the texture is true, and it is far from the small town a model invents by default. The model has no prior about the town, so everything it knows comes from our context, which is the whole thesis. The wider world stays real, so the person knows what a GPU is and ideas stay usable.
- **Why not a real city:** the model falls back on the postcard version of any place it knows, and it knows how real history turned out.
- **Why not a town the model invents:** it comes out generic. The town is authored once, as a **world file**: places, institutions, around 30 named inhabitants, how people earn money, local quirks, a calendar of recurring things (market day, rent day, a festival).
- **Real texture:** local events are taken from real small-town news and real records, with names swapped for the town's. Real life is stranger than generated life.
- **The world is a variable.** Swap the world file and it is a different experiment.
- **The first world file is accepted** (`design/town.md`, written and accepted 2026-11-13): Sulmierz, a powiat seat of 9,380 people in northern Wielkopolska, and Mirogoszcz, the invented former voivodeship capital 34 km away where the exam centre is. The real calendar of 2026 gives the weekdays; day 1 is Wednesday 11 November 2026, so the sample's journal entry is the eve of day 1 and reads "It is the 10th. The transfer went this morning." Also accepted with the file: Jakub's letters arrive on Monday 16 and Monday 30 November (days 6 and 20), the harness draws the day-2 exam results, and Zofia Grzelak's death on day 7 is a seed event.
- **Weather** is a body-and-constraint variable, one line in the morning: rain cancels the allotment, a hot night means bad sleep. It is cheap and it is not news. Season and the weekly rhythm matter more.
- **Language:** English (decided).

### 4.1 The internet: a place in the world, not a tool on the model

Decided that the person can go online (Jakub: "very important"). The number of lookups is decided (2026-11-13); the other mechanics below are proposed.

**Why:** the real web is the richest outside entropy there is. A person who decides to become a rock star to impress someone at work should find real albums and a real article about aliens, not the model's memory of them.

**How it works:**
- **Going online is an action in the world**, at the computer at home or in the town library. The person says what they are looking for; a separate **librarian** step in the harness searches, fetches and hands back what they read. The person's model never holds a search tool.
- **One real page excerpt per lookup**, a few hundred words of the actual text. Not a list of results and not a model's digest: a digest is the model's prior again.
- **Scarce.** Up to two lookups a day for Dorota (decided 2026-11-13). Later seeds can get one to three from the Intellect and Openness dials. The connection can be down; the library has opening hours. Web on against web off is compared in the repeat cycle on the same seeds, not in cycle 1. Scarcity gives each lookup weight and protects boredom: a phone that is always there kills the bored state where recombination happens, for people too.
- **Serendipity is built in.** The librarian sometimes returns the neighbouring result, or follows one link from the page. Most lookups hit, some land next door, a few land far away. Ideas come from the detour more than from the hit.
- **Reading becomes memory.** What they read is stored as fragments like anything else: it fades, it can surface later, it can enter dreams. The dream's noun-stripping is what turns a looked-up thing into material.
- **Lookups feed doing.** The value of the rock-star day is what follows: a second-hand guitar (money), two chords by day three (a skill that grows slowly), a neighbour who complains (an event). Skills and projects are state, and learning takes time.
- **Habituation applies:** browsing the same thing again returns less.
- **Local questions are answered from the world file; everything else from the real web.** The town does not exist online.
- **The web is for timeless material** (music, history, how things work, strange articles). News reaches the person only through the event deck, so a dimension's counterfactual events are not contradicted.

**Why this does not kill ideation:**
- Lookups come from wants inside the life. The person has no idea goal, so there is no answer to look up.
- **The harvester and the lens have no web access.** Ideas are never looked up.
- The one other use of the web comes at the very end: a **prior-art check** on ideas that survived ("does this already exist?").

**Safety and reproducibility:**
- The person's model has no tools, no keys and no way to act, so injected text in a page has nothing to grab. Reading never grants an action. Page text arrives quoted as "what you read".
- The fetcher is GET-only with size and time limits, and refuses loopback and private addresses (the VPS has services on localhost).
- **Every fetch is cached in the run's log.** Replays and forks read the cache, so a day stays a pure function, and forks differ because of their lives, not because a search engine answered differently.
- Excerpts stay short, and nothing verbatim from a page goes into a published idea.
- Search histories are a readout of their own: five histories from five versions of one person.

**Cost:** negligible. DeepSeek's search is $0.75 per 1,000 in jbot's price table.

## 5. The person

### 5.1 One person, forked (decided)

The first experiment uses one seed person. All forks share the same first week, then split into dimensions that differ only by what happens. Any difference in what they come up with is then caused by lived experience. Five different characters in five different worlds cannot show what caused anything; that comes later (5.3).

### 5.2 The character sheet (proposed)

A person is four layers. Only the last three reach the model.

**a. Dials (harness only, never shown to the model).** Personality as mechanics, not adjectives. Trait words in a prompt produce caricature ("as a highly open person I love new ideas"). First-draft mapping onto the ten Big Five aspects:

| Aspect | What it changes in the harness |
|---|---|
| Openness (aesthetic) | Sensory detail the world offers; share of art and nature on the shelf and radio; dream noise |
| Intellect | Share of idea-dense material (science, history, how things work) on the shelf |
| Industriousness | How often the unfinished project is put in front of them; how long free time lasts before fatigue |
| Orderliness | How much of a day follows routine versus gets perturbed |
| Enthusiasm | Social slots per day; mood gained from company |
| Assertiveness | Who starts contact: the person, or the others |
| Compassion | How much of other people's state is surfaced ("Ines looks tired") |
| Politeness | How long swallowed friction stays as hidden tension (and so reaches dreams) |
| Volatility | How hard events swing the mood |
| Withdrawal | After a bad event: chance that social slots are skipped and bad memories resurface |

One mechanic the table lacks, found while writing the seed person (decided 2026-11-13): tension in a relationship record decays at a rate set by Compassion. A grudge is open tension that does not fade, which is different from swallowed friction, and without a slow decay the harness itself would reconcile her.

**b. Biography (fixed).** Concrete facts, never traits: age, work, money, home, family, body. Ten to fifteen specific memories with sensory detail, including failures and embarrassments. Tastes with specifics (which three records, and why). Things they are bad at. An unpopular opinion. At least two places where behaviour contradicts self-image.

**c. Preoccupations (slow-changing).** Two or three standing things: a craft or unfinished project, a tension with someone, a question they keep returning to. These are the prepared mind. An agent with no concerns has nothing for an event to collide with.

**d. Voice (fixed sample).** 400 to 600 words of their own writing, hand-edited so it does not sound like a model. It anchors style against the drift toward one shared LLM voice. A dry voice must still show a person: heat, appetite, and conclusions kept together with their evidence. Jakub read the seed person's first sample as having "no soul"; a bare log is a register a model imitates as easily as a warm one.

**State (harness-owned, changes daily):** mood (valence, energy, two or three named lingering feelings with decay), body (sleep, health), one record per person they know (closeness, tension, last contact, what is unresolved), money, the memory store, a projects folder the person owns.

The seed person is written by hand, not generated by the cheap model: everything forks from this one person. Who they are is chosen for what they let us measure (5.4).

### 5.3 Many characters (later, phase 3)

First vary only the dials with the same biography: a cheap test of whether dials matter at all. Then different biographies. Starting seeds can be combinations of the ten aspects.

Later seeds can be profiles of well-known people (Jakub named Dario Amodei and Kanye West). A famous person has the same problem as a real city: the model plays the public image. Such a profile needs the same specific, hand-gathered material as any other, and nothing it produces is published as that person's words.

### 5.4 The seed person is an instrument (decided; the details of the sheet are proposed)

Jakub: the first person should be one "that could tell us whether the experiment is running well", not a copy of himself. So the seed person is designed to make failures visible.

- **Placed away from the model's default, on points we can count.** A model left alone drifts to one person: warm, curious, articulate about feelings, quick to reconcile. The seed person differs in ways that can be checked (the canaries):
  - blunt, and slow to apologise;
  - does not narrate their feelings;
  - keeps a grudge;
  - holds one or two stubborn opinions that are wrong;
  - is bad at something specific;
  - writes in a recognisable way (short sentences, a few fixed turns of phrase).

  If these fade, the person is dissolving into the assistant. The canaries are about style and stance. Curiosity is left alone, because it is what we are trying to observe.

  Analysis is the same case (Jakub, 2026-11-13): models are analytical by design, so an analytical person runs with the model's grain and the trait proves nothing by being present. The sheet reads two things instead: whose analysis it is (hers starts from what she saw and names a test; the model's is a balanced list from general knowledge), and whether it spreads from faults and pupils to her own feelings.
- **Work outside any idea domain**, with a hands-on craft on the side. A "what if" in the notebook is then news.
- **A regular job with a rotating cast.** Routine makes the mark of an event visible against a flat background. The same stranger can appear in every fork on the same day, which gives more constant stimuli besides Jakub's letters.
- **Far from the model's default protagonist** in age and work.
- **Polish everyday life that Jakub can judge.**
- **Planted facts.** The biography holds specific memories we can quiz later.

**Probes: measuring without disturbing.** At checkpoints the harness copies a person's state and questions the copy. The life itself never sees it. No experiment on humans can do this.
- A personality questionnaire: does expressed character still match the dials, or has it moved to the model's default?
- A memory quiz on the planted facts and on recent events: kept, lost or distorted?
- A voice count on the journal: sentence length, the fixed phrases, how often feelings are named.

Together they give a **persona integrity score** per checkpoint, read next to the divergence curve.

**Calibration events.** A few events with a known expected trace (a lost wallet should still matter three days later) check that consequences persist.

**Reference point.** Before the first run, ask the cold model for "the diary of a person in a small Polish town". That is the attractor, and drift is measured as distance to it.

**The seed person (decided 2026-11-13): a driving instructor** at the town's only driving school. The same routes every day with a different stranger in the driver's seat, waiting outside the exam centre, blunt by trade. The full sheet is drafted in `design/seed-person.md` (2026-11-13) and waits for Jakub's read. Jakub read it the same day and accepted it, with the voice sample rewritten after his critique. What it holds: Dorota Gawlik, 48; her craft is repairing sewing machines (chosen over fishing because a machine in pieces is state the harness can store, and it resists lyrical writing); a husband on shifts, a daughter she owes one sentence, a boss she holds a grudge against, a neighbour who knows what is wrong with her machine. The sheet marks every section as read by the model or kept in the harness, so that labels such as "she is wrong about this" never reach the model.

## 6. Other people

Humans are social. The person's world has five to seven recurring people (partner, family member, someone at work, a friend, a neighbour or antagonist, a wildcard acquaintance), and the person has no power over what they say.

Each one has:
- their own personality file and their own call (later on a different model family, so the person meets a genuinely different mind);
- their own off-screen life, advanced every night by the harness;
- information the person lacks, and things they want from the person;
- their own lossy memory of the person;
- the freedom to be unavailable, dull, or in a bad mood.

Without these, an assistant-trained model playing both sides soothes, agrees and resolves everything, and the person is talking to themself.

When lives fork, these people fork too.

### Jakub's place: the one constant across dimensions (decided)

- **Role:** an old friend who moved away and writes letters. He is himself: he writes about his real life and what he is making, at the natural rate, and never asks for ideas. A publisher or anyone who evaluates output would turn the life into a pitch meeting.
- The exact relation follows the seed person. For the driving instructor: a former pupil who moved away and stayed in touch.
- **The same letter goes to every fork.** Everything else in the world forks; his letters do not. He writes one letter and gets five different replies from five versions of the same person. That is a clean measurement (same stimulus, how far have they diverged) and the replies double as a report in the person's own voice.
- **Mechanics in simulation time:** he cannot answer live, because four weeks pass in four hours. First version: he writes one or two letters before a run; they arrive on set days. Later: the run pauses at the end of each simulated week and sends him the replies over Telegram, with a timeout after which "no letter came this week".

## 7. A day

Beats, not hours. Roughly:

1. **Wake:** body state, weather, a dream fragment (or "you do not remember your dreams").
2. **Morning notebook:** available, never requested.
3. **Routine blocks:** the known part of life, with variation.
4. **An event** from the deck (some days none).
5. **A social beat:** a conversation of a few turns with one of the others.
6. **Free time:** see section 9.
7. **Evening journal:** private and raw.
8. **Night:** the harness works; the person sees none of it (section 8).

About 25 to 30 model calls per simulated day per fork.

## 8. Night: where the unconscious lives

Everything here runs in calls the person never sees.

- **Memory is fragments, not summaries.** Verbatim snippets with quotes and sensory detail, each with day, people, place, feeling, salience and a recall count. Summaries of summaries turn into "today I reflected on the importance of connection".
- **Forgetting is real.** Strength falls with time since last recall. Weak fragments drop out of what the waking person can retrieve. They stay in the log.
- **Recall is partly involuntary.** Each beat gets a few fragments matched to the situation, one matched to the current mood (mood-congruent recall), and one old one at random.
- **The identity file is guarded.** The person cannot rewrite who they are; otherwise they smooth themselves into a generic nice person. A slow, limited revision can happen rarely.
- **The dream:**
  1. Take today's strongest fragments, one older one, and one the waking person has already forgotten. Dreams can reach what waking recall cannot.
  2. Strip the nouns and names. Keep the feeling and the structure ("everyone knew before the family did").
  3. Recombine with noise (high temperature, possibly another model).
  4. Next morning the person gets a degraded fragment, or nothing.
  This is the deliberate distance between a stimulus and anything it later sparks. The theory behind it is Hoel's "overfitted brain": dreams as noise that stops a mind overfitting to its days.
- **Mood update:** computed by the harness from the day's events and the dials.
- **The others' lives** advance off-screen.

## 9. Boredom

A model does not get bored. Given free tokens and no prompt it falls into its attractor: poems about stars, thoughts on consciousness, tidy lists. So boredom is a mechanism:

- Free time is a **room with things to use**: a notebook, a radio playing a real random feed, a shelf of random real pages, a phone, a window, a computer (section 4.1), the unfinished project.
- The person chooses actions for a few steps; the world answers.
- **Habituation:** the harness measures how close each free-time output is to the last few. When the person repeats themself, the world answers flatter and shorter, which pushes them to something else.
- The unfinished project persists between days. That is where things can incubate.

What each model does when bored is a result in its own right.

## 10. Events

- **A deck of about 1,000**, mostly taken from real material.
- **Mix (starting point):** 70% routine with variation, 20% personal perturbations, 10% world news. Human ideas come more from personal-scale friction (a stolen bike, something the landlord said) than from headlines, which are what every model reacts to most predictably. The experiment tests this (section 12).
- **Three scales:** personal, local (the factory closes), world (Etna erupts).
- **Dimensions differ by their event stream.** World events can be real or counterfactual. A counterfactual scandal gets an invented person, so that false claims about real people never leak into anything published.
- **Every event changes state** and its consequences last.

## 11. From life to ideas

The shortest path ("today's news is X, so here is a game about X") happens when the model holds the stimulus and the goal "produce an idea" in the same context. It is broken in several places:

1. **Sparks happen in-life and unasked.** The notebook is always there. Sometimes the person writes a "what if". Nobody asked.
2. **A harvester outside the life** reads notebooks, journals and dreams. It also builds collisions itself: two unrelated memory strands, at least two days apart, with their source episodes recorded. Sparks are labelled "in-life" or "harvested" so the two sources can be compared.
3. **No quota.** If nothing collided, nothing is emitted.
4. **The banality filter:** give a cold model the raw stimuli behind an idea and ask it for ten ideas, a few times over. Anything of ours that lands near one of those is the shortest path, and is discarded or sent back to incubate.
5. **The lens** develops surviving sparks into the target domain. Games first. The same lives can be harvested again later for film or apps without re-running them.

A useful test of distance: what survives of an event should be its feeling and structure, not its nouns. "A game about a spark in a city of GPUs" is still one hop from an NVIDIA headline.

## 12. The experiment

**Phase 1 design:** one person, one shared week, then five forks for three more weeks, isolated from each other.

- **Fork diets (decided 2026-11-13):** give each fork a different event diet, so the open question (headlines or personal friction?) is answered by data:
  - A: routine only, almost no perturbation (control)
  - B: heavy on personal events
  - C: heavy on social and relationship events
  - D: heavy on world news
  - E: the full mix
- **Baseline arm, from day one:** no life at all. Same token budget, same lens: persona plus a random pair of real stimuli, then an idea. If lives cannot beat this, the life is decoration.
- **Blind rating:** ideas from the lives and from the baseline go into one sheet, shuffled and unlabeled. Jakub marks "would I steal this". His reading load per cycle (decided 2026-11-13): a report of about 15 minutes and a blind sheet of about 20 ideas.
- **Divergence curve:** distance between the forks' journals, letters and ideas over time. It starts at zero and should climb. Flat means one mind in five costumes.
- **Persona integrity:** the probes in 5.4, at the end of each simulated week. A falling score means the person is dissolving into the model's default, whatever the ideas look like.
- **Repeats:** one life per diet is an anecdote. A cycle is cheap, so repeat with new seeds before believing a difference.

**Kill test:** if after a full cycle the lives do not beat the baseline in blind ratings and the divergence curve is flat, stop building the life. The baseline plus the banality filter is then the engine.

**Honest expectation:** coherent, slightly bland lives; a filter that kills most ideas; a few per cycle that are odd in a way one-shot prompts are not. The by-products (characters, diaries, a town) may be worth more than the ideas.

## 13. Phases

- **Phase 0:** the day loop, state and logs. One person, one world, three days. Read everything by hand and find where it goes bland.
- **Phase 1:** the experiment in section 12.
- **Phase 2:**
  - **Leaky dimensions.** The forks never talk (model-to-model chat converges on agreement and one voice). Instead artifacts cross, one-way, lossy and rare: one fork's dream turns up in another's world as a book at a flea market; a discarded idea arrives as an anonymous postcard. Compare isolated against leaky.
  - The others on a second model family.
  - Letters with weekly Telegram checkpoints.
- **Phase 3:** many characters (5.3). The same life on different protagonist models (GPT, Haiku, GLM through OpenRouter): same seed, same events, different mind.
- **Phase 4:** more lenses. The universal idea engine.

## 14. Running it

- **Shape:** a plain Python program that builds each call's context itself and calls the model API directly. It is not an agent session.
- **Models:** DeepSeek only for the MVP, the others included (decided for protagonists; see the jbot note for why the others wait too).
- **jbot** (the 24/7 VPS; code and docs in `C:\apps\jbot`: `SPEC.md`, `FINDINGS_2026-11-09.md`, `HANDOFF.md`; no README). Read from its spec on 2026-11-12, not checked on the live server:
  - Today it is a task runner for dsh coding and research sessions, queued through GitHub issues and Telegram. A simulation run is a different kind of job.
  - Server code is Python 3.12 standard library only. The simulation can follow the same rule.
  - The DeepSeek key sits behind a metering proxy on the VPS that only forwards to DeepSeek, and a jbot session's shell never sees the key. So the simulation needs its own way to the API there (its own unit and capped key, or a new job kind in jbot), and a second model family needs a second route. Open.
  - jbot can build the simulation as ordinary code tasks, and its Telegram bot can deliver cycle reports.
  - Early runs can happen on the laptop: the program is light.
- **Cost and time (estimates, from jbot's price table and guessed prompt sizes, not measured):** about 3,000 calls for a five-fork, four-week cycle; roughly $3 to $8; two to four and a half hours if five forks run in parallel.
- **Everything is logged** (every call, every state change) and seeded, so any day can be replayed or forked.

## 15. Failure modes to watch

1. Personality as adjectives: caricature. (Answer: dials in the harness, biography in the prompt.)
2. Model-invented events: generic. (Outside entropy.)
3. Headline-driven ideas: predictable. (Personal scale, persistence, the dream's noun-stripping.)
4. Empty-prompt free time: the attractor. (The room, habituation.)
5. Memory mush and self-imitation. (Fragments, real forgetting, guarded identity.)
6. Everyone is nice. (Others with their own wants, state and secrets.)
7. One voice for all. (Voice sample; watch the divergence curve.)
8. The shortest path. (Section 11.)
9. Reading the soap opera becomes the hobby and the engine is forgotten. (The blind rating keeps it honest.)

## 16. Open questions

The numbers are kept, because `PLAN.md` refers to them.

2. How the simulation reaches the API on the VPS. (section 14; decided in session 5, before session 9)

Settled on 2026-11-13 and moved to the decision log: the seed person (a driving instructor), who builds the harness (section 18), in session 1 questions 1, 3, 5, 6, 7 and 8, and in session 2 question 4. The session-1 digest with the reasons is `design/decisions-1.md`; session 2's reasons are in `design/contracts.md` sections 8.3, 8.4 and 9.4.

## 17. Decision log

| Date | Decision | Who |
|---|---|---|
| 2026-11-12 | Simulation time, not real time; four weeks in about four hours | Jakub |
| 2026-11-12 | Fork one person first; design many characters for later | Jakub |
| 2026-11-12 | English | Jakub |
| 2026-11-12 | First domain is game ideas; universal later | Jakub |
| 2026-11-12 | Forks do not talk in phase 1; leaky dimensions in phase 2 | Jakub (liked Claude's proposal) |
| 2026-11-12 | Dreams, the night stage, the banality filter, the baseline arm and the kill test are in | Jakub (liked Claude's proposal) |
| 2026-11-12 | Jakub takes part as a recurring person; the role is still open | Jakub |
| 2026-11-12 | DeepSeek only for the MVP | Jakub |
| 2026-11-12 | The world is an invented town with real texture | Jakub |
| 2026-11-12 | Jakub's role: an old friend writing the same letter to every fork | Jakub |
| 2026-11-12 | Well-known people as later seeds | Jakub |
| 2026-11-12 | The person can go online | Jakub |
| 2026-11-12 | Fable designs; Opus with dsh delegation implements | Jakub |
| 2026-11-13 | The seed person is not Jakub; it is chosen to show whether the experiment runs well | Jakub |
| 2026-11-13 | The town is in Poland | Jakub |
| 2026-11-13 | The seed person is a driving instructor | Jakub |
| 2026-11-13 | The seed person's sheet (Dorota Gawlik, 48, repairs sewing machines): the Polish texture reads true; the heavy memory of the pupil who died stays ("life is heavy in itself"); Jakub's own facts as her former pupil are filled in; the voice stays dry but must show heat, appetite and her evidence; the rewritten sample, the memory built from his facts and her notebook verdict for him are kept. The sheet is accepted | Jakub |
| 2026-11-13 | Implementation, as a trial: Fable 5.2 orchestrates and dsh (DeepSeek V4.1 Flash, the 1017 checkpoint, max effort) executes. Replaces "Opus with dsh delegation implements" | Jakub |
| 2026-11-13 | Fable uses the Pro quota too fast to orchestrate. New split: Fable (high) writes only the prompts and reads the first three days; Opus xhigh writes the contracts and reviews the core once; Opus high orchestrates dsh and does the rest; dsh writes the code. Sessions in `PLAN.md`. Replaces the row above for who orchestrates | Jakub (Opus proposed the split) |
| 2026-11-13 | The town file is accepted: northern Wielkopolska; day 1 is Wednesday 11 November 2026 on the real calendar; the sample line becomes "It is the 10th. The transfer went this morning."; the rest as written, including letters on days 6 and 20, dice for the day-2 exams and Zofia Grzelak's death on day 7 (Q8) | Jakub (session 1) |
| 2026-11-13 | Reading load per cycle: a report of about 15 minutes and a blind sheet of about 20 ideas (Q1) | Jakub (session 1) |
| 2026-11-13 | Phase 1 forks get diets A to E; a difference is believed only after repeats with new seeds (Q3) | Jakub (session 1) |
| 2026-11-13 | The lens works outside the life (principle 7, Q5) | Jakub (session 1) |
| 2026-11-13 | Up to two web lookups a day for Dorota; web off is compared in the repeat cycle, not in cycle 1 (Q6) | Jakub (session 1) |
| 2026-11-13 | Relationship tension decays at a rate set by Compassion, so a grudge can last (Q7) | Jakub (session 1) |
| 2026-11-13 | Distance (Q4): a lexical measure (TF-IDF cosine, names masked) for the divergence curve and the attractor distance; a count cosine for habituation; a judge call for the banality filter, calibrated on 30 labelled pairs before cycle 1; embeddings later, behind the same function. `design/contracts.md` 8.4 | Jakub (session 2, Opus proposed) |
| 2026-11-13 | A twin fork E′ (E's diet and salt) runs beside the five forks, so the divergence curve is read against a noise floor; about 17% more cost per cycle. Contracts 8.3 | Jakub (session 2, Opus proposed) |
| 2026-11-13 | The baseline arm is matched on spark count and input size and goes through the same filter and lens; the blind sheet takes half from each arm, picked at random among the survivors. Contracts 9.4 | Jakub (session 2, Opus proposed) |
| 2026-11-14 | Marek's departure and Weronika's possible arrival stay in the last week; they are the same in every fork. `design/people.md` J1 | Jakub (session 4, Opus proposed) |
| 2026-11-14 | Jakub writes letter 2 after reading her reply to letter 1. The run stops after day 7 for it; letter 2 is still one text for every fork. People.md J2 and section 5 | Jakub (session 4) |
| 2026-11-14 | The identity card may grow to about 1,000 words, for the facts of seed §3 that fit no card. People.md J3 | Jakub (session 4, Opus proposed) |

## 18. Who does what (decided)

**Changed again on 2026-11-13: Fable no longer orchestrates.** It uses the Pro quota too fast. Fable (effort high) writes the prompts and reads the first three simulated days. Opus xhigh writes the contracts file and reviews the harness core once. Opus high writes the build briefs, reviews each phase and does the rest. dsh still writes the code. The sessions and their order are in `PLAN.md`. Where the text below says Fable orchestrates, read Opus high.

Jakub's split (changed 2026-11-13, as a trial): Fable 5.2 designs and also orchestrates implementation; dsh at max effort on DeepSeek V4.1 Flash (the 1017 checkpoint) writes the code and does the bulk work. This replaces the 2026-11-12 split, in which Opus with dsh delegation implemented.

The line between design and implementation is unchanged: **what the model reads** against **what runs**.

- **Design owns everything the model reads:** the person, the town, the prompts for each beat and for the night, the files for the other people, the harvest, filter and lens prompts, and the rules for choosing events. Generic text here gives generic lives, so this is where the project is won or lost.
- **Implementation owns everything that runs:** the harness, state and logs, the fetcher and its cache, jbot integration, tests, cost metering. The orchestrator (Fable) writes the build plan and the code spec against the real code. Design sessions do not read jbot's code.
- **The hand-over is a short contracts file** from design: the steps of a day, the shape of each piece of state, the invariants (section 2) and the checks that show a phase is done.
- **DeepSeek does the bulk work:** mining and transposing real material for the event deck and the shelf, with samples reviewed.
- **Design comes back twice:** to read the first three simulated days and say where they go bland, and to read the phase 1 results.
- **A design question that comes up during implementation is parked** in a list for the next design session. It is not settled in passing.

Design files, in order: the seed person (accepted 2026-11-13, `design/seed-person.md`), the town (accepted 2026-11-13, `design/town.md`), the prompts (session 3, `design/prompts.md`), the contracts (written 2026-11-13 in session 2, `design/contracts.md`; its three proposals accepted the same day).

**How implementation is staffed (a trial, decided 2026-11-13; not measured on this project):**
- **dsh writes the code, the harness core included** (day loop, state, replay and fork, the night, the measurements). Jakub's reason: in his use, dsh at max effort on V4.1 Flash does better than Sonnet 5.5 in Claude Code, and reviews of its work come back with fewer findings. This replaces the earlier proposal (Sonnet writing, Opus advising).
- **Fable is the orchestrator.** It writes the build plan and each brief from the contracts file, and reviews each phase against the contracts before the next phase starts. The core is small and full of invariants, so that review stays.
- **Volume goes to DeepSeek through dsh:** mining and transposing events, building the shelf, running the simulated cycles. Schema checks and counts prove that work, and samples are read.
- **The core is built by one dsh session at a time, not by many parallel agents (proposed).** jbot's own review (2026-11-09) found that 16 of 33 tasks with the critic stage on ended "done" without a clean review, and gating that much output costs the orchestrator more than reviewing one careful pass.
- **What the trial records (proposed):** findings per phase review, briefs that had to be sent twice, and the share of the Claude window that orchestration took. Those say whether the setup holds.

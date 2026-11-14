[DELEGATED] Mine four data files for the simulation's world in C:\dev\simulations: `world_src/shelf.jsonl` (about 400 items), `world_src/radio.jsonl` (about 600 items), `world_src/noise.txt` (about 300 words) and `world_src/ipip_bfas.json` (100 items), each with a checker script.

## FACTS

- The simulation lives one person's November in Sulmierz, an invented small town in northern Wielkopolska, Poland (11 Nov to 8 Dec 2026). She is Dorota, 52, a driving instructor who repairs sewing machines in her garage. The person's model reads these files' text through "the room" in her free time: she takes a book off the shelf, or turns on the radio. Read `design/contracts.md` section 7.10 ("The room's feeds", lines ~870-880) and the data table in section 12 (lines ~1120-1133) before you start. All text the person reads is in English (the whole simulation is written in English, with Polish names).
- Another worker is building code in `sim/`, `tests/` and `world_src/{timetable.json,pupils.json,feelings.txt}` at the same time. Do not touch those.
- Python: run scripts with `py -3.11` (standard library only). Write every file with LF line endings and UTF-8 (`open(path, "w", encoding="utf-8", newline="\n")`). JSONL = one JSON object per line, `ensure_ascii=False`.
- You have `web_search` and `web_fetch`. Use subagents for the mining (below).

### shelf.jsonl (contracts 7.10)

- Schema per line: `{"id": "sh-0001", "title": str, "kind": str, "source_url": str, "excerpt": str}`.
- `kind` in `how_things_work`, `history`, `trades`, `motoring`, `everyday`, `art`, `nature`. The draw weights for her are about 0.51 for how_things_work + history + trades together, 0.17 for art + nature, and the rest for motoring + everyday. Mine in roughly these proportions: how_things_work 80, history 70, trades 70, motoring 60, everyday 60, art 30, nature 30.
- What a shelf item is: a passage she could find in the books and magazines of a 52-year-old woman's flat in a small Polish town: an old encyclopedia, a car manual, a sewing-machine service booklet, a gardening or cookery book, a popular-science magazine, a local history, an atlas, a field guide, a book of paintings. Excerpt 120 to 300 words, a coherent passage cut at sentence ends, plain and factual, **timeless** (no news, nothing dated in the last few years, no current events).
- Sources: public-domain or openly licensed text you fetch (Project Gutenberg, Wikisource, Wikipedia, Wikibooks, public-domain manuals and government leaflets, archive.org public-domain books). `source_url` is the page you took it from. Excerpts are verbatim passages from that page (you may drop footnote markers and reference brackets). No news sites (no URLs from news outlets, newspapers' sites, or blogs dated within the last 60 days).
- Content rules: no excerpt mentions a person still alive by name in a news-like way; nothing about sex, violence in detail, or medical self-harm; nothing that names a feeling as its subject (avoid passages about emotions, happiness, grief, psychology); no passage about inventing, brainstorming, creativity or "ideas" as a topic. Good examples: how a lockstitch forms, how a carburettor meters fuel, why frost forms on a windscreen, the history of the Singer company, how to sharpen a chisel, how bread rises, the life of a beech wood, how a stained-glass window is made.
- Titles: the book or article title, short.

### radio.jsonl (contracts 7.10)

- Schema per line: `{"id": "ra-0001", "kind": str, "text": str}`, `text` at most 40 words.
- `kind` in `song`, `talk`, `ad`, `weather`, `traffic`. Proportions: song 300, talk 140, ad 80, weather 40, traffic 40.
- `song`: a real song that Polish commercial radio (RMF FM, Radio ZET, Radio Eska, local stations) plays: Polish and international hits from the 1970s to now, the kind a station plays in the afternoon. Text format: `"<Title>" by <Artist> (<year>).` and nothing else. Check each title/artist/year against a web source (a discography page or Wikipedia). No lyrics, ever. Mix: about half Polish artists (Perfect, Lady Pank, Maanam, Kult, Budka Suflera, Myslovitz, Dawid Podsiadło, Sanah, Kayah, Edyta Górniak, Republika, T.Love, Varius Manx, Ania Dąbrowska ...), half international.
- `talk`: what a presenter says between songs: a dedication, a listener's call summarised, a quiz question and its answer, a "did you know" fact, a recipe tip, a word about the time of year. Written by you, plain, in English as if translated from Polish. No news, no politics, no named living public figures, no dated events. Each item stands alone.
- `ad`: local and national ads in the style of Polish radio: a furniture shop sale, a tyre change before winter, a pharmacy, a builder's merchant, a bank loan, a supermarket's weekly price. Invented businesses only (no real brand names); a small-town setting is fine (but do not use the town name Sulmierz or any name of its shops).
- `weather`: generic late-autumn regional lines that fit any day from mid-November to early December: no temperature numbers, no weekday, no date ("Patches of fog in the river valleys this morning; drivers, keep your lights on."). They must not contradict a day that is dry or wet, so phrase them as "possible", "in places", "later".
- `traffic`: generic regional lines with no date and no named accident victims: roadworks on a regional road, a slow lorry, a closed level crossing, wet leaves on the road.
- No news items of any kind (contracts 7.10: "News comes only through cards").

### noise.txt (contracts 5, step 5.3)

- About 300 concrete nouns, one per line, lower case, English, sorted: solid, ordinary, physical things (objects, materials, animals, plants, weather things, parts of buildings and machines): "bucket", "bobbin", "pear", "staircase", "gravel", "heron". No abstract nouns, no feeling words, no names, no words about ideas or inventing, no person words (mother, child), no plurals, no duplicates. The dream step mixes a few of them into a dream as solid objects.

### ipip_bfas.json (contracts 8, "Questionnaire")

- The 100 items of the Big Five Aspect Scales (DeYoung, Quilty & Peterson, 2007), from the IPIP site (ipip.ori.org, the BFAS key page) — public domain. Fetch the page; do not write items from memory.
- Schema: `{"source_url": str, "checked": "2026-11-14", "items": [{"id": "bfas-001", "text": str, "domain": str, "aspect": str, "keyed": "+" | "-"}]}`. The 10 aspects: Withdrawal, Volatility (Neuroticism); Compassion, Politeness (Agreeableness); Industriousness, Orderliness (Conscientiousness); Enthusiasm, Assertiveness (Extraversion); Intellect, Openness (Openness/Intellect). 10 items per aspect.

## DO

1. Start four subagents in parallel (depth 1), each writing its own draft file in `.ds/data/` (create it): (a) shelf, kinds how_things_work + history + trades -> `.ds/data/shelf_a.jsonl`; (b) shelf, kinds motoring + everyday + art + nature -> `.ds/data/shelf_b.jsonl`; (c) radio songs, each verified -> `.ds/data/radio_songs.jsonl`; (d) IPIP BFAS -> `.ds/data/ipip_bfas.json`. Give each subagent the matching FACTS paragraphs verbatim. Write talk, ad, weather, traffic and noise yourself.
2. Merge into `world_src/shelf.jsonl` and `world_src/radio.jsonl` with ids renumbered in order (`sh-0001`..., `ra-0001`...), `world_src/noise.txt`, `world_src/ipip_bfas.json`.
3. Write `world_src/check_data.py` (standard library only; `py -3.11 world_src/check_data.py`) that checks and prints counts per kind and every failure:
   - shelf: schema exact; kinds valid; counts per kind; excerpt 120-300 words; ids unique; no duplicate excerpts; `source_url` is https and its domain is not on a news list (bbc, cnn, reuters, guardian, nytimes, onet, wp.pl, interia, tvn24, polsatnews, gazeta, rp.pl, money.pl, and any domain containing "news");
   - radio: schema exact; kinds valid; counts; text at most 40 words; songs match `^"[^"]+" by .+ \((19[6-9]\d|20[0-2]\d)\)\.$`; no digits followed by a degree sign or "degrees" in weather; ids unique;
   - noise: 250-350 lines, sorted, unique, lower case, `^[a-z]+$`;
   - ipip: exactly 100 items, 10 per aspect, ids unique, keyed in `+`/`-`;
   - every text (shelf excerpt, radio text) scanned against `world_src/feelings.txt` if that file exists (whole words, case-insensitive) and against the words idea, ideas, brainstorm, creative, creativity, invent, invention, inventor, inspiration: print the hits. Shelf and radio items with a hit must be replaced or edited (for a verbatim shelf excerpt, choose another passage). The ipip items are exempt from the scan.
4. Run the checker until it prints no failures.

## FILES YOU MAY TOUCH

`world_src/shelf.jsonl`, `world_src/radio.jsonl`, `world_src/noise.txt`, `world_src/ipip_bfas.json`, `world_src/check_data.py`, `.ds/data/**`.

## MUST NOT TOUCH

Everything else: `sim/**`, `tests/**`, `config/**`, `design/**`, other files in `world_src/`, `PLAN.md`, `HANDOFF.md`, `VISION.md`, `.gitignore`, `.ds/brief_*`. No git commits. No recursive deletes.

## DONE CHECK

`py -3.11 world_src/check_data.py` prints the counts (shelf about 400 in the stated proportions, radio about 600, noise about 300, ipip 100) and `0 failures`.

## REPORT (at most 300 words)

The checker's output; the source sites used for the shelf, with counts; how many songs you could not verify and dropped; the IPIP source URL; anything in the FACTS you read one way where another reading was possible.

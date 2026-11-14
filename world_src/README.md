# world_src

Put the frozen world inputs here, mirroring the `world/` layout in
`design/contracts.md` section 1:

- `deck.jsonl`, `cards.json`, `index.json`, `pupils.json`, `people/<id>.json`
- `letters/day-06.md`, `letters/day-20.md`
- `shelf.jsonl`, `radio.jsonl`, `noise.txt`, `prompts.json`
- `feelings.txt`, `forbidden.txt`, `triggers.json`

`prompts.json` is written by `build-src` from `design/prompts.md` and
`design/seed-person.md` section 6 (B4b). `triggers.json` maps every secret
trigger of the people files to its structured alternatives (B4b);
`forbidden.txt` holds the harness-only phrases the I12 scan refuses.

`index.json` is hand-written (B4c): one card per id in `ids.json`, plus
`mirogoszcz` and `sulmierz` as towns, with aliases, sources and the `go`
places' hours and outdoor flag. `projects.json` is hand-written (B4c): the
hidden causes, actions, needs, effects and observe text of the four projects.
Neither is written by `build-src`.

`py -3.11 -m sim new-run` copies every file under this folder into
`runs/<run_id>/world/`, adds `config/default.json` as `world/config.json`, and
then writes `world/calendar.json`. Files that are expected but absent are listed
in `run.json` under `world_missing`.

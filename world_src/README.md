# world_src

Put the frozen world inputs here, mirroring the `world/` layout in
`design/contracts.md` section 1:

- `deck.jsonl`, `cards.json`, `index.json`, `pupils.json`, `people/<id>.json`
- `letters/day-06.md`, `letters/day-20.md`
- `shelf.jsonl`, `radio.jsonl`, `noise.txt`, `prompts.json`
- `feelings.txt`, `forbidden.txt`

`py -3.11 -m sim new-run` copies every file under this folder into
`runs/<run_id>/world/`, adds `config/default.json` as `world/config.json`, and
then writes `world/calendar.json`. Files that are expected but absent are listed
in `run.json` under `world_missing`.

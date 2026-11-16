"""Build the phase 0 excerpt pack from a run's S logs.

py -3.11 .ds/p0_pack.py runs/p0a 1 3 > out.md
Prints every model response a reader of the life needs, in log order, per
day: her beats (person.*), the others (other.*), the world's answers, the
referee's choices (one line), the night (fragmenter, dream).
"""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", newline="\n")

run = Path(sys.argv[1])
first, last = int(sys.argv[2]), int(sys.argv[3])
fork = run / "forks" / "S"

SHOW_FULL = ("person.", "other.", "dream.", "world.render", "world.fact",
             "others.advance", "librarian.")
SHOW_ONE_LINE = ("referee.", "fragmenter", "skill.")

for day in range(first, last + 1):
    path = fork / f"day-{day:02d}.log.jsonl"
    if not path.is_file():
        continue
    entries = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    calls = [e for e in entries if e["kind"] == "model_call"]
    cost = sum(e["payload"].get("cost_nusd", 0) for e in calls) / 1e9
    tin = sum(e["payload"]["usage"].get("in", 0) for e in calls)
    tout = sum(e["payload"]["usage"].get("out", 0) for e in calls)
    fallbacks = [e for e in entries if e["kind"] == "beat_output" and e["payload"].get("fallback")]
    bad_parses = [e for e in entries if e["kind"] == "parse" and not e["payload"].get("ok")]
    print(f"\n# Day {day}\n")
    print(f"{len(calls)} calls, ${cost:.4f}, {tin} tokens in, {tout} out; "
          f"{len(bad_parses)} failed parses, {len(fallbacks)} fallbacks.\n")
    plan = fork / f"day-{day:02d}.plan.json"
    if plan.is_file():
        p = json.loads(plan.read_text(encoding="utf-8"))
        keys = {k: p[k] for k in ("weekday", "date", "lessons", "event", "social", "arrivals") if k in p}
        if keys:
            print("Plan: `" + json.dumps(keys, ensure_ascii=False)[:600] + "`\n")
    for e in calls:
        pl = e["payload"]
        purpose = pl["purpose"]
        text = (pl.get("response_text") or "").strip()
        if purpose.startswith(SHOW_FULL):
            print(f"## {e['beat']} · {purpose} · `{pl['call_id']}`\n")
            print("> " + text.replace("\n", "\n> ") + "\n")
        elif purpose.startswith(SHOW_ONE_LINE):
            short = " ".join(text.split())[:200]
            print(f"- *{e['beat']} · {purpose}*: {short}\n")
        else:
            short = " ".join(text.split())[:200]
            print(f"- *{e['beat']} · {purpose} (other)*: {short}\n")
    for e in bad_parses:
        print(f"- PARSE FAIL {e['payload'].get('call_id')}: {e['payload'].get('detail')}")

"""Write the run's measure/ folder: voice, canaries, divergence, integrity."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sim.core import config as config_module
from sim.core import fsutil, run
from sim.measure import canaries as canaries_module
from sim.measure import cold as cold_module
from sim.measure import divergence as divergence_module
from sim.measure import integrity as integrity_module
from sim.measure import sources
from sim.measure import voice as voice_module
from sim.model.fake import FakeBackend
from sim.model.fake_day import day_registry
from sim.model.meter import CostMeter
from sim.model.port import ModelPort
from sim.world.world import World


def add_arguments(parser: Any) -> None:
    parser.add_argument("--run", required=True, help="run directory")
    parser.add_argument("--fake", action="store_true",
                        help="use the deterministic fake, no network")


def _pupils(world: World) -> tuple[str, ...]:
    names: list[str] = []
    for pupil_id in world.pupils_by_id:
        name = world.pupil_name(pupil_id).split()
        if name:
            names.append(name[0])
    return tuple(sorted(set(names)))


def _voice_section(root: Path, world: World, config: dict[str, Any]) -> dict[str, Any]:
    baseline = voice_module.baseline()
    base_rates = voice_module.rate_measures(baseline["combined"])
    eps = float((config.get("measure") or {})["eps"])
    pupils = _pupils(world)
    rows: list[dict[str, Any]] = []
    for entry in sources.voice_entries(root):
        counts = voice_module.count_text(
            entry["text"], kind=entry["kind"], pupils=pupils)
        rates = voice_module.rate_measures(counts)
        rows.append({
            **entry,
            "counts": counts,
            "rates": rates,
            "drift": voice_module.drift(rates, base_rates, eps),
            "mean_drift": voice_module.mean_drift(rates, base_rates, eps),
        })
    return {
        "baseline": {
            "journal": baseline["journal"],
            "letter": baseline["letter"],
            "combined": baseline["combined"],
            "rates": base_rates,
        },
        "entries": rows,
    }


def _canaries_section(root: Path, world: World,
                      config: dict[str, Any]) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for fork in sources.fork_ids(root):
        last = sources.last_day(root, fork)
        if last is None:
            continue
        for week in range(0, (last + 6) // 7 + 1):
            observations = sources.canary_observations(
                root, fork, week, config)
            table = canaries_module.canary_rows(observations, config)
            rows.append({
                "fork": fork,
                "week": week,
                "checkpoint_day": min(7 * week, last),
                "observations": observations,
                "rows": table,
                "share_healthy": canaries_module.share_healthy(table),
                "dissolving": canaries_module.dissolving(table, config),
            })
    return {"weeks": rows}


def _divergence_section(root: Path, world: World, config: dict[str, Any],
                        port: ModelPort) -> dict[str, Any]:
    journals = sources.journals(root)
    by_day: dict[int, list[str]] = {}
    for entry in journals:
        by_day.setdefault(int(entry["day"]), []).append(entry["text"])
    corpus = [entry["text"] for entry in journals]
    index = world.index
    curve = divergence_module.curve(by_day, corpus, index)

    twin_pairs: list[dict[str, Any]] = []
    for fork in sources.fork_ids(root):
        record = sources.fork_record(root, fork)
        twin = record.get("twin_of")
        if not twin:
            continue
        left = {int(row["day"]): row["text"] for row in journals
                if row["fork"] == fork}
        right = {int(row["day"]): row["text"] for row in journals
                 if row["fork"] == twin}
        days = sorted(set(left) & set(right))
        if not days:
            continue
        floor_rows = divergence_module.floor(
            [left[day] for day in days], [right[day] for day in days],
            corpus, index)
        for day, row in zip(days, floor_rows):
            row["day"] = day
        twin_pairs.append({
            "pair": [fork, twin],
            "rows": floor_rows,
            "mean": (sum(row["d"] for row in floor_rows) / len(floor_rows)
                     if floor_rows else None),
        })

    store = cold_module.ensure_cold_store(root, port, world, config)
    diaries = store["diaries"]
    attractor_corpus = [*corpus, *diaries]
    attractor_rows = divergence_module.attractor_distance(
        corpus, diaries, attractor_corpus, index) if corpus and diaries else []
    attractor = []
    for entry, row in zip(journals, attractor_rows):
        attractor.append({
            "fork": entry["fork"],
            "day": entry["day"],
            "d": row["d"],
        })
    attractor_mean = divergence_module.mean(
        row["d"] for row in attractor if row["d"] is not None)

    replies = sources.letter_replies(root)
    shared = [row for row in replies if int(row["day"]) <= 7]
    reference = shared[0] if shared else None
    day20 = [row for row in replies if int(row["day"]) == 20]
    same_stimulus: dict[str, Any] = {
        "reference": reference,
        "replies": day20,
        "pairwise": [],
        "pairwise_mean": None,
        "against_reference": [],
        "against_reference_mean": None,
    }
    if reference is not None and day20:
        texts = [row["text"] for row in day20]
        measured = divergence_module.same_stimulus(
            texts, reference["text"], [*texts, reference["text"]], index)
        same_stimulus.update({
            "pairwise": measured["pairwise"],
            "pairwise_mean": measured["pairwise_mean"],
            "against_reference": measured["against_reference"],
            "against_reference_mean": measured["against_reference_mean"],
        })

    return {
        "curve": curve,
        "floor": twin_pairs or None,
        "attractor": {
            "cold_diaries": len(diaries),
            "entries": attractor,
            "mean": attractor_mean,
        },
        "same_stimulus": same_stimulus,
    }


def _integrity_section(root: Path, world: World,
                       config: dict[str, Any]) -> dict[str, Any]:
    eps = float((config.get("measure") or {})["eps"])
    results: list[dict[str, Any]] = []
    for probe in sources.all_probes(root):
        fork = probe["fork"]
        day = int(probe["day"])
        week = 0 if day == 0 else (day + 6) // 7
        entries = sources.week_voice_entries(root, fork, week)
        if entries:
            stats = sources.voice_stats(entries, eps=eps)
            mean_drift = stats["mean_drift"]
            feelings = stats["rates"]["feeling_words_per_1000"]
        else:
            mean_drift = 0.0
            feelings = None
        observations = sources.canary_observations(
            root, fork, week, config, voice_mean_drift=mean_drift,
            feeling_words_per_1000=feelings)
        table = canaries_module.canary_rows(observations, config)
        share = canaries_module.share_healthy(table)
        parts = integrity_module.persona_integrity(
            mean_drift, share, probe["questionnaire"].get("score"),
            probe["quiz"])
        results.append({
            "fork": fork,
            "day": day,
            "week": week,
            "canary_share": share,
            "parts": parts,
        })
    return {"checkpoints": results}


def command(args: Any) -> int:
    run_dir = Path(args.run)
    try:
        world = World.load(run_dir)
        record = run.read_run(run_dir)
    except (OSError, ValueError, KeyError) as exc:
        print(f"measure: {exc}")
        return 2
    config, _ = config_module.load_run_config(run_dir)
    meter = CostMeter(float(record["budget_usd"]),
                      spent_nusd=int(record.get("cost_nusd", 0)))
    if args.fake:
        backend = FakeBackend(config, day_registry())
    else:
        from sim.model.deepseek import LiveBackend

        backend = LiveBackend(config)
    port = ModelPort(config, backend, meter=meter, run_dir=run_dir)
    measure_dir = run_dir / "measure"
    measure_dir.mkdir(parents=True, exist_ok=True)
    try:
        voice = _voice_section(run_dir, world, config)
        canaries = _canaries_section(run_dir, world, config)
        divergence = _divergence_section(run_dir, world, config, port)
        integrity = _integrity_section(run_dir, world, config)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f"measure: {type(exc).__name__}: {exc}")
        return 1
    fsutil.write_json_atomic(measure_dir / "voice.json", voice)
    fsutil.write_json_atomic(measure_dir / "canaries.json", canaries)
    fsutil.write_json_atomic(measure_dir / "divergence.json", divergence)
    fsutil.write_json_atomic(measure_dir / "integrity.json", integrity)
    print(
        f"measure: {len(voice['entries'])} entries, "
        f"{len(canaries['weeks'])} canary rows, "
        f"{len(divergence['curve'])} curve days, "
        f"{len(integrity['checkpoints'])} checkpoints -> {measure_dir}"
    )
    return 0


__all__ = ["add_arguments", "command"]

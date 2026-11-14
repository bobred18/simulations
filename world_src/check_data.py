"""Validate the simulation's mined world data.

Run from the repository root with:

    py -3.11 world_src/check_data.py
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
WORLD = ROOT / "world_src"

SHELF_KINDS = [
    "how_things_work",
    "history",
    "trades",
    "motoring",
    "everyday",
    "art",
    "nature",
]
SHELF_EXPECTED = {
    "how_things_work": 80,
    "history": 70,
    "trades": 70,
    "motoring": 60,
    "everyday": 60,
    "art": 30,
    "nature": 30,
}
RADIO_KINDS = ["song", "talk", "ad", "weather", "traffic"]
RADIO_EXPECTED = {"song": 300, "talk": 140, "ad": 80, "weather": 40, "traffic": 40}

NEWS_DOMAIN_TOKENS = [
    "bbc",
    "cnn",
    "reuters",
    "guardian",
    "nytimes",
    "onet",
    "wp.pl",
    "interia",
    "tvn24",
    "polsatnews",
    "gazeta",
    "rp.pl",
    "money.pl",
    "news",
]

FORBIDDEN_WORDS = [
    "idea",
    "ideas",
    "brainstorm",
    "creative",
    "creativity",
    "invent",
    "invention",
    "inventor",
    "inspiration",
]

SONG_RE = re.compile(r'^"[^"]+" by .+ \((19[6-9]\d|20[0-2]\d)\)\.$')
DEGREE_RE = re.compile(r"\d+\s*(?:\u00b0|degrees?)", re.IGNORECASE)
NOISE_RE = re.compile(r"^[a-z]+$")

BFAS_ASPECTS = {
    "Withdrawal": "Neuroticism",
    "Volatility": "Neuroticism",
    "Compassion": "Agreeableness",
    "Politeness": "Agreeableness",
    "Industriousness": "Conscientiousness",
    "Orderliness": "Conscientiousness",
    "Enthusiasm": "Extraversion",
    "Assertiveness": "Extraversion",
    "Intellect": "Openness/Intellect",
    "Openness": "Openness/Intellect",
}


class Check:
    def __init__(self):
        self.failures = []
        self.counts = {}

    def fail(self, message):
        self.failures.append(message)
        print("FAIL: " + message)

    def read_json(self, path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            self.fail(f"{path.relative_to(ROOT)}: file missing")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.fail(f"{path.relative_to(ROOT)}: cannot read JSON ({exc})")
        return None

    def read_jsonl(self, path):
        rows = []
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                text = f.read()
        except FileNotFoundError:
            self.fail(f"{path.relative_to(ROOT)}: file missing")
            return rows
        except (OSError, UnicodeDecodeError) as exc:
            self.fail(f"{path.relative_to(ROOT)}: cannot read ({exc})")
            return rows
        if text and not text.endswith("\n"):
            self.fail(f"{path.relative_to(ROOT)}: file does not end with a newline")
        for number, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                self.fail(f"{path.relative_to(ROOT)}:{number}: blank line")
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                self.fail(f"{path.relative_to(ROOT)}:{number}: invalid JSON ({exc})")
                continue
            if not isinstance(obj, dict):
                self.fail(f"{path.relative_to(ROOT)}:{number}: line is not a JSON object")
                continue
            rows.append((number, obj))
        return rows

    def check_schema(self, label, number, obj, required):
        actual = set(obj)
        wanted = set(required)
        if actual != wanted:
            missing = sorted(wanted - actual)
            extra = sorted(actual - wanted)
            detail = []
            if missing:
                detail.append("missing " + ", ".join(missing))
            if extra:
                detail.append("extra " + ", ".join(extra))
            self.fail(f"{label}:{number}: schema mismatch ({'; '.join(detail)})")
        for key in required:
            if key in obj and not isinstance(obj[key], str):
                self.fail(f"{label}:{number}: field {key!r} is not a string")


def word_count(text):
    return len(text.split())


def whole_word_pattern(terms):
    if not terms:
        return None
    ordered = sorted({t.strip().lower() for t in terms if t and t.strip()}, key=len, reverse=True)
    if not ordered:
        return None
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in ordered) + r")\b", re.IGNORECASE)


def load_feelings(check):
    path = WORLD / "feelings.txt"
    if not path.exists():
        return []
    terms = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Accept one term per line, and also comma-separated terms.
                terms.extend(part.strip() for part in line.split(","))
    except (OSError, UnicodeDecodeError) as exc:
        check.fail(f"world_src/feelings.txt: cannot read ({exc})")
        return []
    return [t for t in terms if t]


def domain_of(url):
    try:
        parsed = urlparse(url)
    except ValueError:
        return "", ""
    return parsed.scheme, (parsed.hostname or "").lower()


def check_shelf(check, feelings_pattern):
    path = WORLD / "shelf.jsonl"
    rows = check.read_jsonl(path)
    required = ["id", "title", "kind", "source_url", "excerpt"]
    seen_ids = set()
    seen_excerpts = {}
    kind_counts = Counter()
    for number, obj in rows:
        check.check_schema("shelf", number, obj, required)
        if set(obj) != set(required) or not all(isinstance(obj.get(k), str) for k in required):
            continue
        item_id = obj["id"]
        kind = obj["kind"]
        excerpt = obj["excerpt"]
        source = obj["source_url"]

        if kind not in SHELF_KINDS:
            check.fail(f"shelf:{number}: invalid kind {kind!r}")
        else:
            kind_counts[kind] += 1

        if item_id in seen_ids:
            check.fail(f"shelf:{number}: duplicate id {item_id!r}")
        seen_ids.add(item_id)

        if not re.fullmatch(r"sh-\d{4}", item_id):
            check.fail(f"shelf:{number}: id {item_id!r} is not sh-NNNN")

        words = word_count(excerpt)
        if not (120 <= words <= 300):
            check.fail(f"shelf:{number} ({item_id}): excerpt has {words} words, expected 120-300")

        if not excerpt.strip():
            check.fail(f"shelf:{number} ({item_id}): empty excerpt")
        if excerpt in seen_excerpts:
            check.fail(
                f"shelf:{number} ({item_id}): duplicate excerpt of line {seen_excerpts[excerpt]}"
            )
        else:
            seen_excerpts[excerpt] = number

        scheme, host = domain_of(source)
        if scheme != "https":
            check.fail(f"shelf:{number} ({item_id}): source_url is not https ({source!r})")
        if not host:
            check.fail(f"shelf:{number} ({item_id}): source_url has no host")
        else:
            for token in NEWS_DOMAIN_TOKENS:
                if token in host:
                    check.fail(
                        f"shelf:{number} ({item_id}): news-like source domain {host!r}"
                    )
                    break

        if feelings_pattern is not None:
            hits = sorted({m.group(0).lower() for m in feelings_pattern.finditer(excerpt)})
            if hits:
                check.fail(
                    f"shelf:{number} ({item_id}): feeling-word hit(s): {', '.join(hits)}"
                )

    check.counts["shelf_total"] = len(rows)
    check.counts["shelf_kinds"] = dict(kind_counts)
    print(f"shelf: {len(rows)} items")
    for kind in SHELF_KINDS:
        count = kind_counts.get(kind, 0)
        print(f"  {kind}: {count} (expected {SHELF_EXPECTED[kind]})")
        if count != SHELF_EXPECTED[kind]:
            check.fail(
                f"shelf: kind {kind!r} has {count} items, expected {SHELF_EXPECTED[kind]}"
            )
    if len(rows) != sum(SHELF_EXPECTED.values()):
        check.fail(
            f"shelf: {len(rows)} items, expected {sum(SHELF_EXPECTED.values())}"
        )


def check_radio(check, feelings_pattern):
    path = WORLD / "radio.jsonl"
    rows = check.read_jsonl(path)
    required = ["id", "kind", "text"]
    seen_ids = set()
    kind_counts = Counter()
    for number, obj in rows:
        check.check_schema("radio", number, obj, required)
        if set(obj) != set(required) or not all(isinstance(obj.get(k), str) for k in required):
            continue
        item_id = obj["id"]
        kind = obj["kind"]
        text = obj["text"]

        if kind not in RADIO_KINDS:
            check.fail(f"radio:{number}: invalid kind {kind!r}")
        else:
            kind_counts[kind] += 1

        if item_id in seen_ids:
            check.fail(f"radio:{number}: duplicate id {item_id!r}")
        seen_ids.add(item_id)

        if not re.fullmatch(r"ra-\d{4}", item_id):
            check.fail(f"radio:{number}: id {item_id!r} is not ra-NNNN")

        words = word_count(text)
        if words > 40:
            check.fail(f"radio:{number} ({item_id}): {words} words, expected at most 40")
        if not text.strip():
            check.fail(f"radio:{number} ({item_id}): empty text")

        if kind == "song":
            if not SONG_RE.fullmatch(text):
                check.fail(
                    f"radio:{number} ({item_id}): song text does not match title/artist/year format: {text!r}"
                )
            else:
                year = int(re.search(r"\((\d{4})\)\.$", text).group(1))
                if year < 1970:
                    check.fail(f"radio:{number} ({item_id}): song year {year} is before 1970")
        if kind == "weather" and DEGREE_RE.search(text):
            check.fail(
                f"radio:{number} ({item_id}): weather text contains a number with degree/degrees"
            )

        if feelings_pattern is not None:
            hits = sorted({m.group(0).lower() for m in feelings_pattern.finditer(text)})
            if hits:
                check.fail(
                    f"radio:{number} ({item_id}): feeling-word hit(s): {', '.join(hits)}"
                )

    check.counts["radio_total"] = len(rows)
    check.counts["radio_kinds"] = dict(kind_counts)
    print(f"radio: {len(rows)} items")
    for kind in RADIO_KINDS:
        count = kind_counts.get(kind, 0)
        print(f"  {kind}: {count} (expected {RADIO_EXPECTED[kind]})")
        if count != RADIO_EXPECTED[kind]:
            check.fail(
                f"radio: kind {kind!r} has {count} items, expected {RADIO_EXPECTED[kind]}"
            )
    if len(rows) != sum(RADIO_EXPECTED.values()):
        check.fail(
            f"radio: {len(rows)} items, expected {sum(RADIO_EXPECTED.values())}"
        )


def check_noise(check):
    path = WORLD / "noise.txt"
    try:
        with open(path, "r", encoding="utf-8", newline="") as f:
            raw = f.read()
    except FileNotFoundError:
        check.fail("world_src/noise.txt: file missing")
        return
    except (OSError, UnicodeDecodeError) as exc:
        check.fail(f"world_src/noise.txt: cannot read ({exc})")
        return
    if raw and not raw.endswith("\n"):
        check.fail("world_src/noise.txt: file does not end with a newline")
    lines = raw.splitlines()
    print(f"noise: {len(lines)} lines")
    if not (250 <= len(lines) <= 350):
        check.fail(f"noise: {len(lines)} lines, expected 250-350")
    seen = set()
    for number, line in enumerate(lines, 1):
        if not NOISE_RE.fullmatch(line):
            check.fail(f"noise:{number}: {line!r} is not a lower-case letters-only word")
        if line != line.lower():
            check.fail(f"noise:{number}: {line!r} is not lower case")
        if line in seen:
            check.fail(f"noise:{number}: duplicate word {line!r}")
        seen.add(line)
    if lines != sorted(lines):
        check.fail("noise: lines are not in sorted order")


def check_ipip(check):
    path = WORLD / "ipip_bfas.json"
    data = check.read_json(path)
    if data is None:
        return
    if not isinstance(data, dict):
        check.fail("ipip: top-level JSON is not an object")
        return
    if set(data) != {"source_url", "checked", "items"}:
        check.fail(f"ipip: top-level keys are {sorted(data)}")
    source = data.get("source_url")
    if not isinstance(source, str):
        check.fail("ipip: source_url is not a string")
    else:
        scheme, host = domain_of(source)
        if scheme != "https" or not host:
            check.fail(f"ipip: source_url is not a valid https URL ({source!r})")
    if data.get("checked") != "2026-11-14":
        check.fail(f"ipip: checked is {data.get('checked')!r}, expected '2026-11-14'")
    items = data.get("items")
    if not isinstance(items, list):
        check.fail("ipip: items is not a list")
        return

    print(f"ipip: {len(items)} items")
    if len(items) != 100:
        check.fail(f"ipip: {len(items)} items, expected 100")

    required = ["id", "text", "domain", "aspect", "keyed"]
    ids = set()
    texts = set()
    aspect_counts = Counter()
    domain_counts = Counter()
    key_counts = Counter()
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            check.fail(f"ipip:{index}: item is not an object")
            continue
        check.check_schema("ipip", index, item, required)
        if set(item) != set(required) or not all(isinstance(item.get(k), str) for k in required):
            continue
        item_id = item["id"]
        text = item["text"]
        domain = item["domain"]
        aspect = item["aspect"]
        keyed = item["keyed"]
        if item_id in ids:
            check.fail(f"ipip:{index}: duplicate id {item_id!r}")
        ids.add(item_id)
        if not re.fullmatch(r"bfas-\d{3}", item_id):
            check.fail(f"ipip:{index}: id {item_id!r} is not bfas-NNN")
        if not text.strip():
            check.fail(f"ipip:{index} ({item_id}): empty text")
        if text in texts:
            check.fail(f"ipip:{index} ({item_id}): duplicate item text")
        texts.add(text)
        if aspect not in BFAS_ASPECTS:
            check.fail(f"ipip:{index} ({item_id}): unknown aspect {aspect!r}")
        else:
            aspect_counts[aspect] += 1
            if domain != BFAS_ASPECTS[aspect]:
                check.fail(
                    f"ipip:{index} ({item_id}): aspect {aspect!r} mapped to {domain!r}, "
                    f"expected {BFAS_ASPECTS[aspect]!r}"
                )
        if domain not in set(BFAS_ASPECTS.values()):
            check.fail(f"ipip:{index} ({item_id}): unknown domain {domain!r}")
        domain_counts[domain] += 1
        if keyed not in ("+", "-"):
            check.fail(f"ipip:{index} ({item_id}): keyed {keyed!r} is not '+' or '-'")
        key_counts[keyed] += 1

    for aspect in BFAS_ASPECTS:
        count = aspect_counts.get(aspect, 0)
        print(f"  {aspect}: {count} (expected 10)")
        if count != 10:
            check.fail(f"ipip: aspect {aspect!r} has {count} items, expected 10")
    for domain in sorted(set(BFAS_ASPECTS.values())):
        count = domain_counts.get(domain, 0)
        print(f"  {domain}: {count} (expected 20)")
        if count != 20:
            check.fail(f"ipip: domain {domain!r} has {count} items, expected 20")


def main():
    check = Check()
    feelings = load_feelings(check)
    forbidden = list(FORBIDDEN_WORDS) + feelings
    pattern = whole_word_pattern(forbidden)
    if feelings:
        print(f"feeling scan: {len(feelings)} terms from world_src/feelings.txt")
    else:
        print("feeling scan: world_src/feelings.txt absent; fixed forbidden words only")
    print(f"forbidden scan: {len(forbidden)} terms")
    print()

    check_shelf(check, pattern)
    print()
    check_radio(check, pattern)
    print()
    check_noise(check)
    print()
    check_ipip(check)
    print()
    print(f"{len(check.failures)} failures")
    return 0 if not check.failures else 1


if __name__ == "__main__":
    sys.exit(main())

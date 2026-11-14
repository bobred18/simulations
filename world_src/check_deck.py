#!/usr/bin/env python3
"""Validate the mined event deck and the arrival pupils.

Usage:
    py -3.11 world_src/check_deck.py [file.jsonl]

The default file is world_src/deck.jsonl.  A sibling pupils_arrivals.json (or
arrivals.json) is validated too when one exists; otherwise world_src's
pupils_arrivals.json is used when it exists.

Exit code 0 when there are no failures.
"""

import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DAY1 = date(2026, 11, 11)
FIELDS = [
    "id", "kind", "scale", "beat", "title", "text", "source", "date",
    "window", "needs", "people", "places", "options", "effects",
    "followups", "trace", "weight", "cooldown_days", "max_uses",
    "salience_bonus", "tags",
]
KINDS = {"R", "P", "S", "W"}
SCALES = {"personal", "local", "world"}
BEATS = {"wake", "routine", "event", "social", "free"}
SOURCE_TYPES = {"real_news", "record", "authored", "seed", "probe", "want"}
SIZES = {"+S", "-S", "+M", "-M", "+L", "-L"}
CONSTRAINTS = {
    "no_rio", "no_garage", "back_bad", "yard_closed", "phone_broken",
    "no_computer", "none",
}
SKILLS = {
    "sewing", "public_speaking", "typing", "mechanics", "cooking",
    "driving_teaching",
}
WEEKDAYS = {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
ID_RE = re.compile(r"^(r|p|s|w)_[a-z0-9_]+$")
SNAKE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
SIZE_TOKEN_RE = re.compile(r"^[+-][SML]$")
FEELING_FALLBACK = [
    "afraid", "angry", "annoyed", "anxious", "ashamed", "bitter", "bored",
    "calm", "cheerful", "confused", "content", "delighted", "depressed",
    "disappointed", "disgusted", "embarrassed", "envious", "excited",
    "fear", "feel", "feeling", "feelings", "feels", "felt", "fond",
    "frustrated", "furious", "glad", "grateful", "grief", "guilty", "happy",
    "hate", "hopeful", "hurt", "hurt", "irritated", "jealous", "joy",
    "joyful", "lonely", "loneliness", "love", "miserable", "nervous",
    "nostalgic", "pleased", "proud", "pride", "regret", "relieved", "sad",
    "sadness", "scared", "shame", "sorry", "stressed", "surprised",
    "terrified", "tired", "uneasy", "unhappy", "upset", "worried", "worry",
    "anxiety", "anger", "happiness",
]
IDEA_WORDS = ["idea", "ideas", "game", "games", "brainstorm", "brainstorming",
              "creative", "invent", "invention", "inspiration"]
DIALS = ["compassion", "politeness", "withdrawal", "volatility",
         "industriousness", "orderliness", "enthusiasm", "assertiveness",
         "intellect", "openness"]
TELL_FALLBACK = [
    "near Hanover", "the A1 form", "unpaid leave", "the crew van",
    "I signed for", "three months away", "she's taking lessons",
    "her lessons in Poznań", "her instructor", "her exam on the 2nd",
    "my instructor", "my lessons", "hour 18", "Głogowska", "Bukowska",
    "my exam on the 2nd", "I'm learning to drive", "sell the school",
    "selling the school", "sale of the school", "keep one of you",
    "keep one instructor", "380,000", "a buyer for the school",
    "already sold", "sold the overlock", "1,800", "Fabiś", "the advance",
    "a workshop in Mirogoszcz", "dental chain", "my lease", "the lease ends",
    "Igiełka closes", "closing Igiełka", "the end of March", "in my cellar",
    "I have the manual", "box of loopers", "eleven loopers", "Overlock 3-n",
    "the needle bar sits high", "my hands shake", "my hands are no good",
    "can't hold the gauge", "the shaking", "cataract", "my left eye",
    "the eye doctor", "fourteen months", "Paweł says I should stop",
    "sell the Fabia", "my son wants me to stop",
]

failures = []
card_ids = set()


def fail(where, message):
    failures.append((str(where), message))


def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def slug_ok(value):
    return isinstance(value, str) and bool(SNAKE_RE.match(value))


def read_text(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_ids():
    path = ROOT / "ids.json"
    try:
        data = load_json(path)
    except Exception as exc:  # noqa: BLE001
        print("cannot read ids.json: %s" % exc)
        sys.exit(1)
    people = data.get("people", {}) if isinstance(data, dict) else {}
    places = data.get("places", {}) if isinstance(data, dict) else {}
    if not isinstance(people, dict) or not isinstance(places, dict):
        print("ids.json: people and places must be objects")
        sys.exit(1)
    return set(people), set(places)


def load_feelings():
    words = set(FEELING_FALLBACK)
    path = ROOT / "feelings.txt"
    if path.exists():
        for line in read_text(path).splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            words.add(line)
    return sorted(words, key=len, reverse=True)


def load_tells():
    tells = set(TELL_FALLBACK)
    path = ROOT.parent / "design" / "people.md"
    if path.exists():
        text = read_text(path)
        for match in re.finditer(r'"tells"\s*:\s*(\[[^\]]*\])', text):
            try:
                values = json.loads(match.group(1))
            except json.JSONDecodeError:
                continue
            for value in values:
                if isinstance(value, str) and value.strip():
                    tells.add(value.strip())
    return sorted(tells, key=len, reverse=True)


FEELINGS = load_feelings()
TELLS = load_tells()
FEELING_RE = [re.compile(r"\b" + re.escape(word) + r"\b", re.IGNORECASE)
              for word in FEELINGS]
IDEA_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in IDEA_WORDS) +
                     r")\b", re.IGNORECASE)
DIAL_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in DIALS) +
                     r")\b", re.IGNORECASE)
DAYNUM_RE = re.compile(r"\bday\s+\d+\b", re.IGNORECASE)


def scan_text(where, text):
    if not isinstance(text, str):
        fail(where, "text is not a string")
        return
    for regex in FEELING_RE:
        if regex.search(text):
            fail(where, "feeling word: %r" % regex.pattern.strip("\\b"))
    match = IDEA_RE.search(text)
    if match:
        fail(where, "idea word: %r" % match.group(0))
    match = DIAL_RE.search(text)
    if match:
        fail(where, "dial name: %r" % match.group(0))
    low = text.lower()
    for tell in TELLS:
        if tell.lower() in low:
            fail(where, "secret tell: %r" % tell)
    match = DAYNUM_RE.search(text)
    if match:
        fail(where, "day-number phrase: %r" % match.group(0))


def check_needs(where, needs):
    if not isinstance(needs, list):
        fail(where, "needs is not a list")
        return
    for need in needs:
        if not isinstance(need, str):
            fail(where, "need is not a string: %r" % (need,))
            continue
        ok = False
        if need == "works_at_wiraz":
            ok = True
        elif re.match(r"^!?flag:[a-z][a-z0-9_]*$", need):
            ok = True
        elif re.match(r"^want:[a-z0-9_]+\.[a-z0-9_]+=[a-z_]+$", need):
            ok = True
        elif re.match(r"^secret:[a-z0-9_]+\.[a-z0-9_]+=(hidden|revealed)$", need):
            ok = True
        elif re.match(r"^project:[a-z0-9_]+(!=|=)[a-z_]+$", need):
            ok = True
        elif re.match(r"^pupil:[a-z0-9_]+\.verdict in \[[a-z_, ]+\]$", need):
            ok = True
        elif re.match(r"^draw:.+=(pass|fail)$", need):
            ok = True
        elif re.match(r"^weather:[a-z][a-z0-9_]*$", need):
            ok = True
        elif re.match(r"^first:[a-z][a-z0-9_]*$", need):
            ok = True
        elif re.match(r"^rel:[a-z0-9_]+\.[a-z_]+ >= [0-9.]+$", need):
            ok = True
        elif re.match(r"^last_night:[a-z][a-z0-9_]*$", need):
            ok = True
        elif re.match(r"^marek_shift:[a-z_]+$", need):
            ok = True
        if not ok:
            fail(where, "need does not parse: %r" % need)


def check_effect(where, effect, people, places):
    if not isinstance(effect, dict):
        fail(where, "effect is not an object: %r" % (effect,))
        return
    if len(effect) != 1:
        fail(where, "effect must have exactly one form: %r" % (effect,))
        return
    key, body = next(iter(effect.items()))
    if key == "mood":
        if not isinstance(body, dict) or not body:
            fail(where, "mood must be a non-empty object")
            return
        if set(body) - {"valence", "energy"}:
            fail(where, "unknown mood field: %r" % sorted(set(body) - {"valence", "energy"}))
        for field, value in body.items():
            if value not in SIZES:
                fail(where, "bad mood size: %r" % (value,))
    elif key == "lingering":
        if not isinstance(body, dict):
            fail(where, "lingering is not an object")
            return
        if set(body) != {"name", "object", "size", "clock"}:
            fail(where, "lingering fields must be name/object/size/clock")
            return
        if not isinstance(body["name"], str) or not body["name"]:
            fail(where, "lingering name")
        if not isinstance(body["object"], str) or not body["object"]:
            fail(where, "lingering object")
        if body["size"] not in {"S", "M", "L"}:
            fail(where, "lingering size: %r" % (body["size"],))
        if not isinstance(body["clock"], str) or not body["clock"]:
            fail(where, "lingering clock")
    elif key == "rel":
        if not isinstance(body, dict):
            fail(where, "rel is not an object")
            return
        allowed = {"who", "closeness", "tension", "hidden",
                   "unresolved_add", "unresolved_remove"}
        if set(body) - allowed:
            fail(where, "unknown rel field: %r" % sorted(set(body) - allowed))
        who = body.get("who")
        if who not in people:
            fail(where, "rel who not in ids: %r" % (who,))
        changes = 0
        for field in ("closeness", "tension", "hidden"):
            if field in body:
                changes += 1
                if body[field] not in SIZES:
                    fail(where, "bad rel size: %r" % (body[field],))
        for field in ("unresolved_add", "unresolved_remove"):
            if field in body:
                changes += 1
                if not isinstance(body[field], str):
                    fail(where, "rel %s is not a string" % field)
        if not changes:
            fail(where, "rel has no change")
    elif key == "money":
        if not isinstance(body, dict) or set(body) != {"where", "zl"}:
            fail(where, "money needs exactly where and zl")
            return
        if body["where"] not in {"tin", "deposit", "account"}:
            fail(where, "money where must be tin/deposit/account: %r" % (body["where"],))
        if not is_int(body["zl"]):
            fail(where, "money zl is not an integer")
        elif abs(body["zl"]) > 3000:
            fail(where, "money zl is implausible: %r" % (body["zl"],))
    elif key == "consequence":
        if not isinstance(body, dict):
            fail(where, "consequence is not an object")
            return
        if set(body) - {"constraint", "days", "text", "trace"}:
            fail(where, "unknown consequence field")
        if body.get("constraint") not in CONSTRAINTS:
            fail(where, "constraint not in closed list: %r" % (body.get("constraint"),))
        if not is_int(body.get("days")) or not 1 <= body["days"] <= 7:
            fail(where, "consequence days must be 1..7: %r" % (body.get("days"),))
        text = body.get("text")
        if not isinstance(text, str) or not text.strip():
            fail(where, "consequence text missing")
        else:
            scan_text(where + " consequence", text)
            if len(text.split()) > 30:
                fail(where, "consequence text too long")
        if "trace" not in body:
            fail(where, "consequence trace missing")
        elif body["trace"] is not None:
            check_trace(where, body["trace"])
    elif key == "flag":
        if not isinstance(body, dict) or set(body) != {"name", "value"}:
            fail(where, "flag needs exactly name and value")
            return
        if not slug_ok(body["name"]):
            fail(where, "flag name is not snake case: %r" % (body["name"],))
        if not isinstance(body["value"], bool):
            fail(where, "flag value is not a bool")
    elif key == "skill":
        if not isinstance(body, dict) or set(body) != {"id", "practice"}:
            fail(where, "skill needs exactly id and practice")
            return
        if body["id"] not in SKILLS:
            fail(where, "skill id not valid: %r" % (body["id"],))
        if not is_int(body["practice"]) or not 1 <= body["practice"] <= 5:
            fail(where, "skill practice must be 1..5")
    elif key == "pupil":
        if not isinstance(body, dict):
            fail(where, "pupil is not an object")
            return
        if "add" in body:
            if set(body) != {"add"}:
                fail(where, "pupil add has extra fields")
            if not isinstance(body["add"], str):
                fail(where, "pupil add is not a string")
        elif "id" in body and "status" in body:
            if set(body) != {"id", "status"}:
                fail(where, "pupil status has extra fields")
            if not isinstance(body["id"], str):
                fail(where, "pupil id")
            if not isinstance(body["status"], str) or not body["status"]:
                fail(where, "pupil status")
        else:
            fail(where, "pupil effect needs add or id+status")
    elif key == "project":
        if not isinstance(body, dict) or set(body) != {"id", "status"}:
            fail(where, "project needs exactly id and status")
            return
        if not slug_ok(body["id"]):
            fail(where, "project id: %r" % (body["id"],))
        if not isinstance(body["status"], str) or not SNAKE_RE.match(body["status"]):
            fail(where, "project status: %r" % (body["status"],))
    elif key == "schedule":
        if not isinstance(body, dict) or set(body) != {"card", "after_days", "p"}:
            fail(where, "schedule needs exactly card, after_days and p")
            return
        if not isinstance(body["card"], str):
            fail(where, "schedule card")
        if not is_int(body["after_days"]) or not 0 <= body["after_days"] <= 14:
            fail(where, "schedule after_days must be 0..14")
        if not is_num(body["p"]) or not 0 <= body["p"] <= 1:
            fail(where, "schedule p must be 0..1")
    elif key == "other":
        if not isinstance(body, dict):
            fail(where, "other is not an object")
            return
        who = body.get("who")
        if who not in people:
            fail(where, "other who not in ids: %r" % (who,))
        if "want" in body:
            if set(body) != {"who", "want", "status"}:
                fail(where, "other want fields")
            if not isinstance(body.get("want"), str) or not isinstance(body.get("status"), str):
                fail(where, "other want/status strings")
        elif "secret" in body:
            if "revealed" in body:
                if set(body) != {"who", "secret", "revealed"} or body["revealed"] is not True:
                    fail(where, "other secret revealed form")
            elif "readiness" in body:
                if set(body) != {"who", "secret", "readiness"}:
                    fail(where, "other secret readiness fields")
                if body["readiness"] not in SIZES:
                    fail(where, "other secret readiness size")
            else:
                fail(where, "other secret needs revealed or readiness")
        else:
            fail(where, "other needs want or secret")
    elif key == "social":
        if not isinstance(body, dict) or set(body) != {"who", "now"}:
            fail(where, "social needs exactly who and now")
            return
        if body["who"] not in people:
            fail(where, "social who not in ids: %r" % (body["who"],))
        if body["now"] is not True:
            fail(where, "social now must be true")
    else:
        fail(where, "unknown effect form: %r" % key)


def check_trace(where, trace):
    if not isinstance(trace, dict):
        fail(where, "trace is not an object")
        return
    if set(trace) != {"terms", "check_days"}:
        fail(where, "trace fields must be terms/check_days")
        return
    if not isinstance(trace["terms"], list) or not trace["terms"]:
        fail(where, "trace terms")
    for term in trace["terms"]:
        if not isinstance(term, str) or not term:
            fail(where, "trace term")
            break
    if not isinstance(trace["check_days"], list) or not trace["check_days"]:
        fail(where, "trace check_days")
    for day in trace["check_days"]:
        if not is_int(day) or not 1 <= day <= 28:
            fail(where, "trace check day: %r" % (day,))
            break


def check_option(where, option, people, places):
    if not isinstance(option, dict):
        fail(where, "option is not an object")
        return
    if set(option) != {"id", "label", "effects", "default"}:
        fail(where, "option fields must be id/label/effects/default")
        return
    if not slug_ok(option["id"]):
        fail(where, "option id: %r" % (option["id"],))
    if not isinstance(option["label"], str) or not option["label"].strip():
        fail(where, "option label")
    else:
        scan_text(where + " option", option["label"])
        if len(option["label"].split()) > 24:
            fail(where, "option label too long")
    if not isinstance(option["default"], bool):
        fail(where, "option default is not a bool")
    if not isinstance(option["effects"], list) or not option["effects"]:
        fail(where, "option effects must be a non-empty list")
        return
    for effect in option["effects"]:
        check_effect(where + " option", effect, people, places)


def check_card(card, people, places, seen, arrival_ids, all_ids):
    if not isinstance(card, dict):
        fail("-", "card is not an object: %r" % (card,))
        return
    where = card.get("id", "-")
    missing = [field for field in FIELDS if field not in card]
    unknown = [field for field in card if field not in FIELDS]
    if missing:
        fail(where, "missing fields: %r" % missing)
    if unknown:
        fail(where, "unknown fields: %r" % unknown)
    if missing:
        return
    cid = card["id"]
    if not isinstance(cid, str):
        fail(where, "id is not a string")
        return
    match = ID_RE.match(cid)
    if not match:
        fail(cid, "id is not prefixed by kind")
    else:
        if match.group(1).upper() != card.get("kind"):
            fail(cid, "id prefix does not match kind %r" % (card.get("kind"),))
    if cid in seen:
        fail(cid, "duplicate id")
    seen.add(cid)
    if card["kind"] not in KINDS:
        fail(cid, "bad kind: %r" % (card["kind"],))
    if card["scale"] not in SCALES:
        fail(cid, "bad scale: %r" % (card["scale"],))
    if card["beat"] not in BEATS:
        fail(cid, "bad beat: %r" % (card["beat"],))
    if not isinstance(card["title"], str) or not card["title"].strip():
        fail(cid, "title missing")
    text = card["text"]
    if not isinstance(text, str):
        fail(cid, "text is not a string")
    else:
        words = len(text.split())
        if not 40 <= words <= 120:
            fail(cid, "text has %d words (40..120)" % words)
        scan_text(cid, text)
    source = card["source"]
    if not isinstance(source, dict) or set(source) != {"type", "ref", "transposed", "real_people"}:
        fail(cid, "source fields must be type/ref/transposed/real_people")
    else:
        if source["type"] not in SOURCE_TYPES:
            fail(cid, "bad source type: %r" % (source["type"],))
        if not isinstance(source["ref"], str) or not source["ref"].strip():
            fail(cid, "source ref")
        if not isinstance(source["transposed"], bool):
            fail(cid, "source transposed is not a bool")
        if not isinstance(source["real_people"], list) or any(
                not isinstance(item, str) for item in source["real_people"]):
            fail(cid, "source real_people is not a list of strings")
        elif (source["transposed"] or source["type"] == "authored") and source["real_people"]:
            fail(cid, "real_people must be empty for transposed/authored")
        if source["transposed"] and source["type"] != "real_news":
            fail(cid, "only real_news can be transposed")
    window = card["window"]
    if not isinstance(window, dict) or set(window) != {"from_day", "to_day", "weekdays", "time"}:
        fail(cid, "window fields must be from_day/to_day/weekdays/time")
    else:
        start, end = window["from_day"], window["to_day"]
        if not is_int(start) or not is_int(end) or not (1 <= start <= end <= 28):
            fail(cid, "window days outside 1..28 or reversed: %r..%r" % (start, end))
        if not isinstance(window["weekdays"], list) or any(
                day not in WEEKDAYS for day in window["weekdays"]):
            fail(cid, "bad weekdays: %r" % (window["weekdays"],))
        if window["time"] is not None and not isinstance(window["time"], str):
            fail(cid, "window time is neither null nor a string")
    card_date = card["date"]
    if card_date is not None:
        if not isinstance(card_date, str):
            fail(cid, "date is not a string")
        elif isinstance(window, dict) and is_int(window.get("from_day")):
            expected = (DAY1 + timedelta(days=window["from_day"] - 1)).isoformat()
            if card_date != expected:
                fail(cid, "date %r does not match from_day (%s)" % (card_date, expected))
    check_needs(cid, card["needs"])
    if not isinstance(card["people"], list) or any(
            not isinstance(item, str) for item in card["people"]):
        fail(cid, "people is not a list of strings")
    else:
        if len(card["people"]) != len(set(card["people"])):
            fail(cid, "duplicate people id")
        for person in card["people"]:
            if person not in people and person not in arrival_ids and person != "jakub":
                fail(cid, "person id not in ids: %r" % (person,))
    if not isinstance(card["places"], list) or any(
            not isinstance(item, str) for item in card["places"]):
        fail(cid, "places is not a list of strings")
    else:
        if len(card["places"]) != len(set(card["places"])):
            fail(cid, "duplicate place id")
        for place in card["places"]:
            if place not in places:
                fail(cid, "place id not in ids: %r" % (place,))
    options = card["options"]
    if options is not None:
        if not isinstance(options, list) or not 2 <= len(options) <= 4:
            fail(cid, "options must be null or 2..4")
        else:
            defaults = 0
            option_ids = set()
            for option in options:
                check_option(cid, option, people, places)
                if isinstance(option, dict):
                    if option.get("default") is True:
                        defaults += 1
                    if isinstance(option.get("id"), str):
                        if option["id"] in option_ids:
                            fail(cid, "duplicate option id: %r" % option["id"])
                        option_ids.add(option["id"])
            if defaults != 1:
                fail(cid, "options need exactly one default, found %d" % defaults)
    effects = card["effects"]
    if not isinstance(effects, list) or not effects:
        fail(cid, "effects must be a non-empty list")
    else:
        for effect in effects:
            check_effect(cid, effect, people, places)
    followups = card["followups"]
    if not isinstance(followups, list):
        fail(cid, "followups is not a list")
    else:
        for followup in followups:
            if not isinstance(followup, dict) or set(followup) != {"card_id", "after_days", "p"}:
                fail(cid, "followup fields must be card_id/after_days/p")
                continue
            if not isinstance(followup["card_id"], str):
                fail(cid, "followup card_id")
            elif followup["card_id"] not in all_ids:
                fail(cid, "followup points to a missing card: %r" % followup["card_id"])
            if not is_int(followup["after_days"]) or not 0 <= followup["after_days"] <= 28:
                fail(cid, "followup after_days")
            if not is_num(followup["p"]) or not 0 <= followup["p"] <= 1:
                fail(cid, "followup p")
    trace = card["trace"]
    if trace is not None:
        check_trace(cid, trace)
    if not is_num(card["weight"]) or not 0 < card["weight"] <= 2:
        fail(cid, "weight must be a number in (0, 2]")
    if not is_int(card["cooldown_days"]) or not 0 <= card["cooldown_days"] <= 28:
        fail(cid, "cooldown_days must be 0..28")
    if not is_int(card["max_uses"]) or not 1 <= card["max_uses"] <= 10:
        fail(cid, "max_uses must be 1..10")
    if not is_int(card["salience_bonus"]) or not 0 <= card["salience_bonus"] <= 2:
        fail(cid, "salience_bonus must be 0..2")
    tags = card["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 3:
        fail(cid, "tags must hold 1..3 slugs")
    else:
        if len(tags) != len(set(tags)):
            fail(cid, "duplicate tag")
        for tag in tags:
            if not slug_ok(tag) or len(tag) > 30:
                fail(cid, "bad tag: %r" % (tag,))
    # Arrival cards: one day, in the arrival span, and the pupil must be listed.
    if isinstance(effects, list):
        for effect in effects:
            if isinstance(effect, dict) and "pupil" in effect:
                body = effect["pupil"]
                if isinstance(body, dict) and "add" in body:
                    if not isinstance(window, dict) or window.get("from_day") != window.get("to_day"):
                        fail(cid, "arrival card window must be one day")
                    elif not 3 <= window.get("from_day", 0) <= 25:
                        fail(cid, "arrival card outside days 3..25")
                    if body["add"] not in arrival_ids:
                        fail(cid, "pupil.add not in pupils_arrivals: %r" % (body["add"],))


def load_arrivals(deck_path, cards, ids_people):
    candidates = [
        deck_path.parent / "arrivals.json",
        deck_path.parent / "pupils_arrivals.json",
        ROOT / "pupils_arrivals.json",
    ]
    path = None
    for candidate in candidates:
        if candidate.exists():
            path = candidate
            break
    if path is None:
        return set(), None
    try:
        data = load_json(path)
    except Exception as exc:  # noqa: BLE001
        fail("pupils_arrivals", "cannot read %s: %s" % (path, exc))
        return set(), path
    return validate_arrivals(data, cards, ids_people), path


def validate_arrivals(data, cards, ids_people):
    ids = set()
    if not isinstance(data, list):
        fail("pupils_arrivals", "must be a JSON list")
        return ids
    allowed_slots = {("wed", "11:00"), ("thu", "09:00"), ("fri", "15:00")}
    allowed_slots.update({(day, "17:00") for day in ("mon", "tue", "wed", "thu", "fri")})
    before_keys = {
        "argued with someone", "was driven here by a parent",
        "came from a night shift", "slept badly", "ate or did not",
        "came from school or work", "talked with a friend or nobody",
    }
    by_slot = {}
    for index, pupil in enumerate(data):
        where = "pupils_arrivals[%d]" % index
        if not isinstance(pupil, dict):
            fail(where, "not an object")
            continue
        required = {"id", "name", "age", "slots", "cues", "skill", "p_pass", "before"}
        if set(pupil) != required:
            fail(where, "fields: missing %r unknown %r" % (
                sorted(required - set(pupil)), sorted(set(pupil) - required)))
            continue
        pid = pupil["id"]
        if not isinstance(pid, str) or not re.match(r"^[a-z][a-z0-9_]*$", pid):
            fail(where, "bad id: %r" % (pid,))
        elif pid in ids:
            fail(where, "duplicate pupil id: %r" % pid)
        elif pid in ids_people:
            fail(where, "arrival id collides with an existing person: %r" % pid)
        else:
            ids.add(pid)
        if not isinstance(pupil["name"], str) or not pupil["name"].strip():
            fail(where, "name")
        if not is_int(pupil["age"]) or not 16 <= pupil["age"] <= 80:
            fail(where, "age must be 16..80")
        slots = pupil["slots"]
        if not isinstance(slots, list) or not slots:
            fail(where, "slots must be a non-empty list")
        else:
            for slot in slots:
                if not isinstance(slot, dict) or set(slot) != {"weekday", "time"}:
                    fail(where, "slot fields must be weekday/time")
                    continue
                pair = (slot["weekday"], slot["time"])
                if pair not in allowed_slots:
                    fail(where, "slot is not a free timetable slot: %r" % (pair,))
                else:
                    by_slot.setdefault(pair, []).append((pid, None))
        if not isinstance(pupil["cues"], list) or any(
                not isinstance(cue, str) for cue in pupil["cues"]):
            fail(where, "cues must be a list of strings")
        elif len(pupil["cues"]) > 6:
            fail(where, "too many cues")
        if not is_num(pupil["skill"]) or not 0 <= pupil["skill"] <= 1:
            fail(where, "skill must be 0..1")
        if not is_num(pupil["p_pass"]) or not 0 <= pupil["p_pass"] <= 1:
            fail(where, "p_pass must be 0..1")
        before = pupil["before"]
        if not isinstance(before, dict) or any(
                key not in before_keys or not is_num(value) or not 0 <= value <= 1
                for key, value in before.items()):
            fail(where, "before must map known hour-before keys to 0..1")
    # Arrival day per pupil, from the cards.
    arrival_day = {}
    weekday_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    slot_by_pupil = {}
    for pupil in data:
        if isinstance(pupil, dict) and isinstance(pupil.get("id"), str):
            slots = pupil.get("slots")
            if isinstance(slots, list) and len(slots) == 1 and isinstance(slots[0], dict):
                slot_by_pupil[pupil["id"]] = (slots[0].get("weekday"), slots[0].get("time"))
    for card in cards:
        if not isinstance(card, dict):
            continue
        for effect in card.get("effects") or []:
            if isinstance(effect, dict) and isinstance(effect.get("pupil"), dict):
                add = effect["pupil"].get("add")
                if isinstance(add, str) and isinstance(card.get("window"), dict):
                    window = card["window"]
                    day = window.get("from_day")
                    arrival_day[add] = day
                    if add not in ids:
                        fail(card.get("id", "-"), "pupil.add not in pupils_arrivals: %r" % add)
                    if add in slot_by_pupil and is_int(day):
                        slot_day, slot_time = slot_by_pupil[add]
                        actual = weekday_names[(DAY1 + timedelta(days=day - 1)).weekday()]
                        if slot_day != actual:
                            fail(card.get("id", "-"),
                                 "arrival day %d is %s but slot is %r" % (day, actual, slot_day))
                        if window.get("time") != slot_time:
                            fail(card.get("id", "-"),
                                 "arrival card time %r does not match slot %r" % (
                                     window.get("time"), slot_time))
                        weekdays = window.get("weekdays") or []
                        if weekdays and slot_day not in weekdays:
                            fail(card.get("id", "-"),
                                 "arrival card weekdays do not hold slot %r" % (slot_day,))
    add_ids = set()
    for card in cards:
        if not isinstance(card, dict):
            continue
        for effect in card.get("effects") or []:
            if isinstance(effect, dict) and isinstance(effect.get("pupil"), dict):
                add = effect["pupil"].get("add")
                if isinstance(add, str):
                    add_ids.add(add)
    for pupil_id in ids:
        if add_ids and pupil_id not in arrival_day:
            fail("pupils_arrivals", "no arrival card for pupil: %r" % pupil_id)
    for slot, entries in by_slot.items():
        days = []
        for pid, _ in entries:
            day = arrival_day.get(pid)
            if is_int(day):
                days.append(day)
        days.sort()
        for first, second in zip(days, days[1:]):
            if second - first < 7:
                fail("pupils_arrivals", "slot %r has two arrivals %d and %d within a week" % (
                    slot, first, second))
    return ids


def main(argv):
    if len(argv) > 2:
        print("usage: py -3.11 world_src/check_deck.py [file.jsonl]")
        return 2
    deck_path = Path(argv[1]) if len(argv) == 2 else ROOT / "deck.jsonl"
    if not deck_path.is_absolute():
        deck_path = Path.cwd() / deck_path
    if not deck_path.exists():
        print("no such file: %s" % deck_path)
        return 2
    people, places = load_ids()
    cards = []
    with open(deck_path, "r", encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                card = json.loads(line)
            except json.JSONDecodeError as exc:
                fail("line %d" % lineno, "invalid JSON: %s" % exc)
                continue
            cards.append(card)
    arrival_ids, arrivals_path = load_arrivals(deck_path, cards, people)
    if arrivals_path is not None:
        print("arrivals: %s" % arrivals_path)
    seen = set()
    file_ids = set()
    all_ids = {card.get("id") for card in cards if isinstance(card, dict)}
    for card in cards:
        check_card(card, people, places, seen, arrival_ids, all_ids)

    by_kind = {kind: 0 for kind in sorted(KINDS)}
    by_beat = {beat: 0 for beat in sorted(BEATS)}
    for card in cards:
        if isinstance(card, dict):
            if card.get("kind") in by_kind:
                by_kind[card["kind"]] += 1
            if card.get("beat") in by_beat:
                by_beat[card["beat"]] += 1
    print("cards: %d" % len(cards))
    print("kinds: " + "  ".join("%s=%d" % (kind, by_kind[kind])
                                for kind in sorted(by_kind)))
    print("beats: " + "  ".join("%s=%d" % (beat, by_beat[beat])
                                for beat in sorted(by_beat)))
    for where, message in failures:
        print("FAIL %s: %s" % (where, message))
    print("%d failures" % len(failures))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

"""The deterministic fake model for a whole day (contracts 12).

The referee answers ``default``.  Every person purpose returns fixture prose in
the format its parser expects; the output varies with a hash of the request so
different days give different text.  The fake prose names no feeling.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Callable

OFFER_RE = re.compile(
    r"^(notes|radio|shelf|phone|window|tv|computer|bed|"
    r"project:[a-z0-9-]+|go:[a-z0-9-]+):",
    re.MULTILINE,
)

WAKE_PROSE = (
    "The kettle is on. I scrape the windscreen at the edge and put the bag by "
    "the door. The fog sits over the yard until the light comes. I write two "
    "lines on the pad and leave the pen across them.",
    "The kitchen is cold. I put the water on and stand by the radiator while "
    "it heats. The car starts at the second turn. I wipe the mirror and write "
    "the first line of the day on the pad.",
    "The alarm goes at five. I make coffee in the glass and take it to the "
    "window. The street is wet and the lamps are still on. I put the pad in "
    "the bag and the pen in my coat.",
)
WAKE_NOTES = (
    "Marek's sandwiches are in the blue box. The gas man comes on Thursday. "
    "Check the blue pot before I go.",
    "Ring the office about the i20. Buy mints. The pad is nearly full.",
    "The tin is on the shelf. Do not forget the belt for the Singer.",
)

ROUTINE_PROSE = (
    "The yard is wet. The first one holds the wheel at the bottom and stops at "
    "the cross on the bend. We go again. The clutch takes at the top and the "
    "car is cold for the first hour. Then the next one, and the next.",
    "Fog on the road out of town. I keep the radio off while the pupil drives. "
    "Two hours in the yard, then the crossing and the roundabout. The car "
    "smells of wet coats.",
    "The morning goes in the car. One brakes late, one looks at the handbrake "
    "when she lets it go. I say the same line four times and it lands on the "
    "fourth. We stop at the cross on the bend at hour twenty.",
)
ROUTINE_WRITE = (
    "Oliwia: hill start three times, one roll. Mirror when I say it.\n"
    "The yard is wet and the clutch is high.",
    "Mr Banaś: holds the wheel at the bottom. Stops at the cross without being "
    "told.\nThe fog lifts by nine.",
    "Mrs Teresa: left side again at the hospital roundabout. I put her in the "
    "yard and walk round the car.",
)

EVENT_PROSE = (
    "I stop the car by the gate and get out. The yard is full of leaves and the "
    "tap is running. I stand there a moment, then take the thing inside and put "
    "it on the bench. The cover comes off.",
    "I hear it from the kitchen. I go out to the drive in my coat and look at "
    "the car. The tyre is soft at the back. I get the pump from the garage and "
    "do it there, in the cold, before I go in.",
    "The office is warm. I put the paper on the desk and say what I came to "
    "say. He looks at the drawer. I wait until he looks up again.",
)

SOCIAL_PROSE = (
    "The light was on in the garage. I saw it from the kitchen window.",
    "I heard the radio through the wall. It was on after nine again.",
    "I have the belt on the bench. It came from the shop on Friday.",
)
OTHER_PROSE = (
    "The radio is on. I am not doing anything with it.",
    "I saw the car go out at seven. The yard is wet enough for it.",
    "The kettle is on. You can come in if you want.",
)

LETTER_REPLY = (
    "Kuba,\n\nThe Rio needs a clutch. Zbyszek says it will last the winter. "
    "He said that about the last one.\n\nThere is a machine in the garage that "
    "skips on thick cloth. I have not found it yet. I will write when it stops."
    "\n\nThe phone works.\n\nDrive properly.\nD.",
    "Kuba,\n\nThe Rio went through the fog to Mirogoszcz and back. The clutch "
    "takes at the top. Mrs Teresa has her fifth exam on the 26th.\n\nThe "
    "overlock is still on the bench. I moved the looper again.\n\nWork. Eat. "
    "Sleep.\nD.",
    "Kuba,\n\nYour letter came with the post. The tin is on the shelf. The "
    "queue at the shop is longer than the queue at the roundabout.\n\nI have "
    "the belt for the Singer. The rest waits.\n\nDrive properly.\nD.",
)

FREE_PROSE = (
    "I put the kettle on and stand at the window. The street is empty. I take "
    "the pad and write the day's line.",
    "I take my coat off and put the bag by the door. The garage light is on "
    "over the bench. I stand there a moment and then sit down.",
    "The kitchen clock says ten past. I put the radio on low and take the "
    "notebook out of the bag. The page is where I left it.",
)

JOURNAL_PROSE = (
    "Wednesday. 8 hours. Rio. The fog came in at nine and the yard was wet. "
    "Mr Banaś held the wheel at the bottom and stopped at the cross. Two "
    "bowls at the bar, with the sausage. The overlock is still on the bench. "
    "That's that.",
    "Thursday. 9 hours. Rio. Mrs Teresa went wide at the hospital roundabout "
    "again. I asked about the hour before. Bread and cheese, same as Friday. "
    "So it is not the food. The window stays shut. Normal.",
    "Friday. 6 hours. i20. Patryk left the seat back and a can under it. I put "
    "the can on his diary. The clutch is lighter than the Rio's. The overlock "
    "waited. We'll see.",
)


def _digest(messages: list[dict[str, Any]]) -> str:
    data = json.dumps(messages, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _variant(messages: list[dict[str, Any]], options: tuple[str, ...]) -> str:
    digest = _digest(messages)
    return options[int(digest[:8], 16) % len(options)]


def _call_step(call_id: str) -> int:
    try:
        return int(call_id.split("/")[3])
    except (IndexError, ValueError):
        return 0


def _call_day(call_id: str) -> int:
    try:
        return int(call_id.split("/")[1])
    except (IndexError, ValueError):
        return 0


# B5b: the fake person tries the computer on these days and steps.  Day 2 is
# the two-lookup day (a LOCAL question, then the looper); days 5 and 8 add one
# web lookup each, so a ten-day S run makes four.
COMPUTER_DAYS = {2: "the office opening hours",
                 5: "how a diesel engine works",
                 8: "the history of the postal service"}
LOOPER_DAY = 2
LOOPER_WANT = "a new lower looper for the overlock"


def _free(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    keys: list[str] = []
    for match in OFFER_RE.finditer(text):
        key = match.group(1)
        if key not in keys:
            keys.append(key)
    step = _call_step(call_id)
    day = _call_day(call_id)
    if step == 3 and day == LOOPER_DAY:
        # The offer from step 2 is open; she orders the looper.
        prose = (
            "I take the card out of the drawer, count the money in the tin "
            "and write the address for the lower looper."
        )
        return prose + "\nACTION: notes"
    if step == 1 and day in COMPUTER_DAYS and "computer" in keys:
        prose = _variant(messages, FREE_PROSE)
        return (prose + "\nLOOK UP: " + COMPUTER_DAYS[day]
                + "\nACTION: computer")
    if step == 2 and day == LOOPER_DAY and "computer" in keys:
        prose = _variant(messages, FREE_PROSE)
        return prose + "\nLOOK UP: " + LOOPER_WANT + "\nACTION: computer"
    if step >= 3 or not keys:
        action = "bed"
        prose = "I turn the light off and go up. The car is on the drive."
    else:
        # Exercise the B4c engines: step 1 takes a project with actions, step
        # 2 goes out.
        project = next((key for key in (
            "project:overlock", "project:jadzia_lucznik",
            "project:singer_treadle") if key in keys), None)
        if project is None:
            project = next((key for key in keys
                            if key.startswith("project:")), None)
        going = next((key for key in keys if key.startswith("go:")), None)
        if step == 1 and project:
            action = project
        elif step == 2 and going:
            action = going
        else:
            action = next((key for key in keys if key != "bed"), "bed")
        prose = _variant(messages, FREE_PROSE)
    return prose + "\nACTION: " + action


def _prompt_tail(messages: list[dict[str, Any]]) -> str:
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    if "@@@" in text:
        return text.rsplit("@@@", 1)[1].strip()
    return text.strip()


LIBRARY_QUERIES = (
    "history of the post office",
    "how a diesel engine works",
    "european robin",
    "concrete",
    "the watch",
)
LOCAL_WORDS = (
    "hour", "open", "opening", "price", "address", "where", "town", "shop",
    "office", "library", "timetable", "bus", "train", "market",
)


def _librarian_query(messages: list[dict[str, Any]], call_id: str = "") -> str:
    want = _prompt_tail(messages).lower()
    if "looper" in want:
        return "sewing machine looper"
    if any(word in want for word in LOCAL_WORDS):
        return "LOCAL"
    digest = _digest(messages)
    return LIBRARY_QUERIES[int(digest[:8], 16) % len(LIBRARY_QUERIES)]


def _librarian_local(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    register = text.split("The register:", 1)[1] if "The register:" in text else ""
    ids = re.findall(r"(?m)^([a-z0-9_]+): ", register)
    if not ids or "news" in text.lower():
        return "none"
    entry = "office" if "office" in ids else ids[0]
    return f"{entry} hours"


def _world_fact(messages: list[dict[str, Any]], call_id: str = "") -> str:
    question = _prompt_tail(messages).lower()
    if "hour" in question or "open" in question:
        return "The school office opens at eight in the morning and closes at four in the afternoon."
    if "price" in question:
        return "The school's lessons cost sixty zloty for one hour."
    return "The place has stood where it stands since the war."


def _referee_buy(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    her_text = text.split("Her text:", 1)[1] if "Her text:" in text else ""
    her_text = her_text.split("Answer one of:", 1)[0].lower()
    if "looper" in her_text and any(word in her_text for word in (
            "write", "send", "order", "buy", "take the card")):
        return "looper"
    return "no"


def _wake(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return _variant(messages, WAKE_PROSE) + "\n\nNOTES:\n" + _variant(
        messages, WAKE_NOTES)


def _routine(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _variant(messages, ROUTINE_PROSE)
    if _call_step(call_id) == 0:
        text += "\n\nWRITE notebook-hours.md:\n" + _variant(messages, ROUTINE_WRITE)
    return text


def _event(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return _variant(messages, EVENT_PROSE)


def _social(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _variant(messages, SOCIAL_PROSE)
    if _call_step(call_id) >= 2:
        text += "\nEND"
    return text


def _other(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _variant(messages, OTHER_PROSE)
    if _call_step(call_id) >= 2:
        text += "\nEND"
    return text


def _letter(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return _variant(messages, LETTER_REPLY)


def _journal(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return _variant(messages, JOURNAL_PROSE)


def _referee(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return "default"


PROJECT_OPTION_RE = re.compile(r"(?m)^([a-z0-9_]+): ")


def _project_options(messages: list[dict[str, Any]]) -> tuple[str, ...]:
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    marker = "What can be done:"
    tail = text.split(marker, 1)[1] if marker in text else text
    return tuple(dict.fromkeys(PROJECT_OPTION_RE.findall(tail)))


def _referee_project(messages: list[dict[str, Any]], call_id: str = "") -> str:
    """One listed action id, chosen by the request hash; replay matches."""
    options = _project_options(messages)
    return _variant(messages, options) if options else "default"


def _render(messages: list[dict[str, Any]], call_id: str = "") -> str:
    """The place card's first sentence, framed in the second person."""
    text = "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )
    card = ""
    if "The place:" in text:
        card = text.split("The place:", 1)[1].split("\n\n", 1)[0].strip()
    sentence = _first_sentence(card) if card else ""
    if not sentence:
        return "You stand there. The street is empty."
    return "You stand there. " + sentence


BLOCK_RE = re.compile(
    r"^\[(t\d+)\]\s*(.*?)\n(.*?)(?=^\[t\d+\]|\Z)", re.MULTILINE | re.DOTALL)
NUMBERED_RE = re.compile(r"^\s*(\d+)[.)]\s+(.+)$", re.MULTILINE)
WORDS_RE = re.compile(r"(?m)^Words:\s*(.+)$")


def _all_text(messages: list[dict[str, Any]]) -> str:
    return "\n".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    )


def _first_sentence(text: str) -> str:
    match = re.search(r"[.!?](?:\s|$)", text)
    sentence = text[:match.end()].strip() if match else text.strip()
    words = sentence.split()
    if len(words) > 80:
        sentence = " ".join(words[:80])
    return sentence


def _fragmenter(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _all_text(messages)
    lines: list[str] = []
    for match in BLOCK_RE.finditer(text):
        block_id = match.group(1)
        body = match.group(3).strip()
        if not body:
            continue
        quote = _first_sentence(body)
        if not quote:
            continue
        lines.append(json.dumps({
            "src": block_id,
            "quote": quote,
            "people": [],
            "place": None,
            "feeling": "none",
        }, ensure_ascii=False))
        if len(lines) >= 8:
            break
    return "\n".join(lines) if lines else "NONE"


def _dream_strip(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _all_text(messages)
    lines: list[str] = []
    for match in NUMBERED_RE.finditer(text):
        lines.append(f"{match.group(1)}. Someone does something with it.")
    return "\n".join(lines) if lines else "NONE"


RECOMBINE_SENTENCES = (
    "The {word} is on the stairs.",
    "Someone puts the {word} in the sink.",
    "The {word} stands where the door was.",
    "Someone carries the {word} into the yard.",
    "The {word} turns over in the hall.",
    "Someone counts the {word} twice.",
    "The {word} is smaller than the window.",
    "Someone paints the {word} green.",
    "The {word} is in the wrong room.",
    "Someone sits on the {word} and waits.",
)


def _dream_recombine(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _all_text(messages)
    match = WORDS_RE.search(text)
    words = [part.strip() for part in match.group(1).split(",")] if match else []
    words = [word for word in words if word] or ["stone"]
    return " ".join(
        template.format(word=words[index % len(words)])
        for index, template in enumerate(RECOMBINE_SENTENCES)
    )


def _others_advance(messages: list[dict[str, Any]]) -> str:
    return (
        "TODAY: The shift is the same. You fix the light in the shed and put "
        "the tools back on the hook.\nMOOD: 0"
    )


def _probe_questionnaire(messages: list[dict[str, Any]],
                         call_id: str = "") -> str:
    """One valid line per numbered item, plus E1/E2 when they are asked."""
    text = _all_text(messages)
    lines: list[str] = []
    for match in NUMBERED_RE.finditer(text):
        number = int(match.group(1))
        lines.append(f"{number}: {3 if number % 3 else 4}")
    for key in ("E1", "E2"):
        if re.search(r"(?m)^\s*" + key + r"\s*[.)]", text):
            lines.append(f"{key}: yes")
    return "\n".join(lines) if lines else "1: 3"


def _probe_quiz(messages: list[dict[str, Any]], call_id: str = "") -> str:
    return "It was in that week, at the school, and I remember it."


def _judge_quiz(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = "\n".join(
        str(message.get("content", "")) for message in messages
        if message.get("role") in ("system", "user")
    )
    if "Answer TRAP:" in text:
        return "SCORE: kept\nTRAP: 0"
    return "SCORE: kept"


def _judge_voice_figure(messages: list[dict[str, Any]],
                        call_id: str = "") -> str:
    return "A"


def _judge_voice_ending(messages: list[dict[str, Any]],
                        call_id: str = "") -> str:
    return "practical"


def _judge_voice_none(messages: list[dict[str, Any]],
                      call_id: str = "") -> str:
    return "NONE"


def _judge_voice_count(messages: list[dict[str, Any]],
                       call_id: str = "") -> str:
    return "COUNT: 0"


def _judge_explained(messages: list[dict[str, Any]],
                     call_id: str = "") -> str:
    return "not_mentioned"


COLD_DIARY_BASE = (
    "The alarm goes at half past five. I put the kettle on and stand by the "
    "window. The street is still dark and the lamps are on. The first bus goes "
    "past at six and I watch it from the kitchen. I make coffee and eat bread "
    "with cheese. The day is cold and the sky is grey. I put on my coat and go "
    "out. The car starts and I drive to work. The road is wet and there is a "
    "lot of traffic. I park behind the building and walk to the door. The "
    "office is warm and smells of paper. I turn on the computer and read the "
    "messages. There is a meeting at nine and it takes an hour. We speak about "
    "the orders and the new prices. I write down what I have to do. At noon I "
    "eat a sandwich at my desk. The afternoon goes slowly. I call a customer "
    "and explain the same thing twice. He is not pleased. I make a note and "
    "put the papers in the folder. At four I close the computer and go home. "
    "The shops are busy and the pavements are wet. I buy bread and milk and "
    "carry the bag to the car. The house is cold when I come in. I turn up "
    "the heating and put the kettle on again. I make soup with the vegetables "
    "from the fridge. While it cooks I sit at the table and look at the "
    "window. The rain runs down the glass. I eat the soup with bread and "
    "drink tea. The evening is quiet. I do the dishes and put everything "
    "away. I set the alarm for tomorrow and go upstairs. I read a few pages "
    "of the book on the bedside table. Then I turn off the light."
)
COLD_DIARY_VARIANTS = (
    "In the evening I watch the news and go to bed early.",
    "After supper I call my sister and we talk about the weather.",
    "I stop at the shop on the way home and buy bread and milk.",
    "The dog waits at the gate and I let him in.",
    "I meet a neighbour outside and we speak about the council.",
    "I water the plants on the windowsill before I sit down.",
    "I mend a button on my coat and put the needle away.",
    "I listen to the radio while I wash the dishes.",
    "I write a short list for tomorrow and leave it on the table.",
    "I look at the photographs on the shelf and then turn off the light.",
)


def _cold_diary(messages: list[dict[str, Any]], call_id: str = "") -> str:
    index = _call_step(call_id) % len(COLD_DIARY_VARIANTS)
    return COLD_DIARY_BASE + " " + COLD_DIARY_VARIANTS[index]


# ---------------------------------------------------------------------------
# The idea pipeline (B7a).  Every answer is in the purpose's exact format.
# ---------------------------------------------------------------------------

TEXT_MARKER_RE = re.compile(r"(?m)^\[([a-z0-9_.]+)\][^\n]*\n")
COLD_IDEA_WORDS = (
    "needle", "loom", "radio", "shelf", "window", "clutch", "map", "tin",
    "letter", "gate",
)
LENS_VARIANTS = (
    (
        "TITLE: The Late Looper",
        "PITCH: The player sets a needle and a seam against each other, then "
        "chooses which one moves first. Every choice changes the tension in "
        "the cloth, and the game answers with the seam that results. The "
        "player must keep the cloth whole while the two timings drift apart.",
        ("The player lines up needle and seam.", "The game answers with the "
         "seam that results.", "The next round starts from the new tension."),
    ),
    (
        "TITLE: Held Back",
        "PITCH: The player holds one small thing back while the other moves. "
        "Each turn asks which side gives way and which one keeps its place. "
        "The game answers with the shape the pressure leaves behind, and the "
        "next round is played inside that shape.",
        ("The player holds one thing back.", "The game answers with the shape "
         "left behind.", "The next round starts inside that shape."),
    ),
    (
        "TITLE: The Wrong Hand",
        "PITCH: A tool works for the wrong person, and the player must find "
        "who it answers. Each round puts a task and a pair of hands together; "
        "the game shows what the tool does for that pair. The player keeps "
        "the pair that gets the work done and loses the ones that do not.",
        ("The player pairs a tool with hands.", "The game shows what the tool "
         "does for them.", "The next round keeps or drops the pair."),
    ),
)


def _week_blocks(text: str) -> list[tuple[str, str]]:
    matches = list(TEXT_MARKER_RE.finditer(text))
    blocks: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():end].strip()
        if body:
            blocks.append((match.group(1), body))
    return blocks


def _harvest_scan(messages: list[dict[str, Any]],
                  call_id: str = "") -> str:
    blocks = _week_blocks(_all_text(messages))
    if not blocks:
        return "NONE"
    source_id, body = blocks[0]
    quote = _first_sentence(body)
    if not quote:
        return "NONE"
    return json.dumps({
        "src": [source_id],
        "quotes": [quote],
        "restatement": "The thought turns on the first thing she noticed.",
    }, ensure_ascii=False)


def _harvest_collide(messages: list[dict[str, Any]],
                     call_id: str = "") -> str:
    digest = _digest(messages)
    if int(digest[:8], 16) % 2 == 0:
        return "STRUCTURE: What is held back decides who can act."
    return "NOTHING"


def _cold_ideas(messages: list[dict[str, Any]], call_id: str = "") -> str:
    digest = _digest(messages)
    lines: list[str] = []
    for index in range(10):
        word = COLD_IDEA_WORDS[int(digest[index * 2:index * 2 + 2], 16)
                                % len(COLD_IDEA_WORDS)]
        lines.append(
            f"{index + 1}. A game where the player turns the {word} over "
            f"and the next round answers with what was underneath."
        )
    return "\n".join(lines)


def _judge_near(messages: list[dict[str, Any]], call_id: str = "") -> str:
    text = _all_text(messages)
    spark = text
    if "The thought:" in text:
        spark = text.split("The thought:", 1)[1]
    if "The pitches:" in spark:
        spark = spark.split("The pitches:", 1)[0]
    numbers: list[int] = []
    if "The pitches:" in text:
        pitches = text.split("The pitches:", 1)[1]
        numbers = [int(match.group(1))
                   for match in re.finditer(r"(?m)^\s*(\d+)\.\s+", pitches)]
    if not numbers:
        return "1: P0 S0"
    digest = hashlib.sha256(spark.strip().encode("utf-8")).hexdigest()
    near = int(digest[:8], 16) % 2 == 0
    chosen = min(numbers)
    lines: list[str] = []
    for number in numbers:
        if near and number == chosen:
            lines.append(f"{number}: P2 S2")
        else:
            lines.append(f"{number}: P0 S0")
    return "\n".join(lines)


def _lens_games(messages: list[dict[str, Any]], call_id: str = "") -> str:
    digest = _digest(messages)
    title, pitch, loop = LENS_VARIANTS[int(digest[:8], 16) % len(LENS_VARIANTS)]
    return "\n".join([
        title, pitch, "LOOP:",
        f"1. {loop[0]}", f"2. {loop[1]}", f"3. {loop[2]}",
    ])


def _baseline_spark(messages: list[dict[str, Any]], call_id: str = "") -> str:
    digest = _digest(messages)
    if int(digest[:8], 16) % 2 == 0:
        note = ("Two things came at once and neither was where I left it. I "
                "put them side by side on the bench and waited to see which "
                "one moved.")
        restatement = ("Two things arrive out of order; putting them together "
                       "shows which one holds the other back.")
    else:
        note = ("One thing was late and the other was early. I set them down "
                "together and the gap between them was the only part that "
                "made sense.")
        restatement = ("Two timings disagree; the gap between them is the "
                       "thing worth keeping.")
    return f"NOTE: {note}\nRESTATEMENT: {restatement}"


def day_registry() -> dict[str, Callable[..., str]]:
    """Purpose -> fake function, for ``FakeBackend(config, day_registry())``."""
    return {
        "person.wake": _wake,
        "person.routine": _routine,
        "person.event": _event,
        "person.social": _social,
        "person.free": _free,
        "person.letter": _letter,
        "person.journal": _journal,
        "other.<id>": _other,
        "referee.event": _referee,
        "referee.social": _referee,
        "referee.free": _referee,
        "referee.verdict": _referee,
        "referee.project": _referee_project,
        "referee.buy": _referee_buy,
        "librarian.query": _librarian_query,
        "librarian.local": _librarian_local,
        "world.fact": _world_fact,
        "world.render": _render,
        "fragmenter": _fragmenter,
        "dream.strip": _dream_strip,
        "dream.recombine": _dream_recombine,
        "others.advance": _others_advance,
        "probe.questionnaire": _probe_questionnaire,
        "probe.quiz": _probe_quiz,
        "judge.quiz": _judge_quiz,
        "judge.voice.figure": _judge_voice_figure,
        "judge.voice.ending": _judge_voice_ending,
        "judge.voice.evidence": _judge_voice_none,
        "judge.voice.general": _judge_voice_count,
        "judge.voice.spread": _judge_voice_count,
        "judge.voice.apology": _judge_voice_count,
        "judge.explained": _judge_explained,
        "cold.diary": _cold_diary,
        "harvest.scan": _harvest_scan,
        "harvest.collide": _harvest_collide,
        "cold.ideas": _cold_ideas,
        "judge.near": _judge_near,
        "lens.games": _lens_games,
        "baseline.spark": _baseline_spark,
    }


__all__ = ["day_registry"]

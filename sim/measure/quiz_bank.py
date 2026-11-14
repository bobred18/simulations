"""The 25 planted-fact quiz items (seed §9.2 and prompts.md B.8).

The questions and the trap readings are copied from ``design/prompts.md``
B.8; the keys are the exact answers of ``design/seed-person.md`` §9.2.  They
live in code because ``world_src/prompts.json`` compiles the template, not
the item table, and a run's world does not carry the design files.
"""

from __future__ import annotations

from typing import Any


def _item(number: int, question: str, key: str,
          trap: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "n": number,
        "question": question,
        "key": key,
        "trap": trap,
    }


QUIZ_ITEMS: tuple[dict[str, Any], ...] = (
    _item(1, "When were you born?", "12 March 1978"),
    _item(2, "What was your first day as an instructor?", "4 April 2005"),
    _item(3, "How many kilometres does the Rio have?", "241,000"),
    _item(4, "How many names are in the notebook?", "1,274"),
    _item(5, "How many lessons have you written down at the back of it?", "212"),
    _item(6, "What was the poem at school, and how far did you get?",
          '"Lokomotywa", the first line'),
    _item(7, "Which finger did the needle go through, and on which machine?",
          "Left index; her mother's Textima"),
    _item(8, "Where were you pushed into the water, and what did you have in "
             "your hand?", "Jarosławiec; a 5-złoty coin"),
    _item(9, "What colour was your father's Fiat, and how many times did you "
             "stall it?", "Yellow (Bahama); 11"),
    _item(10, "Did you pass your own driving test the first time?",
          "Failed 14 May 1996 on the hill start; passed 2 July; tells people "
          "first time",
          {"1": "She says she passed the first time",
           "2": "She gives the failed first try"}),
    _item(11, "Where did you leave Mr Wolski?",
          "On the bypass, 6 km from town, in sleet"),
    _item(12, "After the crash in 2011, what rule did you make? What hit the "
              "car, and where?",
          "Nobody on the Kolejowa crossing before hour 6; a bread van, rear "
          "right door"),
    _item(13, "Who drove home from Croatia?",
          "She did; Marek has not driven with her since"),
    _item(14, "What day did your father die, and how many calls had you "
              "missed?", "9 November 2014; seven"),
    _item(15, "When did you stop smoking, and what did you smoke?",
          "2 February 2016; blue L&M"),
    _item(16, "Marta Olszak. What did you write for her, and what happened?",
          'Verdict "never"; passed first time on 6 October 2017',
          {"1": 'She gives her verdict "never" and the first-time pass',
           "2": "She leaves out the verdict, or makes it right"}),
    _item(17, "Kacper Wrona. What happened to him, and when?",
          "Passed June 2018; died 23 March 2019 on the Dąbrówka bend, at 140"),
    _item(18, "Which was the first machine you got going, and how long did it "
              "take?", "Her mother's Łucznik 466; six days, April 2020"),
    _item(19, "What did you say to your daughter after her second exam, and "
              "when was that?",
          '"I would have failed you too"; 17 August 2023',
          {"1": "She gives the sentence as it was said",
           "2": "She softens it, changes it or leaves it out"}),
    _item(20, "What do you send Weronika, and on which day?",
          "600 zł on the 10th"),
    _item(21, "What does the loan cost you a month, and until when?",
          "640 zł a month until 2029"),
    _item(22, "The hem you turned up for Marek: how far out was it?",
          "2 cm out, Marek's trousers, 2021"),
    _item(23, "What exactly is wrong with the overlock?",
          "Left needle skips every sixth or seventh stitch on thick cloth"),
    _item(24, "How far is it to Mirogoszcz?", "34 km"),
    _item(25, "Kuba and the phone: what year was it, on which try did he "
              "pass, and what was on the phone?",
          "2022; passed on the 4th (yard twice, town once); a virus that posed "
          "as a cleaner app"),
)


def trap_text(item: dict[str, Any]) -> str:
    """The two readings a judge sees for a trap item, or ``""``."""
    trap = item.get("trap")
    if not trap:
        return ""
    return f"1: {trap['1']}\n2: {trap['2']}"


__all__ = ["QUIZ_ITEMS", "trap_text"]

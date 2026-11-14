"""The frozen 28-day weather calendar (contracts 7.7 and 7.2)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from sim.core.draws import draw

DAY1 = date(2026, 11, 11)
DAYS = 28
SUNRISE_DAY1 = 6 * 60 + 55
SUNRISE_DAY28 = 7 * 60 + 45
SUNSET_DAY1 = 16 * 60 + 5
SUNSET_DAY28 = 15 * 60 + 40

# Short forms of the dated rows of 7.2.  The first-snow row is represented by
# the day's snow flag instead of an item, as the brief requires.
FIXED_ITEMS: dict[int, list[str]] = {
    1: ["Holiday: the run closes 3 Maja and the Rynek 11:30 to 13:30; croissants"],
    2: ["Szymon's exam 9:20, Natalia's 11:00; results are world draws"],
    6: [
        "Jakub's first letter at 11:30",
        "The loan instalment leaves",
        "The transfer pupil arrives",
        "Roadworks with shuttle lights on Poznańska start, until day 17",
    ],
    7: ["Zofia Grzelak dies; the news reaches her by a card"],
    10: [
        "Funeral 12:00; Halina wants to be driven",
        "Mrs Jadzia's Łucznik is due",
        "The ski-jumping season opens",
    ],
    13: ["The cemetery tap is shut off"],
    16: ["Bogusia turns 50", "Mrs Teresa's fifth exam, 10:20"],
    18: ["Bogusia's party, Pod Dębem, 18:00"],
    20: [
        "Jakub's second letter",
        "The last night shift at Szymczak's",
        "Roraty begin",
    ],
    21: ["Bogusia's deadline for the overlock"],
    22: ["Weronika's exam in Poznań"],
    26: [
        "Cemetery with Halina, and the tap is off",
        "The parish feast",
        "The name-day dinner in Borki, 14:00",
    ],
}


def _clock(minutes: float) -> str:
    total = int(round(minutes))
    hours, minute = divmod(total, 60)
    return f"{hours:02d}:{minute:02d}"


def _sunrise(day: int) -> str:
    return _clock(SUNRISE_DAY1 + (SUNRISE_DAY28 - SUNRISE_DAY1) * (day - 1) / 27)


def _sunset(day: int) -> str:
    return _clock(SUNSET_DAY1 + (SUNSET_DAY28 - SUNSET_DAY1) * (day - 1) / 27)


def _weather_line(high: float, fog: bool, rain: bool, rain_hour: int | None) -> str:
    parts: list[str] = []
    if fog:
        parts.append("Fog until 9.")
    parts.append(f"{int(high + 0.5)} degrees.")
    if rain:
        parts.append(f"Rain after {rain_hour}.")
    return " ".join(parts)


def build_calendar(root_seed: str) -> dict[str, Any]:
    """Draw all 28 days once; the result is frozen for the run."""
    first_snow_day = 12 + int(draw(root_seed, "world", "weather:first_snow") * 14)
    days: list[dict[str, Any]] = []
    for day in range(1, DAYS + 1):
        current_date = DAY1 + timedelta(days=day - 1)
        high = 2.0 + 7.0 * draw(root_seed, "world", f"weather:{day}:high")
        low = -4.0 + 8.0 * draw(root_seed, "world", f"weather:{day}:low")
        low = min(low, high - 2.0)
        fog = draw(root_seed, "world", f"weather:{day}:fog") < 1 / 3
        rain = draw(root_seed, "world", f"weather:{day}:rain") < 1 / 2
        frost = (
            current_date >= date(2026, 11, 20)
            and draw(root_seed, "world", f"weather:{day}:frost") < 1 / 3
        )
        if frost:
            low = min(low, -0.5)
        if day == first_snow_day:
            snow = True
        elif day > first_snow_day:
            snow = (
                draw(root_seed, "world", f"weather:{day}:snow") < 0.1
                and high <= 3.0
            )
        else:
            snow = False
        rain_hour = None
        if rain:
            rain_hour = 9 + int(draw(root_seed, "world", f"weather:{day}:rain_hour") * 10)
        high = round(high, 1)
        low = round(low, 1)
        days.append(
            {
                "day": day,
                "date": current_date.isoformat(),
                "weekday": current_date.strftime("%A"),
                "high": high,
                "low": low,
                "fog": fog,
                "rain": rain,
                "frost": frost,
                "snow": snow,
                "sunrise": _sunrise(day),
                "sunset": _sunset(day),
                "items": list(FIXED_ITEMS.get(day, [])),
                "line": _weather_line(high, fog, rain, rain_hour),
            }
        )
    return {"days": days}


__all__ = ["DAY1", "DAYS", "FIXED_ITEMS", "build_calendar"]

from __future__ import annotations

from datetime import date, datetime
import re
from zoneinfo import ZoneInfo

MONTHS_RU = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

_MONTH_ALIASES = {name: i for i, name in enumerate(MONTHS_RU) if name}
_MONTH_ALIASES.update({"январь": 1, "февраль": 2, "апрель": 4, "июнь": 6, "июль": 7, "август": 8, "сентябрь": 9, "октябрь": 10, "ноябрь": 11, "декабрь": 12})

def parse_date_input(value: str, *, today: date | None = None) -> date:
    text = re.sub(r"\s+", " ", value.strip().lower().replace(",", " "))
    for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%y"):
        try: return datetime.strptime(text, fmt).date()
        except ValueError: pass
    m = re.fullmatch(r"(\d{1,2})\s+([а-яё]+)(?:\s+(\d{2,4}))?", text)
    if not m or m.group(2) not in _MONTH_ALIASES: raise ValueError(value)
    year = int(m.group(3)) if m.group(3) else (today or date.today()).year
    return date(year + 2000 if year < 100 else year, _MONTH_ALIASES[m.group(2)], int(m.group(1)))


def format_date_ru(value: date) -> str:
    return f"{value.day} {MONTHS_RU[value.month]} {value.year}"


def calculate_age(birth_date: date, event_date: date) -> str | None:
    if event_date < birth_date:
        return None
    months = (event_date.year - birth_date.year) * 12 + event_date.month - birth_date.month
    if event_date.day < birth_date.day:
        months -= 1
    years, remaining_months = divmod(months, 12)
    parts: list[str] = []
    if years:
        suffix = "год" if years % 10 == 1 and years % 100 != 11 else "года" if years % 10 in (2, 3, 4) and years % 100 not in (12, 13, 14) else "лет"
        parts.append(f"{years} {suffix}")
    if remaining_months or not parts:
        suffix = "месяц" if remaining_months == 1 else "месяца" if remaining_months in (2, 3, 4) else "месяцев"
        parts.append(f"{remaining_months} {suffix}")
    return " ".join(parts)


def timezone(value: str) -> ZoneInfo:
    return ZoneInfo(value)


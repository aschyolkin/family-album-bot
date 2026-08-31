from datetime import date

from app.utils import calculate_age, format_date_ru, parse_date_input


def test_format_date_ru() -> None:
    assert format_date_ru(date(2026, 8, 30)) == "30 августа 2026"


def test_age_full_years_and_months() -> None:
    assert calculate_age(date(2024, 1, 31), date(2026, 8, 30)) == "2 года 6 месяцев"


def test_age_before_birth_is_unknown() -> None:
    assert calculate_age(date(2025, 1, 1), date(2024, 1, 1)) is None


def test_parse_date_input_common_formats() -> None:
    expected = date(2024, 2, 27)
    assert parse_date_input("27.02.2024") == expected
    assert parse_date_input("2024-02-27") == expected
    assert parse_date_input("27 февраля 2024") == expected


def test_age_newborn() -> None:
    assert calculate_age(date(2026, 8, 30), date(2026, 8, 30)) == "0 месяцев"


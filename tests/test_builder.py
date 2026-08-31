from datetime import date

from app.ai.schemas import GeneratedPost
from app.posts.builder import build_publication_text, replace_body


def test_builder_adds_backend_date_and_milestone() -> None:
    generated = GeneratedPost(caption="Сегодня впервые сам забрался на горку.", milestone=True, milestone_type="first_time", milestone_description="Первый раз сам залез на горку", tags=["горка"], confidence=0.9)
    result = build_publication_text(date(2026, 8, 30), generated)
    assert result.startswith("30 августа 2026\n\n")
    assert result.endswith("🏆 Первый раз сам залез на горку")


def test_manual_edit_keeps_date() -> None:
    assert replace_body(date(2026, 8, 30), "Свой текст") == "30 августа 2026\n\nСвой текст"


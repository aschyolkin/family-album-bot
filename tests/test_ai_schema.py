import pytest
from pydantic import ValidationError

from app.ai.schemas import parse_generated_post


def test_parse_structured_llm_output() -> None:
    post = parse_generated_post('{"caption":"Сегодня впервые сказал папа.","milestone":true,"milestone_type":"first_time","milestone_description":"Первое слово «папа»","tags":["речь"],"confidence":0.96}')
    assert post.milestone is True


def test_milestone_requires_description() -> None:
    with pytest.raises(ValidationError):
        parse_generated_post('{"caption":"Текст","milestone":true,"milestone_type":"first_time","milestone_description":null,"tags":[],"confidence":0.8}')


def test_non_milestone_clears_fields() -> None:
    post = parse_generated_post('{"caption":"Прогулка.","milestone":false,"milestone_type":"other","milestone_description":"Лишнее","tags":[],"confidence":0.8}')
    assert post.milestone_type is None
    assert post.milestone_description is None


def test_extra_fields_rejected() -> None:
    with pytest.raises(ValidationError):
        parse_generated_post('{"caption":"Текст","milestone":false,"tags":[],"confidence":0.8,"publish":true}')


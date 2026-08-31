import pytest

from app.domain import PostStatus, ensure_transition


def test_valid_status_transitions() -> None:
    ensure_transition(PostStatus.COLLECTING, PostStatus.PROCESSING)
    ensure_transition(PostStatus.PROCESSING, PostStatus.PREVIEW)
    ensure_transition(PostStatus.PREVIEW, PostStatus.PUBLISHED)


def test_published_post_is_terminal() -> None:
    with pytest.raises(ValueError):
        ensure_transition(PostStatus.PUBLISHED, PostStatus.PREVIEW)


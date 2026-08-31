from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path


class MediaType(StrEnum):
    PHOTO = "photo"
    VIDEO = "video"


class PostStatus(StrEnum):
    COLLECTING = "collecting"
    PROCESSING = "processing"
    PREVIEW = "preview"
    PUBLISHED = "published"
    CANCELLED = "cancelled"
    ERROR = "error"


ALLOWED_TRANSITIONS: dict[PostStatus, set[PostStatus]] = {
    PostStatus.COLLECTING: {PostStatus.PROCESSING, PostStatus.CANCELLED, PostStatus.ERROR},
    PostStatus.PROCESSING: {PostStatus.PREVIEW, PostStatus.ERROR, PostStatus.CANCELLED},
    PostStatus.PREVIEW: {PostStatus.PROCESSING, PostStatus.PUBLISHED, PostStatus.CANCELLED},
    PostStatus.ERROR: {PostStatus.PROCESSING, PostStatus.CANCELLED},
    PostStatus.PUBLISHED: set(),
    PostStatus.CANCELLED: set(),
}


def ensure_transition(current: PostStatus, target: PostStatus) -> None:
    if target not in ALLOWED_TRANSITIONS[current]:
        raise ValueError(f"Invalid post status transition: {current} -> {target}")


@dataclass(slots=True)
class MediaItem:
    file_id: str
    file_unique_id: str
    media_type: MediaType
    position: int = 0
    local_path: Path | None = None
    mime_type: str | None = None


@dataclass(slots=True)
class AlbumContext:
    event_date: date
    child_name: str | None = None
    child_age: str | None = None
    humor_level: str = "medium"
    emoji_enabled: bool = True
    caption_length: str = "short"
    custom_style_prompt: str | None = None


from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GeneratedPost(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    caption: str = Field(min_length=1, max_length=900)
    milestone: bool
    milestone_type: Literal["first_time", "development", "other"] | None = None
    milestone_description: str | None = Field(default=None, max_length=240)
    tags: list[str] = Field(default_factory=list, max_length=8)
    confidence: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def consistent_milestone(self) -> GeneratedPost:
        if self.milestone and not self.milestone_description:
            raise ValueError("milestone_description is required for milestones")
        if not self.milestone:
            self.milestone_type = None
            self.milestone_description = None
        return self


class GenerationResult(BaseModel):
    post: GeneratedPost
    provider: str
    model: str
    prompt_version: str
    raw_response: dict
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost: float | None = None


def parse_generated_post(raw: str) -> GeneratedPost:
    return GeneratedPost.model_validate_json(raw)


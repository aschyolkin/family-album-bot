from sqlalchemy import UniqueConstraint

from app.db.models import Post


def test_media_group_identity_is_unique_per_user() -> None:
    constraints = {
        constraint.name: tuple(column.name for column in constraint.columns)
        for constraint in Post.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    assert constraints["uq_post_user_media_group"] == (
        "telegram_user_id",
        "media_group_id",
    )

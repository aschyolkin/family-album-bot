import uuid

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def preview_keyboard(post_id: uuid.UUID) -> InlineKeyboardMarkup:
    value = str(post_id)
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Опубликовать", callback_data=f"p:publish:{value}"), InlineKeyboardButton(text="✨ Другой вариант", callback_data=f"p:again:{value}")],
        [InlineKeyboardButton(text="✏️ Изменить текст", callback_data=f"p:edit:{value}"), InlineKeyboardButton(text="📅 Изменить дату", callback_data=f"p:date:{value}")],
        [InlineKeyboardButton(text="🗑 Отмена", callback_data=f"p:cancel:{value}")],
    ])

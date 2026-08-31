from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from aiogram import F, Router
from aiogram.enums import ContentType
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.bot.keyboards import preview_keyboard
from app.bot.states import EditCaption, EditDate
from datetime import datetime
from app.domain import MediaItem, MediaType
from app.posts.collector import MediaGroupCollector
from app.posts.publisher import AlreadyHandledError, Publisher
from app.posts.service import PostService
from app.utils import parse_date_input

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class Envelope:
    message: Message
    update_id: int | None


class AlbumHandlers:
    def __init__(self, service: PostService, publisher: Publisher, debounce: float, max_group: int) -> None:
        self.service, self.publisher = service, publisher
        self.router = Router(name="album")
        self.collector = MediaGroupCollector[tuple[uuid.UUID, int]](
            debounce,
            self._process_group,
            max_group,
        )
        self._register()

    def _register(self) -> None:
        self.router.message.register(self.edit_text, EditCaption.waiting_text, F.text)
        self.router.message.register(self.edit_date, EditDate.waiting_date, F.text)
        self.router.message.register(self.receive, F.content_type.in_({ContentType.TEXT, ContentType.PHOTO, ContentType.VIDEO}))
        self.router.callback_query.register(self.callback, F.data.startswith("p:"))

    async def receive(self, message: Message, **data) -> None:
        update = data.get("event_update")
        envelope = Envelope(message, getattr(update, "update_id", None))
        if message.media_group_id:
            if not message.from_user:
                return
            item = self._media_item(message, message.message_id)
            if not item:
                return
            post_id = await self.service.collect_media_group_item(
                telegram_user_id=message.from_user.id,
                message_id=message.message_id,
                update_id=envelope.update_id,
                telegram_timestamp=message.date,
                comment=message.caption,
                media_group_id=message.media_group_id,
                media_item=item,
            )
            if post_id is None:
                return
            await self.collector.add(
                str(post_id),
                (post_id, message.from_user.id),
            )
            return
        await self._process([envelope], None)

    async def _process_group(
        self,
        _group_id: str,
        drafts: list[tuple[uuid.UUID, int]],
    ) -> None:
        await self._process_persisted(*drafts[0])

    async def recover_drafts(self) -> int:
        drafts = await self.service.recoverable_drafts()
        for post_id, telegram_user_id in drafts:
            await self.collector.add(
                str(post_id),
                (post_id, telegram_user_id),
            )
        return len(drafts)

    async def _process_persisted(
        self,
        post_id: uuid.UUID,
        telegram_user_id: int,
    ) -> None:
        notice = await self.service.bot.send_message(
            telegram_user_id,
            "Готовлю подпись…",
        )
        try:
            preview = await self.service.generate(post_id)
            await notice.edit_text(
                preview,
                reply_markup=preview_keyboard(post_id),
            )
        except Exception:
            logger.exception(
                "draft_processing_failed",
                extra={
                    "event": "draft_processing_failed",
                    "telegram_user_id": telegram_user_id,
                    "post_id": str(post_id),
                },
            )
            await notice.edit_text(
                "Не удалось подготовить подпись. Черновик сохранён."
            )

    async def _process(self, envelopes: list[Envelope], group_id: str | None) -> None:
        first = envelopes[0].message
        if not first.from_user:
            return
        media: list[MediaItem] = []
        comment = next((item.message.caption for item in envelopes if item.message.caption), None)
        if len(envelopes) == 1 and first.text:
            comment = first.text
        for position, envelope in enumerate(envelopes):
            message = envelope.message
            item = self._media_item(message, position)
            if item:
                media.append(item)
        notice = await first.answer("Готовлю подпись…")
        try:
            post_id = await self.service.create_draft(telegram_user_id=first.from_user.id, message_id=first.message_id, update_id=envelopes[0].update_id, telegram_timestamp=first.date, comment=comment, media_items=media, media_group_id=group_id)
            if post_id is None:
                await notice.delete()
                return
            preview = await self.service.generate(post_id)
            await notice.edit_text(preview, reply_markup=preview_keyboard(post_id))
        except Exception:
            logger.exception("draft_processing_failed", extra={"event": "draft_processing_failed", "telegram_user_id": first.from_user.id})
            await notice.edit_text("Не удалось подготовить подпись. Черновик сохранён; попробуйте отправить материал ещё раз позже.")

    @staticmethod
    def _media_item(message: Message, position: int) -> MediaItem | None:
        if message.photo:
            photo = message.photo[-1]
            return MediaItem(
                photo.file_id,
                photo.file_unique_id,
                MediaType.PHOTO,
                position,
            )
        if message.video:
            return MediaItem(
                message.video.file_id,
                message.video.file_unique_id,
                MediaType.VIDEO,
                position,
                mime_type=message.video.mime_type,
            )
        return None

    async def callback(self, query: CallbackQuery, state: FSMContext) -> None:
        if not query.data or not query.from_user:
            return
        _, action, raw_id = query.data.split(":", 2)
        try:
            post_id = uuid.UUID(raw_id)
        except ValueError:
            await query.answer("Некорректный черновик", show_alert=True)
            return
        if action == "publish":
            try:
                await query.answer("Публикую…")
                await self.publisher.publish(post_id, query.from_user.id)
                if query.message:
                    await query.message.edit_reply_markup(reply_markup=None)
                    await query.message.answer("Опубликовано ✅")
            except AlreadyHandledError:
                if query.message:
                    await query.message.answer("Этот черновик уже обработан.")
            except Exception:
                if query.message:
                    await query.message.answer("Статус публикации неясен из-за ошибки сети. Автоповтор отключён, чтобы не создать дубль. Проверьте канал.")
        elif action == "again":
            await query.answer("Готовлю другой вариант…")
            previous = await self.service.get_final_caption(post_id, query.from_user.id)
            if not previous:
                await query.answer("Черновик не найден", show_alert=True)
                return
            try:
                preview = await self.service.generate(post_id, previous)
                if query.message:
                    await query.message.edit_text(preview, reply_markup=preview_keyboard(post_id))
            except Exception:
                if query.message:
                    await query.message.answer("Не удалось создать другой вариант. Черновик сохранён.")
        elif action == "edit":
            await state.set_state(EditCaption.waiting_text)
            await state.update_data(post_id=str(post_id))
            await query.answer()
            if query.message:
                await query.message.answer("Пришлите окончательный текст подписи одним сообщением.")
        elif action == "date":
            await state.set_state(EditDate.waiting_date)
            await state.update_data(post_id=str(post_id))
            await query.answer()
            if query.message:
                await query.message.answer("Пришлите дату события в формате ДД.ММ.ГГГГ.")
        elif action == "cancel":
            cancelled = await self.service.cancel(post_id, query.from_user.id)
            await query.answer("Отменено" if cancelled else "Черновик уже обработан")
            if cancelled and query.message:
                await query.message.edit_reply_markup(reply_markup=None)

    async def edit_text(self, message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        data = await state.get_data()
        await state.clear()
        try:
            post_id = uuid.UUID(data["post_id"])
            preview = await self.service.edit(post_id, message.from_user.id, message.text)
        except (KeyError, ValueError, LookupError):
            await message.answer("Черновик уже недоступен для редактирования.")
            return
        await message.answer(preview, reply_markup=preview_keyboard(post_id))

    async def edit_date(self, message: Message, state: FSMContext) -> None:
        if not message.from_user or not message.text:
            return
        data = await state.get_data()
        try:
            value = parse_date_input(message.text)
            post_id = uuid.UUID(data["post_id"])
            preview = await self.service.edit_date(post_id, message.from_user.id, value)
        except (ValueError, KeyError, LookupError):
            await message.answer("Не смог распознать дату. Например: 30.08.2026, 2026-08-30 или 30 августа 2026.")
            return
        await state.clear()
        await message.answer(preview, reply_markup=preview_keyboard(post_id))

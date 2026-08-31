# Family Album Bot

Приватный Telegram-бот для подготовки записей семейного детского альбома. Бот принимает текст, фото, альбомы и видео, создаёт AI-подпись, показывает preview и публикует только после явного нажатия «Опубликовать».

## Architecture

Один async Python-процесс (aiogram 3) использует Telegram long polling. PostgreSQL хранит черновики, каждый элемент MediaGroup, Telegram file_id, настройки и историю генераций. Debounce запускает обработку, но не держит единственную копию альбома в памяти: незаконченная AI-генерация восстанавливается после restart. DeepSeek изолирован интерфейсом AIProvider; фото отправляются vision-модели, для видео ffmpeg извлекает до шести representative frames. Media существует на диске только внутри автоматически очищаемого temporary directory.

Compose поднимает bot и не опубликованный наружу postgres. У публикации есть атомарный claim в БД: повторный callback ничего не отправляет. При неоднозначной сетевой ошибке автоматический повтор публикации запрещён.

Дорогие AI-вызовы проходят через bounded admission queue: число активных запросов и ожидающих задач ограничено. Все прямые и транзитивные Python-зависимости зафиксированы в uv.lock; Docker использует frozen sync.

## Requirements

- VPS Linux, 1–2 vCPU и 1–2 GB RAM
- Docker Engine с Compose plugin
- Telegram bot token
- приватный Telegram-канал, где бот — администратор с Post Messages
- DeepSeek API key

## Configuration

Скопируйте .env.example в .env и заполните значения. Production .env должен иметь режим 0600 и никогда не коммитится.

- ALLOWED_TELEGRAM_USER_IDS — числовые ID членов семьи через запятую.
- TELEGRAM_CHANNEL_ID — только заданный канал.
- AI_MODEL=deepseek-v4-flash-vision-exp — актуальная vision-модель.
- CHILD_NAME и CHILD_BIRTH_DATE необязательны.
- TZ управляет датой события; timestamp Telegram хранится отдельно.

## Deployment

```bash
docker compose build
docker compose up -d
docker compose ps
docker compose exec bot python -m app.healthcheck
```

Миграции Alembic автоматически выполняются entrypoint-скриптом до polling. Контейнеры имеют restart: unless-stopped; PostgreSQL использует named volume.

## Updating

```bash
git pull --ff-only
docker compose build bot
docker compose up -d bot
docker compose exec bot python -m app.healthcheck
```

## Logs

```bash
docker compose logs -f --tail=200 bot
docker compose restart bot
```

Логи структурированы в JSON. Секреты и бинарные media не логируются.

## Backup

```bash
./scripts/backup.sh
./scripts/backup.sh /secure/backup/directory
```

Dump содержит metadata, настройки, записи и Telegram file IDs, но не фотографии. Каталог backups исключён из Git.

## Restore

Остановите bot и убедитесь, что выбран правильный dump:

```bash
docker compose stop bot
docker compose exec -T postgres dropdb --username="$POSTGRES_USER" --if-exists "$POSTGRES_DB"
docker compose exec -T postgres createdb --username="$POSTGRES_USER" "$POSTGRES_DB"
docker compose exec -T postgres pg_restore --username="$POSTGRES_USER" --dbname="$POSTGRES_DB" --no-owner < backups/family-album-TIMESTAMP.dump
docker compose start bot
```

## Troubleshooting

```bash
docker compose ps
docker compose logs --tail=200 bot postgres
docker compose exec bot python -m app.healthcheck --local
docker compose exec bot python -m app.healthcheck
```

Startup намеренно завершается ошибкой при неверном token, недоступном канале, отсутствии права публикации или недоступной AI-модели. PostgreSQL не публикует порт на VPS. Если Telegram timeout возник во время публикации, проверьте канал: бот не делает опасный автоповтор.

## Adding another AI provider

Реализуйте AIProvider из app/ai/base.py, возвращая GenerationResult, добавьте provider factory в startup и соответствующие environment variables. Telegram handlers и post workflow менять не требуется.

## Development

```bash
python -m venv .venv
. .venv/bin/activate
pip install uv==0.12.7
uv sync --frozen --extra dev
pytest
ruff check .
```

Ключевые ограничения MVP: voice/STT не реализованы; видео анализируется по representative frames без аудиотранскрипции; ручное изменение даты предусмотрено схемой данных, но пока не вынесено в Telegram UI.

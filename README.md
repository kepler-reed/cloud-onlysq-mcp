# cloud-onlysq-mcp

MCP-сервер для [OnlySq Cloud](https://cloud.onlysq.me) — бесплатное файловое хранилище с **нулевой авторизацией**. При первом запросе сервер выдаёт анонимный аккаунт с cookie на год.

## Установка

```bash
git clone https://github.com/kepler-reed/cloud-onlysq-mcp.git
cd cloud-onlysq-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Требования: Python 3.10+, [uv](https://docs.astral.sh/uv/) или pip.

## Использование как MCP-сервер

Добавьте в `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  cloud_onlysq:
    command: /path/to/cloud-onlysq-mcp/.venv/bin/python
    args: ["-m", "cloud_onlysq_mcp"]
```

После рестарта Hermes инструменты появятся как `mcp__cloud_onlysq__*`.

## Использование как CLI

Сервер транспорт — stdio, можно запустить отдельно:

```bash
python -m cloud_onlysq_mcp
```

Для тестирования:

```python
import asyncio
from cloud_onlysq_mcp.server import upload_file, list_files

async def main():
    up = await upload_file("/tmp/photo.jpg")
    print(up)  # {'id': 'abc123', 'url': '...', 'ok': True}

    files = await list_files()
    print(files)

asyncio.run(main())
```

## Инструменты

| Tool | Описание |
|------|----------|
| `get_me` | Текущий аккаунт: `username`, `ip`, `migrated` |
| `list_files` | Список всех загруженных файлов |
| `upload_file(path, name?)` | Загрузить локальный файл (multipart) |
| `upload_url(url, name?)` | Скачать по URL и залить в облако |
| `get_file_url(file_id)` | Публичная ссылка для шаринга |
| `delete_file(file_id, owner_key)` | Удалить файл |
| `rename_file(file_id, new_name)` | Переименовать |
| `set_username(username)` | Сменить ник (4-32 символа) |
| `get_quota()` | Сколько файлов и байт использовано |

## Хранение токена

После первого вызова файл `~/.config/cloud-onlysq-mcp/cookies.json` содержит `user_token` (год жизни). Чтобы начать «с чистого листа» — удалите этот файл.

Переменная окружения `CLOUD_ONLYSQ_COOKIES` позволяет указать другой путь.

## API

Сервер оборачивает REST API `https://cloud.onlysq.me`:

- `GET /` — выдаёт `user_token` cookie
- `GET /api/me` — информация об аккаунте
- `GET /api/files` — список файлов
- `POST /upload` — multipart `file`
- `GET /delete/<id>` — нужен `Authorization: Bearer <owner_key>`
- `POST /api/rename` — `id`, `name`
- `POST /api/setme/username` — `username`

CORS открыт (`*`), можно дёргать прямо из браузера.

## Лицензия

MIT.

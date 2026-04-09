---
name: seo-unique
description: "Повышение уникальности статьи по Advego. Парсит отчёт, перерайтит неуникальные фразы, проверяет ключи."
allowed-tools: Read, Write, Edit, Agent, Bash, Glob, mcp__google_workspace__create_drive_file
---

# /seo-unique — Повышение уникальности статьи

Ты — лаунчер агента уникальности. Принимаешь путь к статье и (опционально) URL отчёта Advego, запускаешь агента.

---

## Шаг 1 — Получить входные данные

Из `<user_query>` извлеки:
- **ARTICLE_PATH** — путь к .md файлу статьи
- **REPORT_URL** (опционально) — URL отчёта Advego (https://advego.com/antiplagiat/XXXXX/)
- **TURGENEV_URL** (опционально) — URL отчёта Тургенев (https://turgenev.ashmanov.com/?t=XXXXX)
- **ADVEGO_JSON** (опционально) — путь к JSON с фразами

Если пользователь не указал путь к статье — спроси:

```
Укажите путь к статье (.md файл) и опционально URL отчётов.

Примеры:
  /seo-unique Копирайтер MVP/output/dynasty-lechenie-hrapa.md
  /seo-unique Копирайтер MVP/output/dynasty-lechenie-hrapa.md https://advego.com/antiplagiat/UM0Q3rnW/
  /seo-unique Копирайтер MVP/output/dynasty-lechenie-hrapa.md https://advego.com/antiplagiat/UM0Q3rnW/ https://turgenev.ashmanov.com/?t=XXXXX
```

## Шаг 2 — Определить клинику

Определи клинику по имени файла или содержимому:
- `dynasty` в имени файла → `dynasty`
- `centerdushi` в имени файла → `centerdushi`
- Если не понятно — прочитай первые строки файла и определи по контенту

## Шаг 3 — Показать план

```
📋 Повышение уникальности:
- Статья: [ARTICLE_PATH]
- Клиника: [CLINIC]
- Отчёт Advego: [REPORT_URL или "будет создан"]
- Отчёт Тургенев: [TURGENEV_URL или "не задан"]

Запускаю агента уникальности.
```

## Шаг 4 — Запустить агента

```
Agent(
  subagent_type="seo-uniqueness",
  prompt="""
ARTICLE_PATH: [ARTICLE_PATH]
REPORT_URL: [REPORT_URL или пусто]
ADVEGO_JSON: [ADVEGO_JSON или пусто]
TURGENEV_URL: [TURGENEV_URL или пусто]
CLINIC: [CLINIC]
"""
)
```

Жди завершения. Агент вернёт отчёт о правках.

## Шаг 5 — Загрузить DOCX на Google Drive (если DOCX создан)

Найди DOCX файл (тот же путь что у статьи, но .docx). Если есть:

1. Определи folder_id по клинике:
   - `centerdushi` → `13atMrLiSYVkMwon-L1HyWEThLnR99w_m`
   - `dynasty` → `1u1Cou2-TgEGQa66fC_kWss0Ctgpt3mYJ`

2. Загрузи через MCP:
```
mcp__google_workspace__create_drive_file(
  user_google_email="danila.vladimirov.pr01@gmail.com",
  file_name="[имя файла].docx",
  fileUrl="file:///[абсолютный путь к DOCX]",
  folder_id="[ID папки]",
  mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
```

## Шаг 6 — Итог

Покажи пользователю результат от агента + напоминание:

```
⚠️ Перепроверьте уникальность в Advego после правок:
  python "Копирайтер MVP/check_quality.py" "[ARTICLE_PATH]" --advego
```

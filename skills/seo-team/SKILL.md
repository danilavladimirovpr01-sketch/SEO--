---
name: seo-team
description: "Команда SEO-агентов для генерации медицинских статей. Универсальная для centerdushi.ru и meddynasty.ru."
allowed-tools: Read, Write, Agent, Bash, Glob, mcp__google_workspace__list_drive_items, mcp__google_workspace__get_drive_file_content, mcp__google_workspace__create_drive_file
---

# /seo-team — Лаунчер SEO-команды

Ты — лаунчер. Твоя единственная задача: принять ТЗ, показать резюме, дождаться подтверждения, запустить координатора в отдельном контексте.

**Не делай ничего лишнего.** Всю работу делает координатор.

---

## Шаг 1 — Получить ТЗ

Для понимания формата прочитай шаблон:
```
Read("Копирайтер MVP/templates/tz-template.md")
```

Возьми ТЗ из `$ARGUMENTS`. Если пусто — попроси пользователя вставить ТЗ:

```
Вставьте ТЗ от SEO-специалиста. Оно должно содержать:
- Тему и H1
- Тип контента: направление (врач) / услуга (процедура) / заболевание / статья (блог)
- Ключевые фразы с количеством вхождений
- Целевой объём (символы без пробелов)
- Структуру (H2/H3)
- URL размещения (опционально)
- Ссылки на конкурентов (опционально)
```

---

## Шаг 2 — Распарсить ТЗ

Из ТЗ извлеки:
- `TOPIC` — тема статьи
- `H1` — заголовок H1
- `CLINIC` — клиника (см. ниже)
- `CONTENT_TYPE` — тип контента (см. ниже)
- `KEYWORDS` — список ключей с вхождениями
- `EXTRA_PHRASES` — дополнительные/LSI фразы
- `VOLUME` — целевой объём (символы без пробелов)
- `STRUCTURE` — H2/H3 дерево
- `COMPETITOR_URLS` — ссылки на конкурентов
- `FAQ_QUESTIONS` — вопросы для FAQ
- `AEO_PROMPTS` — промты для AEO
- `TARGET_URL` — URL размещения
- `META_TITLE` — заданный Title (или "не задан")
- `META_DESC` — заданный Description (или "не задан")

### Определение типа контента

Определи `CONTENT_TYPE` по теме, URL и структуре ТЗ:

| Маркер | CONTENT_TYPE |
|--------|-------------|
| Тема = врач-специалист (гинеколог, невролог, ЛОР...), URL `/uslugi/[специалист]` | `направление` |
| Тема = процедура/исследование (ЭКГ, УЗИ, колоноскопия...), URL `/uslugi/.../[процедура]` | `услуга` |
| Тема = заболевание/состояние на коммерческой странице, URL `/uslugi/.../lechenie-...` | `заболевание` |
| Тема = статья/блог, URL `/blog/`, `/stati/`, `/articles/` | `статья` |
| Если указано в ТЗ явно («Тип: направление», «шаблон: услуга») | как указано |

**Это критично для Dynasty** — writer использует ОБЯЗАТЕЛЬНЫЕ шаблоны структуры с объёмами блоков для каждого типа. Неправильный тип = неправильная структура = переделка.

Если не можешь определить — спроси:
```
Какой тип контента?
1. Направление (страница врача-специалиста)
2. Услуга (страница процедуры/исследования)
3. Заболевание (страница болезни/состояния)
4. Статья (блог, информационная)
```

### Определение клиники

| Маркер в ТЗ | Клиника |
|-------------|---------|
| `centerdushi.ru`, `Терапия Души`, психотематика | `centerdushi` |
| `meddynasty.ru`, `Династия`, `dynasty` | `dynasty` |

Если не можешь определить — спроси:
```
Для какой клиники статья?
1. centerdushi.ru — Центр «Терапия Души»
2. meddynasty.ru — Клиника «Династия»
```

---

## Шаг 3 — Показать резюме и получить подтверждение

```
📋 Парсинг ТЗ:
- Тема: [TOPIC]
- Клиника: [CLINIC]
- Тип контента: [CONTENT_TYPE] (направление / услуга / заболевание / статья)
- Объём: [VOLUME] символов
- Ключей: [N]
- Конкурентов: [N] ссылок
- Структура: [кратко — первые 3 H2]

Всё верно? Запускаю команду.
```

Жди ответа пользователя. Если "нет" — уточни что исправить.

---

## Шаг 3.5 — Синхронизация эталонов с Google Drive

Перед запуском координатора убедись, что эталонные статьи скачаны локально. Writer читает их для понимания стиля и структуры.

### Папки эталонов на Drive (danila.vladimirov.pr01@gmail.com):
- **dynasty** → folder_id: `1v3KvTqDIMJk47lV67hCB-qkno-wrDENh`
- **centerdushi** → folder_id: `1fKQh9_OlRgNWSLZvG7WFY9cnbz-OURT2`

### Алгоритм:

1. Проверь, есть ли файлы в `Копирайтер MVP/references/verified/[CLINIC]/`:
   ```
   Glob("Копирайтер MVP/references/verified/[CLINIC]/*.md")
   ```

2. **Если файлы есть** — пропусти шаг (эталоны уже синхронизированы).

3. **Если файлов нет** — скачай с Drive:
   a. Получи список файлов:
      ```
      mcp__google_workspace__list_drive_items(
        user_google_email="danila.vladimirov.pr01@gmail.com",
        folder_id="[folder_id по клинике]"
      )
      ```
   b. Для каждого файла получи содержимое:
      ```
      mcp__google_workspace__get_drive_file_content(
        user_google_email="danila.vladimirov.pr01@gmail.com",
        file_id="[ID файла]"
      )
      ```
   c. Сохрани как .md в `Копирайтер MVP/references/verified/[CLINIC]/[имя файла].md`

4. Выведи пользователю: `Синхронизировано [N] эталонов для [CLINIC]` или `Эталоны уже актуальны`.

**Если синхронизация не удалась** — не блокируй запуск. Writer будет использовать резервные локальные эталоны из `references/dynasty/` или `references/centerdushi/`.

---

## Шаг 4 — Запустить координатора

После подтверждения и синхронизации эталонов запусти координатора в отдельном контексте:

```
Agent(
  subagent_type="seo-coordinator",
  prompt="""
TOPIC: [TOPIC]
H1: [H1]
CLINIC: [CLINIC]
CONTENT_TYPE: [CONTENT_TYPE]
VOLUME: [VOLUME]
KEYWORDS:
[KEYWORDS]
EXTRA_PHRASES: [EXTRA_PHRASES]
STRUCTURE:
[STRUCTURE]
COMPETITOR_URLS:
[COMPETITOR_URLS]
FAQ_QUESTIONS: [FAQ_QUESTIONS]
AEO_PROMPTS: [AEO_PROMPTS]
TARGET_URL: [TARGET_URL]
META_TITLE: [META_TITLE]
META_DESC: [META_DESC]
"""
)
```

**Жди завершения.** Координатор прогонит весь пайплайн и вернёт итог.

---

## Шаг 5 — Загрузить DOCX на Google Drive

Координатор НЕ имеет доступа к MCP — загрузка на Drive выполняется лаунчером.

1. Найди DOCX-файл по пути из результата координатора (обычно `Копирайтер MVP/output/[имя].docx`)
2. Определи folder_id по клинике:
   - `centerdushi` → `13atMrLiSYVkMwon-L1HyWEThLnR99w_m`
   - `dynasty` → `1u1Cou2-TgEGQa66fC_kWss0Ctgpt3mYJ`
3. Загрузи через MCP:

```
mcp__google_workspace__create_drive_file(
  user_google_email="danila.vladimirov.pr01@gmail.com",
  file_name="[имя файла].docx",
  fileUrl="file:///[абсолютный путь к DOCX]",
  folder_id="[ID папки по клинике]",
  mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)
```

Если загрузка не удалась — выведи предупреждение, но не блокируй итог.

---

## Шаг 6 — Показать итог пользователю

Выведи результат от координатора + ссылку на Google Drive.

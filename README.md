# SEO Team & SEO Unique — Claude Code Skills

Команды Claude Code для генерации и проверки уникальности медицинских SEO-статей.
Универсально для двух клиник: **centerdushi.ru** (Центр «Терапия Души») и **meddynasty.ru** (Клиника «Династия»).

---

## Скиллы

### `/seo-team` — генерация статьи под ключ

Полный пайплайн: ресёрч конкурентов → сбор статистики → планирование (outline) → написание → валидация (SEO/логика/стиль) → фиксы → DOCX → загрузка на Google Drive.

Запуск:
```
/seo-team <ТЗ от SEO-специалиста>
```

Лаунчер парсит ТЗ, определяет клинику и тип контента (направление / услуга / заболевание / статья), затем запускает `seo-coordinator`, который управляет всем пайплайном.

### `/seo-unique` — повышение уникальности по Advego/Тургенев

Принимает путь к .md-статье + (опционально) URL отчётов Advego и Тургенев.
Парсит неуникальные фразы, перерайтит их, перепроверяет ключи, сохраняет DOCX.

Запуск:
```
/seo-unique <путь к .md> [https://advego.com/antiplagiat/...] [https://turgenev.ashmanov.com/?t=...]
```

---

## Структура

```
skills/
  seo-team/SKILL.md            — лаунчер команды
  seo-unique/skill.md          — лаунчер агента уникальности

agents/
  seo-coordinator.md           — дирижёр пайплайна
  seo-planner.md               — outline + маппинг фактов
  seo-researcher-competitors.md — анализ конкурентов из ТЗ
  seo-researcher-stats.md      — статистика + URL для перелинковки
  seo-writer.md                — основной копирайтер
  seo-validator-seo.md         — проверка ключей, структуры, мета
  seo-validator-logic.md       — логика, дубли, «текст для пациентов»
  seo-validator-style.md       — stop-slop, запрещённые слова, тон
  seo-uniqueness.md            — перерайт под Advego
  seo-shared/                  — общие правила, шаблоны, анти-слопы
    article-templates.md
    banned-phrases.txt
    medical-accuracy.md
    positive-style-examples.md
    self-validation-algorithm.md
    seo-rules.md
    stop-slop-ru.md
    stop-slop/                 — скилл stop-slop (RU/EN)
    validation-script.sh
    writing-rules.md
  copywriter-knowledge/        — база знаний centerdushi
  dynasty-knowledge/           — база знаний dynasty

scripts/                       — Python-скрипты
  check_quality.py             — главный чекер: ключи + Advego + Тургенев
  validate_article.py          — валидация по SEO-правилам
  validate_dynasty.py          — валидация шаблонов Dynasty
  validate_keywords.py         — проверка вхождений ключей
  parse_advego_report.py       — парсер отчёта Advego
  parse_turgenev_report.py     — парсер отчёта Тургенев
  compare_articles.py          — дифф двух версий
  md_to_docx.py                — экспорт в DOCX

templates/                     — шаблоны ТЗ + требования Dynasty (CSV)

references/                    — эталонные статьи Dynasty для few-shot
  verified/dynasty/            — актуальные верифицированные эталоны
  dynasty/                     — исторические версии с правками врача
```

---

## Установка

1. Скопируй `skills/seo-team/` и `skills/seo-unique/` в `.claude/skills/` своего проекта.
2. Скопируй всё из `agents/` в `.claude/agents/`.
3. Скопируй `scripts/`, `templates/`, `references/` в подпапку проекта (например, `Копирайтер MVP/`) и поправь пути в SKILL.md / агентах, если структура отличается.
4. Установи Python-зависимости для скриптов:
   ```
   pip install python-docx beautifulsoup4 requests
   ```

---

## Как работает пайплайн `/seo-team`

1. **Launcher** (`seo-team/SKILL.md`) парсит ТЗ, определяет `CLINIC` и `CONTENT_TYPE`, подтягивает эталоны с Google Drive, запускает координатора.
2. **Coordinator** (`seo-coordinator`) оркестрирует:
   - `seo-researcher-competitors` — извлекает идеи из конкурентов
   - `seo-researcher-stats` — собирает актуальную статистику + URL перелинковки
   - `seo-planner` — строит outline с бюджетом символов и маппингом фактов по секциям
   - `seo-writer` — пишет статью по outline, используя `seo-shared/` правила и эталоны
   - `seo-validator-seo` / `-logic` / `-style` — три независимые проверки
   - Writer фиксит замечания; цикл повторяется до чистой валидации
   - `md_to_docx.py` — экспорт
3. **Launcher** загружает DOCX на Google Drive в папку клиники.

## Как работает `/seo-unique`

1. Агент `seo-uniqueness` парсит отчёт Advego (скрипт `parse_advego_report.py`)
2. Находит неуникальные фразы в .md-статье
3. Перерайтит их, сохраняя ключи, стиль и медицинскую точность
4. Проверяет, что вхождения ключей не сломались (`validate_keywords.py`)
5. Сохраняет DOCX, launcher грузит его на Drive

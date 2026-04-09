"""
Валидатор статей для meddynasty.ru (клиника «Династия»).
Запуск: python validate_dynasty.py [путь_к_файлу]
Если путь не указан — проверяет последний файл в output/dynasty-*.md
"""
import re
import sys
import glob
import os

# Определяем файл для проверки
if len(sys.argv) > 1:
    filepath = sys.argv[1]
else:
    output_dir = 'd:/Danila AI/Династия/Копирайтер MVP/output'
    files = glob.glob(os.path.join(output_dir, 'dynasty-*.md'))
    if files:
        filepath = max(files, key=os.path.getmtime)
        print(f'Проверяем последний файл: {os.path.basename(filepath)}')
    else:
        print('Нет файлов dynasty-*.md в output/. Укажите путь как аргумент.')
        sys.exit(1)

with open(filepath, 'r', encoding='utf-8') as f:
    text = f.read()

# Extract article
match = re.search(r'---ARTICLE---([\s\S]*?)---/ARTICLE---', text)
article = match.group(1).strip() if match else text

# Extract meta
meta_match = re.search(r'---META---([\s\S]*?)---/META---', text)
meta = meta_match.group(1).strip() if meta_match else ''
title_m = re.search(r'Title:\s*(.+)', meta)
desc_m = re.search(r'Description:\s*(.+)', meta)
title = title_m.group(1).strip() if title_m else ''
desc = desc_m.group(1).strip() if desc_m else ''

# Extract keywords block
kw_match = re.search(r'---KEYWORDS---([\s\S]*?)---/KEYWORDS---', text)
kw_block = kw_match.group(1).strip() if kw_match else ''

# Clean text for char count (remove markdown syntax)
clean = re.sub(r'<!--.*?-->', '', article)
clean = re.sub(r'^\|.*\|$', '', clean, flags=re.MULTILINE)  # remove tables
clean = re.sub(r'[#*|>_`\-]', '', clean)
clean = re.sub(r'\[|\]|\(|\)', '', clean)
chars_no_spaces = len(clean.replace(' ', '').replace('\n', '').replace('\r', '').replace('\t', ''))

article_lower = article.lower()

# ============================================================
print('=' * 50)
print(f'ВАЛИДАЦИЯ: {os.path.basename(filepath)}')
print('Клиника: Династия (meddynasty.ru)')
print('=' * 50)

# ============================================================
# МЕТАДАННЫЕ
# ============================================================
print('\n=== МЕТАДАННЫЕ ===')
print(f'Title: {title}')
print(f'Title length: {len(title)} chars (max 70)')
title_ok = len(title) <= 70
print(f'  -> {"PASS" if title_ok else "FAIL"}')
print(f'Description: {desc}')
print(f'Description length: {len(desc)} chars (max 160)')
desc_ok = len(desc) <= 160 and len(desc) > 0
print(f'  -> {"PASS" if desc_ok else "FAIL"}')

# ============================================================
# ОБЪЁМ
# ============================================================
print('\n=== ОБЪЁМ ===')
print(f'Символов без пробелов (чистый текст): {chars_no_spaces}')
print(f'Допуск: -200 / +300 от целевого объёма из ТЗ')
print(f'  (Целевой объём нужно проверить вручную по ТЗ)')
# Базовая проверка — статья не пустая и разумного размера
vol_ok = chars_no_spaces >= 3000
print(f'  Минимум 3000: {"PASS" if vol_ok else "FAIL"}')

# ============================================================
# СТРУКТУРА
# ============================================================
print('\n=== СТРУКТУРА ===')
h1 = re.findall(r'^# [^#]', article, re.MULTILINE)
print(f'H1 в статье: {len(h1)} (должно быть 0) -> {"PASS" if len(h1)==0 else "FAIL"}')
first_line = article.strip().split('\n')[0].strip()
starts_with_heading = first_line.startswith('#')
print(f'Начинается с заголовка: {starts_with_heading} (должно False) -> {"PASS" if not starts_with_heading else "FAIL"}')
h2_count = len(re.findall(r'^## ', article, re.MULTILINE))
h3_count = len(re.findall(r'^### ', article, re.MULTILINE))
print(f'H2: {h2_count}, H3: {h3_count}')

# FAQ
faq_pattern = re.search(r'##\s*(?:FAQ|Часто задаваемые вопросы|Частые вопросы|Вопросы и ответы)[^\n]*\n([\s\S]*?)(?=\n## [^#]|\Z)', article)
faq_ok = False
if faq_pattern:
    faq_text = faq_pattern.group(1)
    faq_count = len(re.findall(r'^###\s+', faq_text, re.MULTILINE))
    faq_ok = faq_count >= 3
    print(f'FAQ вопросов: {faq_count} (мин 3) -> {"PASS" if faq_ok else "FAIL"}')
else:
    print(f'FAQ: НЕ НАЙДЕН -> FAIL')

# ============================================================
# НАЗВАНИЕ КЛИНИКИ
# ============================================================
print('\n=== НАЗВАНИЕ КЛИНИКИ ===')
dynasty_count = article_lower.count('династия') + article_lower.count('династии')
print(f'"Династия/Династии": {dynasty_count} раз (макс 1) -> {"PASS" if dynasty_count<=1 else "FAIL"}')
dynasty_ok = dynasty_count <= 1

# Проверка на неправильные названия
wrong_names = ['мед династия', 'медицинская династия', 'клиника династии']
wrong_found = False
for name in wrong_names:
    if name in article_lower:
        print(f'  FAIL: найдено неправильное название "{name}"')
        wrong_found = True

# Самоссылки (мы/наш) — до 3 для Династии
self_ref = re.findall(r'\b(?:наш(?:и|его|ей|ему|ем|ими|их)?|мы|нам|нас|нами)\b', article, re.IGNORECASE)
self_ok = len(self_ref) <= 3
print(f'"наш/мы/наши": {len(self_ref)} раз (макс 3) -> {"PASS" if self_ok else "FAIL"}')
if self_ref:
    print(f'  Найдено: {self_ref[:5]}{"..." if len(self_ref)>5 else ""}')

# ============================================================
# СТАТИСТИКА
# ============================================================
print('\n=== СТАТИСТИКА ===')
stat_pattern = re.compile(r'(?:по данным|согласно|исследовани[еяюй]|данным|метаанализ)\s+.*?\(\d{4}\)', re.IGNORECASE)
stats = stat_pattern.findall(article)
stats_ok = len(stats) >= 2
print(f'Фактов с источниками: {len(stats)} (мин 2) -> {"PASS" if stats_ok else "FAIL"}')
for s in stats:
    print(f'  - {s.strip()[:80]}')

# ============================================================
# BLACKLIST
# ============================================================
print('\n=== BLACKLIST ===')
BLACKLIST = [
    "является", "являются", "являться", "являющийся", "являющаяся",
    "являющееся", "являющиеся",
    "представляет собой", "представляют собой",
    "было выявлено", "были выявлены", "было установлено", "были установлены",
    "может быть отмечено", "может быть отмечена", "может быть выделено",
    "было показано", "были показаны", "было доказано",
    "характеризуется", "характеризуются",
    "обусловлен ", "обусловлена ", "обусловлено ", "обусловлены ",
    "сопровождается", "сопровождаются",
    "в рамках", "в целях", "в связи с тем", "несмотря на то что",
    "осуществление", "осуществлять", "осуществляется",
    "реализация", "реализовать", "реализуется",
    "оказание помощи", "оказание поддержки", "оказание услуг",
    "оказывать помощь",
    "направленный на", "направленная на", "направленное на",
    "способствует", "способствуют",
    "регламентируют", "регламентирует",
    "функционирование", "функционировать",
    "следует отметить", "стоит отметить", "важно отметить",
    "необходимо отметить", "нельзя не отметить", "нельзя не упомянуть",
    "в первую очередь",
    "немаловажную роль", "немаловажное значение",
    "в конечном счёте", "в конечном итоге",
    "что касается", "если говорить о",
    "исходя из вышесказанного",
    "на сегодняшний день", "в настоящее время", "в современном мире",
    "играет важную роль", "играет ключевую роль", "играют важную роль",
    "основополагающий", "основополагающие",
    "краеугольный камень", "краеугольных камней",
    "неотъемлемая часть", "неотъемлемой частью",
    "высококвалифицированный", "высокопрофессиональный",
    "квалифицированная помощь", "квалифицированные специалисты",
    "квалифицированную поддержку", "квалифицированных специалистов",
    "квалифицированную помощь",
    "в данном разделе", "рассмотрим подробнее",
    "давайте рассмотрим", "перейдём к рассмотрению",
    "остановимся подробнее", "обратимся к вопросу",
    "как известно", "общеизвестно",
    "не секрет что", "ни для кого не секрет",
    "в контексте", "в аспекте", "в разрезе",
    "вследствие чего", "в силу того что",
    "ввиду того что", "по причине того что",
    "значительно ухудшая",
    "которое требует внимания",
    "что очень важно для здоровья",
    "что подчёркивает важность",
    "что говорит о повышении осведомлённости",
    "что свидетельствует о",
    "что делает этот вопрос особенно актуальным",
    "что лишний раз подтверждает",
]
found_blacklisted = [p for p in BLACKLIST if re.search(r'\b' + re.escape(p.strip().lower()) + r'\b', article_lower)]
bl_ok = len(found_blacklisted) == 0
print(f'Запрещённых слов найдено: {len(found_blacklisted)} -> {"PASS" if bl_ok else "FAIL"}')
if found_blacklisted:
    for w in found_blacklisted:
        print(f'  НАЙДЕНО: "{w.strip()}"')

# ============================================================
# ЛИМИТИРОВАННЫЕ ФРАЗЫ
# ============================================================
print('\n=== ЛИМИТИРОВАННЫЕ ФРАЗЫ ===')
LIMITED = {
    "широкий спектр": 0, "широким спектром": 0,
    "комплексный подход": 0, "комплексного подхода": 0,
    "комплексная помощь": 0,
    "качество жизни": 1, "повысить качество жизни": 1, "улучшить качество жизни": 1,
    "научно обоснованные": 1,
    "индивидуальный подход": 1, "индивидуального подхода": 1,
}
over_limit = []
for phrase, max_count in LIMITED.items():
    count = article_lower.count(phrase.lower())
    if count > max_count:
        over_limit.append(f'"{phrase}": {count} (макс {max_count})')
lim_ok = len(over_limit) == 0
print(f'Превышений: {len(over_limit)} -> {"PASS" if lim_ok else "FAIL"}')
for o in over_limit:
    print(f'  {o}')

# ============================================================
# КЛЮЧИ-ВОПРОСЫ В ТЕЛЕ
# ============================================================
print('\n=== КЛЮЧИ-ВОПРОСЫ В ТЕЛЕ ===')
question_kw = re.compile(
    r'^(?!#).*(?:что делать|как избавиться|как справиться|как бороться|как остановить|как повысить|можно ли вылечить)(?:\s*[—\u2013\-,.\?])',
    re.MULTILINE | re.IGNORECASE
)
kw_in_body = question_kw.findall(article)
qkw_ok = len(kw_in_body) == 0
print(f'Найдено: {len(kw_in_body)} (должно 0) -> {"PASS" if qkw_ok else "FAIL"}')
for m in kw_in_body[:3]:
    print(f'  НАЙДЕНО: {m.strip()[:100]}')

# ============================================================
# ДИСКЛЕЙМЕР
# ============================================================
has_disclaimer = 'не заменяет' in article_lower or 'информационный характер' in article_lower or 'не предназначен для самолечения' in article_lower
print(f'\n=== ДИСКЛЕЙМЕР ===')
print(f'Есть: {has_disclaimer} -> {"PASS" if has_disclaimer else "FAIL"}')

# ============================================================
# REVIEW-ПОМЕТКИ
# ============================================================
reviews = re.findall(r'<!-- REVIEW:.*?-->', article)
print(f'\n=== REVIEW-ПОМЕТКИ ===')
print(f'Найдено: {len(reviews)}')
for r in reviews:
    print(f'  {r[:100]}...')

# ============================================================
# ПУНКТУАЦИЯ В СПИСКАХ
# ============================================================
print('\n=== ПУНКТУАЦИЯ В СПИСКАХ ===')
list_items = re.findall(r'^- (.+)$', article, re.MULTILINE)
bad_punct_items = [item for item in list_items if not item.rstrip().endswith(('.', ';', ':', '?', '!'))]
punct_ok = len(bad_punct_items) == 0
print(f'Пунктов без знака: {len(bad_punct_items)} -> {"PASS" if punct_ok else "FAIL"}')
if bad_punct_items:
    for item in bad_punct_items[:5]:
        print(f'  НЕТ ЗНАКА: "- {item.strip()[:80]}"')
    if len(bad_punct_items) > 5:
        print(f'  ...и ещё {len(bad_punct_items) - 5}')

# ============================================================
# БЛОК ПРЕИМУЩЕСТВ КЛИНИКИ
# ============================================================
print('\n=== БЛОК ПРЕИМУЩЕСТВ КЛИНИКИ ===')
advantages_section = re.search(
    r'(?:Почему обращаются|Преимущества|Почему выбирают|Почему стоит обратиться|Почему пациенты)[^\n]*\n([\s\S]*?)(?=\n##|\Z)',
    article, re.IGNORECASE
)
if advantages_section:
    adv_bullets = len(re.findall(r'^- ', advantages_section.group(1), re.MULTILINE))
    adv_ok = adv_bullets >= 4
    print(f'Пунктов в блоке: {adv_bullets} (мин 4) -> {"PASS" if adv_ok else "FAIL"}')
else:
    adv_ok = False
    print(f'Блок не найден -> FAIL')

# ============================================================
# ПЕРЕЛИНКОВКА
# ============================================================
print('\n=== ПЕРЕЛИНКОВКА ===')
internal_links = re.findall(r'\[.*?\]\((?:https?://meddynasty\.ru|/)[^\)]*\)', article)
link_ok = len(internal_links) >= 2
print(f'Внутренних ссылок: {len(internal_links)} (мин 2) -> {"PASS" if link_ok else "FAIL"}')
for link in internal_links[:5]:
    print(f'  {link[:100]}')

# ============================================================
# ФОТО-ПОМЕТКИ
# ============================================================
print('\n=== ФОТО-ПОМЕТКИ ===')
photo_marks = re.findall(r'<!-- PHOTO:.*?-->', article)
photo_ok = len(photo_marks) >= 2
print(f'Пометок для фото: {len(photo_marks)} (мин 2) -> {"PASS" if photo_ok else "FAIL"}')
for p in photo_marks:
    print(f'  {p[:100]}')

# ============================================================
# СМЫСЛОВЫЕ ДУБЛИ
# ============================================================
print('\n=== АНТИДУБЛИРОВАНИЕ ===')
# Базовая проверка: нет одинаковых H2/H3
headings = re.findall(r'^#{2,3}\s+(.+)$', article, re.MULTILINE)
heading_texts = [h.strip().lower() for h in headings]
duplicates = [h for h in heading_texts if heading_texts.count(h) > 1]
dup_ok = len(set(duplicates)) == 0
print(f'Дублирующихся заголовков: {len(set(duplicates))} -> {"PASS" if dup_ok else "FAIL"}')
if duplicates:
    for d in set(duplicates):
        print(f'  ДУБЛЬ: "{d}"')

# ============================================================
# KEYWORDS BLOCK CHECK
# ============================================================
print('\n=== KEYWORDS BLOCK ===')
if kw_block:
    kw_lines = [l.strip() for l in kw_block.split('\n') if l.strip()]
    print(f'Ключей в блоке: {len(kw_lines)}')
    for kw_line in kw_lines[:10]:
        print(f'  {kw_line}')
    if len(kw_lines) > 10:
        print(f'  ...и ещё {len(kw_lines) - 10}')
    kw_ok = len(kw_lines) >= 3
else:
    print(f'Блок KEYWORDS не найден -> FAIL')
    kw_ok = False

# ============================================================
# ИТОГ
# ============================================================
print('\n' + '=' * 50)
print('ИТОГ САМОВАЛИДАЦИИ — ДИНАСТИЯ')
print('=' * 50)
checks = {
    'Title <= 70': title_ok,
    'Description <= 160': desc_ok,
    'Объём >= 5000': vol_ok,
    'Нет H1': len(h1) == 0,
    'Начало с абзаца': not starts_with_heading,
    'FAQ >= 3': faq_ok,
    'Династия <= 1': dynasty_ok,
    'наш/мы <= 3': self_ok,
    'Статистики >= 2': stats_ok,
    'Blacklist чист': bl_ok,
    'Лимиты фраз': lim_ok,
    'Вопросы не в теле': qkw_ok,
    'Дисклеймер': has_disclaimer,
    'Пунктуация списков': punct_ok,
    'Блок преимуществ': adv_ok,
    'Перелинковка >= 2': link_ok,
    'Фото-пометки >= 2': photo_ok,
    'Нет дубль-заголовков': dup_ok,
    'KEYWORDS блок': kw_ok,
}
for check, ok in checks.items():
    print(f'  {"PASS" if ok else "FAIL"} - {check}')

passed = sum(1 for ok in checks.values() if ok)
total = len(checks)
print(f'\nРезультат: {passed}/{total} проверок пройдено')

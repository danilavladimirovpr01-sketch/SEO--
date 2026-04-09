import re
import sys

with open('d:/Danila AI/Династия/Копирайтер MVP/output/psiholog.md', 'r', encoding='utf-8') as f:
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

# Clean text for char count (remove markdown syntax)
clean = re.sub(r'<!--.*?-->', '', article)
clean = re.sub(r'^\|.*\|$', '', clean, flags=re.MULTILINE)  # remove tables
clean = re.sub(r'[#*|>_`\-]', '', clean)
clean = re.sub(r'\[|\]|\(|\)', '', clean)
chars_no_spaces = len(clean.replace(' ', '').replace('\n', '').replace('\r', '').replace('\t', ''))

print('=== МЕТАДАННЫЕ ===')
print(f'Title: {title}')
print(f'Title length: {len(title)} chars (max 60)')
title_ok = len(title) <= 60
print(f'  -> {"PASS" if title_ok else "FAIL"}')
print(f'Description: {desc}')
print(f'Description length: {len(desc)} chars (140-160)')
desc_ok = 140 <= len(desc) <= 160
print(f'  -> {"PASS" if desc_ok else "FAIL"}')
print()

print('=== ОБЪЁМ ===')
print(f'Символов без пробелов (чистый текст): {chars_no_spaces}')
print(f'Цель: 7000 (допуск -50/+100 = 6950-7100)')
vol_ok = 6950 <= chars_no_spaces <= 7100
print(f'  -> {"PASS" if vol_ok else "FAIL - нужна корректировка"}')
print()

# Check H1
article_lower = article.lower()
h1 = re.findall(r'^# [^#]', article, re.MULTILINE)
print('=== СТРУКТУРА ===')
print(f'H1 в статье: {len(h1)} (должно быть 0) -> {"PASS" if len(h1)==0 else "FAIL"}')
first_line = article.strip().split('\n')[0].strip()
starts_with_heading = first_line.startswith('#')
print(f'Начинается с заголовка: {starts_with_heading} (должно False) -> {"PASS" if not starts_with_heading else "FAIL"}')
h2_count = len(re.findall(r'^## ', article, re.MULTILINE))
h3_count = len(re.findall(r'^### ', article, re.MULTILINE))
print(f'H2: {h2_count}, H3: {h3_count}')

# FAQ
faq_pattern = re.search(r'##\s*(?:FAQ|Часто задаваемые вопросы|Вопросы и ответы)[^\n]*\n([\s\S]*?)(?=\n## [^#]|\Z)', article)
if faq_pattern:
    faq_text = faq_pattern.group(1)
    faq_count = len(re.findall(r'^###\s+', faq_text, re.MULTILINE))
    faq_ok = 3 <= faq_count <= 5
    print(f'FAQ вопросов: {faq_count} (3-5) -> {"PASS" if faq_ok else "FAIL"}')
print()

# Center name
center_count = article_lower.count('терапия души')
print('=== НАЗВАНИЕ ЦЕНТРА ===')
print(f'"Терапия Души": {center_count} раз (макс 1) -> {"PASS" if center_count<=1 else "FAIL"}')

wrong_names = ['центр души', 'деликатная терапия души', 'деликатная душа', 'центр деликатной терапии']
for name in wrong_names:
    if name in article_lower:
        print(f'  FAIL: найдено неправильное название "{name}"')

# Self-references
self_ref = re.findall(r'\b(?:наш(?:и|его|ей|ему|ем|ими|их)?|мы|нам|нас|нами)\b', article, re.IGNORECASE)
self_ok = len(self_ref) <= 2
print(f'"наш/мы/наши": {len(self_ref)} раз (макс 2) -> {"PASS" if self_ok else "FAIL"}')
if self_ref:
    print(f'  Найдено: {self_ref}')
print()

# Stats
stat_pattern = re.compile(r'(?:по данным|согласно|исследовани[еяюй]|данным)\s+.*?\(\d{4}\)', re.IGNORECASE)
stats = stat_pattern.findall(article)
stats_ok = len(stats) >= 2
print('=== СТАТИСТИКА ===')
print(f'Фактов с источниками: {len(stats)} (мин 2) -> {"PASS" if stats_ok else "FAIL"}')
for s in stats:
    print(f'  - {s.strip()[:80]}')
print()

# Full blacklist check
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
    "квалифицированную поддержку",
    "квалифицированные психологи", "квалифицированных специалистов",
    "квалифицированных психологов", "квалифицированную помощь",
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

found_blacklisted = [p for p in BLACKLIST if p.strip().lower() in article_lower]
bl_ok = len(found_blacklisted) == 0
print('=== BLACKLIST ===')
print(f'Запрещённых слов найдено: {len(found_blacklisted)} -> {"PASS" if bl_ok else "FAIL"}')
if found_blacklisted:
    for w in found_blacklisted:
        print(f'  НАЙДЕНО: "{w.strip()}"')
print()

# Limited phrases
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
print('=== ЛИМИТИРОВАННЫЕ ФРАЗЫ ===')
print(f'Превышений: {len(over_limit)} -> {"PASS" if lim_ok else "FAIL"}')
for o in over_limit:
    print(f'  {o}')
print()

# Keywords
keywords = [
    'психолог', 'консультация психолога', 'помощь психолога',
    'услуги психолога', 'врач психолог', 'запись на приём к психологу',
    'индивидуальная консультация психолога', 'анонимный психолог', 'хороший психолог'
]
print('=== КЛЮЧЕВЫЕ ФРАЗЫ ===')
for kw in keywords:
    count = article_lower.count(kw.lower())
    print(f'  "{kw}": {count}')
print()

# Question keywords in body
question_kw = re.compile(
    r'^(?!#).*(?:что делать|как избавиться|как справиться|как бороться|как преодолеть|как побороть)(?:\s*[—\u2013\-,.\?])',
    re.MULTILINE | re.IGNORECASE
)
kw_in_body = question_kw.findall(article)
qkw_ok = len(kw_in_body) == 0
print('=== КЛЮЧИ-ВОПРОСЫ В ТЕЛЕ ===')
print(f'Найдено: {len(kw_in_body)} (должно 0) -> {"PASS" if qkw_ok else "FAIL"}')
print()

# Disclaimer
has_disclaimer = 'не заменяет' in article_lower or 'информационный характер' in article_lower
print(f'=== ДИСКЛЕЙМЕР ===')
print(f'Есть: {has_disclaimer} -> {"PASS" if has_disclaimer else "FAIL"}')

# REVIEW comments
reviews = re.findall(r'<!-- REVIEW:.*?-->', article)
print(f'\n=== REVIEW-ПОМЕТКИ ===')
print(f'Найдено: {len(reviews)}')
for r in reviews:
    print(f'  {r[:100]}...')

# ============================================================
# ПРОВЕРКИ ПО КОММЕНТАРИЯМ КОПИРАЙТЕРА (Максим)
# ============================================================
print()
print('=' * 50)
print('ПРОВЕРКИ КОПИРАЙТЕРА (Максим)')
print('=' * 50)

# М1. Ключи-вопросы не вставлены механически в тело текста
# (расширенная проверка — кроме question_kw выше, ловим ещё паттерны)
print()
mechanical_patterns = [
    r'^(?!#).*(?:что делать)\s*[—\u2013\-]',     # «Панические атаки что делать —»
    r'^(?!#).*(?:как избавиться)\s*[—\u2013\-]',  # «Навязчивые мысли как избавиться —»
    r'^(?!#).*(?:как справиться)\s*[—\u2013\-]',
    r'^(?!#).*(?:как бороться)\s*[—\u2013\-]',
    r'^(?!#).*(?:как преодолеть)\s*[—\u2013\-]',
]
mech_found = []
for pat in mechanical_patterns:
    mech_found.extend(re.findall(pat, article, re.MULTILINE | re.IGNORECASE))
mech_ok = len(mech_found) == 0
print(f'М1. Ключи не вставлены механически: {"PASS" if mech_ok else "FAIL"} ({len(mech_found)} нарушений)')
for m in mech_found:
    print(f'  НАЙДЕНО: {m.strip()[:100]}')

# М2. Нет шаблонных/канцелярских оборотов (синие маркеры Максима + расширение)
COPYWRITER_TEMPLATES = [
    "значительно ухудшая", "которое требует внимания",
    "что говорит о повышении осведомлённости",
    "повседневное самочувствие и благополучие",
    "что подчёркивает важность", "что свидетельствует о",
    "что делает этот вопрос особенно актуальным",
    "что лишний раз подтверждает", "что очень важно для здоровья",
    "играет важную роль", "играет ключевую роль",
    "это инвестиция в", "профессиональная поддержка в ситуациях",
    "целенаправленная работа над улучшением",
    "ключевой аспект",
]
found_templ = [t for t in COPYWRITER_TEMPLATES if t.lower() in article_lower]
templ_ok = len(found_templ) == 0
print(f'М2. Нет канцелярских оборотов (Максим): {"PASS" if templ_ok else "FAIL"} ({len(found_templ)})')
for t in found_templ:
    print(f'  НАЙДЕНО: "{t}"')

# М3. Сквозная линия «не слабость, а забота о себе»
care_patterns = [
    'забота о себе', 'забота о психическом',
    'не слабость', 'не признак слабости', 'не крайняя мера',
    'нормальная практика', 'нормально.*обратиться',
]
care_count = 0
care_found = []
for pat in care_patterns:
    matches = re.findall(pat, article_lower)
    care_count += len(matches)
    care_found.extend(matches)
care_ok = care_count >= 2
print(f'М3. Сквозная «забота о себе»: {"PASS" if care_ok else "FAIL"} ({care_count} точек, мин 2)')
for c in care_found:
    print(f'  - "{c}"')

# М4. Есть маркированный список состояний (в блоке «когда обращаться»)
bullet_count = len(re.findall(r'^- ', article, re.MULTILINE))
list_ok = bullet_count >= 5
print(f'М4. Список состояний (маркированный): {"PASS" if list_ok else "FAIL"} ({bullet_count} пунктов, мин 5)')

# М6. Пунктуация в списках (точка/точка с запятой после каждого пункта)
list_items = re.findall(r'^- (.+)$', article, re.MULTILINE)
bad_punct_items = [item for item in list_items if not item.rstrip().endswith(('.', ';', ':', '?', '!'))]
punct_ok = len(bad_punct_items) == 0
print(f'М6. Пунктуация в списках: {"PASS" if punct_ok else "FAIL"} ({len(bad_punct_items)} пунктов без знака)')
if bad_punct_items:
    for item in bad_punct_items[:5]:
        print(f'  НЕТ ЗНАКА: "- {item.strip()[:80]}"')
    if len(bad_punct_items) > 5:
        print(f'  ...и ещё {len(bad_punct_items) - 5}')

# М5. Единый блок преимуществ Центра
# Ищем секцию с преимуществами (маркированный список внутри блока про Центр)
advantages_section = re.search(
    r'(?:Почему обращаются|Преимущества|Почему выбирают)[^\n]*\n([\s\S]*?)(?=\n##|\Z)',
    article, re.IGNORECASE
)
if advantages_section:
    adv_bullets = len(re.findall(r'^- ', advantages_section.group(1), re.MULTILINE))
    adv_ok = adv_bullets >= 4
    print(f'М5. Блок преимуществ Центра: {"PASS" if adv_ok else "FAIL"} ({adv_bullets} пунктов, мин 4)')
else:
    adv_ok = False
    print(f'М5. Блок преимуществ Центра: FAIL (не найден)')

# Summary
print('\n' + '='*50)
print('ИТОГ САМОВАЛИДАЦИИ')
print('='*50)
checks = {
    'Title <= 60': title_ok,
    'Description 140-160': desc_ok,
    'Объём 6950-7100': vol_ok,
    'Нет H1': len(h1)==0,
    'Начало с абзаца': not starts_with_heading,
    'FAQ 3-5': faq_ok if faq_pattern else False,
    'Центр <= 1': center_count<=1,
    'наш/мы <= 2': self_ok,
    'Статистики >= 2': stats_ok,
    'Blacklist чист': bl_ok,
    'Лимиты фраз': lim_ok,
    'Вопросы не в теле': qkw_ok,
    'Дисклеймер': has_disclaimer,
    # Проверки копирайтера (Максим)
    'М1 Ключи не механич.': mech_ok,
    'М2 Нет канцелярита': templ_ok,
    'М3 «Забота о себе»': care_ok,
    'М4 Список состояний': list_ok,
    'М5 Блок преимуществ': adv_ok,
    'М6 Пунктуация списков': punct_ok,
}
for check, ok in checks.items():
    print(f'  {"PASS" if ok else "FAIL"} - {check}')

passed = sum(1 for ok in checks.values() if ok)
total = len(checks)
print(f'\nРезультат: {passed}/{total} проверок пройдено')

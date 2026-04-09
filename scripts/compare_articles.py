import re

def analyze(text, label):
    print(f"\n{'='*60}")
    print(f"  {label}")
    print(f"{'='*60}")

    # Extract article body (handle both formats)
    match = re.search(r'---ARTICLE---([\s\S]*?)---/ARTICLE---', text)
    article = match.group(1).strip() if match else text
    article_lower = article.lower()

    # Meta
    meta_match = re.search(r'---META---([\s\S]*?)---/META---', text)
    title, desc = '', ''
    if meta_match:
        meta = meta_match.group(1)
        t = re.search(r'Title:\s*(.+)', meta)
        d = re.search(r'Description:\s*(.+)', meta)
        title = t.group(1).strip() if t else ''
        desc = d.group(1).strip() if d else ''
    else:
        t = re.search(r'^Title:\s*(.+)', text, re.MULTILINE)
        d = re.search(r'^Description:\s*(.+)', text, re.MULTILINE)
        title = t.group(1).strip() if t else ''
        desc = d.group(1).strip() if d else ''

    print(f"\nTitle ({len(title)} chars): {title}")
    print(f"Description ({len(desc)} chars): {desc}")

    # Volume
    clean = re.sub(r'<!--.*?-->', '', article)
    clean = re.sub(r'^\|.*\|$', '', clean, flags=re.MULTILINE)
    clean = re.sub(r'[#*|>_`\-]', '', clean)
    clean = re.sub(r'\[|\]|\(|\)', '', clean)
    chars = len(clean.replace(' ', '').replace('\n', '').replace('\r', '').replace('\t', ''))
    print(f"\nОбъём (символов без пробелов): {chars}")

    # Structure
    h1 = len(re.findall(r'^# [^#]', article, re.MULTILINE))
    h2 = len(re.findall(r'^## ', article, re.MULTILINE))
    h3 = len(re.findall(r'^### ', article, re.MULTILINE))
    # Also check non-markdown headings (docx format)
    if h2 == 0:
        # Count lines that look like headings (short, no punctuation at end except ?)
        lines = article.split('\n')
        heading_like = [l for l in lines if l.strip() and len(l.strip()) < 80 and not l.strip().startswith(('|', '-', '*')) and l.strip()[0].isupper() and (l.strip().endswith('?') or not any(c in l.strip()[-1] for c in '.;,'))]

    print(f"H1: {h1}, H2: {h2}, H3: {h3}")
    starts_heading = article.strip().split('\n')[0].strip().startswith('#')
    print(f"Начинается с заголовка: {starts_heading}")

    # FAQ
    faq_match = re.search(r'(?:^## )?(?:FAQ|Часто задаваемые вопросы|Вопросы и ответы)[^\n]*\n([\s\S]*?)(?=\n## [^#]|\Z)', article, re.MULTILINE)
    if faq_match:
        faq_text = faq_match.group(1)
        faq_h3 = len(re.findall(r'^### ', faq_text, re.MULTILINE))
        faq_q = len(re.findall(r'\?\s*$', faq_text, re.MULTILINE))
        faq_count = faq_h3 if faq_h3 > 0 else faq_q
        print(f"FAQ вопросов: {faq_count}")

    # Center name
    center = article_lower.count('терапия души')
    # Also count "терапии души"
    center += article_lower.count('терапии души')
    print(f'\n"Терапия Души": {center} раз (макс 1)')

    # Wrong names
    wrong = ['центр души', 'деликатная терапия души', 'деликатная душа']
    found_wrong = [n for n in wrong if n in article_lower]
    if found_wrong:
        print(f"Неправильные названия: {found_wrong}")

    # Self-references
    self_ref = re.findall(r'\b(?:наш(?:и|его|ей|ему|ем|ими|их)?|мы|нам|нас|нами)\b', article, re.IGNORECASE)
    print(f'"наш/мы/наши": {len(self_ref)} раз (макс 2)')

    # Stats
    stat_pattern = re.compile(r'(?:по данным|согласно|исследовани[еяюй]|данным)\s+.*?\(\d{4}\)', re.IGNORECASE)
    stats = stat_pattern.findall(article)
    print(f"Статистика с источниками: {len(stats)}")
    for s in stats:
        print(f"  - {s.strip()[:80]}")

    # Blacklist
    BLACKLIST = [
        "является", "являются", "являться", "являющийся", "являющаяся",
        "являющееся", "являющиеся", "представляет собой", "представляют собой",
        "было выявлено", "были выявлены", "было установлено", "были установлены",
        "может быть отмечено", "может быть отмечена", "может быть выделено",
        "было показано", "были показаны", "было доказано",
        "характеризуется", "характеризуются",
        "обусловлен ", "обусловлена ", "обусловлено ", "обусловлены ",
        "сопровождается", "сопровождаются",
        "в рамках", "в целях", "в связи с тем", "несмотря на то что",
        "осуществление", "осуществлять", "осуществляется",
        "реализация", "реализовать", "реализуется",
        "оказание помощи", "оказание поддержки", "оказание услуг", "оказывать помощь",
        "направленный на", "направленная на", "направленное на",
        "способствует", "способствуют", "регламентируют", "регламентирует",
        "функционирование", "функционировать",
        "следует отметить", "стоит отметить", "важно отметить",
        "необходимо отметить", "нельзя не отметить", "нельзя не упомянуть",
        "в первую очередь", "немаловажную роль", "немаловажное значение",
        "в конечном счёте", "в конечном итоге",
        "что касается", "если говорить о", "исходя из вышесказанного",
        "на сегодняшний день", "в настоящее время", "в современном мире",
        "играет важную роль", "играет ключевую роль", "играют важную роль",
        "основополагающий", "основополагающие",
        "краеугольный камень", "неотъемлемая часть", "неотъемлемой частью",
        "высококвалифицированный", "высокопрофессиональный",
        "квалифицированная помощь", "квалифицированные специалисты",
        "квалифицированную поддержку", "квалифицированные психологи",
        "квалифицированных специалистов", "квалифицированных психологов",
        "квалифицированную помощь",
        "в данном разделе", "рассмотрим подробнее", "давайте рассмотрим",
        "перейдём к рассмотрению", "остановимся подробнее", "обратимся к вопросу",
        "как известно", "общеизвестно", "не секрет что", "ни для кого не секрет",
        "в контексте", "в аспекте", "в разрезе",
        "вследствие чего", "в силу того что", "ввиду того что", "по причине того что",
        "значительно ухудшая", "которое требует внимания",
        "что очень важно для здоровья", "что подчёркивает важность",
        "что говорит о повышении осведомлённости", "что свидетельствует о",
        "что делает этот вопрос особенно актуальным", "что лишний раз подтверждает",
    ]
    found_bl = [p for p in BLACKLIST if p.strip().lower() in article_lower]
    print(f"\nBlacklist нарушений: {len(found_bl)}")
    for w in found_bl:
        print(f"  НАЙДЕНО: \"{w.strip()}\"")

    # Limited phrases
    LIMITED = {
        "широкий спектр": 0, "широким спектром": 0,
        "комплексный подход": 0, "комплексного подхода": 0,
        "комплексная помощь": 0,
        "качество жизни": 1, "индивидуальный подход": 1,
    }
    over = []
    for phrase, mx in LIMITED.items():
        c = article_lower.count(phrase.lower())
        if c > mx:
            over.append(f'"{phrase}": {c} (макс {mx})')
    if over:
        print(f"Лимитированные фразы превышены: {over}")

    # Keywords
    keywords = [
        'психолог', 'консультация психолога', 'помощь психолога',
        'услуги психолога', 'врач психолог', 'запись на приём к психологу',
        'индивидуальная консультация психолога', 'анонимный психолог', 'хороший психолог'
    ]
    print(f"\nКлючи:")
    for kw in keywords:
        c = article_lower.count(kw.lower())
        mark = "OK" if c >= 1 else "MISSING"
        print(f"  {mark} \"{kw}\": {c}")

    # Disclaimer
    has_disc = 'не заменяет' in article_lower or 'информационный характер' in article_lower
    print(f"\nДисклеймер: {'Есть' if has_disc else 'НЕТ'}")

    # Has table?
    has_table = '|' in article and '---' in article
    print(f"Таблица: {'Есть' if has_table else 'Нет'}")

    # Sentence length analysis
    sentences = re.split(r'[.!?]+', clean)
    sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) > 10]
    if sentences:
        avg_len = sum(len(s.split()) for s in sentences) / len(sentences)
        max_len = max(len(s.split()) for s in sentences)
        print(f"\nСредняя длина предложения: {avg_len:.1f} слов")
        print(f"Максимальная длина предложения: {max_len} слов")

# Read both articles
with open('d:/Danila AI/Династия/Копирайтер MVP/output/psiholog.md', 'r', encoding='utf-8') as f:
    my_text = f.read()

with open('/tmp/other_article.txt', 'r', encoding='utf-8') as f:
    other_text = f.read()

analyze(my_text, "МОЙ АГЕНТ (seo-copywriter)")
analyze(other_text, "ДРУГОЙ АГЕНТ (docx)")

print(f"\n\n{'='*60}")
print("  СРАВНИТЕЛЬНАЯ ТАБЛИЦА")
print(f"{'='*60}")

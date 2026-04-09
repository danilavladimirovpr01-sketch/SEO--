"""
Валидатор ключевых слов с морфологическим подсчётом.
Использование: python validate_keywords.py "файл.md" "ключ1:5" "ключ2:3" ...
Формат ключей: "фраза:требуемое_количество"
Выход: таблица с PASS/FAIL + общий статус (exit code 0 = ok, 1 = fail)
"""
import re
import sys
import os

try:
    import pymorphy3
    morph = pymorphy3.MorphAnalyzer()
except ImportError:
    try:
        import pymorphy2
        morph = pymorphy2.MorphAnalyzer()
    except ImportError:
        print("ОШИБКА: pip install pymorphy3 pymorphy3-dicts-ru")
        sys.exit(2)


def normalize_word(word: str) -> str:
    """Приводит слово к нормальной форме (лемме)."""
    parsed = morph.parse(word)
    if parsed:
        return parsed[0].normal_form
    return word.lower()


def count_phrase_morphological(text_words_normal: list, text_raw: str, phrase: str) -> int:
    """
    Считает вхождения фразы в тексте с учётом морфологии.
    Для однословных ключей — по леммам.
    Для многословных — regex по всем формам каждого слова фразы.
    """
    phrase_words = phrase.lower().replace('-', ' ').split()

    if len(phrase_words) == 1:
        target_lemma = normalize_word(phrase_words[0])
        return sum(1 for w in text_words_normal if w == target_lemma)

    # Многословная фраза: строим regex из всех форм каждого слова
    parts = []
    for pw in phrase_words:
        parsed = morph.parse(pw)
        if parsed:
            forms = set()
            for p in parsed[:3]:  # топ-3 разбора
                forms.update(f.word for f in p.lexeme)
            forms.add(pw.lower())
            # Сортируем по длине (длинные первыми — для корректного regex)
            sorted_forms = sorted(forms, key=len, reverse=True)
            parts.append('(?:' + '|'.join(re.escape(f) for f in sorted_forms) + ')')
        else:
            parts.append(re.escape(pw))

    pattern = r'\b' + r'\s+'.join(parts) + r'\b'
    matches = re.findall(pattern, text_raw.lower())
    return len(matches)


def extract_article(text: str) -> str:
    """Извлекает текст статьи из markdown."""
    match = re.search(r'---ARTICLE---([\s\S]*?)---/ARTICLE---', text)
    if match:
        return match.group(1).strip()
    # Если нет маркеров — весь текст
    return text


def clean_text(text: str) -> str:
    """Очищает markdown-разметку, оставляя чистый текст."""
    t = re.sub(r'<!--.*?-->', '', text)
    t = re.sub(r'^\|.*\|$', '', t, flags=re.MULTILINE)
    t = re.sub(r'\[([^\]]*)\]\([^\)]*\)', r'\1', t)  # ссылки -> текст
    t = re.sub(r'[#*>`]', '', t)
    t = re.sub(r'-', ' ', t)
    return t


def main():
    if len(sys.argv) < 3:
        print("Использование: python validate_keywords.py файл.md 'ключ1:5' 'ключ2:3' ...")
        sys.exit(2)

    filepath = sys.argv[1]
    if not os.path.isfile(filepath):
        print(f"ОШИБКА: файл '{filepath}' не найден")
        sys.exit(2)

    # Парсим ключи
    keywords = []
    for arg in sys.argv[2:]:
        if ':' in arg:
            parts = arg.rsplit(':', 1)
            phrase = parts[0].strip()
            try:
                required = int(parts[1].strip())
            except ValueError:
                phrase = arg.strip()
                required = 1
        else:
            phrase = arg.strip()
            required = 1
        if phrase:
            keywords.append((phrase, required))

    # Читаем файл
    with open(filepath, 'r', encoding='utf-8') as f:
        raw = f.read()

    article = extract_article(raw)
    clean = clean_text(article)

    # Лемматизируем все слова текста (для однословных ключей)
    words_raw = re.findall(r'[а-яёa-z]+', clean.lower())
    words_normal = [normalize_word(w) for w in words_raw]

    # Подсчёт
    print("=" * 60)
    print(f"  ВАЛИДАЦИЯ КЛЮЧЕВЫХ СЛОВ: {os.path.basename(filepath)}")
    print("=" * 60)
    print()
    print(f"{'Ключевая фраза':<40} {'Треб':>5} {'Факт':>5} {'Статус':>8}")
    print("-" * 60)

    # Допустимый перебор: +2 от требуемого (user: "допустимо 1-2 вверх или вниз")
    OVERUSE_TOLERANCE = 2

    total_ok = 0
    total_fail = 0
    total_overuse = 0
    results = []

    for phrase, required in keywords:
        actual = count_phrase_morphological(words_normal, clean, phrase)
        overuse = actual - required
        if actual < required:
            if actual > 0:
                status = f"FAIL -{required - actual}"
            else:
                status = f"FAIL -{required}"
            total_fail += 1
        elif overuse > OVERUSE_TOLERANCE:
            status = f"OVER +{overuse}"
            total_overuse += 1
        else:
            status = "OK"
            total_ok += 1

        results.append((phrase, required, actual, status))
        print(f"{phrase:<40} {required:>5} {actual:>5} {status:>8}")

    print("-" * 60)
    print(f"Итого: {total_ok} OK, {total_fail} FAIL, {total_overuse} OVERUSE из {len(keywords)} ключей")
    print()

    has_problems = total_fail > 0 or total_overuse > 0

    if total_fail > 0:
        print(f"FAIL — {total_fail} ключей не набрали нужное количество вхождений")
        print()
        print("НЕДОБОР:")
        for phrase, required, actual, status in results:
            if actual < required:
                print(f"  {phrase}: нужно {required}, есть {actual}, добавить {required - actual}")
        print()

    if total_overuse > 0:
        print(f"OVERUSE — {total_overuse} ключей превышают норму (допустимо +{OVERUSE_TOLERANCE})")
        print()
        print("ПЕРЕСПАМ (убрать лишние вхождения):")
        for phrase, required, actual, status in results:
            if actual - required > OVERUSE_TOLERANCE:
                print(f"  {phrase}: норма {required}, есть {actual}, убрать {actual - required - OVERUSE_TOLERANCE}")
        print()

    if not has_problems:
        print("PASS — все ключи в норме")
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()

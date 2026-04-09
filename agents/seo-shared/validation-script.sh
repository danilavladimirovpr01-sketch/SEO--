#!/bin/bash
# Скрипт валидации SEO-статьи
# Использование: bash validation-script.sh "файл.md" "ключ1" "ключ2" ...
# Путь к banned-phrases.txt определяется относительно скрипта

set -uo pipefail

FILE="$1"
shift

if [ ! -f "$FILE" ]; then
  echo "ОШИБКА: Файл '$FILE' не найден"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BANNED_FILE="$SCRIPT_DIR/banned-phrases.txt"

# === Извлечь текст статьи (между ---ARTICLE--- и ---/ARTICLE---) ===
ARTICLE_TEXT=$(sed -n '/^---ARTICLE---$/,/^---\/ARTICLE---$/p' "$FILE" | sed '1d;$d')

if [ -z "$ARTICLE_TEXT" ]; then
  echo "ПРЕДУПРЕЖДЕНИЕ: Блок ---ARTICLE--- не найден, анализирую весь файл"
  ARTICLE_TEXT=$(cat "$FILE")
fi

echo "========================================"
echo "  ВАЛИДАЦИЯ: $(basename "$FILE")"
echo "========================================"
echo ""

# === 1. Подсчёт символов без пробелов ===
CHARS=$(echo "$ARTICLE_TEXT" | tr -d ' \t\n\r' | wc -c)
echo "📊 СИМВОЛЫ БЕЗ ПРОБЕЛОВ: $CHARS"
echo ""

# === 2. Подсчёт слов ===
WORDS=$(echo "$ARTICLE_TEXT" | wc -w)
echo "📊 СЛОВ: $WORDS"
echo ""

# === 3. Проверка запрещённых слов ===
echo "🔍 ЗАПРЕЩЁННЫЕ СЛОВА:"
BANNED_COUNT=0
if [ -f "$BANNED_FILE" ]; then
  while IFS= read -r phrase; do
    # Пропускаем комментарии и пустые строки
    [[ "$phrase" =~ ^#.*$ ]] && continue
    [[ -z "$phrase" ]] && continue

    COUNT=$(echo "$ARTICLE_TEXT" | grep -oi "$phrase" | wc -l)
    if [ "$COUNT" -gt 0 ]; then
      echo "  ❌ НАЙДЕНО ($COUNT): $phrase"
      BANNED_COUNT=$((BANNED_COUNT + COUNT))
    fi
  done < "$BANNED_FILE"

  if [ "$BANNED_COUNT" -eq 0 ]; then
    echo "  ✅ Запрещённых слов не найдено"
  else
    echo "  ⚠️  Итого нарушений: $BANNED_COUNT"
  fi
else
  echo "  ⚠️  Файл $BANNED_FILE не найден, пропускаю проверку"
fi
echo ""

# === 4. Проверка лимитированных фраз ===
echo "🔍 ЛИМИТИРОВАННЫЕ ФРАЗЫ:"
LIMIT_ISSUES=0

for limited_phrase in "качество жизни" "научно обоснованные" "индивидуальный подход" "индивидуального подхода"; do
  COUNT=$(echo "$ARTICLE_TEXT" | grep -oi "$limited_phrase" | wc -l)
  if [ "$COUNT" -gt 1 ]; then
    echo "  ❌ ПРЕВЫШЕН ЛИМИТ ($COUNT > 1): $limited_phrase"
    LIMIT_ISSUES=$((LIMIT_ISSUES + 1))
  elif [ "$COUNT" -eq 1 ]; then
    echo "  ✅ В лимите ($COUNT/1): $limited_phrase"
  fi
done

if [ "$LIMIT_ISSUES" -eq 0 ]; then
  echo "  ✅ Все лимитированные фразы в норме"
fi
echo ""

# === 5. Подсчёт вхождений ключей ===
if [ $# -gt 0 ]; then
  echo "🔍 ВХОЖДЕНИЯ КЛЮЧЕЙ:"
  for key in "$@"; do
    COUNT=$(echo "$ARTICLE_TEXT" | grep -oi "$key" | wc -l)
    echo "  $key: $COUNT"
  done
  echo ""
fi

# === 6. Проверка структуры ===
echo "🔍 СТРУКТУРА:"
H1_COUNT=$(echo "$ARTICLE_TEXT" | grep -c "^# " || true)
if [ "$H1_COUNT" -gt 0 ]; then
  echo "  ❌ Найдено H1 заголовков: $H1_COUNT (должно быть 0)"
else
  echo "  ✅ H1 заголовков нет"
fi

FIRST_LINE=$(echo "$ARTICLE_TEXT" | head -1)
if [[ "$FIRST_LINE" == "##"* ]]; then
  echo "  ❌ Статья начинается с заголовка: '$FIRST_LINE'"
else
  echo "  ✅ Статья начинается с абзаца"
fi
echo ""

# === 7. Проверка плотности ключей ===
if [ $# -gt 0 ] && [ "$WORDS" -gt 0 ]; then
  echo "🔍 ПЛОТНОСТЬ КЛЮЧЕЙ:"
  TOTAL_KEY_COUNT=0
  for key in "$@"; do
    COUNT=$(echo "$ARTICLE_TEXT" | grep -oi "$key" | wc -l)
    KEY_WORDS=$(echo "$key" | wc -w)
    TOTAL_KEY_COUNT=$((TOTAL_KEY_COUNT + COUNT * KEY_WORDS))
  done
  # Плотность = (слова ключей / всего слов) * 100
  DENSITY=$(awk "BEGIN {printf \"%.2f\", $TOTAL_KEY_COUNT * 100 / $WORDS}")
  echo "  Общая плотность: ${DENSITY}% (лимит: 1.5%)"
  DENSITY_OVER=$(awk "BEGIN {print ($DENSITY > 1.5) ? 1 : 0}")
  if [ "$DENSITY_OVER" -eq 1 ]; then
    echo "  ❌ ПРЕВЫШЕНА плотность ключей"
  else
    echo "  ✅ Плотность в норме"
  fi
  echo ""
else
  DENSITY_OVER=0
fi

# === ИТОГ ===
echo "========================================"
TOTAL_ISSUES=$((BANNED_COUNT + LIMIT_ISSUES + H1_COUNT + DENSITY_OVER))
if [ "$TOTAL_ISSUES" -eq 0 ]; then
  echo "  ✅ PASS — нарушений не обнаружено"
else
  echo "  ❌ FAIL — найдено $TOTAL_ISSUES нарушений"
fi
echo "========================================"

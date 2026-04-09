#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Конвертация статьи из .md в .docx с таблицами качества и ключевых слов.

Использование:
    python "Копирайтер MVP/md_to_docx.py" "Копирайтер MVP/output/article.md"

Выходной файл: тот же путь, но с расширением .docx
"""
import re
import sys
import os

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")

sys.stdout.reconfigure(encoding="utf-8")

from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.enum.text import WD_ALIGN_PARAGRAPH

try:
    import pymorphy3
    _morph = pymorphy3.MorphAnalyzer()
except ImportError:
    try:
        import pymorphy2
        _morph = pymorphy2.MorphAnalyzer()
    except ImportError:
        _morph = None


def extract_section(content, tag):
    m = re.search(rf"---{tag}---\s*(.*?)\s*---/{tag}---", content, re.DOTALL)
    return m.group(1).strip() if m else ""


def _normalize_word(word):
    """Нормализация слова через pymorphy2."""
    if _morph is None:
        return word.lower()
    parsed = _morph.parse(word)
    return parsed[0].normal_form if parsed else word.lower()


def count_occurrences(text, phrase):
    """Морфологический подсчёт: 'матки', 'маткой' считаются как 'матка'."""
    phrase_words = phrase.lower().split()
    phrase_normals = [_normalize_word(w) for w in phrase_words]
    phrase_len = len(phrase_words)

    # Токенизация текста
    tokens = re.findall(r"[а-яёa-z0-9-]+", text.lower())
    token_normals = [_normalize_word(t) for t in tokens]

    count = 0
    for i in range(len(token_normals) - phrase_len + 1):
        window = token_normals[i:i + phrase_len]
        if window == phrase_normals:
            count += 1
    return count


def set_cell_bg(cell, hex_color):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def cell_text(cell, text, bold=False, align=None, color=None):
    p = cell.paragraphs[0]
    p.clear()
    run = p.add_run(text)
    run.bold = bold
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    if align:
        p.alignment = align


def sf(run):
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)


def add_inline(p, text):
    parts = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = p.add_run(part[2:-2])
            run.bold = True
            sf(run)
        elif part.startswith("*") and part.endswith("*"):
            run = p.add_run(part[1:-1])
            run.italic = True
            sf(run)
        elif part:
            run = p.add_run(part)
            sf(run)


def convert(md_path):
    with open(md_path, encoding="utf-8") as f:
        content = f.read()

    keywords_raw = extract_section(content, "KEYWORDS")
    quality_raw = extract_section(content, "QUALITY")
    article_raw = extract_section(content, "ARTICLE")
    article_raw = re.sub(r"<!--.*?-->", "", article_raw, flags=re.DOTALL).strip()

    # Парсим ключевые слова
    keywords = []
    for line in keywords_raw.split("\n"):
        line = line.strip()
        if " - " in line:
            phrase, count = line.rsplit(" - ", 1)
            try:
                keywords.append((phrase.strip(), int(count.strip())))
            except ValueError:
                pass

    # Считаем фактические вхождения
    article_clean = re.sub(r"[*_#\[\]]", "", article_raw).lower()

    doc = Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(12)

    # ══════════════════════════════════════════
    # БЛОК 1: ПРОВЕРКА КАЧЕСТВА
    # ══════════════════════════════════════════
    h = doc.add_heading("Проверка качества статьи", level=1)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    quality_rows = []
    for line in quality_raw.split("\n"):
        line = line.strip()
        if not line or ": " not in line:
            continue
        key, val = line.split(": ", 1)
        is_pass = "✅" in val
        is_fail = "❌" in val
        val_clean = val.replace("✅", "").replace("❌", "").replace("⚠️", "").strip()
        quality_rows.append((key, val_clean, is_pass, is_fail))

    if quality_rows:
        tbl = doc.add_table(rows=1 + len(quality_rows), cols=3)
        tbl.style = "Table Grid"
        for i, header in enumerate(["Параметр", "Значение", "Статус"]):
            cell_text(tbl.rows[0].cells[i], header, bold=True)
            set_cell_bg(tbl.rows[0].cells[i], "D9D9D9")
        for ri, (key, val, is_pass, is_fail) in enumerate(quality_rows):
            row = tbl.rows[ri + 1]
            cell_text(row.cells[0], key)
            cell_text(row.cells[1], val)
            if is_pass:
                cell_text(row.cells[2], "✅ PASS", color="007700")
                set_cell_bg(row.cells[2], "E8F5E9")
            elif is_fail:
                cell_text(row.cells[2], "❌ FAIL", color="CC0000")
                set_cell_bg(row.cells[2], "FFEBEE")
            else:
                cell_text(row.cells[2], "—")

    doc.add_paragraph()

    # ══════════════════════════════════════════
    # БЛОК 2: КЛЮЧЕВЫЕ СЛОВА
    # ══════════════════════════════════════════
    doc.add_heading("Ключевые слова", level=2)
    doc.add_paragraph()

    if keywords:
        tbl2 = doc.add_table(rows=1 + len(keywords), cols=4)
        tbl2.style = "Table Grid"
        for i, header in enumerate(["Ключевая фраза", "Требуется", "Фактически", "Статус"]):
            cell_text(tbl2.rows[0].cells[i], header, bold=True)
            set_cell_bg(tbl2.rows[0].cells[i], "D9D9D9")
        for ri, (phrase, required) in enumerate(keywords):
            actual = count_occurrences(article_clean, phrase)
            row = tbl2.rows[ri + 1]
            cell_text(row.cells[0], phrase)
            cell_text(row.cells[1], str(required))
            cell_text(row.cells[2], str(actual))
            diff = actual - required
            if diff == 0:
                cell_text(row.cells[3], "✅", color="007700")
                set_cell_bg(row.cells[3], "E8F5E9")
            elif diff > 0:
                cell_text(row.cells[3], f"⬆ +{diff}", color="CC6600")
                set_cell_bg(row.cells[3], "FFF3E0")
            else:
                cell_text(row.cells[3], f"⬇ {diff}", color="CC0000")
                set_cell_bg(row.cells[3], "FFEBEE")

    doc.add_paragraph()
    doc.add_paragraph()
    p = doc.add_paragraph("━" * 40)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph()

    # ══════════════════════════════════════════
    # СТАТЬЯ
    # ══════════════════════════════════════════
    for line in article_raw.split("\n"):
        line = line.rstrip()
        if not line:
            continue
        if line.startswith("### "):
            h = doc.add_heading(line[4:], level=3)
            for r in h.runs:
                sf(r)
        elif line.startswith("## "):
            h = doc.add_heading(line[3:], level=2)
            for r in h.runs:
                sf(r)
        elif line.startswith("# "):
            h = doc.add_heading(line[2:], level=1)
            for r in h.runs:
                sf(r)
        elif re.match(r"^[-*] ", line):
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, line[2:])
        elif re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number")
            add_inline(p, re.sub(r"^\d+\. ", "", line))
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(6)
            add_inline(p, line)

    docx_path = os.path.splitext(md_path)[0] + ".docx"
    doc.save(docx_path)
    print(f"DOCX_PATH: {docx_path}")
    return docx_path


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    convert(sys.argv[1])

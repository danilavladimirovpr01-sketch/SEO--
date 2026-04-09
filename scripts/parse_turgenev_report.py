#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Парсер отчёта Тургенев — извлекает проблемные фразы из отчёта.

Использование:
    PYTHONUTF8=1 python -X utf8 parse_turgenev_report.py <report_url>
    PYTHONUTF8=1 python -X utf8 parse_turgenev_report.py <report_url> --debug

Примеры:
    python parse_turgenev_report.py "https://turgenev.ashmanov.com/?t=m85b68374588c752f86b7d9dc309b5782"

Выход: JSON-файл tmp/turgenev-phrases-report.json
"""
import sys
import os
import re
import json
import time

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def parse_turgenev_report(report_url, save_debug_html=False):
    """Open Turgenev report page and extract highlighted problem phrases.

    Turgenev highlights different violation types with different colors:
    - frequency (частотность): repeated words in short window
    - style (стилистика): AI-like sentence patterns
    - readability (читаемость): complex/long sentences

    Returns:
        dict with:
        - risk: int (total score)
        - phrases: list of {text, type, violation}
        - details: {frequency: int, style: int, readability: int}
    """
    from playwright.sync_api import sync_playwright

    result = {
        "risk": 0,
        "phrases": [],
        "details": {},
        "report_url": report_url
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        )
        page = context.new_page()

        print(f"  🔍 Открываю отчёт Тургенев: {report_url}")
        page.goto(report_url, timeout=30000)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(3000)

        if save_debug_html:
            debug_path = os.path.join(SCRIPT_DIR, "tmp", "turgenev_report_debug.html")
            os.makedirs(os.path.dirname(debug_path), exist_ok=True)
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(page.content())
            print(f"  🔍 Debug HTML: {debug_path}")

        # --- Extract scores from keep_isum hidden input ---
        # Format: bb-mix:8;doubles:4;slop_words:3;queries-mix:0;fog-mix:0;fre:1
        isum_raw = page.evaluate("""() => {
            const el = document.querySelector('input[name="keep_isum"]');
            return el ? el.value : null;
        }""")
        if isum_raw:
            parts = dict(p.split(":") for p in isum_raw.split(";") if ":" in p)
            result["risk"] = int(parts.get("bb-mix", 0))
            result["details"] = {
                "frequency": int(parts.get("doubles", 0)),
                "style": int(parts.get("slop_words", 0)),
                "readability": int(parts.get("fre", 0)),
            }
        else:
            # Fallback: parse from .isum elements
            isum_els = page.query_selector_all(".isum")
            if len(isum_els) >= 4:
                try:
                    result["risk"] = int(isum_els[0].inner_text().strip())
                    result["details"] = {
                        "frequency": int(isum_els[1].inner_text().strip()),
                        "style": int(isum_els[2].inner_text().strip()),
                        "readability": int(isum_els[3].inner_text().strip()),
                    }
                except (ValueError, IndexError):
                    pass

        # --- Extract highlighted phrases from TinyMCE iframe ---
        # Turgenev renders text in iframe name="textfield_ifr"
        # Classes: xhl bb1 = frequency, xhl bb2 = style
        iframe_phrases = []
        try:
            page.wait_for_selector("#textfield_ifr", timeout=10000)
            page.wait_for_timeout(2000)

            # Access iframe by name
            iframe = page.frame(name="textfield_ifr")
            if not iframe and len(page.frames) > 1:
                iframe = page.frames[1]

            if iframe:
                # Get consecutive highlighted spans and group them into phrases
                raw_spans = iframe.evaluate("""() => {
                    const spans = [];
                    // bb1 = frequency (doubles), bb2 = style (slop_words)
                    const els = document.querySelectorAll('span.xhl');
                    for (const el of els) {
                        const text = el.textContent || '';
                        const cls = el.className || '';
                        let violation = 'highlighted';
                        if (cls.includes('bb1')) violation = 'frequency';
                        else if (cls.includes('bb2')) violation = 'style';
                        else if (cls.includes('bb3')) violation = 'readability';
                        spans.push({ text, violation });
                    }
                    return spans;
                }""")

                # Group consecutive same-type spans into phrases
                if raw_spans:
                    phrases_grouped = []
                    current_phrase = ""
                    current_type = None

                    for span in raw_spans:
                        text = span.get("text", "")
                        vtype = span.get("violation", "highlighted")

                        if vtype == current_type:
                            current_phrase += text
                        else:
                            if current_phrase.strip() and current_type:
                                phrases_grouped.append({
                                    "text": current_phrase.strip(),
                                    "violation": current_type
                                })
                            current_phrase = text
                            current_type = vtype

                    if current_phrase.strip() and current_type:
                        phrases_grouped.append({
                            "text": current_phrase.strip(),
                            "violation": current_type
                        })

                    # Filter: keep phrases 3+ chars, deduplicate
                    seen = set()
                    for p in phrases_grouped:
                        t = p["text"]
                        if len(t) >= 3 and t not in seen:
                            seen.add(t)
                            iframe_phrases.append(p)

        except Exception as e:
            print(f"  ⚠️ Ошибка при парсинге iframe: {e}")

        result["phrases"] = iframe_phrases

        if not result["phrases"]:
            print("  ⚠️ Фразы не найдены в iframe. Сохраняю debug HTML...")
            if not save_debug_html:
                debug_path = os.path.join(SCRIPT_DIR, "tmp", "turgenev_report_debug.html")
                os.makedirs(os.path.dirname(debug_path), exist_ok=True)
                with open(debug_path, "w", encoding="utf-8") as f:
                    f.write(page.content())
                print(f"  📁 HTML: {debug_path}")

        browser.close()

    return result


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    report_url = args[0]
    debug = "--debug" in args

    if not report_url.startswith("http"):
        print(f"❌ Ожидается URL отчёта Тургенев, получено: {report_url}")
        sys.exit(1)

    print(f"\n🔍 Парсинг отчёта Тургенев...")
    result = parse_turgenev_report(report_url, save_debug_html=debug)

    # Save results
    output_dir = os.path.join(SCRIPT_DIR, "tmp")
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, "turgenev-phrases-report.json")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\n📊 Результат:")
    print(f"  Риск: {result.get('risk', '?')} баллов")
    print(f"  Детали: {result.get('details', {})}")
    print(f"  Проблемных фраз/слов: {len(result.get('phrases', []))}")
    if result.get("phrases"):
        print(f"\n  Примеры проблемных слов:")
        by_type = {}
        for p in result["phrases"][:20]:
            v = p.get("violation", "unknown")
            by_type.setdefault(v, []).append(p["text"])
        for vtype, words in by_type.items():
            print(f"    {vtype}: {', '.join(words[:5])}")
    print(f"\n  💾 Сохранено: {json_path}")

    if not result.get("phrases"):
        print("\n  ⚠️ Фразы не найдены. Запусти с --debug и проверь tmp/turgenev_report_debug.html")


if __name__ == "__main__":
    main()

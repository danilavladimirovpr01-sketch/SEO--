#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Парсер отчёта Advego Plagiatus — извлекает неуникальные фразы из отчёта.

Использование:
    PYTHONUTF8=1 python -X utf8 parse_advego_report.py <report_url_or_article_path> [--recheck]

Примеры:
    # Парсить готовый отчёт по URL:
    python parse_advego_report.py https://advego.com/antiplagiat/UM0Q3rnW/

    # Отправить статью на проверку, дождаться и парсить:
    python parse_advego_report.py "Копирайтер MVP/output/dynasty-lechenie-hrapa.md"

    # Перепроверить статью (если уже проверялась):
    python parse_advego_report.py "Копирайтер MVP/output/dynasty-lechenie-hrapa.md" --recheck

Выход: JSON-файл с неуникальными фразами (рядом с исходной статьёй или в tmp/).
"""
import sys
import os
import re
import json
import time

if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")

# Reuse config from check_quality
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from check_quality import (
    ADVEGO_COOKIES_PATH, ADVEGO_LOGIN, ADVEGO_PASSWORD,
    _advego_is_logged_in, _advego_manual_login,
    _advego_extract_report_url, extract_article
)


def _parse_report_page(page):
    """Parse Advego report page and extract non-unique phrases.

    Advego highlights non-unique text with colored backgrounds:
    - Yellow/orange spans = exact matches (совпадения/equality)
    - Green spans = rewrite matches (рерайт)

    Returns dict with:
    - uniqueness: int (%)
    - equality: int (%)
    - phrases: list of {text, type, source_url, context}
    - sources: list of {url, match_percent}
    """
    # Wait for report to fully load
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(2000)

    result = {
        "uniqueness": 0,
        "equality": 0,
        "phrases": [],
        "sources": [],
        "raw_blocks": []
    }

    # Extract percentages from page
    body_text = page.inner_text("body")
    pct_match = re.search(r"(\d+)%\s*/\s*(\d+)%", body_text)
    if pct_match:
        result["uniqueness"] = int(pct_match.group(1))
        result["equality"] = int(pct_match.group(2))

    # Strategy: Advego renders the checked text with inline colored spans/backgrounds.
    # We extract highlighted fragments using multiple selectors.

    # Method 1: Extract via JavaScript — find all colored text spans in the report
    phrases_data = page.evaluate("""() => {
        const phrases = [];

        // Advego uses spans/elements with background-color for highlighting
        // Yellow/orange = exact match, green = rewrite
        const allElements = document.querySelectorAll('span[style*="background"], font[color], .ap_equal, .ap_rewrite, .equal_text, .rewrite_text, [class*="plagiat"], [class*="equal"], [class*="rewrite"], [class*="match"]');

        for (const el of allElements) {
            const text = el.innerText?.trim();
            if (!text || text.length < 4) continue;

            const style = window.getComputedStyle(el);
            const bgColor = style.backgroundColor;
            const className = el.className || '';

            let type = 'unknown';
            // Classify by color or class
            if (className.includes('equal') || className.includes('plagiat')) {
                type = 'exact';
            } else if (className.includes('rewrite')) {
                type = 'rewrite';
            } else if (bgColor) {
                // Yellow/orange = exact, green = rewrite
                const rgb = bgColor.match(/\\d+/g);
                if (rgb && rgb.length >= 3) {
                    const [r, g, b] = rgb.map(Number);
                    if (r > 200 && g > 150 && b < 100) type = 'exact';       // yellow/orange
                    else if (r > 200 && g > 200 && b < 150) type = 'exact';   // light yellow
                    else if (g > 150 && r < 150 && b < 150) type = 'rewrite'; // green
                    else if (g > 200 && r > 100 && b < 180) type = 'rewrite'; // light green
                    else type = 'highlighted';
                }
            }

            if (type !== 'unknown') {
                phrases.push({text, type, className});
            }
        }

        return phrases;
    }""")

    # Method 2: Extract via the report text container with data attributes
    phrases_data_2 = page.evaluate("""() => {
        const phrases = [];

        // Look for the main text container in the report
        const containers = document.querySelectorAll('#result_text, .result_text, .antiplagiat_result, .check_result, [id*="result"], [class*="result_text"]');

        for (const container of containers) {
            // Find all child spans/elements with styling
            const children = container.querySelectorAll('*');
            for (const child of children) {
                if (child.children.length > 3) continue; // Skip containers
                const text = child.innerText?.trim();
                if (!text || text.length < 4) continue;

                const style = child.getAttribute('style') || '';
                const cls = child.className || '';
                const tag = child.tagName.toLowerCase();

                // Check for background highlight
                const hasBg = style.includes('background') ||
                              cls.includes('highlight') ||
                              cls.includes('match') ||
                              cls.includes('equal') ||
                              cls.includes('rewrite');

                if (hasBg || (tag === 'font' && child.getAttribute('color'))) {
                    let type = 'highlighted';
                    if (cls.includes('equal') || style.includes('yellow') || style.includes('#ff')) type = 'exact';
                    if (cls.includes('rewrite') || style.includes('green') || style.includes('#0f') || style.includes('#9f')) type = 'rewrite';

                    phrases.push({text, type, tag, cls: cls.substring(0, 50)});
                }
            }
        }

        return phrases;
    }""")

    # Method 3: Fallback — get ALL text nodes with non-white background
    phrases_data_3 = page.evaluate("""() => {
        const phrases = [];
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);

        while (walker.nextNode()) {
            const node = walker.currentNode;
            const parent = node.parentElement;
            if (!parent || !node.textContent?.trim()) continue;

            const text = node.textContent.trim();
            if (text.length < 4) continue;

            const style = window.getComputedStyle(parent);
            const bg = style.backgroundColor;

            // Skip white/transparent backgrounds
            if (!bg || bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent' || bg === 'rgb(255, 255, 255)') continue;

            const rgb = bg.match(/\\d+/g);
            if (!rgb || rgb.length < 3) continue;
            const [r, g, b] = rgb.map(Number);

            // Skip near-white and near-black
            if (r > 240 && g > 240 && b > 240) continue;
            if (r < 20 && g < 20 && b < 20) continue;

            let type = 'highlighted';
            if (r > 200 && g > 150 && b < 130) type = 'exact';
            if (r < 180 && g > 180 && b < 150) type = 'rewrite';

            phrases.push({text, type, bg});
        }

        return phrases;
    }""")

    # Merge all methods, deduplicate
    all_raw = []
    seen_texts = set()

    for source in [phrases_data, phrases_data_2, phrases_data_3]:
        if not source:
            continue
        for item in source:
            text = item.get("text", "").strip()
            if text and len(text) >= 4 and text not in seen_texts:
                seen_texts.add(text)
                all_raw.append({
                    "text": text,
                    "type": item.get("type", "highlighted")
                })

    result["phrases"] = all_raw

    # Extract source URLs from the report
    sources_data = page.evaluate("""() => {
        const sources = [];
        // Advego lists sources with match percentages
        const links = document.querySelectorAll('a[href*="http"]');
        for (const link of links) {
            const href = link.getAttribute('href') || '';
            const text = link.innerText?.trim() || '';
            const parent = link.parentElement;
            const parentText = parent?.innerText || '';

            // Look for percentage near the link
            const pctMatch = parentText.match(/(\\d+(?:\\.\\d+)?)\\s*%/);

            // Skip Advego's own links
            if (href.includes('advego.com')) continue;

            if (href.startsWith('http')) {
                sources.push({
                    url: href,
                    text: text.substring(0, 100),
                    match_percent: pctMatch ? parseFloat(pctMatch[1]) : null
                });
            }
        }
        return sources;
    }""")

    if sources_data:
        result["sources"] = sources_data

    # Extract block-level statistics if available
    blocks_data = page.evaluate("""() => {
        const blocks = [];
        // Look for block statistics table
        const rows = document.querySelectorAll('tr, .stat_row, [class*="block_stat"]');
        for (const row of rows) {
            const text = row.innerText?.trim();
            if (!text) continue;
            // Match patterns like "Блок 1: 15%" or "Уникальность блока: 92%"
            const blockMatch = text.match(/(?:блок|block)\\s*(\\d+)?.*?(\\d+)\\s*%/i);
            if (blockMatch) {
                blocks.push({
                    block: blockMatch[1] ? parseInt(blockMatch[1]) : null,
                    percent: parseInt(blockMatch[2]),
                    raw: text.substring(0, 200)
                });
            }
        }
        return blocks;
    }""")

    if blocks_data:
        result["raw_blocks"] = blocks_data

    # Also save the full page HTML structure for debugging (first time only)
    return result


def _ensure_logged_in():
    """Ensure we have valid Advego cookies. Login if needed.
    Must be called OUTSIDE any sync_playwright() context."""
    from playwright.sync_api import sync_playwright

    if not os.path.exists(ADVEGO_COOKIES_PATH):
        print("  🔑 Нужен вход в Advego...")
        if not _advego_manual_login():
            return False
        return True

    # Quick check: open page, see if cookies work
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        with open(ADVEGO_COOKIES_PATH, encoding="utf-8") as f:
            context.add_cookies(json.load(f))
        page.goto("https://advego.com/antiplagiat/", timeout=30000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1500)
        logged_in = _advego_is_logged_in(page)
        browser.close()

    if not logged_in:
        print("  🔑 Сессия истекла, нужен вход в Advego...")
        if not _advego_manual_login():
            return False

    return True


def parse_advego_report(report_url, save_debug_html=False):
    """Open Advego report page and extract non-unique phrases.

    Args:
        report_url: URL like https://advego.com/antiplagiat/UM0Q3rnW/
        save_debug_html: If True, save page HTML for debugging

    Returns:
        dict with uniqueness, equality, phrases, sources
    """
    from playwright.sync_api import sync_playwright

    # Ensure login BEFORE opening main Playwright context
    if not _ensure_logged_in():
        return {"error": "Не удалось войти в Advego"}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # Load cookies
        if os.path.exists(ADVEGO_COOKIES_PATH):
            with open(ADVEGO_COOKIES_PATH, encoding="utf-8") as f:
                context.add_cookies(json.load(f))

        page.goto(report_url, timeout=30000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(3000)

        # Wait for report to be ready (check complete)
        body = page.inner_text("body")
        if "проверяется" in body or "в очереди" in body or "Не проверено" in body:
            print("  ⏳ Отчёт ещё не готов, ожидаю...")
            for i in range(60):  # Max 30 min
                page.wait_for_timeout(30000)
                page.reload()
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2000)
                body = page.inner_text("body")
                pct = re.search(r"(\d+)%\s*/\s*(\d+)%", body)
                if pct and "Перепроверить" in body:
                    print(f"  ✅ Отчёт готов ({(i+1)*30}с)")
                    break
                print(f"  ⏳ Ожидаю... ({(i+1)*30}с)")
            else:
                browser.close()
                return {"error": "Таймаут ожидания отчёта (30 мин)"}

        # Save debug HTML if requested
        if save_debug_html:
            debug_path = os.path.join(SCRIPT_DIR, "tmp", "advego_report_debug.html")
            os.makedirs(os.path.dirname(debug_path), exist_ok=True)
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(page.content())
            print(f"  🔍 Debug HTML: {debug_path}")

        # Parse the report
        result = _parse_report_page(page)
        result["report_url"] = report_url

        # Save cookies
        with open(ADVEGO_COOKIES_PATH, "w", encoding="utf-8") as f:
            json.dump(context.cookies(), f)

        browser.close()
        return result


def check_and_parse(article_path, recheck=False):
    """Submit article to Advego, wait for result, parse report.

    Full flow:
    1. Extract text from article
    2. Submit to Advego (or use existing report)
    3. Wait for check to complete
    4. Parse highlighted phrases from report
    5. Save results to JSON

    Returns: dict with parsed report data
    """
    from playwright.sync_api import sync_playwright

    if not os.path.exists(article_path):
        return {"error": f"Файл не найден: {article_path}"}

    text = extract_article(article_path)
    chars = len(text.replace(" ", "").replace("\n", ""))
    print(f"  📄 {os.path.basename(article_path)}: {chars} символов")

    # Check if we already have a report URL in the file
    report_url = None
    if not recheck:
        with open(article_path, "r", encoding="utf-8") as f:
            content = f.read()
        m = re.search(r"https://advego\.com/antiplagiat/\w{6,16}/", content)
        if m:
            report_url = m.group(0)
            print(f"  📋 Найден отчёт: {report_url}")

    if report_url and not recheck:
        # Parse existing report
        result = parse_advego_report(report_url, save_debug_html=True)
    else:
        # Submit and parse
        print("  🚀 Отправляю в Advego...")

        # Ensure login BEFORE opening Playwright context
        if not _ensure_logged_in():
            return {"error": "Не удалось войти в Advego"}

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            context = browser.new_context()
            page = context.new_page()

            if os.path.exists(ADVEGO_COOKIES_PATH):
                with open(ADVEGO_COOKIES_PATH, encoding="utf-8") as f:
                    context.add_cookies(json.load(f))

            page.goto("https://advego.com/antiplagiat/", timeout=30000)
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(1500)

            # Submit text
            textarea = page.locator("#unique_job_text").first
            textarea.click()
            textarea.fill(text)
            page.evaluate("""
                var ta = document.getElementById('unique_job_text');
                if (ta) {
                    ta.dispatchEvent(new Event('input', {bubbles: true}));
                    ta.dispatchEvent(new Event('change', {bubbles: true}));
                    ta.dispatchEvent(new KeyboardEvent('keyup', {bubbles: true}));
                }
            """)
            page.wait_for_timeout(1000)
            page.evaluate("unique_check_form(true)")
            page.wait_for_timeout(5000)

            # Get report URL
            report_url = _advego_extract_report_url(page)
            if report_url:
                print(f"  📋 Отчёт: {report_url}")

            # Wait for completion
            max_wait = 1800
            start = time.time()
            while time.time() - start < max_wait:
                body = page.inner_text("body")
                pct = re.search(r"(\d+)%\s*/\s*(\d+)%", body)
                if pct and "Перепроверить" in body and "Не проверено" not in body:
                    print(f"  ✅ Проверка завершена ({int(time.time()-start)}с)")
                    break

                if not report_url:
                    report_url = _advego_extract_report_url(page)

                elapsed = int(time.time() - start)
                print(f"  ⏳ Ожидаю результат... ({elapsed}с)")
                page.wait_for_timeout(30000)
                if report_url:
                    page.goto(report_url, timeout=30000)
                else:
                    page.reload()
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2000)
            else:
                with open(ADVEGO_COOKIES_PATH, "w", encoding="utf-8") as f:
                    json.dump(context.cookies(), f)
                browser.close()
                return {"error": "Таймаут (30 мин)"}

            # Parse the report page
            result = _parse_report_page(page)
            result["report_url"] = report_url or page.url

            # Save debug HTML
            debug_path = os.path.join(SCRIPT_DIR, "tmp", "advego_report_debug.html")
            os.makedirs(os.path.dirname(debug_path), exist_ok=True)
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(page.content())

            with open(ADVEGO_COOKIES_PATH, "w", encoding="utf-8") as f:
                json.dump(context.cookies(), f)
            browser.close()

    # Save results as JSON
    output_dir = os.path.join(SCRIPT_DIR, "tmp")
    os.makedirs(output_dir, exist_ok=True)

    base_name = os.path.splitext(os.path.basename(article_path))[0] if article_path.endswith(".md") else "report"
    json_path = os.path.join(output_dir, f"advego-phrases-{base_name}.json")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"\n📊 Результат:")
    print(f"  Уникальность: {result.get('uniqueness', '?')}%")
    print(f"  Совпадения: {result.get('equality', '?')}%")
    print(f"  Неуникальных фраз: {len(result.get('phrases', []))}")
    print(f"  Источников: {len(result.get('sources', []))}")
    print(f"  💾 Сохранено: {json_path}")

    return result


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)

    target = args[0]
    recheck = "--recheck" in args
    debug = "--debug" in args

    if target.startswith("http"):
        # Parse existing report by URL
        result = parse_advego_report(target, save_debug_html=debug)

        output_dir = os.path.join(SCRIPT_DIR, "tmp")
        os.makedirs(output_dir, exist_ok=True)
        json_path = os.path.join(output_dir, "advego-phrases-report.json")

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        print(f"\n📊 Результат:")
        print(f"  Уникальность: {result.get('uniqueness', '?')}%")
        print(f"  Неуникальных фраз: {len(result.get('phrases', []))}")
        print(f"  💾 Сохранено: {json_path}")
    else:
        # Submit article and parse
        check_and_parse(target, recheck=recheck)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Проверка качества статьи через Advego (уникальность) и Тургенев (риск).

Использование (из корня проекта):
    PYTHONUTF8=1 python -X utf8 check_quality.py path/to/article.md
    PYTHONUTF8=1 python -X utf8 check_quality.py path/to/article.md --wait
    PYTHONUTF8=1 python -X utf8 check_quality.py --status ADVEGO_KEY

Флаги:
    --wait      Ждать результат Advego (может занять 2-10 минут)
    --turgenev  Проверить только Тургенев (быстро)
    --advego    Проверить только Advego
    --status KEY Проверить статус проверки Advego по ключу
"""
import sys
import os

# Force UTF-8 on Windows
if sys.platform == "win32":
    os.environ.setdefault("PYTHONUTF8", "1")
import re
import json
import time
import requests
import warnings

warnings.filterwarnings("ignore", message="Unverified HTTPS request")

# --- Config ---
def _find_dotenv():
    """Search for .env file up from script dir and cwd."""
    candidates = []
    try:
        candidates.append(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    candidates.append(os.getcwd())
    for start in candidates:
        d = start
        for _ in range(5):
            p = os.path.join(d, ".env")
            if os.path.exists(p):
                return p
            d = os.path.dirname(d)
    return ""

DOTENV_PATH = _find_dotenv()

def load_env():
    """Load .env file."""
    env = {}
    if os.path.exists(DOTENV_PATH):
        with open(DOTENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip()
    return env

env = load_env()
ADVEGO_TOKEN = os.environ.get("ADVEGO_API_TOKEN") or env.get("ADVEGO_API_TOKEN", "")
ADVEGO_LOGIN = os.environ.get("ADVEGO_LOGIN") or env.get("ADVEGO_LOGIN", "")
ADVEGO_PASSWORD = os.environ.get("ADVEGO_PASSWORD") or env.get("ADVEGO_PASSWORD", "")
TURGENEV_KEY = os.environ.get("TURGENEV_API_KEY") or env.get("TURGENEV_API_KEY", "")

ADVEGO_COOKIES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".advego_cookies.json")

def _is_valid_advego_key_static(key):
    """Valid Advego report key: alphanumeric, has letters+digits, 6-16 chars, no underscores."""
    if not key or len(key) < 6 or len(key) > 16:
        return False
    if "_" in key:
        return False
    if not re.match(r"^[a-zA-Z0-9]+$", key):
        return False
    if not re.search(r"[a-zA-Z]", key) or not re.search(r"[0-9]", key):
        return False
    return True


def extract_article(filepath):
    """Extract article text from markdown file (between ---ARTICLE--- markers)."""
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    match = re.search(r"---ARTICLE---([\s\S]*?)---/ARTICLE---", text)
    if match:
        article = match.group(1).strip()
    else:
        article = text

    # Clean markdown for plain text
    clean = re.sub(r"<!--.*?-->", "", article)
    clean = re.sub(r"^#{1,3}\s+", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean)
    clean = re.sub(r"\*([^*]+)\*", r"\1", clean)
    clean = re.sub(r"^\s*[-*]\s+", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"^\s*\d+\.\s+", "", clean, flags=re.MULTILINE)
    clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", clean)
    clean = re.sub(r"\n{3,}", "\n\n", clean)
    return clean.strip()


# --- Advego Semantic (Playwright) ---
def check_advego_semantic(text):
    """Check text with Advego SEO semantic analysis via Playwright browser."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"error": "Playwright не установлен: pip install playwright && playwright install chromium"}

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto("https://advego.com/text/seo/", timeout=30000)

            # Выбираем язык "Русский"
            page.select_option("#id_lang", "ru")

            # Вставляем текст в правильный textarea
            page.fill("#job_text_seo", text)

            # Запускаем проверку через JS (форма отправляется через $.ajax)
            page.evaluate("text_spell_check()")

            # Ждём появления результатов
            page.wait_for_selector(".seo_table", timeout=60000)

            # Извлекаем метрики из таблицы общих показателей
            result = {}
            rows = page.query_selector_all(".seo_table tr")
            for row in rows:
                cells = row.query_selector_all("td")
                if len(cells) >= 2:
                    key = cells[0].inner_text().strip()
                    val = cells[1].inner_text().strip()
                    if key and val:
                        result[key] = val

            # Извлекаем топ слов (плотность)
            top_words = []
            word_rows = page.query_selector_all(".seo_table_words tr, .words_table tr")
            for row in word_rows:
                cells = row.query_selector_all("td")
                if len(cells) >= 2:
                    word = cells[0].inner_text().strip()
                    density = cells[1].inner_text().strip()
                    if word and density:
                        top_words.append({"word": word, "density": density})

            browser.close()
            return {"metrics": result, "top_words": top_words[:15]}

    except Exception as e:
        return {"error": str(e)}


def print_advego_semantic_result(result):
    """Pretty print Advego semantic results."""
    if "error" in result:
        print(f"  ❌ Ошибка: {result['error']}")
        return

    metrics = result.get("metrics", {})
    for k, v in metrics.items():
        print(f"  {k}: {v}")

    top_words = result.get("top_words", [])
    if top_words:
        print(f"\n  📊 Топ слов:")
        for w in top_words[:10]:
            print(f"    {w['word']}: {w['density']}")


# --- Advego Unique (Browser) ---
def _advego_save_cookies(context):
    import json as _json
    with open(ADVEGO_COOKIES_PATH, "w", encoding="utf-8") as f:
        _json.dump(context.cookies(), f)


def _advego_is_logged_in(page):
    """Check if current page shows logged-in state."""
    try:
        # Check URL — if redirected to login page, not logged in
        if "/login" in page.url or "/join" in page.url:
            return False
        # Check for logout link or user menu
        html = page.content()
        markers = ["logout", "exit", "Выйти", "Личный кабинет", "Баланс", "lk.advego", "user_balance", "my_account"]
        return any(m in html for m in markers)
    except Exception:
        return False


def _advego_manual_login():
    """Auto-login to Advego, open visible browser if captcha needed. Returns True on success."""
    import json as _json
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://advego.com/antiplagiat/", timeout=30000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1500)

        if not _advego_is_logged_in(page):
            # Click "Вход" button top-right
            try:
                page.locator("a:has-text('Вход'), button:has-text('Вход'), .login-link, a[href*='login']").first.click(timeout=5000)
                page.wait_for_timeout(1000)
            except Exception:
                pass

            # Fill login form
            try:
                page.locator("#login-form-login").fill(ADVEGO_LOGIN)
                page.locator("#login-form-pwd").fill(ADVEGO_PASSWORD)
                page.wait_for_timeout(500)
                # Submit — try clicking the keycaptcha button or regular submit
                page.locator("#login_ok, button[type='submit']:near(#login-form-pwd), input[type='submit']").first.click(timeout=5000)
            except Exception as e:
                print(f"  ⚠️ Авто-заполнение не сработало: {e}")

            print("  🌐 Браузер открыт. Если нужна капча — решите её вручную.")
            print("  ⏳ Ожидаю входа (макс. 2 мин)...")

            # Wait for login
            for _ in range(120):
                page.wait_for_timeout(1000)
                if _advego_is_logged_in(page):
                    break
            else:
                browser.close()
                return False

        with open(ADVEGO_COOKIES_PATH, "w", encoding="utf-8") as f:
            _json.dump(ctx.cookies(), f)
        print("  ✅ Вход выполнен, куки сохранены.")
        browser.close()
        return True


def _advego_extract_report_url(page):
    """Extract report URL from current Advego page."""
    _is_valid = _is_valid_advego_key_static

    # Method 1: current URL
    current_url = page.url
    m = re.search(r"advego\.com/antiplagiat/(\w{6,})/?", current_url)
    if m and _is_valid(m.group(1)):
        return f"https://advego.com/antiplagiat/{m.group(1)}/"

    # Method 2: "проверена" link
    try:
        for el in page.locator("a:has-text('проверена')").all():
            href = el.get_attribute("href") or ""
            lm = re.search(r"/antiplagiat/([a-zA-Z0-9]{6,16})/?", href)
            if lm and _is_valid(lm.group(1)):
                return f"https://advego.com/antiplagiat/{lm.group(1)}/"
    except Exception:
        pass

    # Method 3: any antiplagiat link
    try:
        for el in page.locator("a[href*='/antiplagiat/']").all():
            href = el.get_attribute("href") or ""
            lm = re.search(r"/antiplagiat/([a-zA-Z0-9]{6,16})/?", href)
            if lm and _is_valid(lm.group(1)):
                return f"https://advego.com/antiplagiat/{lm.group(1)}/"
    except Exception:
        pass

    # Method 4: from HTML
    try:
        html = page.content()
        for hm in re.finditer(r'/antiplagiat/([a-zA-Z]\w{5,})/', html):
            if _is_valid(hm.group(1)):
                return f"https://advego.com/antiplagiat/{hm.group(1)}/"
    except Exception:
        pass

    return ""


def _advego_save_screenshot(page, filepath):
    """Save screenshot of Advego report page as proof of uniqueness check.
    Advego reports are private (no public sharing without PRO account),
    so we save a screenshot alongside the article."""
    try:
        # Build screenshot path: same dir as article, same name + _advego.png
        base = os.path.splitext(filepath)[0]
        screenshot_path = base + "_advego.png"
        page.screenshot(path=screenshot_path, full_page=True)
        print(f"  📸 Скриншот отчёта Advego: {screenshot_path}")
        return screenshot_path
    except Exception as e:
        print(f"  ⚠️ Не удалось сохранить скриншот: {e}")
        return ""


def _advego_run_check(text, filepath=""):
    """Run actual check using saved cookies. Returns result dict.
    Waits for Advego to FULLY complete the check (polls if queued)."""
    import json as _json
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        if os.path.exists(ADVEGO_COOKIES_PATH):
            with open(ADVEGO_COOKIES_PATH, encoding="utf-8") as f:
                context.add_cookies(_json.load(f))

        page.goto("https://advego.com/antiplagiat/", timeout=30000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1500)

        if not _advego_is_logged_in(page):
            browser.close()
            return {"error": "not_logged_in"}

        # Fill text and trigger input events so the form activates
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

        # Submit via JS function
        page.evaluate("unique_check_form(true)")

        # Wait for redirect to result page
        page.wait_for_timeout(5000)

        # Extract result page URL — poll only this URL, never re-submit
        result_url = _advego_extract_report_url(page)
        if not result_url:
            # Fallback: use current URL if it changed from /antiplagiat/
            current = page.url
            if current != "https://advego.com/antiplagiat/" and "/antiplagiat/" in current:
                result_url = current

        if result_url:
            print(f"  📋 Страница результата: {result_url}")
            # Navigate to result page to ensure we're polling the right URL
            if page.url != result_url:
                page.goto(result_url, timeout=30000)
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(2000)

        # --- Poll until Advego FULLY completes the check ---
        # Submit happened ONCE above. Now we only reload the RESULT page.
        max_wait_sec = 1800  # 30 minutes max
        poll_interval_sec = 30
        start_time = time.time()
        attempt = 0

        while time.time() - start_time < max_wait_sec:
            attempt += 1
            body = page.inner_text("body")

            # Check if result is ready: has percentage AND recheck button
            pct_match = re.search(r"(\d+)%\s*/\s*(\d+)%", body)
            has_recheck = "Перепроверить" in body

            if pct_match and has_recheck:
                if "Не проверено" not in body:
                    print(f"  ✅ Advego завершил проверку ({int(time.time()-start_time)}с)")
                    break

            # Try to find result URL if we don't have it yet
            if not result_url:
                result_url = _advego_extract_report_url(page)
                if result_url:
                    print(f"  📋 Найдена страница результата: {result_url}")

            # Still waiting
            elapsed = int(time.time() - start_time)
            if "будет проверен" in body or "в очереди" in body:
                print(f"  ⏳ В очереди Advego... ({elapsed}с)")
            elif "проверяется" in body or "Не проверено" in body:
                print(f"  ⏳ Advego проверяет... ({elapsed}с)")
            else:
                print(f"  ⏳ Ожидаю результат Advego... ({elapsed}с)")

            page.wait_for_timeout(poll_interval_sec * 1000)
            # Reload ONLY the result page, not the submission form
            if result_url:
                page.goto(result_url, timeout=30000)
            else:
                page.reload()
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_timeout(2000)
        else:
            _advego_save_cookies(context)
            browser.close()
            return {"error": f"Таймаут ожидания результата Advego ({max_wait_sec}с)"}

        # --- Save screenshot of report as proof ---
        if filepath:
            _advego_save_screenshot(page, filepath)

        # --- Extract final results ---
        body = page.inner_text("body")
        report_url = _advego_extract_report_url(page)

        _advego_save_cookies(context)
        browser.close()

        # Parse "92% / 84%" — first number is uniqueness, second is equality
        match = re.search(r"(\d+)%\s*/\s*(\d+)%", body)
        if match:
            return {"status": "done", "uniqueness": int(match.group(1)), "equality": int(match.group(2)), "report_url": report_url}

        # Fallback: plain %
        m = re.search(r"(\d+)\s*%", body)
        if m:
            u = int(m.group(1))
            return {"status": "done", "uniqueness": u, "equality": 100 - u, "report_url": report_url}

        return {"error": "Не удалось распарсить результат"}


def check_advego_unique_browser(text, filepath=""):
    """Check text uniqueness via Advego website (fast, browser-based).
    If filepath is provided, saves a screenshot of the report alongside the article."""
    try:
        from playwright.sync_api import sync_playwright  # noqa: just check import
    except ImportError:
        return {"error": "Playwright не установлен: pip install playwright && playwright install chromium"}

    try:
        # If no cookies — manual login first
        if not os.path.exists(ADVEGO_COOKIES_PATH):
            if not _advego_manual_login():
                return {"error": "Не удалось войти в Advego."}

        result = _advego_run_check(text, filepath=filepath)

        # Cookies expired — re-login and retry once
        if result.get("error") == "not_logged_in":
            print("  🔄 Сессия истекла, нужен повторный вход...")
            if not _advego_manual_login():
                return {"error": "Не удалось войти в Advego."}
            result = _advego_run_check(text, filepath=filepath)

        return result

    except Exception as e:
        return {"error": str(e)}


# --- Turgenev API ---
def check_turgenev(text):
    """Check text with Turgenev API. Returns risk score and details."""
    if not TURGENEV_KEY:
        return {"error": "TURGENEV_API_KEY not set"}

    for attempt in range(3):
        try:
            r = requests.post("https://turgenev.ashmanov.com/", data={
                "api": "risk",
                "key": TURGENEV_KEY,
                "text": text,
                "more": "1"
            }, verify=False, timeout=30)
            break
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            if attempt < 2:
                time.sleep(5)
                continue
            return {"error": "Таймаут соединения после 3 попыток"}

    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code}"}

    data = r.json()
    if "error" in data:
        return {"error": data["error"]}

    # Parse details
    details = {}
    for block in data.get("details", []):
        block_name = block.get("block", "unknown")
        details[block_name] = {
            "score": block.get("sum", 0),
            "params": {p["name"]: p["value"] for p in block.get("params", [])}
        }

    return {
        "risk": data.get("risk", -1),
        "link": f"https://turgenev.ashmanov.com/?t={data.get('link', '')}",
        "details": details
    }


# --- Advego API ---
def advego_request(method, params, endpoint=""):
    """Make Advego JSON-RPC request with retry."""
    if not ADVEGO_TOKEN:
        return {"error": "ADVEGO_API_TOKEN not set"}

    url = f"https://api.advego.com/json/antiplagiat/{endpoint}"
    payload = {
        "jsonrpc": "2.0",
        "method": method,
        "params": {"token": ADVEGO_TOKEN, **params},
        "id": 1
    }
    for attempt in range(3):
        try:
            r = requests.post(url, json=payload, verify=False, timeout=90)
            data = r.json()
            if "error" in data:
                return {"error": data["error"]}
            return data.get("result", data)
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            if attempt < 2:
                time.sleep(5)
                continue
            return {"error": f"Connection failed after 3 attempts: {e}"}


def advego_check_balance():
    """Check Advego symbol balance."""
    result = advego_request("unique_get_money_symbols", {})
    if "error" in result:
        return result
    return {
        "symbols": int(result.get("money_symbols", 0)),
        "auto_buy": bool(result.get("money_symbols_auto", 0))
    }


def advego_submit(text):
    """Submit text to Advego for plagiarism check.
    On -101 (same check in progress), retry with a unique marker."""
    result = advego_request("unique_text_add", {
        "text": text,
        "lang": "ru"
    }, endpoint="add/")

    if isinstance(result, dict) and result.get("error") == -101:
        # Same text already being checked — add invisible timestamp marker and retry
        import datetime
        marker = f"\n\n[{datetime.datetime.now().isoformat()}]"
        result = advego_request("unique_text_add", {
            "text": text + marker,
            "lang": "ru"
        }, endpoint="add/")

    if isinstance(result, dict) and "error" in result and not result.get("key"):
        return {"error": f"{result.get('error')} — {result.get('error_msg', '')}"}
    return {"key": result.get("key", "")}


def advego_status(key):
    """Check Advego plagiarism check status."""
    result = advego_request("unique_check", {
        "key": key,
        "report_json": 1
    }, endpoint="get/")

    if "error" in result:
        return result

    status = result.get("status", "unknown")
    if status == "done":
        report = result.get("report", {}) if isinstance(result.get("report"), dict) else {}
        equality = report.get("equality", 0)
        rewrite = report.get("rewrite", 0)
        uniqueness = 100 - equality
        return {
            "status": "done",
            "uniqueness": uniqueness,
            "equality": equality,
            "rewrite": rewrite,
            "report_url": result.get("report_url", ""),
        }
    return {"status": status}


# --- Update QUALITY section in article file ---
def _update_quality_section(filepath, turgenev_result, advego_result, semantic_result):
    """Write quality check results back into the ---QUALITY--- section of the article file.
    Merges new results with existing ones (partial runs don't erase previous data)."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        # Parse existing QUALITY lines to preserve them
        existing = {}
        m = re.search(r"---QUALITY---\n(.*?)\n---/QUALITY---", content, re.DOTALL)
        if m:
            for line in m.group(1).strip().split("\n"):
                line = line.strip()
                if line.startswith("Тургенев:"):
                    existing["turgenev"] = line
                elif line.startswith("Advego уникальность:"):
                    existing["advego"] = line
                elif line.startswith("Advego семантика:"):
                    existing["semantic"] = line

        # Build new results (overwrite existing for the checks that ran)
        if turgenev_result and "error" not in turgenev_result:
            risk = turgenev_result["risk"]
            link = turgenev_result.get("link", "")
            emoji = "✅" if risk <= 5 else ("⚠️" if risk <= 8 else "❌")
            existing["turgenev"] = f"Тургенев: {risk} баллов {emoji} (лимит 5) — {link}"
        elif turgenev_result and "error" in turgenev_result:
            existing["turgenev"] = f"Тургенев: ❌ {turgenev_result['error']}"

        if advego_result and advego_result.get("status") == "done":
            uniq = advego_result.get("uniqueness", 0)
            eq = advego_result.get("equality", 0)
            report_url = advego_result.get("report_url", "")
            emoji = "✅" if uniq >= 90 else ("⚠️" if uniq >= 85 else "❌")
            advego_line = f"Advego уникальность: {uniq}% {emoji} (совпадения {eq}%)"
            if report_url:
                advego_line += f" — {report_url}"
            existing["advego"] = advego_line

        if semantic_result and "error" not in semantic_result:
            metrics = semantic_result.get("metrics", {})
            water = metrics.get("Вода", "—")
            nausea_c = metrics.get("Классическая тошнота документа", "—")
            nausea_a = metrics.get("Академическая тошнота документа", "—")
            existing["semantic"] = f"Advego семантика: вода {water}, тошнота {nausea_c} (класс.) / {nausea_a} (акад.)"

        if not existing:
            return

        # Assemble in stable order
        lines = []
        for key in ("turgenev", "advego", "semantic"):
            if key in existing:
                lines.append(existing[key])

        new_quality = "---QUALITY---\n" + "\n".join(lines) + "\n---/QUALITY---"
        if "---QUALITY---" in content:
            content = re.sub(r"---QUALITY---.*?---/QUALITY---", new_quality, content, flags=re.DOTALL)
        else:
            content = new_quality + "\n\n" + content

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"\n✅ Результаты записаны в файл.")
    except Exception as e:
        print(f"\n⚠️ Не удалось записать в файл: {e}")


# --- Main ---
def print_turgenev_result(result):
    """Pretty print Turgenev results."""
    if "error" in result:
        print(f"  ❌ Ошибка: {result['error']}")
        return

    risk = result["risk"]
    emoji = "✅" if risk <= 5 else ("⚠️" if risk <= 8 else "❌")
    print(f"  {emoji} Общий риск: {risk} баллов")
    print(f"  🔗 {result['link']}")

    for block_name, block_data in result.get("details", {}).items():
        score = block_data["score"]
        if score > 0:
            print(f"  ├── {block_name}: +{score}")


def print_advego_result(result):
    """Pretty print Advego results."""
    if "error" in result:
        print(f"  ❌ Ошибка: {result['error']}")
        return

    status = result.get("status", "")
    if status == "done":
        uniq = result.get("uniqueness", 0)
        emoji = "✅" if uniq >= 90 else ("⚠️" if uniq >= 85 else "❌")
        print(f"  {emoji} Уникальность: {uniq}%")
        print(f"  📝 Совпадения: {result.get('equality', 0)}%")
        print(f"  📝 Рерайт: {result.get('rewrite', 0)}%")
        if result.get("report_url"):
            print(f"  🔗 {result['report_url']}")
    else:
        print(f"  ⏳ Статус: {status} (проверка ещё идёт)")


def main():
    args = sys.argv[1:]

    if not args:
        print(__doc__)
        sys.exit(1)

    # --status KEY mode
    if "--status" in args:
        idx = args.index("--status")
        key = args[idx + 1] if idx + 1 < len(args) else ""
        if not key:
            print("Укажите ключ: --status KEY")
            sys.exit(1)
        print(f"\n📋 Статус проверки Advego: {key}")
        result = advego_status(key)
        print_advego_result(result)
        sys.exit(0)

    filepath = args[0]
    only_turgenev = "--turgenev" in args
    only_advego = "--advego" in args
    only_semantic = "--semantic" in args
    do_wait = "--wait" in args

    if not os.path.exists(filepath):
        print(f"Файл не найден: {filepath}")
        sys.exit(1)

    print(f"\n📄 Файл: {os.path.basename(filepath)}")
    text = extract_article(filepath)
    chars = len(text.replace(" ", "").replace("\n", ""))
    print(f"📊 Символов без пробелов: {chars}")

    turgenev_result = None
    advego_result = None
    semantic_result = None

    # --- Turgenev ---
    if not only_advego and not only_semantic:
        print(f"\n🔍 Тургенев:")
        turgenev_result = check_turgenev(text)
        print_turgenev_result(turgenev_result)

    # --- Advego уникальность (через браузер — быстро) ---
    if not only_turgenev and not only_semantic:
        print(f"\n🔍 Advego уникальность (браузер):")
        advego_result = check_advego_unique_browser(text, filepath=filepath)
        print_advego_result(advego_result)

    # --- Advego семантика (браузер) ---
    if not only_turgenev and not only_advego:
        print(f"\n🔍 Advego семантика:")
        semantic_result = check_advego_semantic(text)
        print_advego_semantic_result(semantic_result)

    # --- Записываем результаты в файл ---
    _update_quality_section(filepath, turgenev_result, advego_result, semantic_result)

    print()


if __name__ == "__main__":
    main()

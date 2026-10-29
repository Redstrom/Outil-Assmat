"""Diagnostic : print toutes les erreurs JS qui surviennent à l'ouverture d'admin.html"""
import sys
import os
import time
import threading
import uvicorn

sys.path.insert(0, os.path.abspath("app/backend"))

# Set test DB env vars BEFORE any backend import
os.environ["TOOL_DB_URL"] = "sqlite:///" + os.path.join(os.environ.get("TEMP", "C:/Users/Redstrom/AppData/Local/Temp"), "_kilo_diag.db")
os.environ["TOOL_JWT_SECRET"] = "diag-secret"

from main import app

def run_server():
    config = uvicorn.Config(app, host="127.0.0.1", port=8001, log_level="warning")
    server = uvicorn.Server(config)
    server.run()

t = threading.Thread(target=run_server, daemon=True)
t.start()
time.sleep(2)

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    errors = []
    consoles = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda msg: consoles.append(f"[{msg.type}] {msg.text[:300]}"))
    try:
        page.goto("http://127.0.0.1:8001/admin.html", wait_until="load", timeout=10000)
        time.sleep(1)
        check = page.evaluate("() => ({loadSuiviReglements: typeof loadSuiviReglements, switchTab: typeof switchTab, verifyAuth: typeof verifyAuth, sanitize: typeof sanitize, escapeAttr: typeof escapeAttr, escapeAttr2: typeof escapeAttr2, getHeaders: typeof getHeaders})")
        print(f"FUNCTIONS: {check}")
    except Exception as e:
        print(f"GOTO ERROR: {e}")
    print(f"ERRORS ({len(errors)}):")
    for e in errors:
        print(f"  {e}")
    print(f"CONSOLES ({len(consoles)}):")
    for c in consoles[:10]:
        print(f"  {c}")
    browser.close()

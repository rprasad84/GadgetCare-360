"""Sends one test message to your n8n webhook and prints exactly what n8n answers.
Run from the project folder:   .venv\Scripts\python test_email.py
It never prints your secret, only its length and the first/last character."""
import requests
from backend import config

url, sec = config.N8N_WEBHOOK_URL, config.N8N_WEBHOOK_SECRET
print("URL    :", url or "(missing)")
print("Secret :", f"{len(sec)} characters, starts '{sec[:1]}' ends '{sec[-1:]}'" if sec else "(missing)")
if not url or not sec:
    raise SystemExit("Fix .env first.")
if sec != sec.strip() or '"' in sec or "'" in sec:
    print("WARNING: secret has spaces or quote marks - remove them in .env")
r = requests.post(url, json={"subject": "[TEST] Support ticket from test_email.py", "body": "This is a test message from your E-Commerce Support Agent."},
                  headers={"X-Webhook-Secret": sec}, timeout=30)
print("HTTP   :", r.status_code)
print("Reply  :", r.text[:300])
print("OK - check Gmail" if r.ok else "FAILED - 403 means the n8n credential value differs from .env")

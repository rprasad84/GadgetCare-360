"""Chat screen - same look and feel as the ZANA chatbot (maroon and gold chat panel)."""
import html
import re
import time
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components

from avatar import avatar_html

API = "http://127.0.0.1:8000"
BOT_NAME = "GadgetCare 360"

st.set_page_config(page_title="GadgetCare 360", page_icon="💬", layout="centered", initial_sidebar_state="collapsed")
st.markdown(f"<style>{(Path(__file__).parent / 'theme.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

import os
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent / ".env", encoding="utf-8-sig")
SHOW_TRACE = os.getenv("SHOW_TRACE", "false").strip().lower() in ("1", "true", "yes")  # developer-only debug view
LANGS = {"English": "English", "தமிழ் (Tamil)": "Tamil", "हिन्दी (Hindi)": "Hindi", "తెలుగు (Telugu)": "Telugu",
         "ಕನ್ನಡ (Kannada)": "Kannada", "മലയാളം (Malayalam)": "Malayalam"}
QUICK_REPLIES = [("📦 Where is my order?", "Where is my order?"), ("↩️ Return policy", "What is your return policy?"),
                 ("🎧 Show me earbuds", "Show me earbuds"), ("🛒 What is in my cart?", "What is in my cart?")]


# ---------- small helpers ----------
def when(ts):
    if not ts:
        return ""
    return "Just now" if time.time() - ts < 60 else time.strftime("%I:%M %p", time.localtime(ts)).lower()


def fmt(text):
    safe = html.escape(text)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"(?m)^\s*[-*]\s+", "&bull; ", safe)
    return safe.replace("\n", "<br>")


def user_html(m):
    return ("<div class='zc-user-wrap'>"
            f"<div class='zc-user-meta'>{when(m.get('ts'))}<b>&#10003;&#10003;</b></div>"
            f"<div class='zc-user-line'><div class='zc-reply'>&#8630;</div><div class='zc-user-bubble'>{fmt(m['content'])}</div></div></div>")


def bot_html(m, state="smiling"):
    css = "zc-bot-bubble zc-error" if m.get("is_error") else "zc-bot-bubble"
    stamp = f" &bull; {when(m.get('ts'))}" if m.get("ts") else ""
    return (f"<div class='zc-bot-meta'>{html.escape(BOT_NAME)}{stamp}</div>"
            f"<div class='zc-bot-row'>{avatar_html(state, 30)}<div class='{css}'>{fmt(m['content'])}</div></div>")


def typing_html():
    return (f"<div class='zc-bot-meta'>{html.escape(BOT_NAME)}</div>"
            f"<div class='zc-bot-row'>{avatar_html('smiling', 30)}<div class='zc-typing'><span></span><span></span><span></span></div></div>")


def header():
    st.markdown(f"<div class='zc-header'>{avatar_html('smiling', 52)}<div><div class='zc-title'>{html.escape(BOT_NAME)}</div>"
                "<div class='zc-status'>Orders &bull; Products &bull; Cart &bull; Policies</div></div></div>", unsafe_allow_html=True)


# ---------- backend ----------
header()
try:
    users = requests.get(f"{API}/users", timeout=10).json()
except requests.RequestException:
    st.error("The backend is not running. Start the project with run.bat and wait a few seconds, then refresh.")
    st.stop()

ss = st.session_state
ss.setdefault("chats", {})
ss.setdefault("pending", None)
ss.setdefault("file_key", 0)
names = {u["user_id"]: u["name"] for u in users}

left, right = st.columns([3, 2])
with left:
    uid = st.selectbox("Test user", list(names), format_func=lambda i: f"{i} - {names[i]}", key="uid", label_visibility="collapsed")
with right:
    st.selectbox("Language", list(LANGS), index=0, key="lang", label_visibility="collapsed")  # English is the default
state = requests.get(f"{API}/state/{uid}", timeout=10).json()

if uid not in ss.chats:
    first = names[uid].split()[0]
    welcome = {"role": "assistant", "content": f"Hi {first}! I can track your orders, find products, add items to your cart and answer "
               "questions about our policies. What do you need?", "ts": time.time()}
    ss.chats[uid] = [welcome] + [{"role": "user" if h["role"] == "customer" else "assistant", "content": h["content"]} for h in state["history"]]
chat = ss.chats[uid]


def submit(text):
    ss.scroll_down = True
    chat.append({"role": "user", "content": text, "ts": time.time()})
    proof = ss.get(f"proof_{uid}_{ss.file_key}")
    ss.pending = {"uid": uid, "text": text, "language": LANGS[ss.get("lang", "English")], "file": (proof.name, proof.getvalue()) if proof else None}


def clear_screen():
    ss.chats[uid] = chat[:1]


# ---------- tray: proof upload, cart and tickets ----------
with st.expander(f"📎 Attach proof  ·  🛍️ Cart ({sum(c['qty'] for c in state['cart'])})  ·  🎫 Tickets ({len(state['tickets'])})"):
    st.markdown("<span class='zc-tray'></span>", unsafe_allow_html=True)
    st.file_uploader("Attach proof (PNG, JPG or PDF, max 5 MB)", type=["png", "jpg", "jpeg", "pdf"], key=f"proof_{uid}_{ss.file_key}")
    st.markdown("**Cart**")
    for c in state["cart"]:
        st.write(f"{c['qty']} × {c['name']} — ₹{c['amount']:,}")
    if not state["cart"]:
        st.caption("Empty")
    st.markdown("**Tickets**")
    for t in state["tickets"]:
        st.write(f"TKT-{t['id']} · {t['priority']} · {t['issue_key']}")
        st.caption(f"Email: {t['email_status']}")
    if not state["tickets"]:
        st.caption("None")

st.markdown("<div class='zc-day'><span>Today</span></div>", unsafe_allow_html=True)

# ---------- conversation ----------
for m in chat:
    if m["role"] == "user":
        st.markdown(user_html(m), unsafe_allow_html=True)
        continue
    st.markdown(bot_html(m, m.get("avatar", "smiling")), unsafe_allow_html=True)
    if SHOW_TRACE and m.get("trace"):
        with st.expander("🔍 Agent trace"):
            lines = [html.escape(x) for x in m["trace"]] + [f"📄 {html.escape(x)}" for x in m.get("sources", [])]
            st.markdown("<div class='zc-trace-line'>" + "<br>".join(lines) + "</div>", unsafe_allow_html=True)

slot = st.empty()  # typing dots appear here
if not any(m["role"] == "user" for m in chat) and not ss.pending:
    for i, (label, text) in enumerate(QUICK_REPLIES):
        st.button(label, key=f"quick_{uid}_{i}", on_click=submit, args=(text,))
elif not ss.pending:
    st.button("Clear screen", key="clear", on_click=clear_screen)

st.markdown("<div class='zc-spacer'></div>", unsafe_allow_html=True)

# ---------- input bar ----------
with st.form("ask_form", clear_on_submit=True):
    box, send = st.columns([6, 1])
    typed = box.text_input("message", key="msg", label_visibility="collapsed", max_chars=1000,
                           placeholder="Type your message...")
    sent = send.form_submit_button("➤")
    st.markdown("<div class='zc-foot'>🔒 Demo store with sample data</div>", unsafe_allow_html=True)
if sent and typed.strip() and not ss.pending:
    submit(typed.strip())
    st.rerun()

if ss.pending:
    p = ss.pending
    slot.markdown(typing_html(), unsafe_allow_html=True)
    files = {"file": p["file"]} if p["file"] else None
    try:
        res = requests.post(f"{API}/chat", data={"user_id": p["uid"], "message": p["text"], "language": p["language"]}, files=files, timeout=180).json()
    except requests.RequestException:
        res = {"reply": "The backend did not answer. Please try again.", "trace": ["Error: backend did not answer"], "sources": []}
    rejected = any("guardrail: rejected" in t for t in res["trace"])
    failed = any(t.startswith("Error") for t in res["trace"])
    ss.chats[p["uid"]].append({"role": "assistant", "content": res["reply"], "ts": time.time(), "trace": res["trace"],
                               "sources": res["sources"], "is_error": failed,
                               "avatar": "error" if failed else "confused" if rejected else "smiling"})
    if p["file"] and not (rejected or failed):
        ss.file_key += 1
    ss.pending = None
    ss.scroll_down = True
    st.rerun()

# scroll to the newest message only after the customer sends something; on first load the top (user name) stays visible
if ss.pop("scroll_down", False):
    components.html("<script>const d=window.parent.document;const m=d.querySelector('[data-testid=\"stMain\"]')||d.querySelector('section.main');"
                    "if(m){m.scrollTo({top:m.scrollHeight});}</script>", height=0)

"""FastAPI backend. Runs only on your own PC (127.0.0.1)."""
import asyncio, secrets, uuid
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from . import agents, config, guardrails, rag, store

app = FastAPI(title="E-Commerce Support Agent")
store.init()
store.export_excel()
_user_locks = {}


def need_user(user_id):
    if user_id not in store.USERS:
        raise HTTPException(404, "Unknown user")


@app.get("/users")
def users():
    return list(store.USERS.values())


@app.get("/state/{user_id}")
def state(user_id: str):
    need_user(user_id)
    return {"cart": store.cart(user_id), "tickets": store.tickets(user_id), "history": store.history(user_id, 30)}


@app.post("/chat")
async def chat(user_id: str = Form(...), message: str = Form(...), language: str = Form("English"),
               file: Optional[UploadFile] = File(None)):
    need_user(user_id)
    if language not in config.LANGUAGES.values():
        language = "English"
    ok, text = guardrails.check_message(user_id, message)
    if not ok:
        store.log_error(user_id, "rejected message", text)
        return {"reply": await asyncio.to_thread(agents.translate, text, language), "trace": ["Input guardrail: rejected"], "sources": []}
    attachment = None
    if file is not None:
        data = await file.read(config.MAX_FILE_BYTES + 1)
        ok, info = guardrails.check_file(file.filename or "", data)
        if not ok:
            store.log_error(user_id, "rejected file", info)
            return {"reply": await asyncio.to_thread(agents.translate, info, language), "trace": ["File guardrail: rejected"], "sources": []}
        folder = config.DATA / "uploads"
        folder.mkdir(exist_ok=True)
        path = folder / f"{user_id}_{uuid.uuid4().hex[:8]}.{info}"
        path.write_bytes(data)
        attachment = str(path)
    async with _user_locks.setdefault(user_id, asyncio.Lock()):
        try:
            return await agents.handle(user_id, text, attachment, language)
        except Exception as e:  # show a friendly message, keep the detail in the log
            store.log_error(user_id, "agent error", f"{type(e).__name__}: {e}")
            return {"reply": "Sorry, something went wrong. Please try again.",
                    "trace": [f"Error: {type(e).__name__} (see data/escalations_log.xlsx, Errors sheet)"], "sources": []}


def need_admin(password):
    if not config.ADMIN_PASSWORD or not secrets.compare_digest(password.encode(), config.ADMIN_PASSWORD.encode()):
        raise HTTPException(401, "Wrong password, or ADMIN_PASSWORD is empty in .env")


@app.post("/admin/reset-data")
def reset_data(confirm: str = Form(""), x_admin_password: str = Header("")):
    need_admin(x_admin_password)
    if confirm != "DELETE":
        raise HTTPException(400, "Type DELETE to confirm")
    return store.reset_customer_data()


@app.post("/admin/upload")
def upload(file: UploadFile = File(...), x_admin_password: str = Header("")):
    if not config.ADMIN_PASSWORD or not secrets.compare_digest(x_admin_password.encode(), config.ADMIN_PASSWORD.encode()):
        raise HTTPException(401, "Wrong password, or ADMIN_PASSWORD is empty in .env")
    name = Path(file.filename or "").name
    if Path(name).suffix.lower() not in (".pdf", ".md", ".txt"):
        raise HTTPException(400, "Only PDF, MD or TXT")
    data = file.file.read(config.MAX_FILE_BYTES + 1)
    if len(data) > config.MAX_FILE_BYTES:
        raise HTTPException(400, "File larger than 5 MB")
    (rag.POLICY_DIR / name).write_bytes(data)
    try:
        return {"saved": name, "chunks": rag.build()}
    except Exception as e:
        raise HTTPException(500, f"Saved, but indexing failed: {type(e).__name__}")

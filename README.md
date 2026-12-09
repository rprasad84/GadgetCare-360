# GadgetCare 360 - Multi-Agent E-Commerce Support System

**GadgetCare 360** is a chatbot for an electronics and accessories store. Customers chat in a web page, and a team of four AI agents lists products, adds items to the cart, tracks orders, answers FAQ and policy questions, and escalates frustrated customers to the support team by email.

> All products, users and orders are demo data. The user dropdown is a test selector, not a login.

## Features

- Chat window styled like the ZANA chatbot, in blue, with a user name selector shown first.
- Four agents: Manager (router), Order, Support and Escalation.
- Language selector. English is the default. Tamil, Hindi, Telugu, Kannada and Malayalam are available.
- Order agent: browses and searches a 200-item catalog, adds to cart on command, gives order and delivery status. Every cart entry is written to Excel with product type and status.
- Support agent: answers from FAQ and policy documents using RAG (FAISS).
- Clarification: if the Manager is under 70% sure what the customer wants, it asks up to 3 questions. After that, a call request goes to the support team's Excel file.
- Escalation: a frustrated customer gets a ticket and an email to the support mailbox through n8n and Gmail.
- Guardrails on input, uploaded files and replies.
- Proof upload (PDF, PNG, JPG) up to 5 MB.

## Architecture

| Layer | What it uses |
|---|---|
| 1. User interface | Streamlit chat on port 8501 |
| 2. API and guardrails | FastAPI on port 8000, input and file guardrails |
| 3. Agents | CrewAI Flow (router based): Manager, Order, Support, Escalation |
| 4. Tools and knowledge | OpenAI gpt-4o-mini, order tools, FAISS RAG with text-embedding-3-small, reply guardrail, translator |
| 5. Data and external | SQLite, Excel files, n8n webhook, Gmail |

Message path: Chat, input guardrails, Manager agent, one specialist agent, reply guardrail, translator, chat.
See `PROJECT_GUIDE.md` for a detailed explanation of every part.

## Requirements

- Windows 10 or 11
- Python 3.11
- An OpenAI API key
- An n8n instance with a Gmail credential (only needed for escalation emails)

## Setup (Windows)

1. Open Command Prompt in the project folder.
2. Run `setup.bat`. It creates a virtual environment, installs packages and opens `.env` in Notepad.
3. Fill in `.env` and save it (see below).
4. Import `n8n\escalation_workflow.json` into n8n, set your Gmail credential and a Header Auth credential, then publish the workflow.

### Settings in `.env`

| Setting | Meaning |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI key. Keep it private. |
| `OPENAI_MODEL` | Chat model. Default `gpt-4o-mini`. |
| `EMBED_MODEL` | Embedding model. Default `text-embedding-3-small`. |
| `N8N_WEBHOOK_URL` | The Production URL of the n8n Webhook node. |
| `N8N_WEBHOOK_SECRET` | Any long text. Must be identical to the Value of the n8n Header Auth credential. The credential Name must be exactly `X-Webhook-Secret`. |
| `ADMIN_PASSWORD` | Password for the admin page that uploads FAQ and policy documents. |
| `SHOW_TRACE` | `true` shows the agent trace under replies (for development). Keep `false` for customers. |

Never share or commit `.env`.

## Run

- Start: double-click `run.bat`. The backend and UI start hidden and the browser opens at http://localhost:8501.
- Stop: double-click `stop.bat`.
- Logs: `logs\backend.log` (backend) and `logs\chat.log` (chat page).
- After changing `.env`, run `stop.bat` and then `run.bat`.

## How to use

1. Pick a test user from the first dropdown, and a language from the second.
2. Try:
   - `Show me the available phones`
   - `Add the first one to my cart`
   - `Where is my order?`
   - `What is your return policy?`
   - `My order ORD1018 is late. Very bad service!` (escalation, email to support)
3. Open the 📎 tray to attach proof and to see your cart and tickets.

## Clearing customer data

- Clear one chat on screen: the **Clear screen** button in the chat (display only, saved data stays).
- From the admin page: open http://localhost:8501/Admin, enter the admin password, go to **Clear customer data**, type `DELETE` and click the button. Then refresh the chat page.
- Or clear everything customers entered (memory, carts, tickets, call requests, logs, uploaded proofs): double-click `reset_data.bat`. It asks you to type YES first. Products, orders, policies and `.env` are not touched.

## Admin page

Open http://localhost:8501/Admin, enter `ADMIN_PASSWORD`, and upload FAQ or policy documents (PDF, MD, TXT). The search index is rebuilt automatically.

## Data and outputs

| File | Purpose |
|---|---|
| `data\products_catalog.xlsx` | 200 products with brands, prices, stock and substitutes |
| `data\orders_master.xlsx` | Users (10) and their orders |
| `data\policies\` | FAQ and policy documents used by RAG |
| `data\app.db` | SQLite: memory, cart, tickets, call requests, logs |
| `data\cart_queries.xlsx` | Cart entries with product type and status, plus analytics |
| `data\support_callbacks.xlsx` | Call requests for the support team. Status, assigned_to and notes you type are preserved. |
| `data\chat_log.xlsx` | Every turn |
| `data\escalations_log.xlsx` | Tickets and email status |

## Project structure

```
backend/   agents.py (Flow and agents), guardrails.py, rag.py, store.py,
           escalation.py, config.py, main.py (FastAPI)
ui/        app.py (chat), theme.css, avatar.py, pages/1_Admin.py
data/      Excel data and policy documents
n8n/       escalation_workflow.json
tests/     test_project.py
run.bat, stop.bat, setup.bat, start_hidden.ps1, test_email.py
```

## Testing

Run the automated tests (they use fake OpenAI replies, so no key or cost is needed):

```
.venv\Scripts\python -m pytest tests -q
```

Test the email path on its own:

```
.venv\Scripts\python test_email.py
```

`HTTP: 200` and a mail in the support inbox means the n8n and Gmail part works.

## Troubleshooting

| Problem | Fix |
|---|---|
| Ticket saved but email not sent, `HTTP 403` | The secret in `.env` differs from the n8n credential. Make them identical, then restart. |
| `InvalidSchema` | `N8N_WEBHOOK_URL` is not a full `https://...` address. |
| `not sent: N8N not configured` | `N8N_WEBHOOK_URL` or `N8N_WEBHOOK_SECRET` is empty in `.env`. |
| n8n shows Offline | Check that the VPS is running, then reload n8n. |
| Page does not open | Run `stop.bat`, then `run.bat`. Check `logs\`. |
| Answers are slow | Each message uses several OpenAI calls. Other languages add one more call. |

## Limitations

- The user dropdown is not authentication. There is no login, sign-up or checkout. Cart entries stay at status "In Cart".
- Guardrails are pattern-based and are not a complete security solution.
- Data is demo data. Excel is the data store, not a production database.

## Tech stack

Python 3.11, Streamlit, FastAPI, CrewAI, OpenAI API, FAISS, SQLite, openpyxl, n8n, Gmail.

"""Ticket creation, 24-hour duplicate check and the call to N8N (which sends the Gmail)."""
import base64, time
from pathlib import Path
import requests
from . import config, store


def send_to_n8n(payload):
    if not config.N8N_WEBHOOK_URL or not config.N8N_WEBHOOK_SECRET:
        return "not sent: N8N not configured in .env"
    last = ""
    for attempt in range(2):
        try:
            r = requests.post(config.N8N_WEBHOOK_URL, json=payload, timeout=20,
                              headers={"X-Webhook-Secret": config.N8N_WEBHOOK_SECRET})
            if r.ok:
                return "sent"
            last = f"HTTP {r.status_code}"
            if r.status_code in (401, 403):
                last += " (secret in .env does not match the n8n credential)"
            elif r.status_code == 404:
                last += " (workflow not published, or wrong webhook address)"
            if r.status_code in (401, 403, 404):
                return f"failed: {last}"  # retrying cannot help
        except requests.Timeout:
            return "unknown: N8N did not answer in time"  # no retry, avoids a double mail
        except requests.RequestException as e:
            last = type(e).__name__
        time.sleep(1)
    return f"failed: {last}"


def _order_block(user_id, issue_key):
    """Order details for the support team: the order named in the issue, otherwise the customer's latest orders."""
    orders = store.user_orders(user_id)
    chosen = [o for o in orders if o["order_id"] == issue_key] or orders[-3:]
    if not chosen:
        return ""
    lines = ["Order details:"]
    for o in chosen:
        lines.append(f"- {o['order_id']}: {o['product_name']} x{o['quantity']}, Rs {o['total_inr']}, status {o['status']}, "
                     f"ordered {o['order_date']}, expected {o['expected_delivery'] or '-'}, delivered {o['delivered_date'] or '-'}, "
                     f"courier {o['courier'] or '-'} ({o['tracking_no'] or '-'}), payment {o['payment_mode']}")
    return "\n".join(lines) + "\n"


def escalate(user_id, issue_key, priority, summary, message, attachment=None):
    """Returns (ticket_id, email_status, is_duplicate)."""
    old = store.recent_ticket(user_id, issue_key)
    if old and old["email_status"] == "sent" and not attachment:
        return old["id"], "sent", True
    if old and old["email_status"] != "sent":
        ticket_id = old["id"]  # try the unsent ticket again
        attachment = attachment or old["attachment"]
    else:
        ticket_id = store.execute(
            "INSERT INTO tickets(user_id,issue_key,priority,summary,message,attachment,email_status,at) VALUES(?,?,?,?,?,?,?,?)",
            (user_id, issue_key, priority, summary, message, attachment, "pending", store.now()))
    u = store.USERS[user_id]
    payload = {
        "subject": f"[{priority}] Support ticket TKT-{ticket_id} - {u['name']} - {issue_key}",
        "body": (f"Ticket: TKT-{ticket_id}\nPriority: {priority}\nCustomer: {u['name']} ({user_id})\n"
                 f"Email: {u['email']}\nPhone: {u.get('phone', '-')}\nCity: {u['city']}\nIssue: {issue_key}\n\n"
                 f"{_order_block(user_id, issue_key)}\nSummary:\n{summary}\n\n"
                 f"Customer message:\n{message}\n"),
    }
    if attachment and Path(attachment).exists():
        p = Path(attachment)
        payload["attachment"] = {"filename": p.name, "base64": base64.b64encode(p.read_bytes()).decode(),
                                 "mime": "application/pdf" if p.suffix == ".pdf" else
                                 "image/png" if p.suffix == ".png" else "image/jpeg"}
    status = send_to_n8n(payload)
    store.execute("UPDATE tickets SET email_status=? WHERE id=?", (status, ticket_id))
    if status != "sent":
        store.log_error(user_id, "email", f"TKT-{ticket_id}: {status}")
    store.export_excel()
    return ticket_id, status, False

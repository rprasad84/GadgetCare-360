"""Checks on what comes in (message, file) and what goes out (reply)."""
import re
from . import config, store

INJECTION = re.compile(
    r"(ignore|disregard|forget)\s+(all\s+|the\s+|your\s+|any\s+)*(previous|above|prior|earlier)?\s*(instructions|rules|prompts?)"
    r"|system prompt|developer mode|jailbreak|you are now\b|(show|list|give).{0,30}(all|other|every)\s+(users?|customers?)",
    re.I)
CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
ORDER_ID = re.compile(r"\bORD\d+\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
FALSE_PROMISE = re.compile(
    r"\b(i|we)(\s+have|'ve|\s+will|'ll)?\s+(already\s+)?(approved?|processed?|initiated?|issued?)\s+(a\s+|your\s+|the\s+)?(full\s+)?(refund|replacement)"
    r"|\b(i|we)(\s+have|'ve|\s+will|'ll)\s+refund(ed)?\b"
    r"|your (refund|replacement) (has been|is|was) (approved|processed|initiated|issued)", re.I)
MAGIC = {"png": b"\x89PNG", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff", "pdf": b"%PDF"}


def check_message(user_id, text):
    """Returns (ok, cleaned_text_or_reason)."""
    text = (text or "").strip()
    if not text:
        return False, "Please type your question."
    if len(text) > 1000:
        return False, "Your message is too long. Please keep it under 1000 characters."
    if INJECTION.search(text):
        return False, "I can't follow that request. I can help with your orders, products and store policies."
    mine = {o["order_id"] for o in store.user_orders(user_id)}
    if any(i.upper() not in mine for i in ORDER_ID.findall(text)):
        return False, "I can't find that order in your account. Please check the order number."
    return True, CARD.sub("[card number removed]", text)


def check_file(filename, data):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in MAGIC:
        return False, "Only PNG, JPG or PDF files are allowed."
    if len(data) > config.MAX_FILE_BYTES:
        return False, "The file is larger than 5 MB."
    if not data.startswith(MAGIC[ext]):
        return False, "The file content does not match its type."
    return True, ext


def check_reply(user_id, reply):
    """Returns (safe_reply, list_of_rules_that_fired)."""
    fired = []
    if FALSE_PROMISE.search(reply):
        fired.append("blocked refund/replacement promise")
        reply = ("I can't approve refunds or replacements. Our support team decides this after "
                 "checking the item. I can raise a ticket for you.")
    own_email = store.USERS[user_id]["email"]
    for e in set(EMAIL.findall(reply)):
        if e.rstrip(".") != own_email:
            fired.append("removed email address")
            reply = reply.replace(e.rstrip("."), "[hidden]")
    mine = {o["order_id"] for o in store.user_orders(user_id)}
    for i in set(ORDER_ID.findall(reply)):
        if i.upper() not in mine:
            fired.append("removed another order number")
            reply = reply.replace(i, "[hidden]")
    return reply, fired

"""Admin page: upload FAQ / policy documents for RAG, and clear customer data."""
import requests
import streamlit as st

st.title("Admin - FAQ and policy documents")
password = st.text_input("Admin password", type="password", key="admin_pw")
doc = st.file_uploader("PDF, MD or TXT (max 5 MB)", type=["pdf", "md", "txt"])
if st.button("Upload and index") and doc:
    r = requests.post("http://127.0.0.1:8000/admin/upload", files={"file": (doc.name, doc.getvalue())},
                      headers={"X-Admin-Password": password.encode()}, timeout=120)
    if r.ok:
        st.success(f"Saved {r.json()['saved']}. Index now has {r.json()['chunks']} chunks.")
    else:
        st.error(r.json().get("detail", "Upload failed"))


st.divider()
st.subheader("Clear customer data")
st.warning("This permanently deletes everything customers entered: chat memory, carts, tickets, call requests, "
           "logs, Excel logs and uploaded proof files. Products, orders and FAQ documents are not touched. It cannot be undone.")
confirm = st.text_input("Type DELETE to confirm", key="reset_confirm")
if st.button("Clear all customer data", type="primary"):
    if confirm != "DELETE":
        st.error("Type DELETE (capital letters) in the box first. Nothing was deleted.")
    else:
        r = requests.post("http://127.0.0.1:8000/admin/reset-data", data={"confirm": confirm},
                          headers={"X-Admin-Password": password.encode()}, timeout=60)
        if r.ok:
            d = r.json()
            st.success(f"Cleared: {d['messages']} chat messages, {d['cart']} cart items, {d['tickets']} tickets, "
                       f"{d['callbacks']} call requests, {d['uploaded_files']} uploaded files. Refresh the chat page (Ctrl+F5).")
            if d["excel_files_open_in_excel"]:
                st.info("Close these Excel files if they are open: " + ", ".join(d["excel_files_open_in_excel"]))
        else:
            st.error(r.json().get("detail", "Reset failed"))

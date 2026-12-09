"""RAG: split policy documents, embed them, search with FAISS."""
import re, threading
import faiss
import numpy as np
from pypdf import PdfReader
from . import config

POLICY_DIR = config.DATA / "policies"
MIN_SCORE = 0.25
_lock = threading.Lock()
_index, _chunks = None, []


def embed(texts):
    from openai import OpenAI
    res = OpenAI().embeddings.create(model=config.EMBED_MODEL, input=texts)
    v = np.array([d.embedding for d in res.data], dtype="float32")
    faiss.normalize_L2(v)
    return v


def read_file(path):
    if path.suffix.lower() == ".pdf":
        return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def split(text, source, size=900):
    chunks = []
    for part in re.split(r"\n(?=#{1,3} )", text):
        part = part.strip()
        if len(part) < 20:
            continue
        title = part.splitlines()[0].lstrip("# ")[:60]
        for i in range(0, len(part), size - 150):
            chunks.append({"source": source, "section": title, "text": part[i:i + size]})
    return chunks


def build():
    global _index, _chunks
    with _lock:
        chunks = []
        for f in sorted(POLICY_DIR.glob("*")):
            if f.suffix.lower() in (".md", ".txt", ".pdf"):
                chunks += split(read_file(f), f.name)
        if not chunks:
            _index, _chunks = None, []
            return 0
        vectors = []
        for i in range(0, len(chunks), 100):
            vectors.append(embed([c["text"] for c in chunks[i:i + 100]]))
        v = np.vstack(vectors)
        index = faiss.IndexFlatIP(v.shape[1])
        index.add(v)
        _index, _chunks = index, chunks
        return len(chunks)


def search(question, k=4):
    if _index is None:
        build()
    if _index is None:
        return []
    scores, ids = _index.search(embed([question]), k)
    return [_chunks[i] for s, i in zip(scores[0], ids[0]) if i >= 0 and s >= MIN_SCORE]

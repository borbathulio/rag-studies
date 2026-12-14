"""Study assistant: ask questions about your PDFs and Markdown notes and get answers that cite the exact page.

Usage: python rag.py handout.pdf notes.md ...
"""
import math
import re
import sys
from collections import Counter
from pathlib import Path

import anthropic
from pypdf import PdfReader

MODEL = "claude-opus-5-5"
TOP_K = 8

SYSTEM = """You are a study assistant. Answer using only the provided documents, in the same language as the question.
If the answer is not in them, say you could not find it in the materials. Be direct. Use plain text, no Markdown."""


def load(path: str) -> list[dict]:
    """Splits a file into chunks: one per PDF page, one per Markdown section."""
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        return [
            {"label": f"{p.name}, p. {i}", "file": p.name, "page": i, "text": page.extract_text() or ""}
            for i, page in enumerate(PdfReader(p).pages, start=1)
        ]
    sections = re.split(r"(?m)^(?=#{1,6} )", p.read_text(encoding="utf-8"))
    return [
        {"label": f"{p.name}, section \"{s.splitlines()[0].lstrip('# ').strip()}\"", "file": p.name, "page": None, "text": s}
        for s in sections if s.strip()
    ]


def tokens(text: str) -> list[str]:
    return re.findall(r"\w{3,}", text.lower())


def retrieve(chunks: list[dict], question: str, k: int = TOP_K) -> list[dict]:
    """BM25 ranking over the chunks."""
    # shortcut: keyword search misses synonyms; switch to embeddings if answers often come back "not found"
    docs = [Counter(tokens(c["text"])) for c in chunks]
    avg = sum(sum(d.values()) for d in docs) / max(len(docs), 1)
    df = Counter(t for d in docs for t in d)
    n = len(docs)

    def score(d: Counter) -> float:
        length = sum(d.values())
        total = 0.0
        for t in set(tokens(question)):
            if t in d:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                total += idf * d[t] * 2.2 / (d[t] + 1.2 * (0.25 + 0.75 * length / avg))
        return total

    ranked = sorted(zip(chunks, docs), key=lambda cd: score(cd[1]), reverse=True)
    return [c for c, d in ranked[:k] if score(d) > 0]


def ask(client: anthropic.Anthropic, chunks: list[dict], question: str) -> dict:
    """Returns {"answer": text with [n] markers, "sources": [{"label", "file", "page"}]}."""
    hits = retrieve(chunks, question)
    if not hits:
        return {"answer": "I could not find anything about this in your materials.", "sources": []}

    content = [
        {
            "type": "document",
            "source": {"type": "text", "media_type": "text/plain", "data": c["text"]},
            "title": c["label"],
            "citations": {"enabled": True},
        }
        for c in hits
    ]
    content.append({"type": "text", "text": question})

    msg = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
    )
    if msg.stop_reason == "refusal":
        return {"answer": "The model declined to answer.", "sources": []}

    answer, sources = "", []
    for block in msg.content:
        if block.type != "text":
            continue
        answer += block.text
        for cit in block.citations or []:
            hit = hits[cit.document_index]
            source = {k: hit[k] for k in ("label", "file", "page")}
            if source not in sources:
                sources.append(source)
            answer += f" [{sources.index(source) + 1}]"
    return {"answer": answer, "sources": sources}


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    chunks = [c for path in sys.argv[1:] for c in load(path)]
    print(f"{len(chunks)} chunks loaded. Ask a question (Ctrl+D to quit).")
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    while True:
        try:
            question = input("\n> ").strip()
        except EOFError:
            break
        if question:
            result = ask(client, chunks, question)
            print("\n" + result["answer"])
            for i, src in enumerate(result["sources"], 1):
                print(f"  [{i}] {src['label']}")


if __name__ == "__main__":
    main()

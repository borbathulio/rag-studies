"""Assistente de estudos: pergunte sobre suas apostilas (PDF/Markdown) e receba respostas com a página citada.

Uso: python rag.py apostila.pdf anotacoes.md ...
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

SYSTEM = """Você é um assistente de estudos. Responda em português usando apenas os documentos fornecidos.
Se a resposta não estiver neles, diga que não encontrou nos materiais. Seja direto."""


def load(path: str) -> list[dict]:
    """Splits a file into chunks: one per PDF page, one per Markdown section."""
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        return [
            {"label": f"{p.name}, p. {i}", "text": page.extract_text() or ""}
            for i, page in enumerate(PdfReader(p).pages, start=1)
        ]
    sections = re.split(r"(?m)^(?=#{1,6} )", p.read_text(encoding="utf-8"))
    return [
        {"label": f"{p.name}, seção \"{s.splitlines()[0].lstrip('# ').strip()}\"", "text": s}
        for s in sections if s.strip()
    ]


def tokens(text: str) -> list[str]:
    return re.findall(r"\w{3,}", text.lower())


def retrieve(chunks: list[dict], question: str, k: int = TOP_K) -> list[dict]:
    """BM25 ranking over the chunks."""
    # shortcut: keyword search misses synonyms; switch to embeddings if answers come back "não encontrei" too often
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


def ask(client: anthropic.Anthropic, chunks: list[dict], question: str) -> str:
    hits = retrieve(chunks, question)
    if not hits:
        return "Não encontrei nada sobre isso nos materiais."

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
        return "O modelo recusou responder."

    answer, sources = "", []
    for block in msg.content:
        if block.type != "text":
            continue
        answer += block.text
        for cit in block.citations or []:
            label = hits[cit.document_index]["label"]
            if label not in sources:
                sources.append(label)
            answer += f" [{sources.index(label) + 1}]"
    if sources:
        answer += "\n\nFontes:\n" + "\n".join(f"  [{i}] {s}" for i, s in enumerate(sources, 1))
    return answer


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    chunks = [c for path in sys.argv[1:] for c in load(path)]
    print(f"{len(chunks)} trechos carregados. Faça sua pergunta (Ctrl+D para sair).")
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    while True:
        try:
            question = input("\n> ").strip()
        except EOFError:
            break
        if question:
            print("\n" + ask(client, chunks, question))


if __name__ == "__main__":
    main()

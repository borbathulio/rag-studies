from rag import load, retrieve

CHUNKS = load("examples/biology.md")


def test_markdown_split_by_section():
    labels = [c["label"] for c in CHUNKS]
    assert 'biology.md, section "Mitochondria"' in labels
    assert 'biology.md, section "Ribosome"' in labels


def test_retrieve_ranks_relevant_section_first():
    top = retrieve(CHUNKS, "Which organelle performs protein synthesis?")
    assert top[0]["label"].endswith('"Ribosome"')


def test_retrieve_returns_nothing_for_unrelated_question():
    assert retrieve(CHUNKS, "football championship winner") == []


def test_ask_maps_citations_to_pages():
    from types import SimpleNamespace as NS
    from rag import ask

    cit = NS(document_index=0)
    msg = NS(stop_reason="end_turn", content=[NS(type="text", text="The ribosome.", citations=[cit])])
    client = NS(beta=NS(messages=NS(create=lambda **kw: msg)))
    out = ask(client, CHUNKS, "protein synthesis")
    assert out["answer"] == "The ribosome. [1]"
    assert out["sources"] == [{"label": 'biology.md, section "Ribosome"', "file": "biology.md", "page": None}]


def test_api_validates_uploads(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient
    import api

    monkeypatch.setattr(api, "ask", lambda client, chunks, q: {"answer": f"{len(chunks)} chunks", "sources": []})
    http = TestClient(api.app)

    ok = http.post("/api/ask", data={"question": "ribosome"},
                   files=[("files", ("biology.md", open("examples/biology.md", "rb")))])
    assert ok.status_code == 200 and ok.json()["answer"] == "4 chunks"

    bad = http.post("/api/ask", data={"question": "x"}, files=[("files", ("../evil.exe", b"x"))])
    assert bad.status_code == 400

    assert http.post("/api/ask", data={"question": "x"}).status_code == 400


def test_api_daily_limit(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    from fastapi.testclient import TestClient
    import api

    monkeypatch.setattr(api, "ask", lambda client, chunks, q: {"answer": "ok", "sources": []})
    monkeypatch.setattr(api, "DAILY_LIMIT", 1)
    monkeypatch.setitem(api.usage, "count", 0)
    http = TestClient(api.app)

    def post():
        return http.post("/api/ask", data={"question": "ribosome"},
                         files=[("files", ("biology.md", open("examples/biology.md", "rb")))])

    assert post().status_code == 200
    assert post().status_code == 429

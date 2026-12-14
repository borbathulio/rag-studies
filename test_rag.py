from rag import load, retrieve

CHUNKS = load("exemplos/biologia.md")


def test_markdown_split_by_section():
    labels = [c["label"] for c in CHUNKS]
    assert 'biologia.md, seção "Mitocôndria"' in labels
    assert 'biologia.md, seção "Ribossomo"' in labels


def test_retrieve_ranks_relevant_section_first():
    top = retrieve(CHUNKS, "Qual organela faz a síntese de proteínas?")
    assert top[0]["label"].endswith('"Ribossomo"')


def test_retrieve_returns_nothing_for_unrelated_question():
    assert retrieve(CHUNKS, "quem ganhou a copa xyz") == []


def test_ask_maps_citations_to_pages():
    from types import SimpleNamespace as NS
    from rag import ask

    cit = NS(document_index=0)
    msg = NS(stop_reason="end_turn", content=[NS(type="text", text="O ribossomo.", citations=[cit])])
    client = NS(beta=NS(messages=NS(create=lambda **kw: msg)))
    out = ask(client, CHUNKS, "síntese de proteínas")
    assert 'O ribossomo. [1]' in out
    assert '[1] biologia.md, seção "Ribossomo"' in out

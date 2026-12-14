# 📚 Assistente de Estudos com RAG

Faça perguntas sobre suas apostilas em **PDF** ou anotações em **Markdown** e receba a resposta com a **página exata** onde a informação foi encontrada.

```
> Qual organela faz a síntese de proteínas?

O ribossomo realiza a síntese de proteínas, traduzindo o RNA mensageiro em cadeias de aminoácidos. [1]

Fontes:
  [1] biologia.md, seção "Ribossomo"
```

## Como funciona (RAG)

1. **Indexação**: cada página de PDF (ou seção de Markdown) vira um trecho.
2. **Recuperação**: os 8 trechos mais relevantes para a pergunta são escolhidos com BM25, um ranking por palavras-chave em Python puro, sem banco vetorial.
3. **Geração**: os trechos vão ao Claude como documentos com [Citations](https://platform.claude.com/docs/en/build-with-claude/citations) ativado. A API devolve, para cada frase, o documento de onde ela veio, e o programa o converte em "arquivo, p. N".

As citações vêm da API, não do texto gerado pelo modelo, por isso a página citada é sempre um dos trechos enviados.

## Uso

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # https://console.anthropic.com
python rag.py apostila.pdf exemplos/biologia.md
```

## Testes

```bash
pip install pytest && pytest
```

## Limitações

- A busca é por palavras-chave: sinônimos não são encontrados. O próximo passo seria trocar por embeddings.
- PDFs escaneados (imagem) não têm texto extraível; precisam de OCR antes.
- O índice é refeito a cada execução (rápido para algumas apostilas, lento para centenas).
- Interface de linha de comando; não há interface web.

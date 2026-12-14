# 📚 RAG Study Assistant

Upload your study materials (**PDF** or **Markdown**), ask questions, and get answers that cite the **exact page** they came from. Click a citation to open the original PDF at that page.

**Live demo:** _coming soon_

![Study Assistant screenshot](docs/screenshot.png)

**Stack:** Next.js 16 · React 19 · TypeScript · Tailwind CSS · Python · FastAPI · Claude API

## How it works

RAG (Retrieval-Augmented Generation) means the model answers from *your* documents instead of from memory:

1. **Chunking** – each PDF page (or Markdown section) becomes one chunk, keeping its file name and page number.
2. **Retrieval** – the 8 chunks most relevant to the question are ranked with [BM25](https://en.wikipedia.org/wiki/Okapi_BM25), implemented in ~20 lines of plain Python (no vector database).
3. **Generation** – the chunks are sent to Claude as documents with [Citations](https://platform.claude.com/docs/en/build-with-claude/citations) enabled. The API reports which document each sentence came from, which the app maps back to `file, page N`.

Because citations come from the API rather than from generated text, a cited page is always one that was actually retrieved: the model cannot invent a page number.

```
rag-studies/
├── rag.py          # chunking, BM25 retrieval, Claude call with citations (also a CLI)
├── api.py          # FastAPI endpoint used by the web app
├── test_rag.py
├── examples/       # sample notes
└── web/            # Next.js front-end
```

## Technical decisions

- **BM25 instead of embeddings.** Zero infrastructure and fully explainable ranking. The trade-off is that synonyms are missed; embeddings are the natural next step.
- **Stateless API.** Files are sent with each question, so the back-end stores nothing about the user and can run on serverless platforms. For very large PDFs, caching the parsed chunks would be the next step.
- **Next.js rewrites** forward `/api/*` to the Python service, so the browser talks to a single origin and no CORS configuration is needed.
- **Cost guard for the public demo.** `DAILY_LIMIT` caps how many questions the API answers per day, so a public link cannot run up an unbounded bill.
- **Light/dark theme** follows the OS by default, can be toggled, and is applied before first paint to avoid a flash of the wrong theme.
- **PDFs never leave the browser for display.** Citation links open a local `blob:` URL with `#page=N`, so there is no file storage on the server.

## Running locally

Requires Python 3.10+, Node 20+ and an Anthropic API key ([console.anthropic.com](https://console.anthropic.com)).

```bash
# 1. back-end
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...
uvicorn api:app --port 8000

# 2. front-end (in another terminal)
cd web
npm install
npm run dev
```

Open http://localhost:3000. Set `API_URL` if the back-end runs elsewhere.

There is also a command-line version:

```bash
python rag.py handout.pdf examples/biology.md
```

## Deployment

The front-end runs on **Vercel** and the API on **Render** (both have free tiers).

1. **API on Render** – [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/borbathulio/rag-studies)
   Uses `render.yaml`. Fill in `ANTHROPIC_API_KEY` when asked. `DAILY_LIMIT` defaults to 20 questions/day.
2. **Front-end on Vercel** – [![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2Fborbathulio%2Frag-studies&root-directory=web&env=API_URL)
   Root directory: `web`. Set `API_URL` to the Render URL (e.g. `https://rag-studies-api.onrender.com`).

Also set a monthly spend limit in the Anthropic Console as a second safety net. On Render's free tier the API sleeps when idle, so the first question after a pause can take about a minute.

## Tests

```bash
pip install pytest httpx
pytest
```

## Limitations

- Keyword retrieval misses synonyms (see technical decisions).
- Scanned PDFs have no extractable text and need OCR first.
- Answers are returned in one piece, without streaming.

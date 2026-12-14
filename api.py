"""HTTP API for the web front-end. Run: uvicorn api:app --reload"""
import os
import tempfile
from datetime import date
from pathlib import Path

import anthropic
from fastapi import FastAPI, Form, HTTPException, UploadFile

from rag import ask, load

MAX_BYTES = 20 * 1024 * 1024  # per file
ALLOWED = {".pdf", ".md"}
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "0"))  # questions per day across all visitors; 0 = unlimited

# shortcut: in-memory, per process, resets on restart; move to Redis if the demo runs on several instances
usage = {"day": date.today(), "count": 0}

app = FastAPI()
client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY


@app.post("/api/ask")
async def ask_endpoint(question: str = Form(..., max_length=2000), files: list[UploadFile] = []) -> dict:
    # shortcut: files are re-sent and re-parsed on every question (stateless); cache chunks if PDFs get large
    if not question.strip():
        raise HTTPException(400, "Empty question.")
    if not files:
        raise HTTPException(400, "Upload at least one file.")

    chunks = []
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            name = Path(f.filename or "").name  # drop any directory part sent by the client
            if Path(name).suffix.lower() not in ALLOWED:
                raise HTTPException(400, f"Unsupported file type: {name}. Use PDF or Markdown.")
            data = await f.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise HTTPException(413, f"{name} is larger than 20 MB.")
            path = Path(tmp) / name
            path.write_bytes(data)
            try:
                chunks += load(str(path))
            except Exception:
                raise HTTPException(400, f"Could not read {name}.")

    if DAILY_LIMIT:
        if usage["day"] != date.today():
            usage.update(day=date.today(), count=0)
        if usage["count"] >= DAILY_LIMIT:
            raise HTTPException(429, "This demo reached its daily question limit. Try again tomorrow, or run it locally.")
        usage["count"] += 1

    try:
        return ask(client, chunks, question)
    except anthropic.APIStatusError as e:
        raise HTTPException(502, f"Claude API error ({e.status_code}).")
    except anthropic.APIConnectionError:
        raise HTTPException(502, "Could not connect to the Claude API.")

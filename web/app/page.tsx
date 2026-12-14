"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";

type Source = { label: string; file: string; page: number | null };
type Turn = { question: string; answer: string; sources: Source[] };

export default function Home() {
  const [files, setFiles] = useState<File[]>([]);
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // One object URL per uploaded file, so a citation can open the original at the cited page.
  const urls = useMemo(() => new Map(files.map((f) => [f.name, URL.createObjectURL(f)])), [files]);
  useEffect(() => () => urls.forEach((u) => URL.revokeObjectURL(u)), [urls]);

  function addFiles(list: FileList | null) {
    if (!list) return;
    const incoming = Array.from(list);
    setFiles((prev) => [...prev.filter((f) => !incoming.some((n) => n.name === f.name)), ...incoming]);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const q = question.trim();
    if (!q || !files.length || loading) return;

    const body = new FormData();
    body.append("question", q);
    files.forEach((f) => body.append("files", f));

    setLoading(true);
    setError("");
    try {
      const res = await fetch("/api/ask", { method: "POST", body });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail ?? `Request failed (${res.status}).`);
      setTurns((t) => [...t, { question: q, ...data }]);
      setQuestion("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  function toggleTheme() {
    const dark = document.documentElement.classList.toggle("dark");
    localStorage.setItem("theme", dark ? "dark" : "light");
  }

  function sourceHref(s: Source) {
    const url = urls.get(s.file);
    return url && s.page ? `${url}#page=${s.page}` : url;
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-8 px-6 py-12">
      <header>
        <div className="flex items-center justify-between gap-4">
          <h1 className="text-3xl font-semibold tracking-tight">Study Assistant</h1>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle dark mode"
            title="Toggle dark mode"
            className="rounded-full p-2 text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800"
          >
            {/* Icons switch via CSS, so the button needs no React state and never mismatches on hydration. */}
            <svg className="h-5 w-5 dark:hidden" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
            </svg>
            <svg className="hidden h-5 w-5 dark:block" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
            </svg>
          </button>
        </div>
        <p className="mt-2 text-zinc-600 dark:text-zinc-400">
          Upload your PDFs or Markdown notes and ask questions. Every answer cites the exact page it came from.
        </p>
      </header>

      <section aria-labelledby="files-heading" className="flex flex-col gap-3">
        <h2 id="files-heading" className="text-sm font-medium uppercase tracking-wide text-zinc-500">
          Study materials
        </h2>
        <label
          className="flex cursor-pointer flex-col items-center gap-1 rounded-xl border-2 border-dashed border-zinc-300 p-6 text-center hover:border-blue-500 focus-within:border-blue-500 dark:border-zinc-700"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            addFiles(e.dataTransfer.files);
          }}
        >
          <span className="font-medium">Drop files here or click to browse</span>
          <span className="text-sm text-zinc-500">PDF or Markdown, up to 20 MB each</span>
          <input
            type="file"
            accept=".pdf,.md"
            multiple
            className="sr-only"
            onChange={(e) => {
              addFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>
        {files.length > 0 && (
          <ul className="flex flex-wrap gap-2">
            {files.map((f) => (
              <li
                key={f.name}
                className="flex items-center gap-2 rounded-full bg-zinc-100 py-1 pl-3 pr-1 text-sm dark:bg-zinc-800"
              >
                {f.name}
                <button
                  type="button"
                  aria-label={`Remove ${f.name}`}
                  onClick={() => setFiles((prev) => prev.filter((p) => p !== f))}
                  className="rounded-full px-2 text-zinc-500 hover:bg-zinc-200 hover:text-zinc-900 dark:hover:bg-zinc-700 dark:hover:text-zinc-100"
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-label="Conversation" aria-live="polite" className="flex flex-col gap-6">
        {turns.map((t, i) => (
          <article key={i} className="flex flex-col gap-3">
            <p className="self-end rounded-2xl bg-blue-600 px-4 py-2 text-white">{t.question}</p>
            <div className="rounded-2xl bg-zinc-100 px-4 py-3 dark:bg-zinc-800">
              <p className="whitespace-pre-wrap leading-relaxed">
                {t.answer.split(/(\[\d+\])/).map((part, j) => {
                  const n = part.match(/^\[(\d+)\]$/)?.[1];
                  const src = n ? t.sources[Number(n) - 1] : undefined;
                  if (!src) return part;
                  return (
                    <a
                      key={j}
                      href={sourceHref(src)}
                      target="_blank"
                      rel="noreferrer"
                      title={src.label}
                      className="mx-0.5 rounded bg-blue-100 px-1 text-xs font-semibold text-blue-700 no-underline hover:bg-blue-200 dark:bg-blue-900 dark:text-blue-200"
                    >
                      {n}
                    </a>
                  );
                })}
              </p>
              {t.sources.length > 0 && (
                <ol className="mt-3 border-t border-zinc-200 pt-3 text-sm dark:border-zinc-700">
                  {t.sources.map((s, j) => (
                    <li key={j}>
                      <a href={sourceHref(s)} target="_blank" rel="noreferrer" className="text-blue-700 hover:underline dark:text-blue-300">
                        [{j + 1}] {s.label}
                      </a>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </article>
        ))}
        {loading && <p className="text-zinc-500">Searching your materials…</p>}
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-4 py-2 text-red-700 dark:bg-red-950 dark:text-red-300">
            {error}
          </p>
        )}
      </section>

      <form onSubmit={onSubmit} className="sticky bottom-4 flex gap-2">
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <input
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={files.length ? "Ask something about your materials…" : "Add a file first"}
          maxLength={2000}
          className="flex-1 rounded-xl border border-zinc-300 bg-white px-4 py-3 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/30 dark:border-zinc-700 dark:bg-zinc-900"
        />
        <button
          type="submit"
          disabled={!question.trim() || !files.length || loading}
          className="rounded-xl bg-blue-600 px-5 font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </main>
  );
}

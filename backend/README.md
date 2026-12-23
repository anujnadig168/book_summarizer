# Book Summarizer Backend

FastAPI backend for the Book Summarization Web Application.

## Getting Started

1. Install dependencies:
```
poetry install
```

2. Run the application:
```
poetry run uvicorn app.main:app --reload --port 8000
```

## Testing

To run tests:
```
poetry run pytest
```

To measure how often chapter summaries get known facts right, with the real model (takes a few minutes):
```
poetry run python -m evals.check_facts --runs 2
```
Run it before and after changing a prompt or the model. Results vary between runs, and it only notices the mistakes described in `evals/facts.json`, so read some summaries too (`--show`).

## API Endpoints

- `GET /health`: Health check endpoint
- `GET /api/books`: Get a list of books
- `GET /api/books/{book_id}`: Get a book and its chapters
- `POST /api/books/{book_id}/locate`: Find a reader's place from `{"phrase": "..."}`, `{"percent": 25}` or `{"chapter": 3}`
- `POST /api/books/{book_id}/prepare`: Start summarizing chapters in the background, for a reader with a bookmark in `{"chapter": 3}` or without one (`{}`)
- `GET /api/books/{book_id}/prepare`: How far that is, as `{"state": "working", "done": 7, "total": 23}`. The state is `working`, `paused`, `battery`, `ready` or `idle`
- `POST /api/books/{book_id}/welcome-back`: Remind a reader of the story up to `{"chapter": 3, "offset": 6101}`. Streams one JSON object per line: `place`, `scene`, `progress`, `chapter`, `paragraphs` (of the full story, as they are written), `story` or `error`

## How Summaries Work

1. `chapter_service.py` splits the book into chapters using the EPUB's table of contents, or headings in the plain text if there is no usable EPUB.
2. `bookmark_service.py` finds the reader's place. Nothing after it is ever sent to the model.
3. `summary_service.py` describes the last scene, summarizes each chapter in passages that fit the model's context, each with a reminder of what came just before so that the model knows who "he" or "she" is, then tells the story so far from those summaries. The story is told in up to five parts, and the last three chapters always get their own, so a recap reaches the bookmark. An answer that hits the model's length limit is asked for again, shorter.
4. `name_service.py` checks the names in every answer against the text. Misspelled names are corrected. If a name is not in the text, the model is asked again, and sentences that still use it are left out.
5. The setting of the last scene is only shown if the model can quote words from the text for it, and every name in it is in the text. This does not prove that the setting is right.
6. Parsed books and all model answers are cached in `data/cache.db`. Changing the model or a prompt makes new answers; delete the file to clear everything.

## Background Summaries

Chapter summaries take most of the time of a recap, so `background_service.py` makes them ahead of time. It starts when a book is opened, and goes on after a recap:

- It does chapters from the first one to three past the bookmark, or the first 20 if there is no bookmark yet.
- It makes way for recaps, works on one book at a time (the one opened last), and waits while a Linux computer runs on battery.
- Recaps never use chapters past the bookmark, even when their summaries are ready.

With the chapters ready, a recap of *Pride and Prejudice* up to chapter 20 took 24 seconds instead of almost 4 minutes. Getting them ready took a little over 4 minutes.

## Choosing a Model

The recommended model is `qwen3:4b-instruct`. To use another, pull it with `ollama pull`, set `LLM_MODEL` in `.env` and restart the backend. Recaps are then written again, because saved ones belong to the model that wrote them.

These were compared in December 2026 on an RTX 2060 (6 GB) with a 4096-token context. Times are for a first recap of *Pride and Prejudice* (to 12%) and *Alice's Adventures in Wonderland* (to 40%).

| Model | *P&P* | *Alice* | GPU memory in use | Findings |
|---|---|---|---|---|
| `qwen3:4b-instruct` | 83s | 68s | 3.1 GB | Most accurate story overall; some misspelled names and wrong settings |
| `llama3.2` | 66s | 65s | 2.6 GB | Stories stopped well before the bookmark; wrong settings |
| `qwen3.5:4b` | 155s* | 80s | 3.8 GB | Best last scenes; stories were cut off and had invented details |
| `gemma4:e2b-it-qat` | 123s* | 45s | 2.7 GB | Often too vague; left out major events |

\* Includes a slow first load from disk.

This was one run per book, checked by hand, so treat it as a guide. All of these models get some facts wrong.

Prefer models that answer directly: the app does not turn off "thinking", which can use up the answer's token limit.

## Reducing Memory Use

Ollama keeps earlier prompts in system RAM, up to 8 GB by default, until the model has not been used for about 5 minutes. This does not help recaps, because every request is about a different text. Turning it off made no difference to speed:

| Prompt cache | RAM used by the model process |
|---|---|
| Default | 5.2 GB after a short recap, 8.4 GB after long ones |
| Off | 0.9 GB, and 2.8 GB for a moment while the model loads |

On Linux, where Ollama runs as a systemd service:

```
sudo mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="LLAMA_ARG_CACHE_RAM=0"\n' | sudo tee /etc/systemd/system/ollama.service.d/cache-ram.conf
sudo systemctl daemon-reload && sudo systemctl restart ollama
```

If you start Ollama yourself, use `LLAMA_ARG_CACHE_RAM=0 ollama serve`. The setting applies to everything that uses Ollama. If you also have long chats with it, a limit in MiB such as `1024` keeps some of the benefit. This was tested with Ollama 0.40.25.

## Settings

Set these in `.env`:

- `OLLAMA_HOST`, `LLM_MODEL`: the Ollama server and model
- `LLM_NUM_CTX` (default 4096): context size in tokens. Raise it for models that support more, which means fewer and larger passages.
- `LLM_TIMEOUT_SECONDS` (default 300): limit for a single model call
- `BACKGROUND_SUMMARIES` (default `true`): set to `false` to only summarize when a recap is opened
- `CACHE_DB_PATH`: where the cache is stored
- `FRONTEND_ORIGIN` (default `http://localhost:3000`): where the frontend is served from

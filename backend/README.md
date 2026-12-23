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

## API Endpoints

- `GET /health`: Health check endpoint
- `GET /api/books`: Get a list of books
- `GET /api/books/{book_id}`: Get a book and its chapters
- `POST /api/books/{book_id}/locate`: Find a reader's place from `{"phrase": "..."}`, `{"percent": 25}` or `{"chapter": 3}`
- `POST /api/books/{book_id}/welcome-back`: Remind a reader of the story up to `{"chapter": 3, "offset": 6101}`. Streams one JSON object per line: `place`, `scene`, `progress`, `chapter`, `story` or `error`

## How Summaries Work

1. `chapter_service.py` splits the book into chapters using the EPUB's table of contents, or headings in the plain text if there is no usable EPUB.
2. `bookmark_service.py` finds the reader's place. Nothing after it is ever sent to the model.
3. `summary_service.py` describes the last scene, summarizes each chapter in passages that fit the model's context, then tells the story so far from those summaries.
4. Parsed books and all model answers are cached in `data/cache.db`. Changing the model or a prompt makes new answers; delete the file to clear everything.

## Settings

Set these in `.env`:

- `OLLAMA_HOST`, `LLM_MODEL`: the Ollama server and model
- `LLM_NUM_CTX` (default 4096): context size in tokens. Raise it for models that support more, which means fewer and larger passages.
- `LLM_TIMEOUT_SECONDS` (default 300): limit for a single model call
- `CACHE_DB_PATH`: where the cache is stored
- `FRONTEND_ORIGIN` (default `http://localhost:3000`): where the frontend is served from

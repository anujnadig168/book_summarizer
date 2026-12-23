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
- `GET /api/books/{book_id}`: Get details for a specific book
- `GET /api/books/{book_id}/chapters`: List the chapters of a book
- `POST /api/summarize`: Summarize a book up to and including a chapter (`{"book_id": 84, "chapter": 3}`)

## How Summaries Work

1. `chapter_service.py` splits the book into chapters using the EPUB's table of contents, or headings in the plain text if there is no usable EPUB.
2. `summary_service.py` summarizes each chapter in passages that fit the model's context, then combines the chapter summaries into a recap.
3. Parsed books and all model answers are cached in `data/cache.db`. Changing the model or a prompt makes new answers; delete the file to clear everything.

## Settings

Set these in `.env`:

- `OLLAMA_HOST`, `LLM_MODEL`: the Ollama server and model
- `LLM_NUM_CTX` (default 4096): context size in tokens. Raise it for models that support more, which means fewer and larger passages.
- `LLM_TIMEOUT_SECONDS` (default 300): limit for a single model call
- `CACHE_DB_PATH`: where the cache is stored

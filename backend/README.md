# Dogear Backend

FastAPI backend for Dogear.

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

To measure how often a search finds the passages that answer a question (needs `ollama pull embeddinggemma`):
```
poetry run python -m evals.check_search
```

## API Endpoints

- `GET /health`: Health check endpoint
- `GET /api/books`: Get a page of 32 books, for example `?search=austen&page=2`. With `stories=true`, only novels and short stories
- `GET /api/books/{book_id}`: Get a book and its chapters
- `GET /api/books/{book_id}/cover`: Get its cover from Project Gutenberg. The website takes the colours of a page from it, and browsers only allow that for pictures from this server
- `POST /api/books/{book_id}/locate`: Find a reader's place from `{"phrase": "..."}`, `{"percent": 25}` or `{"chapter": 3}`. A place comes with the last lines before it and the minutes it takes to read the rest of the chapter
- `POST /api/books/{book_id}/prepare`: Start summarizing chapters in the background, for a reader with a bookmark in `{"chapter": 3}` or without one (`{}`)
- `GET /api/books/{book_id}/prepare`: How far that is, as `{"state": "working", "done": 7, "total": 23}`. The state is `working`, `paused`, `battery`, `ready` or `idle`
- `POST /api/books/{book_id}/welcome-back`: Remind a reader of the story up to `{"chapter": 3, "offset": 6101}`. Streams one JSON object per line: `place`, `scene`, `progress`, `chapter`, `paragraphs` (of the full story, as they are written), `story`, `character` (one card each), and at the end `done` or `error`

## Book Catalogue

`catalogue_service.py` searches a local copy of Project Gutenberg's own catalogue, so searching takes milliseconds and works offline. It is downloaded from gutenberg.org at the first search (5.6 MB, about 3 seconds), saved in `data/catalogue-2.db`, and updated in the background when it is a week old. If an update fails, the old copy stays in use.

A search finds books with all the words in the title, or in the names of the authors, translators and editors. The most downloaded books of the last 30 days come first. The home page only suggests books that Project Gutenberg labels as novels or short stories, which leaves out collected works, plays and law books. Books themselves are downloaded from gutenberg.org when they are opened for the first time.

## How Summaries Work

1. `chapter_service.py` splits the book into chapters using the EPUB's table of contents, or headings in the plain text if there is no usable EPUB.
2. `bookmark_service.py` finds the reader's place. Recaps are written only from the text before it.
3. `summary_service.py` describes the last scene, summarizes each chapter in passages that fit the model's context, each with a reminder of what came just before so that the model knows who "he" or "she" is, then tells the story so far from those summaries. The story is told in up to five parts, and the last three chapters always get their own, so a recap reaches the bookmark. An answer that hits the model's length limit is asked for again, shorter.
4. `name_service.py` checks the names in every answer against the text. Misspelled names are corrected. If a name is not in the text, the model is asked again, and sentences that still use it are left out.
5. `event_service.py` checks claims that something decisive happened: a marriage proposal, an engagement, a marriage, a death, an elopement or a lie. Everything written from the chapter summaries (the story, the short version and the character cards) needs a word for the event close to the names in the claim. If there is none, the model is asked again, and sentences that still claim it are left out. Chapter summaries are only checked for one mistake, because novels often tell real events without a plain word for them: asking for someone's "hand" at a ball is about a dance, and once became an accepted marriage proposal.
6. The setting of the last scene is only shown if the model can quote words from the text for it, and every name in it is in the text. This does not prove that the setting is right.
7. Parsed books and all model answers are cached in `data/cache.db`. Changing the model or a prompt makes new answers; delete the file to clear everything.

## Character Cards

After the story, a recap describes up to 10 characters: who they are, and what part they have played up to the bookmark.

1. `character_service.py` finds the names without the model, and works out which belong to one person ("Lizzy", "Miss Elizabeth", "Elizabeth Bennet"). A reference that could be to several people, like "Miss Bennet" in a family of sisters, is left out. A name is only as complete as what the reader has read.
2. `card_service.py` asks the model which names are people rather than places, unless they have a title like "Mr.".
3. The model writes two or three short sentences about each person, from the sentences that mention them in the book and in the chapter summaries.
4. `relation_service.py` checks ties to other named people, because small models mix these up (Miss Bingley as "the sister of Mr. Darcy"), also when asked to check them. A tie needs a sentence in the book with both people and such a tie, and brothers and sisters must not have different surnames. If a claim fails, the model is asked again, and a sentence that still has it is left out.

Known limits:

- Only names and ties are checked. What someone did can be wrong, more so in books made of letters and diaries, and mistakes in chapter summaries carry over.
- A correct tie is left out when the book never states it in one sentence.
- A nickname that is not in the list in `character_service.py` counts as another person, and narrators who say "I" are counted too little.

Each card takes about 1 to 3 seconds the first time on an RTX 2060. They are written again when the bookmark moves, because they describe how things stand there.

## Background Summaries

Chapter summaries take most of the time of a recap, so `background_service.py` makes them ahead of time. It starts when a book is opened, and goes on after a recap:

- It does chapters from the first one to three past the bookmark, or the first 20 if there is no bookmark yet.
- It makes way for recaps, works on one book at a time (the one opened last), and waits while a Linux computer runs on battery.
- Recaps never use chapters past the bookmark, even when their summaries are ready.

With the chapters ready, a recap of *Pride and Prejudice* up to chapter 20 took 24 seconds instead of almost 4 minutes. Getting them ready took a little over 4 minutes.

## Searching a Book

`search_service.py` finds the passages before a bookmark that are closest in meaning to a question. It is the first step towards [questions about a book](../project_plan.md), and the app does not use it yet.

It splits chapters into passages of a few paragraphs, and `embedding_service.py` turns each into numbers with `embeddinggemma`. This took 78 seconds for the 976 passages of three books, on a laptop running on battery, which slows down its GPU. It is done once. After that, a search takes about 0.1 seconds.

These ways to search were compared in December 2026 on the 34 questions in `evals/questions.json` that have an answer: 24 that one passage can answer, and 10 that need several chapters (30 pieces of evidence).

| Search | Answered by the best 8 passages (of 24) | Evidence in the best 5 chapters (of 30) |
|---|---|---|
| Passages by meaning | 23 | 19 |
| Summaries by meaning, then the best passages of the best 5 chapters | 22 | 23 |
| Passages by word | 18 | 14 |
| Passages by word and by meaning | 22 | |
| All combined | 23 | |

- Searching by word never answered a question that searching by meaning missed. It fails when readers use other words than the book.
- Questions that need several chapters were rarely answered by 8 passages (2 of 10 at best). Summaries are better at choosing chapters to read for these.
- `qwen3-embedding:0.6b` was compared too. It answered 21 of 24, took 124 seconds and used more memory (1.2 GB instead of 0.7 GB).
- `embeddinggemma` and `qwen3:4b-instruct` fit together on a 6 GB GPU, using 3.9 GB.

The questions were written with the books at hand, and passages that also answer a question were added after a first run. Small differences mean little with so few questions.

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

`qwen3:8b` was compared later, with thinking turned off, on 13 chapters with known facts (`evals`) and a full recap of *Pride and Prejudice* to chapter 20:

| Model | Facts found | Mistakes | Per chapter | Full recap with characters | GPU memory in use |
|---|---|---|---|---|---|
| `qwen3:4b-instruct` (two runs) | 18 and 16 of 19 | 0 and 1 | 16s | 4.6 min | 3.1 GB |
| `qwen3:8b` (one run) | 17 of 19 | 0 | 55s | 15.3 min | 4.7 GB, with 21% of the model on the CPU |

Its chapter summaries read better and its character descriptions were more useful, but its recap said that Darcy proposed to Elizabeth and that she was engaged to Mr. Collins. A model of this size needs a GPU with about 8 GB.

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
- `CATALOGUE_DB_PATH`: where the catalogue is stored (a version number is added to the name)
- `FRONTEND_ORIGIN` (default `http://localhost:3000`): where the frontend is served from

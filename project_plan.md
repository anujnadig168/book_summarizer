# Book Summarization Web Application

## Project Overview

A web application for readers who return to a book after weeks or months and have forgotten what happened. It allows them to:

1. Select a book from Project Gutenberg
2. Show where their bookmark is
3. Get an AI-generated reminder of the story up to that point, without spoilers

### Principles

- **No spoilers**: nothing after the bookmark is used in what the reader sees.
- **Quickest parts first**: show each part as soon as it is ready.
- **Never repeat work**: save every model answer, so reading on only costs what is new.
- **Runs locally**: the model runs on the user's own computer, with no API costs.

## Tech Stack

- **Frontend**: React, React Router, plain CSS
- **Backend**: Python, FastAPI, Poetry, Pytest
- **AI**: Ollama with `qwen3:4b-instruct` (see [Choosing a Model](backend/README.md#choosing-a-model))
- **Storage**: SQLite for parsed books and model answers; bookmarks are kept in the browser
- **Book source**: Project Gutenberg, searched through the Gutendex API

## How It Works

1. The user selects a book. The backend downloads it and splits it into chapters.
2. The user finds their place by phrase, chapter or percentage, and confirms it.
3. The backend describes the last scene, then summarizes each chapter up to the bookmark.
4. It tells the story so far from those summaries, in short and in full.
5. The frontend shows each part as it arrives.

The API and the individual services are described in [backend/README.md](backend/README.md).

## Roadmap

### Done

- Chapter detection, from the EPUB contents or from headings in the text
- Summaries by chapter, in passages that fit the model, with caching
- Welcome back screen: last lines, last scene, and the story so far
- Redesigned interface with search, a "Continue reading" shelf, phone layout and dark mode
- Name check: misspelled names are corrected, and names that are not in the text are left out
- Setting of the last scene based on a quotation from the text, or left out
- Full recaps told in parts, so that they always reach the bookmark
- Fewer mix-ups of who did what, by telling the model what came just before each passage
- A set of known facts to measure changes to prompts and models (`backend/evals`)
- Chapters summarized in the background when a book is opened, up to a few past the bookmark
- Comparison of four local models, and the switch to `qwen3:4b-instruct`

### Phase 1: More accurate recaps (next)

Later phases build on these results, so mistakes here would spread.

- Improve settings in books made of letters and diaries, such as *Dracula*
- Reduce the wrong claims about who did what that remain, which are misreadings within a passage. Shorter passages and a second checking pass did not help, so this probably needs a better model
- Compare `qwen3:8b` with the current model using `backend/evals`, before building on relationships between characters

### Phase 2: Chapter notes

- In the same background pass, save structured notes for each chapter: who appears, what changes, and which questions are left open
- Use only notes before the bookmark, even when later chapters are already processed

### Phase 3: Character cards and open threads

- A card for each character met so far: who they are, how they relate to others, and where they were last seen
- A list of questions the story has raised and not yet answered

### Phase 4: Character map

- A graph of the characters and their relationships
- A chapter slider to see how it changed, which stops at the bookmark

### Phase 5: Questions about the book

- Answer questions such as "Who is Mr. Collins again?" from passages before the bookmark
- Find a place from a vague description, such as "the part where they dance at the ball"
- Show the original passages behind a claim
- Search by meaning with a small local embedding model, stored in the existing SQLite database

## Challenges & Considerations

- **Accuracy**: small local models mix up names, places and relationships. The name check does not catch wrong claims about who did what, and a setting can be quoted from the text and still be wrong.
- **Speed**: the first recap of a book takes minutes when it is asked for before the background summaries are ready.
- **Memory**: the model must fit on a 6 GB GPU, and Ollama's prompt cache can take 8 GB of system RAM unless it is [turned off](backend/README.md#reducing-memory-use).
- **Book search**: Gutendex can be slow or time out. Results are saved for a day, but a new search can still fail.
- **Spoilers**: notes and search must be limited to the bookmark now that chapters are processed ahead of the bookmark.

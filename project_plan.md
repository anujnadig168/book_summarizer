# Dogear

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
- **Book source**: Project Gutenberg, searched in a local copy of its catalogue

## How It Works

1. The user selects a book. The backend downloads it and splits it into chapters.
2. The user finds their place by phrase, chapter or percentage, and confirms it.
3. The backend describes the last scene, then summarizes each chapter up to the bookmark.
4. It tells the story so far from those summaries, in short and in full.
5. It makes a card for each main character, with who they are and what they have done so far.
6. The frontend shows each part as it arrives.

The API and the individual services are described in [backend/README.md](backend/README.md).

## Roadmap

### Done

- Chapter detection, from the EPUB contents or from headings in the text
- Summaries by chapter, in passages that fit the model, with caching
- "Previously on" recap: last lines, last scene, and the story so far
- Redesigned interface with search, a "Continue reading" shelf, phone layout and dark mode
- Name check: misspelled names are corrected, and names that are not in the text are left out
- Event check: proposals, marriages, deaths and the like are left out of the story when the chapter summaries do not have them
- Setting of the last scene based on a quotation from the text, or left out
- Full recaps told in parts, so that they always reach the bookmark
- Fewer mix-ups of who did what, by telling the model what came just before each passage
- A set of known facts to measure changes to prompts and models (`backend/evals`)
- Chapters summarized in the background when a book is opened, up to a few past the bookmark
- Character cards: who someone is, what part they have played so far, and where they were first and last mentioned
- Chapter notes: each chapter summary lists the main characters it mentions
- Search in a local copy of the Project Gutenberg catalogue, instead of the Gutendex service, which often did not respond
- Comparison of four local models, and the switch to `qwen3:4b-instruct`

### Phase 1: More accurate recaps

Later phases build on these results, so mistakes here would spread.

- Reduce the wrong claims about who did what that remain, which are misreadings within a passage. Shorter passages and a second checking pass did not help, so this probably needs a better model
- The model comparison and better scene settings are on the [to-do list](TODO.md)

### Phase 2: Open threads

- Save which questions each chapter leaves open, and show the ones not yet answered at the bookmark
- Use only chapters before the bookmark, even when later ones are already processed

### Phase 3: Richer character cards

- More reliable family ties and events. The current model still gets some wrong, so this probably needs a better one
- Prepare the cards in the background, as chapter summaries are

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
- **Book search**: words must be spelled as in the catalogue ("Dostoyevsky"). Only the 100 most downloaded books are ranked by popularity.
- **Spoilers**: notes and search must be limited to the bookmark now that chapters are processed ahead of the bookmark.

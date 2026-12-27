# Dogear

Pick your book back up. Dogear is a web application that allows users to select books from open sources, show where their bookmark is, and get an AI-generated reminder of the story up to that point, without spoilers.

**[Try the demo](https://anujnadig168.github.io/book_summarizer/app/)** in your browser, with nothing to install. It has recaps of a few books that the app made ahead of time. To use any book and any page, [run it on your computer](#setup-and-installation).

## Features

- Browse and search for books from Project Gutenberg
- Find your place by typing a few words from the page, or by chapter or percentage
- Get your "Previously on" recap, side by side: the page of the book where you stopped, and next to it "Dogear's notes", which hold everything the AI wrote. They tell you the last scene and who was in it, the story so far (short or full), and who the main characters are
- See the whole book as a strip of chapters with a ribbon at your place. Click a chapter you have read to look back at it, or drag the ribbon to move your bookmark
- Click the name of a character to see who they are and which chapters they are in
- Keep bookmarks in the browser. The home page opens at the page where you stopped last, and lists the other books that are waiting for you
- Pages in the colours of the book's cover, for phones and larger screens, light and dark

## Project Structure

```
personal_app/book_summarizer/
├── frontend/          # React frontend application
├── backend/           # Python/FastAPI backend application
├── landing/           # Front page of the website with the demo
├── docs/              # Documentation files
└── README.md          # This file
```

## Setup and Installation

### Prerequisites

- Python 3.11 or higher
- Node.js and npm
- [Ollama](https://ollama.com) with the default model pulled (`ollama pull qwen3:4b-instruct`, a 2.5 GB download)
- For reasonable speed, a GPU with about 4 GB of free memory, plus about 3 GB of free RAM with [Ollama's prompt cache turned off](backend/README.md#reducing-memory-use), or up to 9 GB without

### Backend Setup

1. Navigate to the backend directory:
   ```
   cd backend
   ```

2. Install dependencies using Poetry:
   ```
   poetry install
   ```
   Note: If you encounter issues with Poetry installation, make sure the README.md file exists in the backend directory.

3. Create a `.env` file based on the `.env.template`:
   ```
   cp .env.template .env
   ```

4. Edit the `.env` file if your Ollama address or model differs. See [Choosing a Model](backend/README.md#choosing-a-model).

5. Start the backend server:
   ```
   poetry run uvicorn app.main:app --reload --port 8000
   ```

### Frontend Setup

1. Navigate to the frontend directory:
   ```
   cd frontend
   ```

2. Install dependencies:
   ```
   npm install
   ```

3. If you encounter PostCSS issues during startup, install PostCSS v8:
   ```
   npm install --save postcss@8.4.31
   ```

4. Start the development server:
   ```
   npm start
   ```

## Usage

1. Open your browser and navigate to http://localhost:3000
2. Browse the available books or search for a specific book
3. Select a book to view its details
4. Type a few words from the page you stopped at, or pick a chapter or percentage
5. Confirm your place to get your "Previously on" recap. The first one for a book takes a while; finished chapters are saved

## Online Demo

The demo is the same website without a backend. Its recaps are files in `frontend/public/demo`, made by the real app and model. It is at `app/` on the [website](https://anujnadig168.github.io/book_summarizer/), behind a landing page. Every push to `main` that changes the frontend or the landing page tests the frontend and puts both on GitHub Pages.

- To choose other books or bookmarks, change `BOOKMARKS` in `backend/demo/export.py`, and run this from the backend directory:
  ```
  poetry run python -m demo.export
  ```
- To build the demo, run `npm run build:demo` from the frontend directory. The result is in `frontend/build-demo`.
- To change the landing page, edit `landing/index.html`. You can open it in a browser as it is, but its links into the demo only work on the finished site. To put it together with the demo, run `npm install` once and then `npm run build` from the landing directory. The result is in `landing/site`.

The same command makes the example that people without a bookmark see on the home page, in the demo and in the app. Its bookmarks are `EXAMPLE_PLACES` in the same file.

Read new recaps before publishing them, because the model can get events wrong.

## Testing

### Backend Tests

Run the backend tests using pytest as specified in the project requirements:

```
cd backend
poetry install
poetry run pytest
```

### Frontend Tests

```
cd frontend
CI=true npm test
```

## Technologies Used

- **Frontend**: React, React Router
- **Backend**: Python, FastAPI, Poetry (as specified in project requirements)
- **AI**: Ollama (local models)
- **Data Source**: Project Gutenberg API
- **Typeface**: Libre Caslon, under the [SIL Open Font License](frontend/src/fonts/OFL.txt)
- **Testing**: pytest (as specified in project requirements)

## Troubleshooting

### Backend Issues

- If you get a "README.md not found" error during Poetry installation, create an empty README.md file in the backend directory.
- If the backend server fails to start with an "Address already in use" error, try changing the port number in the command.
- If recaps fail with "Could not reach Ollama", check that Ollama is running (`ollama list`).
- If recaps fail with "Ollama returned error 404", pull the model named in `backend/.env`.
- If recaps are very slow, run `ollama ps` during one: the model should show "100% GPU". On a laptop, plug in the charger.

### Frontend Issues

- If you encounter PostCSS or Tailwind CSS configuration issues, ensure you have PostCSS v8 installed.

## License

This project is for personal use only.

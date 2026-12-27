// Stands in for the server in the online demo, and for the example in the app. The files are made by backend/demo/export.py.
const FOLDER = `${process.env.PUBLIC_URL}/demo`;

// Milliseconds before each part of a recap, so that it builds up like a real one, only faster
const DELAYS = { scene: 700, chapter: 120, paragraphs: 300, story: 500, character: 150 };

const load = async (path, signal) => {
  let response;
  try {
    response = await fetch(`${FOLDER}/${path}`, { signal });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new Error('The demo could not be loaded. Check your internet connection.');
  }
  // Some hosts answer with a web page instead of an error when a file does not exist.
  if (!response.ok || !response.headers.get('content-type')?.includes('json')) {
    throw new Error('This is not part of the demo.');
  }
  return response.json();
};

const wait = (milliseconds) => new Promise((resolve) => { setTimeout(resolve, milliseconds); });

const demoApi = {
  getBooks: async (search = '', page = 1, signal) => {
    const words = search.toLowerCase().split(/\s+/);
    const results = (await load('books.json', signal)).filter(({ title, authors }) => {
      const text = [title, ...authors.map(({ name }) => name)].join(' ').toLowerCase();
      return words.every((word) => text.includes(word));
    });
    return { count: results.length, results };
  },

  getStories: (signal) => load('books.json', signal),

  coverUrl: (bookId) => `${FOLDER}/${bookId}/cover.jpg`,

  /** A book with a few bookmarks to try, each with the scene before it: { id, title, author, chapters, places } */
  getExample: (signal) => load('example.json', signal),

  /** Like the server's, with the places that have a recap: { ..., places } */
  getBook: (bookId, signal) => load(`${bookId}/book.json`, signal),

  prepare: async () => {},

  prepareStatus: async () => null,

  async *welcomeBack(bookId, chapter, offset, signal) {
    const parts = await load(`${bookId}/${chapter}.json`, signal);
    if (parts[0].offset !== offset) throw new Error('This bookmark is not part of the demo.');
    for (const part of parts) {
      if (DELAYS[part.type]) await wait(DELAYS[part.type]);
      if (signal?.aborted) return;
      yield part;
    }
  },
};

export default demoApi;

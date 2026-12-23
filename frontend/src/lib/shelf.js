// The reader's bookmarks, kept in this browser: [{ id, title, author, place, savedAt }], newest first.
const KEY = 'bookSummarizer.shelf';

export const getShelf = () => {
  try {
    const shelf = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(shelf) ? shelf : [];
  } catch {
    return [];
  }
};

const store = (shelf) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(shelf));
  } catch {
    // Storage may be full or blocked. Recaps still work without a shelf.
  }
  return shelf;
};

export const removeFromShelf = (bookId) => store(getShelf().filter(({ id }) => id !== bookId));

export const saveToShelf = ({ id, title, author }, place) =>
  store([{ id, title, author, place, savedAt: Date.now() }, ...getShelf().filter((book) => book.id !== id)]);

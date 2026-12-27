// The reader's bookmarks, kept in this browser: [{ id, title, author, place, setting, savedAt }],
// the one opened last first. The setting is where the last scene takes place, when it is known.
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

export const saveToShelf = ({ id, title, author }, place, setting) => {
  const shelf = getShelf();
  const before = shelf.find((book) => book.id === id);
  // Looking at a recap again does not change where or when the reader stopped.
  const same = before?.place.chapter === place.chapter && before?.place.offset === place.offset;
  return store([
    { id, title, author, place, setting: setting ?? (same ? before.setting : ''), savedAt: same ? before.savedAt : Date.now() },
    ...shelf.filter((book) => book.id !== id),
  ]);
};

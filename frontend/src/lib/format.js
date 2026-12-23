/** "Austen, Jane" -> "Jane Austen" */
export const authorName = (name) => {
  const [last, first, ...rest] = name.split(', ');
  return first && !rest.length ? `${first.replace(/\s*\(.*\)/, '')} ${last}` : name;
};

export const authorNames = (authors) =>
  authors?.length ? authors.map(({ name }) => authorName(name)).join(', ') : 'Unknown author';

/** Without the subtitle: "Frankenstein; or, the modern prometheus" -> "Frankenstein" */
export const shortTitle = (title) => title.split(/\s*[;:]\s/)[0];

export const coverUrl = (bookId) =>
  `https://www.gutenberg.org/cache/epub/${bookId}/pg${bookId}.cover.medium.jpg`;

export const recapPath = (bookId, { chapter, offset }) =>
  `/books/${bookId}?chapter=${chapter}&offset=${offset}`;

export const placeLabel = ({ chapter_title: title, finished_chapter: finished, percent }) =>
  `${finished ? 'End of' : 'In'} ${title} · ${Math.round(percent)}%`;

/** Where a character comes up, from the titles of all chapters that mention them */
export const mentionedLabel = (titles) => {
  const last = titles[titles.length - 1];
  return titles.length > 1 ? `First mentioned in ${titles[0]}, last in ${last}` : `Only mentioned in ${last}`;
};

/** The end of a text, starting at a whole word */
export const lastWords = (text, length) =>
  text.length <= length ? text : `…${text.slice(-length).replace(/^\S*\s+/, '')}`;

/** "today", "3 months ago" */
export const timeAgo = (timestamp, now = Date.now()) => {
  const days = Math.floor((now - timestamp) / 86400000);
  const format = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
  if (days < 14) return format.format(-days, 'day');
  if (days < 60) return format.format(-Math.floor(days / 7), 'week');
  if (days < 365) return format.format(-Math.floor(days / 30), 'month');
  return format.format(-Math.floor(days / 365), 'year');
};

/** What to say about chapters that are summarized ahead, or null when there is nothing to say */
export const prepareLabel = ({ state, done, total }, chapterCount) => {
  if (state === 'working') return `Getting ready: ${done} of ${total}`;
  if (state === 'battery') return 'Waiting for the charger';
  if (state === 'ready') return total < chapterCount ? `Chapters 1 to ${total} are ready` : 'All chapters are ready';
  return null;
};

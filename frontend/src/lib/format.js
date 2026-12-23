/** "Austen, Jane" -> "Jane Austen" */
export const authorName = (name) => {
  const [last, first, ...rest] = name.split(', ');
  return first && !rest.length ? `${first.replace(/\s*\(.*\)/, '')} ${last}` : name;
};

export const authorNames = (authors) =>
  authors?.length ? authors.map(({ name }) => authorName(name)).join(', ') : 'Unknown author';

export const coverUrl = (bookId) =>
  `https://www.gutenberg.org/cache/epub/${bookId}/pg${bookId}.cover.medium.jpg`;

export const recapPath = (bookId, { chapter, offset }) =>
  `/books/${bookId}?chapter=${chapter}&offset=${offset}`;

export const placeLabel = ({ chapter_title: title, finished_chapter: finished, percent }) =>
  `${finished ? 'End of' : 'In'} ${title} · ${Math.round(percent)}%`;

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

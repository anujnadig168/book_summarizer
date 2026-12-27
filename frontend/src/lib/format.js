import { chapterName, chapterShort } from './chapters';

/** "Austen, Jane" -> "Jane Austen", and "Tolstoy, Leo, graf" -> "Leo Tolstoy" */
export const authorName = (name) => {
  const [last, first, ...rest] = name.split(', ');
  // What follows in small letters is a title. Anything else is another author.
  return first && rest.every((part) => /^\p{Ll}/u.test(part)) ? `${first.replace(/\s*\(.*\)/, '')} ${last}` : name;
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
  `${finished ? 'End of' : 'In'} ${chapterName(title)} · ${Math.round(percent)}%`;

/** Where a character comes up, from the titles of all chapters that mention them */
export const mentionedLabel = (titles) => {
  const last = chapterShort(titles[titles.length - 1]);
  return titles.length > 1 ? `First mentioned in ${chapterShort(titles[0])}, last in ${last}` : `Only mentioned in ${last}`;
};

/** The end of a text, starting at a whole word */
export const lastWords = (text, length) =>
  text.length <= length ? text : `…${text.slice(-length).replace(/^\S*\s+/, '')}`;

const SENTENCE_END = /[.!?][”"’]?\s+/g;

/** The end of a text, starting at a sentence if one starts early enough */
export const lastSentences = (text, length) => {
  if (text.length <= length) return text;
  const end = text.slice(-length);
  const [match] = end.slice(0, length / 2).matchAll(SENTENCE_END);
  return match ? end.slice(match.index + match[0].length) : lastWords(text, length);
};

export const firstSentences = (text, count) => {
  const ends = [...text.matchAll(SENTENCE_END)].filter(({ index }) => !/\b(Mr|Mrs|Dr|St)$/.test(text.slice(0, index)));
  return ends.length < count ? text : text.slice(0, ends[count - 1].index + ends[count - 1][0].length).trimEnd();
};

export const capitalized = (text) => text.charAt(0).toUpperCase() + text.slice(1);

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

import { authorName, lastWords, mentionedLabel, placeLabel, prepareLabel, shortTitle, timeAgo } from './format';
import { getShelf, removeFromShelf, saveToShelf } from './shelf';

beforeEach(() => localStorage.clear());

test('author names read naturally', () => {
  expect(authorName('Austen, Jane')).toBe('Jane Austen');
  expect(authorName('Wells, H. G. (Herbert George)')).toBe('H. G. Wells');
  expect(authorName('Homer')).toBe('Homer');
  expect(authorName('Austen, Jane, Smith, Bob')).toBe('Austen, Jane, Smith, Bob');
});

test('chapters that are summarized ahead', () => {
  expect(prepareLabel({ state: 'working', done: 7, total: 23 }, 61)).toBe('Getting ready: 7 of 23');
  expect(prepareLabel({ state: 'battery', done: 7, total: 23 }, 61)).toBe('Waiting for the charger');
  expect(prepareLabel({ state: 'ready', done: 23, total: 23 }, 61)).toBe('Chapters 1 to 23 are ready');
  expect(prepareLabel({ state: 'ready', done: 61, total: 61 }, 61)).toBe('All chapters are ready');
  expect(prepareLabel({ state: 'paused', done: 7, total: 23 }, 61)).toBeNull();
  expect(prepareLabel({ state: 'idle', done: 0, total: 0 }, 61)).toBeNull();
});

test('titles without their subtitle', () => {
  expect(shortTitle('Frankenstein; or, the modern prometheus')).toBe('Frankenstein');
  expect(shortTitle('Middlemarch: A Study')).toBe('Middlemarch');
  expect(shortTitle("Alice's Adventures in Wonderland")).toBe("Alice's Adventures in Wonderland");
});

test('time since the bookmark', () => {
  const day = 86400000;
  expect(timeAgo(0, day / 2)).toBe('today');
  expect(timeAgo(0, 5 * day)).toBe('5 days ago');
  expect(timeAgo(0, 100 * day)).toBe('3 months ago');
  expect(timeAgo(0, 800 * day)).toBe('2 years ago');
});

test('excerpts start at a whole word', () => {
  expect(lastWords('my partner to introduce you', 18)).toBe('…to introduce you');
  expect(lastWords('short', 18)).toBe('short');
});

test('place label', () => {
  const place = { chapter_title: 'Chapter 2', percent: 12.4 };
  expect(placeLabel({ ...place, finished_chapter: true })).toBe('End of Chapter 2 · 12%');
  expect(placeLabel({ ...place, finished_chapter: false })).toBe('In Chapter 2 · 12%');
});

test('where a character comes up', () => {
  expect(mentionedLabel(['Chapter 1', 'Chapter 2', 'Chapter 9'])).toBe('First mentioned in Chapter 1, last in Chapter 9');
  expect(mentionedLabel(['Chapter 3'])).toBe('Only mentioned in Chapter 3');
});

test('shelf keeps one bookmark per book, newest first', () => {
  saveToShelf({ id: 1, title: 'One' }, { chapter: 1 });
  saveToShelf({ id: 2, title: 'Two' }, { chapter: 1 });
  saveToShelf({ id: 1, title: 'One' }, { chapter: 5 });
  expect(getShelf().map(({ id, place }) => [id, place.chapter])).toEqual([[1, 5], [2, 1]]);
  expect(removeFromShelf(1)).toHaveLength(1);
});

test('damaged shelf is treated as empty', () => {
  localStorage.setItem('bookSummarizer.shelf', '{oops');
  expect(getShelf()).toEqual([]);
});

import { authorName, lastWords, placeLabel, timeAgo } from './format';
import { getShelf, removeFromShelf, saveToShelf } from './shelf';

beforeEach(() => localStorage.clear());

test('author names read naturally', () => {
  expect(authorName('Austen, Jane')).toBe('Jane Austen');
  expect(authorName('Wells, H. G. (Herbert George)')).toBe('H. G. Wells');
  expect(authorName('Homer')).toBe('Homer');
  expect(authorName('Austen, Jane, Smith, Bob')).toBe('Austen, Jane, Smith, Bob');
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

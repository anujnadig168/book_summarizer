import { chapterInText, chapterName, chapterShort, endOf, spotAt, spotOf, stoppedLabel } from './chapters';
import { mainColour } from './colours';
import {
  authorName, authorNames, firstSentences, lastSentences, lastWords, mentionedLabel, placeLabel, prepareLabel, shortTitle, timeAgo,
} from './format';
import { nameFinder } from './names';
import { getShelf, removeFromShelf, saveToShelf } from './shelf';

beforeEach(() => localStorage.clear());

test('author names read naturally', () => {
  expect(authorName('Austen, Jane')).toBe('Jane Austen');
  expect(authorName('Wells, H. G. (Herbert George)')).toBe('H. G. Wells');
  expect(authorName('Homer')).toBe('Homer');
  expect(authorName('Austen, Jane, Smith, Bob')).toBe('Austen, Jane, Smith, Bob');
  expect(authorNames([{ name: 'Tolstoy, Leo, graf' }, { name: 'Homer' }])).toBe('Leo Tolstoy, Homer');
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

test('opening a recap again keeps the date and the scene, and a new bookmark does not', () => {
  jest.useFakeTimers('modern');
  jest.setSystemTime(1000);
  const book = { id: 1, title: 'One' };
  saveToShelf(book, { chapter: 1, offset: 5 }, 'At home');
  jest.setSystemTime(9000);
  expect(saveToShelf(book, { chapter: 1, offset: 5 })[0]).toMatchObject({ setting: 'At home', savedAt: 1000 });
  expect(saveToShelf(book, { chapter: 1, offset: 6 })[0]).toMatchObject({ setting: '', savedAt: 9000 });
  jest.useRealTimers();
});

test('damaged shelf is treated as empty', () => {
  localStorage.setItem('bookSummarizer.shelf', '{oops');
  expect(getShelf()).toEqual([]);
});

test.each([
  ['CHAPTER XIX', 'Chapter 19', 'chapter 19'],
  ['Chapter 1. Mr. Sherlock Holmes', 'Chapter 1: Mr. Sherlock Holmes', 'chapter 1'],
  ['CHAPTER II JONATHAN HARKER’S JOURNAL—continued', 'Chapter 2: Jonathan Harker’s Journal—continued', 'chapter 2'],
  ['BOOK ONE THE COMING OF THE MARTIANS – IX. THE FIGHTING BEGINS', 'Book 1, chapter 9: The Fighting Begins', 'book 1, chapter 9'],
  ['Book the First—Recalled to Life – CHAPTER I. The Period', 'Book 1, chapter 1: The Period', 'book 1, chapter 1'],
  ['PART IV – CHAPTER II', 'Part 4, chapter 2', 'part 4, chapter 2'],
  ['PART VI – EPILOGUE', 'Part 6: Epilogue', 'part 6: Epilogue'],
  ['SECOND EPILOGUE – CHAPTER XI', 'Second Epilogue, chapter 11', 'Second Epilogue, chapter 11'],
  ['ACT III – SCENE II. A Room in Capulet’s House', 'Act 3, scene 2: A Room in Capulet’s House', 'act 3, scene 2'],
  ['I. A SCANDAL IN BOHEMIA', 'Chapter 1: A Scandal in Bohemia', 'chapter 1'],
  ['Chapter Twenty-One', 'Chapter 21', 'chapter 21'],
  ['STAVE THREE', 'Stave 3', 'stave 3'],
  ['BOOK XIII', 'Book 13', 'book 13'],
  ['III', 'Chapter 3', 'chapter 3'],
  ['Letter 1', 'Letter 1', 'letter 1'],
  ['THE DEAD', 'The Dead', '“The Dead”'],
  ['HENRY VIII AND THE O’BRIENS', 'Henry VIII and the O’Briens', '“Henry VIII and the O’Briens”'],
  ['Where I Lived, and What I Lived For', 'Where I Lived, and What I Lived For', '“Where I Lived, and What I Lived For”'],
  ['Capítulo VI. De lo que le pasó', 'Capítulo VI. De lo que le pasó', '“Capítulo VI. De lo que le pasó”'],
])('chapter title %s', (title, name, inText) => {
  expect(chapterName(title)).toBe(name);
  expect(chapterInText(title)).toBe(inText);
  expect(name.startsWith(chapterShort(title))).toBe(true);
});

test('spots in a book', () => {
  const chapters = [{ percent: 10 }, { percent: 10 }, { percent: 50 }, { percent: 100 }];
  expect(spotAt(chapters, 5)).toEqual({ number: 1, percent: 5, part: 0.5, finished: false });
  expect(spotAt(chapters, 30)).toEqual({ number: 3, percent: 30, part: 0.5, finished: false });
  expect(spotAt(chapters, 100).number).toBe(4);
  expect(endOf(chapters, 3)).toEqual({ number: 3, percent: 50, part: 1, finished: true });
  // The percentage of a place is rounded, and the server knows the chapter better.
  expect(spotOf(chapters, { chapter: 4, percent: 50, finished_chapter: false })).toMatchObject({ number: 4, part: 0 });
  expect(stoppedLabel(spotAt(chapters, 30), 'CHAPTER III')).toBe('partway through chapter 3');
  expect(stoppedLabel(spotAt(chapters, 12), 'CHAPTER III')).toBe('near the start of chapter 3');
  expect(stoppedLabel(spotAt(chapters, 49), 'CHAPTER III')).toBe('near the end of chapter 3');
  expect(stoppedLabel(endOf(chapters, 3), 'CHAPTER III')).toBe('at the end of chapter 3');
});

test('sentences', () => {
  expect(firstSentences('Mr. Hill is tall. He sings. He left.', 2)).toBe('Mr. Hill is tall. He sings.');
  expect(firstSentences('Only one.', 2)).toBe('Only one.');
  expect(lastSentences('It rained. She left the house at once', 32)).toBe('She left the house at once');
  expect(lastSentences('one long line without any end in it', 20)).toBe('…any end in it');
});

test('names of characters are found once, and only when they can mean one person', () => {
  const darcy = { name: 'Mr. Darcy' };
  const lizzy = { name: 'Elizabeth Bennet' };
  const jane = { name: 'Jane Bennet' };
  const find = nameFinder([darcy, lizzy, jane]);
  expect(find(['Elizabeth saw Miss Darcy.', 'Darcy and Elizabeth met Miss Bennet.'])).toEqual([
    [{ who: lizzy, text: 'Elizabeth' }, ' saw Miss Darcy.'],
    [{ who: darcy, text: 'Darcy' }, ' and Elizabeth met Miss Bennet.'],
  ]);
  expect(find(['Janet left.'])).toEqual([['Janet left.']]);
  expect(nameFinder([])(['Jane'])).toEqual([['Jane']]);
});

test('the colour of a cover, whatever is black or grey on it', () => {
  const [black, grey, red] = [[0, 0, 0, 255], [90, 90, 90, 255], [120, 20, 10, 255]];
  expect(mainColour([...red, ...red])).toEqual([7, 61]);
  expect(mainColour([...black, ...grey, ...red, ...red])).toEqual([7, 61]);
  expect(mainColour([...black, ...grey])[1]).toBe(0);
});

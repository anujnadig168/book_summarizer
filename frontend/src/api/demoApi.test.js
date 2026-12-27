import fs from 'fs';
import path from 'path';
import demoApi from './demoApi';

const FOLDER = path.join(__dirname, '../../public/demo');
const PARTS = ['place', 'scene', 'progress', 'chapter', 'paragraphs', 'story', 'character', 'done'];
const read = (file) => JSON.parse(fs.readFileSync(path.join(FOLDER, file), 'utf8'));
const books = read('books.json');

beforeEach(() => {
  global.fetch = jest.fn(async (url) => {
    const file = path.join(FOLDER, url.split('/demo/')[1]);
    return fs.existsSync(file)
      ? { ok: true, headers: new Map([['content-type', 'application/json']]), json: async () => JSON.parse(fs.readFileSync(file, 'utf8')) }
      : { ok: false, headers: new Map() };
  });
});

test('every bookmark of the demo has a complete recap', () => {
  expect(books.length).toBeGreaterThan(0);
  for (const { id } of books) {
    const { places, chapters } = read(`${id}/book.json`);
    for (const place of places) {
      const parts = read(`${id}/${place.chapter}.json`);
      expect(parts[0]).toEqual({ type: 'place', ...place });
      expect(parts[parts.length - 1]).toEqual({ type: 'done' });
      expect(parts.every(({ type }) => PARTS.includes(type))).toBe(true);
      // Nothing from after the bookmark
      const summaries = parts.filter(({ type }) => type === 'chapter');
      expect(summaries.map(({ number }) => number)).toEqual(chapters.slice(0, place.chapter).map(({ number }) => number));
      const seen = parts.filter(({ type }) => type === 'character').flatMap((part) => part.chapters);
      expect(Math.max(0, ...seen)).toBeLessThanOrEqual(place.chapter);
    }
  }
});

test('the example has a scene for every bookmark, and says which ones have a whole recap', async () => {
  const { id, chapters, places } = await demoApi.getExample();
  expect(places.some((place) => !place.finished_chapter && place.minutes_left > 0)).toBe(true);
  expect(places.map(({ percent }) => percent)).toEqual(places.map(({ percent }) => percent).sort((a, b) => a - b));
  for (const { chapter, offset, happening, has_recap: hasRecap } of places) {
    expect(chapter).toBeLessThanOrEqual(chapters.length);
    expect(happening).toBeTruthy();
    expect(read(`${id}/book.json`).places.some((place) => place.chapter === chapter && place.offset === offset)).toBe(hasRecap);
  }
  expect(places[places.length - 1].has_recap).toBe(true);
});

test('every book has a cover to take its colours from', () => {
  for (const { id } of books) expect(fs.existsSync(path.join(FOLDER, `${id}/cover.jpg`))).toBe(true);
});

test('books can be searched', async () => {
  expect((await demoApi.getBooks()).results).toHaveLength(books.length);
  const [{ id, title, authors: [{ name }] }] = books;
  const { results } = await demoApi.getBooks(`${name.split(',')[0]} ${title}`);
  expect(results.map((book) => book.id)).toEqual([id]);
  expect((await demoApi.getBooks('animal farm')).count).toBe(0);
});

test('a recap stops when the reader leaves', async () => {
  const [{ id }] = books;
  const { places: [place] } = await demoApi.getBook(id);
  const controller = new AbortController();
  const types = [];
  for await (const part of demoApi.welcomeBack(id, place.chapter, place.offset, controller.signal)) {
    types.push(part.type);
    controller.abort();
  }
  expect(types).toEqual(['place']);
});

test('other places are not part of the demo', async () => {
  const [{ id }] = books;
  const { places: [place] } = await demoApi.getBook(id);
  await expect(demoApi.getBook(999)).rejects.toThrow('not part of the demo');
  await expect(demoApi.welcomeBack(id, place.chapter, 1).next()).rejects.toThrow('not part of the demo');
});

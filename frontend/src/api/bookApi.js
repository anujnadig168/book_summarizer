import axios from 'axios';
import { DEMO } from '../lib/demo';
import demoApi from './demoApi';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

/** A message for the reader, from the server's explanation where there is one. */
export const errorMessage = (error, fallback) => {
  const detail = error.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (error.code === 'ERR_NETWORK') return 'Cannot reach the book server. Is the backend running?';
  return DEMO ? error.message : fallback;
};

/** Yields one parsed object per line of a streamed response. */
export async function* readLines(stream) {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  while (true) {
    const { done, value } = await reader.read();
    buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) yield JSON.parse(line);
    if (done) break;
  }
  if (buffer.trim()) yield JSON.parse(buffer);
}

const serverApi = {
  getBooks: async (search = '', page = 1, signal) =>
    (await axios.get(`${API_URL}/api/books`, { params: { search, page }, signal })).data,

  /** Popular novels and short stories, without collected works, plays and the like */
  getStories: async (signal) => (await axios.get(`${API_URL}/api/books`, { params: { stories: true }, signal })).data.results,

  /** The cover, from a place where the browser may read its colours */
  coverUrl: (bookId) => `${API_URL}/api/books/${bookId}/cover`,

  /** { id, title, author, chapters: [{ number, title, percent }] } */
  getBook: async (bookId, signal) => (await axios.get(`${API_URL}/api/books/${bookId}`, { signal })).data,

  /** Places matching { phrase }, { percent } or { chapter } */
  locate: async (bookId, query) => (await axios.post(`${API_URL}/api/books/${bookId}/locate`, query)).data,

  /** Lets the server summarize chapters ahead of the recap. It is only a head start, so failing is fine. */
  prepare: (bookId, chapter) => axios.post(`${API_URL}/api/books/${bookId}/prepare`, { chapter }).catch(() => {}),

  /** { state, done, total } of the chapters that are summarized ahead */
  prepareStatus: async (bookId, signal) => (await axios.get(`${API_URL}/api/books/${bookId}/prepare`, { signal })).data,

  /** Yields the parts of the recap as they become ready */
  async *welcomeBack(bookId, chapter, offset, signal) {
    const response = await fetch(`${API_URL}/api/books/${bookId}/welcome-back`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chapter, offset }),
      signal,
    });
    if (!response.ok) {
      const { detail } = await response.json().catch(() => ({}));
      throw new Error(typeof detail === 'string' ? detail : 'This bookmark could not be opened.');
    }
    yield* readLines(response.body);
  },
};

export default DEMO ? demoApi : serverApi;

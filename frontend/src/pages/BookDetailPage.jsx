import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import bookApi, { errorMessage } from '../api/bookApi';
import demoApi from '../api/demoApi';
import BookmarkPicker from '../components/BookmarkPicker';
import Cover from '../components/Cover';
import PlaceList from '../components/PlaceList';
import PrepareStatus from '../components/PrepareStatus';
import Recap from '../components/Recap';
import Top from '../components/Top';
import { usePageColour } from '../lib/colours';
import { DEMO, EXAMPLE_BOOK } from '../lib/demo';
import { authorName, placeLabel, recapPath, shortTitle } from '../lib/format';
import { getShelf } from '../lib/shelf';

/** A book: its recap, or the question where the reader stopped. The example is a recap that was made ahead. */
const BookDetailPage = ({ example = false }) => {
  const params = useParams();
  const bookId = example ? EXAMPLE_BOOK : Number(params.bookId);
  const [search] = useSearchParams();
  const navigate = useNavigate();
  const [book, setBook] = useState(null);
  const [error, setError] = useState(null);
  const api = example ? demoApi : bookApi;
  const demo = DEMO || example;

  usePageColour(bookId, api.coverUrl(bookId));

  useEffect(() => {
    const controller = new AbortController();
    setBook(null);
    setError(null);
    api.getBook(bookId, controller.signal)
      .then((data) => {
        setBook({ ...data, author: authorName(data.author) });
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'This book could not be opened.'));
      });
    return () => controller.abort();
  }, [api, bookId]);

  // The bookmark is in the address, so a recap can be reloaded and the back button works.
  const chapter = Number(search.get('chapter'));
  const offset = Number(search.get('offset'));
  const hasPlace = chapter > 0 && offset > 0;
  const saved = !example && getShelf().find(({ id }) => id === bookId);
  const savedChapter = saved ? saved.place.chapter : undefined;

  useEffect(() => {
    if (book) document.title = `${hasPlace ? `Previously on ${shortTitle(book.title)}` : book.title} · Dogear`;
  }, [book, hasPlace]);

  useEffect(() => {
    // A recap does this by itself when it is done.
    if (book && !hasPlace) api.prepare(book.id, savedChapter);
  }, [api, book, hasPlace, savedChapter]);

  const pathTo = useCallback((place) => {
    const path = recapPath(bookId, place);
    return example ? path.replace(/^[^?]*/, '/example') : path;
  }, [bookId, example]);
  const openRecap = (place) => navigate(pathTo(place));

  let title = error ? 'This book didn’t open' : 'Opening book…';
  if (book) title = shortTitle(book.title);

  return (
    <>
      <Top bookId={bookId}>
        <div className={`title ${hasPlace ? 'with-strip' : ''}`}>
          <Cover key={bookId} bookId={bookId} title={book?.title} lazy={false} />
          <div>
            <h1 className={title.length > 45 ? 'long' : ''}>
              {book && hasPlace && <em>Previously on </em>}
              {title}
            </h1>
            {book && <p>{book.author}{!hasPlace && ` · ${book.chapters.length} chapters`}</p>}
            {example && <p>An example that was made ahead of time. <Link to="/">Find your own book</Link></p>}
            {book && !demo && <PrepareStatus book={book} />}
          </div>
        </div>
      </Top>
      <main className="wrap">
        {error && (
          <div className="notice error" role="alert">
            <p>{error}</p>
            <Link to={DEMO ? '/' : '/books'}>Choose another book</Link>
          </div>
        )}
        {!error && !book && <div className="lines opening" role="status" aria-label="Opening book"><i /><i /><i /></div>}
        {book && hasPlace && (
          <Recap key={book.id} book={book} chapter={chapter} offset={offset} api={api} demo={demo} keep={!example} pathTo={pathTo} />
        )}
        {book && !hasPlace && (
          <div className="picker">
            {saved && (
              <p className="notice">
                Your last bookmark: {placeLabel(saved.place)}.{' '}
                <Link to={pathTo(saved.place)}>Open its recap</Link>
              </p>
            )}
            {demo ? (
              <section className="panel">
                <h2>Where did you stop reading?</h2>
                <p className="hint">In the full app you can type a few words from any page. The demo has these bookmarks.</p>
                <PlaceList places={book.places} onPick={openRecap} />
              </section>
            ) : <BookmarkPicker book={book} onPick={openRecap} />}
          </div>
        )}
      </main>
    </>
  );
};

export default BookDetailPage;

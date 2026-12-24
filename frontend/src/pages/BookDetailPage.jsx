import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import bookApi, { errorMessage } from '../api/bookApi';
import BookmarkPicker from '../components/BookmarkPicker';
import Cover from '../components/Cover';
import PlaceList from '../components/PlaceList';
import PrepareStatus from '../components/PrepareStatus';
import Recap from '../components/Recap';
import { DEMO } from '../lib/demo';
import { authorName, placeLabel, recapPath, shortTitle } from '../lib/format';
import { getShelf } from '../lib/shelf';

const BookDetailPage = () => {
  const { bookId } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [book, setBook] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    setBook(null);
    setError(null);
    bookApi.getBook(bookId, controller.signal)
      .then((data) => {
        setBook({ ...data, author: authorName(data.author) });
      })
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'This book could not be opened.'));
      });
    return () => controller.abort();
  }, [bookId]);

  // The bookmark is in the address, so a recap can be reloaded and the back button works.
  const chapter = Number(params.get('chapter'));
  const offset = Number(params.get('offset'));
  const hasPlace = chapter > 0 && offset > 0;
  const saved = getShelf().find(({ id }) => id === Number(bookId));
  const savedChapter = saved?.place.chapter;

  useEffect(() => {
    if (book) document.title = `${hasPlace ? `Previously on ${shortTitle(book.title)}` : book.title} · Dogear`;
  }, [book, hasPlace]);

  useEffect(() => {
    // A recap does this by itself when it is done.
    if (book && !hasPlace) bookApi.prepare(book.id, savedChapter);
  }, [book, hasPlace, savedChapter]);

  const openRecap = (place) => navigate(recapPath(bookId, place));

  if (error) {
    return (
      <div className="notice error" role="alert">
        <p>{error}</p>
        <Link to="/books">Browse other books</Link>
      </div>
    );
  }

  return (
    <div className="book-page">
      <aside>
        <Cover key={bookId} bookId={bookId} title={book?.title} />
        <div>
          <h1>{book ? book.title : 'Opening book…'}</h1>
          {book && <p>{book.author}</p>}
          {book && <p className="hint">{book.chapters.length} chapters</p>}
          {book && !DEMO && <PrepareStatus book={book} />}
        </div>
      </aside>
      <div>
        {!book && <div className="lines" role="status" aria-label="Opening book"><i /><i /><i /></div>}
        {book && hasPlace && (
          <Recap
            key={`${chapter}-${offset}`}
            book={book}
            chapter={chapter}
            offset={offset}
            onChangePlace={() => navigate(`/books/${bookId}`)}
          />
        )}
        {book && !hasPlace && (
          <>
            {saved && (
              <p className="notice">
                Your last bookmark: {placeLabel(saved.place)}.{' '}
                <Link to={recapPath(bookId, saved.place)}>Open its recap</Link>
              </p>
            )}
            {DEMO ? (
              <section className="panel">
                <h2>Where did you stop reading?</h2>
                <p className="hint">In the full app you can type a few words from any page. The demo has these bookmarks.</p>
                <PlaceList places={book.places} onPick={openRecap} />
              </section>
            ) : <BookmarkPicker book={book} onPick={openRecap} />}
          </>
        )}
      </div>
    </div>
  );
};

export default BookDetailPage;

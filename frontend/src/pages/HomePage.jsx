import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import bookApi, { errorMessage } from '../api/bookApi';
import BookGrid from '../components/BookGrid';
import Cover from '../components/Cover';
import SearchBox from '../components/SearchBox';
import { DEMO } from '../lib/demo';
import { placeLabel, recapPath, timeAgo } from '../lib/format';
import { getShelf, removeFromShelf } from '../lib/shelf';

const HomePage = () => {
  const [shelf, setShelf] = useState(getShelf);
  const [popular, setPopular] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    document.title = 'Dogear';
    const controller = new AbortController();
    bookApi.getBooks('', 1, controller.signal)
      .then(({ results }) => setPopular(results.slice(0, 12)))
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'Popular books could not be loaded.'));
      });
    return () => controller.abort();
  }, []);

  return (
    <>
      <section className="hero">
        <h1>Pick your book back up</h1>
        <p>
          Tell us where your bookmark is. We’ll remind you what was happening, who was there and how
          the story got to that point, without spoiling what comes next.
        </p>
        {!DEMO && <SearchBox />}
      </section>

      {shelf.length > 0 && (
        <section>
          <h2>Continue reading</h2>
          <ul className="shelf">
            {shelf.map(({ id, title, author, place, savedAt }) => (
              <li key={id}>
                <Link to={recapPath(id, place)}>
                  <Cover bookId={id} title={title} />
                  <div>
                    <strong>{title}</strong>
                    <span>{author}</span>
                    <span>{placeLabel(place)}</span>
                    <div className="meter" aria-hidden="true"><i style={{ width: `${place.percent}%` }} /></div>
                    <span className="hint">Bookmarked {timeAgo(savedAt)}</span>
                  </div>
                </Link>
                <button
                  type="button"
                  className="remove"
                  aria-label={`Remove ${title} from this list`}
                  onClick={() => setShelf(removeFromShelf(id))}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <div className="section-head">
          <h2>{DEMO ? 'Try one of these' : 'Popular books'}</h2>
          {!DEMO && <Link to="/books">Browse all</Link>}
        </div>
        {error ? <p className="notice error">{error}</p> : <BookGrid books={popular} placeholders={DEMO ? 3 : 12} />}
      </section>
    </>
  );
};

export default HomePage;

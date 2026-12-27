import React, { useEffect, useState } from 'react';
import bookApi, { errorMessage } from '../api/bookApi';
import FirstVisit from '../components/FirstVisit';
import SearchBox from '../components/SearchBox';
import StandingBooks from '../components/StandingBooks';
import WelcomeBack from '../components/WelcomeBack';
import { DEMO } from '../lib/demo';
import { getShelf, removeFromShelf } from '../lib/shelf';
import './home.css';

const HomePage = () => {
  const [shelf, setShelf] = useState(getShelf);
  const [stories, setStories] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    document.title = 'Dogear';
    const controller = new AbortController();
    bookApi.getStories(controller.signal)
      .then(setStories)
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'Popular books could not be loaded.'));
      });
    return () => controller.abort();
  }, []);

  const returning = shelf.length > 0;
  const others = stories?.filter(({ id }) => !shelf.some((book) => book.id === id));

  const suggestions = others?.length !== 0 && (
    <section className="block">
      <div className="section-head">
        <h2>{returning ? 'Reading something else?' : 'Or pick one off the shelf'}</h2>
        {returning && !DEMO && <SearchBox />}
      </div>
      {error ? <p className="notice error">{error}</p> : <StandingBooks books={others} />}
    </section>
  );

  return returning
    ? <WelcomeBack shelf={shelf} onRemove={(id) => setShelf(removeFromShelf(id))}>{suggestions}</WelcomeBack>
    : <FirstVisit>{suggestions}</FirstVisit>;
};

export default HomePage;

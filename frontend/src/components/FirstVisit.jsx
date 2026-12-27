import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import demoApi from '../api/demoApi';
import BookPage from './BookPage';
import SearchBox from './SearchBox';
import Strip from './Strip';
import Top from './Top';
import { chapterShort } from '../lib/chapters';
import { DEMO } from '../lib/demo';
import { capitalized, recapPath } from '../lib/format';

/** The home page of someone without bookmarks: a real book to try the idea on */
const FirstVisit = ({ children }) => {
  const [example, setExample] = useState(null);
  const [place, setPlace] = useState(null);
  const [moved, setMoved] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    demoApi.getExample(controller.signal)
      .then((found) => {
        setExample(found);
        setPlace(found.places[1]);
      })
      .catch(() => {}); // The page works without the example.
    return () => controller.abort();
  }, []);

  const handleMove = (next, elsewhere) => {
    setPlace(next);
    setMoved(elsewhere);
  };

  // In the app, a real recap of this book would take minutes, so it shows one that was made ahead.
  const whole = place && example.places.find((other) => other.has_recap && other.percent >= place.percent);
  const wholePath = whole && (DEMO ? recapPath(example.id, whole) : `/example?chapter=${whole.chapter}&offset=${whole.offset}`);

  return (
    <>
      <Top className={example ? 'with-strip' : ''}>
        <div className="ask">
          <div>
            <h1>Now, where were we?</h1>
            <p>
              Put a book down months ago? Show Dogear your bookmark, and it reminds you of the story up to that page.
              Never a word about what comes after.
            </p>
          </div>
          {!DEMO && <SearchBox label="What were you reading?" />}
        </div>
        {example && <p className="try">Try it on <cite>{example.title}</cite>: drag the ribbon to where you stopped.</p>}
      </Top>
      <main className="wrap">
        {place && (
          <section aria-label="Example">
            <Strip
              chapters={example.chapters}
              place={place}
              stops={example.places}
              help={moved && `The example has ${example.places.length} bookmarks, so the ribbon went to the nearest one.`}
              onMove={handleMove}
            />
            <div className="spread try-out">
              <BookPage
                title={example.title}
                chapter={chapterShort(place.chapter_title)}
                excerpt={place.excerpt}
                finished={place.finished_chapter}
              />
              <div className="card notes">
                <p className="by-ai"><b>Dogear’s notes</b> <span>Written by AI from the chapters you’ve read. It can get things wrong.</span></p>
                <h2>What was happening</h2>
                <p className="setting">{capitalized(place.setting)}</p>
                <p>{place.happening}</p>
                <p className="more"><Link to={wholePath}>See a whole recap</Link></p>
              </div>
            </div>
          </section>
        )}
        {children}
      </main>
    </>
  );
};

export default FirstVisit;

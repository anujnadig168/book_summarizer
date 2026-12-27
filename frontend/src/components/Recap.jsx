import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { errorMessage } from '../api/bookApi';
import BookPage from './BookPage';
import ChapterNotes from './ChapterNotes';
import FindPlace from './FindPlace';
import Notes from './Notes';
import Strip from './Strip';
import { chapterInText, chapterShort, spotOf, stoppedLabel } from '../lib/chapters';
import { saveToShelf } from '../lib/shelf';
import './recap.css';

const EMPTY = { place: null, scene: null, progress: null, chapters: [], paragraphs: [], story: null, characters: [], done: null };

const addPart = (recap, { type, ...part }) => {
  if (type === 'chapter') return { ...recap, chapters: [...recap.chapters, part] };
  if (type === 'paragraphs') return { ...recap, paragraphs: [...recap.paragraphs, ...part.paragraphs] };
  if (type === 'character') return { ...recap, characters: [...recap.characters, part] };
  return { ...recap, [type]: part };
};

const isSame = (a, b) => a?.chapter === b?.chapter && a?.offset === b?.offset;

const restLabel = ({ chapter_title: title, finished_chapter: finished, minutes_left: minutes }) => {
  if (finished) return null;
  return `The rest of ${chapterInText(title)} is still to come${minutes ? `, about ${minutes} ${minutes === 1 ? 'minute' : 'minutes'} of reading` : ''}.`;
};

/** The bookmarks of the demo, where there is no server to find other ones */
const DemoPlaces = ({ places, now, pathTo }) => (
  <p className="find">
    The demo has these bookmarks:{' '}
    {places.map((place, index) => (
      <React.Fragment key={place.chapter}>
        {index > 0 && ', '}
        {isSame(place, now) ? <b>{chapterShort(place.chapter_title)}</b> : <Link to={pathTo(place)}>{chapterShort(place.chapter_title)}</Link>}
      </React.Fragment>
    ))}. In the full app, you can type a few words from any page.
  </p>
);

/**
 * The recap up to a bookmark: the page of the book where the reader stopped, and next to it what the AI wrote.
 * The api is the server's, or the demo's when there are only recaps that were made ahead (demo).
 */
const Recap = ({ book, chapter, offset, api, demo, keep, pathTo }) => {
  const navigate = useNavigate();
  const { state } = useLocation();
  const [recap, setRecap] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [open, setOpen] = useState(null);
  const [person, setPerson] = useState(null);
  const [moveError, setMoveError] = useState(null);
  const page = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      // The old place stays until the new one is there, so that the page does not jump.
      setRecap(({ place }) => ({ ...EMPTY, place }));
      setError(null);
      setMoveError(null);
      setOpen(null);
      try {
        let finished = false;
        let place = null;
        for await (const part of api.welcomeBack(book.id, chapter, offset, controller.signal)) {
          if (controller.signal.aborted) return;
          if (part.type === 'error') throw new Error(part.message);
          if (part.type === 'place') place = part;
          if (part.type === 'done') finished = true;
          if (keep && part.type === 'place') saveToShelf(book, place);
          if (keep && part.type === 'scene') saveToShelf(book, place, part.setting);
          setRecap((current) => addPart(current, part));
        }
        if (!finished) throw new Error('The connection was lost.');
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof TypeError ? 'Cannot reach the book server. Is the backend running?' : err.message);
        }
      }
    };
    load();
    return () => controller.abort();
  }, [api, book, chapter, offset, keep, attempt]);

  // The page of the book stays in sight next to the notes. One that is taller than the window shows its end.
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      entry.target.style.setProperty('--tall', `${entry.target.offsetHeight}px`);
    });
    observer.observe(page.current);
    return () => observer.disconnect();
  }, []);

  const { place, chapters, characters } = recap;
  const chapterTitle = useCallback((number) => book.chapters[number - 1].title, [book]);
  const handleOpen = useCallback((number) => setOpen((now) => (now === number ? null : number)), []);

  const moveTo = (next, moved) => {
    if (isSame(next, { chapter, offset })) return;
    setRecap({ ...EMPTY, place: next });
    navigate(pathTo(next), { state: { from: place, moved } });
  };

  const handleMove = async (target, moved) => {
    if (demo) {
      moveTo(target, moved);
      return;
    }
    setMoveError(null);
    try {
      const [found] = await api.locate(book.id, target.finished ? { chapter: target.number } : { percent: target.percent });
      moveTo(found);
    } catch (err) {
      setMoveError(errorMessage(err, 'Your bookmark could not be moved. Please try again.'));
    }
  };

  let help = place && 'Click a chapter to look back at it, or drag the ribbon to change your place.';
  if (moveError) {
    help = <span role="alert">{moveError}</span>;
  } else if (state?.from) {
    const { from, moved } = state;
    help = (
      <>
        {moved && 'The demo only has a few bookmarks, so the ribbon went to the nearest one. '}
        Your bookmark was {stoppedLabel(spotOf(book.chapters, from), from.chapter_title)}.{' '}
        <button type="button" className="link" onClick={() => navigate(pathTo(from))}>Put it back</button>
      </>
    );
  }

  return (
    <>
      <Strip
        chapters={book.chapters}
        place={place}
        stops={demo ? book.places : undefined}
        open={open}
        marked={person?.chapters}
        failed={Boolean(error)}
        help={help}
        onOpen={handleOpen}
        onMove={handleMove}
      />
      <ChapterNotes
        book={book}
        open={open}
        place={place}
        chapters={chapters}
        characters={characters}
        working={!recap.story && !error}
        onOpen={setOpen}
      />
      <div className="spread">
        <section className="book-side" ref={page} aria-label="The last lines you read, from the book">
          {place ? (
            <BookPage
              title={book.title}
              chapter={chapterShort(place.chapter_title)}
              excerpt={place.excerpt}
              finished={place.finished_chapter}
              rest={restLabel(place)}
            />
          ) : !error && <div className="lines" role="status" aria-label="Opening your bookmark"><i /><i /><i /></div>}
          {demo ? <DemoPlaces places={book.places} now={place} pathTo={pathTo} /> : <FindPlace book={book} onPick={moveTo} />}
        </section>
        <Notes
          key={`${chapter}-${offset}`}
          recap={recap}
          error={error}
          demo={demo}
          chapterTitle={chapterTitle}
          onRetry={() => setAttempt(attempt + 1)}
          onPerson={setPerson}
        />
      </div>
    </>
  );
};

export default Recap;

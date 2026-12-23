import React, { useEffect, useState } from 'react';
import bookApi from '../api/bookApi';
import { placeLabel, shortTitle } from '../lib/format';
import { saveToShelf } from '../lib/shelf';

const EMPTY = { place: null, scene: null, progress: null, chapters: [], paragraphs: [], story: null };

const LENGTHS = [
  ['short', 'In short'],
  ['full', 'In full'],
  ['chapters', 'By chapter'],
];

const addPart = (recap, { type, ...part }) => {
  if (type === 'chapter') return { ...recap, chapters: [...recap.chapters, part] };
  if (type === 'paragraphs') return { ...recap, paragraphs: [...recap.paragraphs, ...part.paragraphs] };
  return { ...recap, [type]: part };
};

const Loading = ({ label }) => (
  <div className="lines" role="status" aria-label={label}><i /><i /><i /></div>
);

const Recap = ({ book, chapter, offset, onChangePlace }) => {
  const [recap, setRecap] = useState(EMPTY);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [length, setLength] = useState('short');

  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      setRecap(EMPTY);
      setError(null);
      try {
        let finished = false;
        for await (const part of bookApi.welcomeBack(book.id, chapter, offset, controller.signal)) {
          if (controller.signal.aborted) return;
          if (part.type === 'error') throw new Error(part.message);
          if (part.type === 'place') saveToShelf(book, part);
          if (part.type === 'story') finished = true;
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
  }, [book, chapter, offset, attempt]);

  const { place, scene, progress, chapters, paragraphs, story } = recap;
  const showProgress = !story && !error && progress;

  return (
    <div className="recap">
      <h2 className="recap-title">Previously on <cite>{shortTitle(book.title)}</cite>…</h2>
      <div className="bookmark-bar">
        <span>{place ? placeLabel(place) : 'Opening your bookmark…'}</span>
        <button type="button" className="link-button" onClick={onChangePlace}>Change bookmark</button>
        {place && <div className="meter" aria-hidden="true"><i style={{ width: `${place.percent}%` }} /></div>}
      </div>

      {error && (
        <div className="notice error" role="alert">
          <p>{error} Finished parts are saved, so trying again continues from here.</p>
          <button type="button" className="button" onClick={() => setAttempt(attempt + 1)}>Try again</button>
        </div>
      )}

      {place && (
        <section>
          <h2>The last lines you read</h2>
          <blockquote>{place.excerpt}</blockquote>
        </section>
      )}

      {place && (scene || !error) && (
        <section>
          <h2>What was happening</h2>
          {scene ? (
            <>
              {scene.setting && <p className="setting">{scene.setting}</p>}
              <p>{scene.happening}</p>
              {scene.people.length > 0 && (
                <ul className="people" aria-label="Who is there">
                  {scene.people.map(({ name, note }) => (
                    <li key={name}><strong>{name}</strong><span>{note}</span></li>
                  ))}
                </ul>
              )}
            </>
          ) : <Loading label="Recalling the last scene" />}
        </section>
      )}

      {(progress || story) && (
        <section>
          <div className="section-head">
            <h2>The story so far</h2>
            <div className="segmented" role="group" aria-label="Length of the recap">
              {LENGTHS.map(([value, label]) => (
                <button key={value} type="button" aria-pressed={length === value} onClick={() => setLength(value)}>
                  {label}
                </button>
              ))}
            </div>
          </div>

          {showProgress && (
            <div className="progress">
              <label htmlFor="progress">
                {progress.done < progress.total
                  ? `Going over chapter ${progress.done + 1} of ${progress.total}`
                  : 'Putting it all together'}
              </label>
              <progress id="progress" value={progress.done} max={progress.total + 1} />
              <p className="hint">
                This takes a while the first time, and is quick after that.
                {length !== 'chapters' && ' Finished chapters are already under “By chapter”.'}
              </p>
            </div>
          )}

          {length === 'short' && story && <p className="lead">{story.short}</p>}
          {length === 'full' && paragraphs.map((paragraph, index) => <p key={index}>{paragraph}</p>)}
          {length === 'chapters' && (
            <div className="chapters">
              {/* The most recent chapter matters most, so it comes first. */}
              {[...chapters].reverse().map(({ number, title, summary }, index) => (
                <details key={number} open={index === 0}>
                  <summary>{title}</summary>
                  <p>{summary}</p>
                </details>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
};

export default Recap;

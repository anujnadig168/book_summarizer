import React, { useState } from 'react';
import bookApi, { errorMessage } from '../api/bookApi';
import { lastWords, placeLabel } from '../lib/format';

const WAYS = [
  ['phrase', 'A few words'],
  ['chapter', 'Chapter'],
  ['percent', 'Percentage'],
];

const BookmarkPicker = ({ book, onPick }) => {
  const [way, setWay] = useState('phrase');
  const [phrase, setPhrase] = useState('');
  const [chapter, setChapter] = useState(1);
  const [percent, setPercent] = useState(25);
  const [places, setPlaces] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);

  const reset = () => {
    setPlaces(null);
    setError(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    reset();
    setSearching(true);
    try {
      const found = await bookApi.locate(book.id, { [way]: { phrase, chapter, percent }[way] });
      // A chapter is unmistakable. The other ways need a look at the text to be sure.
      if (way === 'chapter') onPick(found[0]);
      else setPlaces(found);
    } catch (err) {
      setError(errorMessage(err, 'Something went wrong. Please try again.'));
    } finally {
      setSearching(false);
    }
  };

  return (
    <section className="panel">
      <h2>Where did you stop reading?</h2>
      <div className="segmented" role="group" aria-label="How to find your place">
        {WAYS.map(([value, label]) => (
          <button key={value} type="button" aria-pressed={way === value} onClick={() => { setWay(value); reset(); }}>
            {label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit}>
        {way === 'phrase' && (
          <>
            <label htmlFor="phrase">Type a few words in a row from the page you’re on</label>
            <div className="inline-form">
              <input
                id="phrase"
                value={phrase}
                maxLength={500}
                onChange={(e) => { setPhrase(e.target.value); reset(); }}
                placeholder="Five or more words work best"
                autoComplete="off"
                required
              />
              <button className="button" disabled={searching}>Find my place</button>
            </div>
          </>
        )}
        {way === 'chapter' && (
          <>
            <label htmlFor="chapter">The last chapter you finished</label>
            <div className="inline-form">
              <select id="chapter" value={chapter} onChange={(e) => setChapter(Number(e.target.value))}>
                {book.chapters.map(({ number, title }) => (
                  <option key={number} value={number}>{title}</option>
                ))}
              </select>
              <button className="button" disabled={searching}>Catch me up</button>
            </div>
          </>
        )}
        {way === 'percent' && (
          <>
            <label htmlFor="percent">How far you are: <strong>{percent}%</strong></label>
            <div className="inline-form">
              <input
                id="percent"
                type="range"
                min="1"
                max="100"
                value={percent}
                onChange={(e) => { setPercent(Number(e.target.value)); reset(); }}
              />
              <button className="button" disabled={searching}>Find my place</button>
            </div>
          </>
        )}
      </form>

      <div aria-live="polite">
        {error && <p className="notice error">{error}</p>}
        {places?.length === 0 && (
          <p className="notice">
            Those words aren’t in this edition. Try a different sentence, or pick a chapter instead.
          </p>
        )}
        {places?.length > 0 && (
          <>
            <p className="hint">{places.length === 1 ? 'Is this where you stopped?' : 'This appears more than once. Which one is it?'}</p>
            <ul className="places">
              {places.map((place) => (
                <li key={`${place.chapter}-${place.offset}`}>
                  <button type="button" onClick={() => onPick(place)}>
                    <span className="place-label">{placeLabel(place)}</span>
                    <q>{lastWords(place.excerpt, 220)}</q>
                    <span className="place-action">Catch me up from here</span>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </section>
  );
};

export default BookmarkPicker;

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import bookApi, { errorMessage } from '../api/bookApi';
import PlaceList from './PlaceList';

/** Moves the bookmark to a few words that the reader types */
const FindPlace = ({ book, onPick }) => {
  const [phrase, setPhrase] = useState('');
  const [places, setPlaces] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);

  const reset = () => {
    setPlaces(null);
    setError(null);
  };

  const pick = (place) => {
    setPhrase('');
    reset();
    onPick(place);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    reset();
    setSearching(true);
    try {
      const found = await bookApi.locate(book.id, { phrase });
      // The page above shows the words, so a single match needs no question first.
      if (found.length === 1) pick(found[0]);
      else setPlaces(found);
    } catch (err) {
      setError(errorMessage(err, 'Something went wrong. Please try again.'));
    } finally {
      setSearching(false);
    }
  };

  return (
    <form className="find" onSubmit={handleSubmit}>
      <label htmlFor="phrase">Not the right spot? Type a few words from the page you’re on.</label>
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
        <button className="button" disabled={searching}>Find</button>
      </div>
      <div aria-live="polite">
        {error && <p className="message">{error}</p>}
        {places?.length === 0 && <p className="message">Those words aren’t in this edition. Try a different sentence.</p>}
        {places?.length > 0 && (
          <>
            <p className="message">This appears more than once. Which one is it?</p>
            <PlaceList places={places} onPick={pick} />
          </>
        )}
      </div>
      <p className="message"><Link to={`/books/${book.id}`}>Pick a chapter or a percentage instead</Link></p>
    </form>
  );
};

export default FindPlace;

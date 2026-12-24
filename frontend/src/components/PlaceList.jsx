import React from 'react';
import { lastWords, placeLabel } from '../lib/format';

/** Places in a book to choose from, each with the words before it */
const PlaceList = ({ places, onPick }) => (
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
);

export default PlaceList;

import React from 'react';
import { Link } from 'react-router-dom';
import bookApi from '../api/bookApi';
import Cover from './Cover';
import { chapterInText } from '../lib/chapters';
import { useColour } from '../lib/colours';
import { capitalized, recapPath, shortTitle, timeAgo } from '../lib/format';

/** How far a book was read: a thin line in the colour of its cover, with a small ribbon */
const Line = ({ bookId, percent }) => {
  const [hue, saturation] = useColour(bookId, bookApi.coverUrl(bookId)) ?? [];
  const colour = hue === undefined ? {} : {
    '--h': hue,
    '--s': `${saturation}%`,
    // Dark yellow would look olive.
    ...(hue > 40 && hue < 70 && { '--l': '42%' }),
  };
  return <span className="line" style={{ ...colour, '--at': percent / 100 }} aria-hidden="true" />;
};

/** The other books that the reader put down */
const WaitingBooks = ({ books, onRemove }) => (
  <ul className="waiting">
    {books.map(({ id, title, place, setting, savedAt }) => (
      <li key={id}>
        <Link to={recapPath(id, place)}>
          <Cover bookId={id} title={shortTitle(title)} />
          <span>
            <b>{shortTitle(title)}</b>
            <small>{capitalized([setting, chapterInText(place.chapter_title), timeAgo(savedAt)].filter(Boolean).join(' · '))}</small>
          </span>
          <Line bookId={id} percent={place.percent} />
          <span className="percent">{Math.round(place.percent)}%</span>
        </Link>
        <button type="button" className="remove" aria-label={`Remove ${title} from this list`} onClick={() => onRemove(id)}>×</button>
      </li>
    ))}
  </ul>
);

export default WaitingBooks;

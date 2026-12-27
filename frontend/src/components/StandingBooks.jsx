import React from 'react';
import { Link } from 'react-router-dom';
import Cover from './Cover';
import { authorNames, shortTitle } from '../lib/format';

const COUNT = 8; // wide windows show the first six, so that they fill one row

/** Books on a shelf. The corner of the one under the pointer folds over. */
const StandingBooks = ({ books }) => (
  <ul className="standing" aria-busy={!books}>
    {(books?.slice(0, COUNT) ?? Array(COUNT).fill(null)).map((book, index) => (
      <li key={book?.id ?? index}>
        {book ? (
          <Link to={`/books/${book.id}`}>
            <span className="stand"><Cover bookId={book.id} title={shortTitle(book.title)} /></span>
            <b>{shortTitle(book.title)}</b>
            <span>{authorNames(book.authors)}</span>
          </Link>
        ) : <span className="stand"><span className="cover loading" /></span>}
      </li>
    ))}
  </ul>
);

export default StandingBooks;

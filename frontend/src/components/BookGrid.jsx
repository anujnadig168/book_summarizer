import React from 'react';
import { Link } from 'react-router-dom';
import Cover from './Cover';
import { authorNames } from '../lib/format';

/** Books from the catalogue, or placeholders while there are none yet. */
const BookGrid = ({ books, placeholders = 12 }) => (
  <ul className="book-grid" aria-busy={!books}>
    {books
      ? books.map(({ id, title, authors }) => (
          <li key={id}>
            <Link to={`/books/${id}`} className="book-card">
              <Cover bookId={id} title={title} />
              <strong>{title}</strong>
              <span>{authorNames(authors)}</span>
            </Link>
          </li>
        ))
      : Array.from({ length: placeholders }, (_, index) => (
          <li key={index}><div className="cover loading" /></li>
        ))}
  </ul>
);

export default BookGrid;

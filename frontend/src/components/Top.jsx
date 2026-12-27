import React from 'react';
import Header from './Header';
import { coverUrl } from '../lib/format';

/** The coloured top of every page, with the cover of a book behind it if there is one */
const Top = ({ bookId, className = '', children }) => (
  <header className={`top ${className}`}>
    <div className="band" style={bookId ? { '--cover': `url(${coverUrl(bookId)})` } : undefined} />
    <div className="wrap">
      <Header />
      {children}
    </div>
  </header>
);

export default Top;

import React from 'react';
import { Link, NavLink } from 'react-router-dom';

const Header = () => (
  <header className="site-header">
    <div className="container">
      <Link to="/" className="logo">
        <svg viewBox="0 0 16 22" width="14" height="20" aria-hidden="true">
          <path d="M1 0h14v22l-7-5.5L1 22z" fill="currentColor" />
        </svg>
        BookSummarizer
      </Link>
      <nav>
        <NavLink to="/" end>Home</NavLink>
        <NavLink to="/books">Browse</NavLink>
        <NavLink to="/about">About</NavLink>
      </nav>
    </div>
  </header>
);

export default Header;

import React from 'react';
import { Link, NavLink } from 'react-router-dom';
import { DEMO } from '../lib/demo';

const Header = () => (
  <header className="site-header">
    <div className="container">
      <Link to="/" className="logo">
        <svg viewBox="2 0 19 24" width="19" height="24" aria-hidden="true">
          <path d="M5 0h6l10 10v11a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3V3a3 3 0 0 1 3-3z" fill="currentColor" />
          <path d="M11 0l10 10h-8a2 2 0 0 1-2-2z" fill="#fff" fillOpacity="0.65" />
        </svg>
        Dogear
      </Link>
      <nav>
        <NavLink to="/" end>Home</NavLink>
        {!DEMO && <NavLink to="/books">Browse</NavLink>}
        <NavLink to="/about">About</NavLink>
      </nav>
    </div>
  </header>
);

export default Header;

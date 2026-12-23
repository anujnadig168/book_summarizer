import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';

const SearchBox = ({ initial = '' }) => {
  const [term, setTerm] = useState(initial);
  const navigate = useNavigate();

  const handleSubmit = (e) => {
    e.preventDefault();
    navigate(term.trim() ? `/books?search=${encodeURIComponent(term.trim())}` : '/books');
  };

  return (
    <form className="inline-form" role="search" onSubmit={handleSubmit}>
      <input
        type="search"
        aria-label="Search by title or author"
        placeholder="Search by title or author"
        value={term}
        onChange={(e) => setTerm(e.target.value)}
      />
      <button className="button">Search</button>
    </form>
  );
};

export default SearchBox;

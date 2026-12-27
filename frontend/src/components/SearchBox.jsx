import React, { useId, useState } from 'react';
import { useNavigate } from 'react-router-dom';

const SearchBox = ({ initial = '', label }) => {
  const [term, setTerm] = useState(initial);
  const navigate = useNavigate();
  const id = useId();

  const handleSubmit = (e) => {
    e.preventDefault();
    navigate(term.trim() ? `/books?search=${encodeURIComponent(term.trim())}` : '/books');
  };

  return (
    <form className="search" role="search" onSubmit={handleSubmit}>
      {label && <label htmlFor={id}>{label}</label>}
      <div className="inline-form">
        <input
          id={id}
          type="search"
          aria-label={label ? undefined : 'Search by title or author'}
          placeholder="Title or author"
          value={term}
          onChange={(e) => setTerm(e.target.value)}
        />
        <button className="button">Find it</button>
      </div>
    </form>
  );
};

export default SearchBox;

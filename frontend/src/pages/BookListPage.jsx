import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import bookApi, { errorMessage } from '../api/bookApi';
import BookGrid from '../components/BookGrid';
import SearchBox from '../components/SearchBox';
import Top from '../components/Top';

const PER_PAGE = 32; // fixed by the catalogue

const BookListPage = () => {
  // Kept in the address, so that going back from a book returns to the same results.
  const [params, setParams] = useSearchParams();
  const search = params.get('search') || '';
  const page = Math.max(1, Number(params.get('page')) || 1);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    document.title = 'Browse books · Dogear';
    const controller = new AbortController();
    setResult(null);
    setError(null);
    bookApi.getBooks(search, page, controller.signal)
      .then(setResult)
      .catch((err) => {
        if (!controller.signal.aborted) setError(errorMessage(err, 'Books could not be loaded. Please try again.'));
      });
    return () => controller.abort();
  }, [search, page]);

  const totalPages = result ? Math.ceil(result.count / PER_PAGE) : 0;
  const goTo = (next) => {
    setParams({ ...(search && { search }), page: next });
    window.scrollTo(0, 0);
  };

  return (
    <>
      <Top>
        <div className="page-head">
          <h1>{search ? `Results for “${search}”` : 'Browse books'}</h1>
          <SearchBox key={search} initial={search} />
        </div>
      </Top>
      <main className="wrap">
        {!result && !error && (
          <p className="hint" role="status">Searching the library…</p>
        )}
        {error && <p className="notice error">{error}</p>}
        {!error && result?.results.length !== 0 && <BookGrid books={result?.results} placeholders={18} />}
        {result?.results.length === 0 && (
          <p className="notice">
            No books found. Check the spelling, or search for the author’s last name. The library is Project Gutenberg, which
            mostly has books that are out of copyright in the United States, so many books from after 1930 are missing.
          </p>
        )}
        {totalPages > 1 && (
          <nav className="pagination" aria-label="Pages">
            <button type="button" className="button secondary" disabled={page <= 1} onClick={() => goTo(page - 1)}>
              Previous
            </button>
            <span>Page {page} of {totalPages.toLocaleString('en')}</span>
            <button type="button" className="button secondary" disabled={page >= totalPages} onClick={() => goTo(page + 1)}>
              Next
            </button>
          </nav>
        )}
      </main>
    </>
  );
};

export default BookListPage;

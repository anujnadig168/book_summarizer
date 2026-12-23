import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import bookApi from '../api/bookApi';

const BookDetailPage = () => {
  const { bookId } = useParams();
  const navigate = useNavigate();
  const [book, setBook] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [chapters, setChapters] = useState(null);
  const [chapter, setChapter] = useState(1);
  const [summarizing, setSummarizing] = useState(false);
  const [summary, setSummary] = useState(null);
  const [summaryError, setSummaryError] = useState(null);

  useEffect(() => {
    const loadBookDetails = async () => {
      try {
        setLoading(true);
        const bookData = await bookApi.getBookById(bookId);
        setBook(bookData);
        setLoading(false);
      } catch (err) {
        setError('Failed to load book details. Please try again later.');
        setLoading(false);
        console.error('Error loading book details:', err);
      }
    };

    const loadChapters = async () => {
      try {
        setChapters(await bookApi.getChapters(bookId));
      } catch (err) {
        setSummaryError(err.response?.data?.detail || 'Failed to load the chapters of this book.');
      }
    };

    loadBookDetails();
    loadChapters();
  }, [bookId]);

  const handleSummarize = async () => {
    try {
      setSummarizing(true);
      setSummary(null);
      setSummaryError(null);
      setSummary(await bookApi.summarizeBook(bookId, chapter));
    } catch (err) {
      setSummaryError(
        err.response?.data?.detail || 'Failed to generate summary. Please try again later.'
      );
    } finally {
      setSummarizing(false);
    }
  };

  const handleGoBack = () => {
    navigate(-1);
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex flex-col items-center justify-center my-8">
          <div className="animate-spin rounded-full h-16 w-16 border-4 border-indigo-300 border-t-indigo-600"></div>
          <p className="mt-4 text-gray-600">Loading book details...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded mb-4">
          {error}
        </div>
        <button
          onClick={handleGoBack}
          className="text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
        >
          <span>← Back to books</span>
        </button>
      </div>
    );
  }

  if (!book) {
    return (
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="text-center py-8">
          <p className="text-gray-500">Book not found.</p>
        </div>
        <button
          onClick={handleGoBack}
          className="text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
        >
          <span>← Back to books</span>
        </button>
      </div>
    );
  }

  return (
    <div style={{ marginLeft: '40px' }} className="max-w-4xl mx-auto px-8 sm:px-10 lg:px-12 py-8">
      <button
        onClick={handleGoBack}
        className="text-indigo-600 hover:text-indigo-800 flex items-center gap-1 mb-6"
      >
        <span>← Back to books</span>
      </button>

      <div className="bg-white shadow overflow-hidden sm:rounded-lg">
        <div className="px-8 py-6 sm:px-10">
          <div className="flex flex-col md:flex-row">
            <div className="flex-grow">
              <h3 className="text-2xl font-bold leading-6 text-gray-900">{book.title}</h3>
              <p className="mt-1 max-w-2xl text-sm text-gray-500">
                {book.authors && book.authors.length > 0
                  ? book.authors.map((author) => author.name).join(', ')
                  : 'Unknown Author'}
              </p>
            </div>
            {book.formats && book.formats['image/jpeg'] && (
              <div className="mt-4 md:mt-0 flex justify-center">
                <img
                  src={book.formats['image/jpeg']}
                  alt={book.title}
                  className="h-48 w-auto object-cover shadow-md rounded-md"
                />
              </div>
            )}
          </div>
        </div>
        <div className="border-t border-gray-200 px-8 py-6 sm:px-10">
          <div className="flex flex-col space-y-4">
            <div>
              <label
                htmlFor="chapter"
                className="block text-sm font-medium text-gray-700 mb-1"
              >
                Summarize the book up to the end of:
              </label>
              <div className="mt-1">
                <select
                  id="chapter"
                  value={chapter}
                  onChange={(e) => setChapter(Number(e.target.value))}
                  disabled={!chapters}
                  className="shadow-sm focus:ring-indigo-500 focus:border-indigo-500 block sm:text-sm border-gray-300 rounded-md"
                >
                  {chapters ? (
                    chapters.map(({ number, title }) => (
                      <option key={number} value={number}>{title}</option>
                    ))
                  ) : (
                    <option>{summaryError ? 'Chapters unavailable' : 'Loading chapters...'}</option>
                  )}
                </select>
              </div>
            </div>
            
            <div className="mt-4">
              <div>
                <button
                  onClick={handleSummarize}
                  disabled={summarizing || !chapters}
                  style={{ width: '150px', minWidth: '100px', height: '35px', minHeight: '35px' }}
                  className={`inline-flex justify-center items-center rounded-md border border-transparent shadow-md px-10 py-2 text-sm font-medium text-white transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-teal-500 ${
                    summarizing
                      ? 'bg-teal-400 cursor-not-allowed'
                      : 'bg-teal-600 hover:bg-teal-700'
                  }`}
              >
                {summarizing ? (
                  <div className="flex items-center justify-center w-full">
                    <div className="flex items-center space-x-2">
                      <div className="flex space-x-1">
                        <div className="w-3 h-3 bg-white rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                        <div className="w-3 h-3 bg-white rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                        <div className="w-3 h-3 bg-white rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                      </div>
                      <span className="ml-2">Creating AI Summary</span>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center space-x-4">
                    <span className="mr-5">✨</span>
                    <span>Generate Summary</span>
                  </div>
                )}
                </button>
              </div>
              {summarizing && (
                <p className="mt-2 text-sm text-gray-500">
                  The first summary of a book can take several minutes. Finished chapters are saved.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      {summaryError && (
        <div className="mt-8 bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
          {summaryError}
        </div>
      )}

      {/* Summary section */}
      {summary && (
        <div className="mt-8 bg-white shadow overflow-hidden sm:rounded-lg">
          <div className="px-4 py-5 sm:px-6">
            <h3 className="text-lg leading-6 font-medium text-gray-900">
              Summary up to {summary.chapters[summary.chapters.length - 1].title}
            </h3>
            <p className="mt-1 max-w-2xl text-sm text-gray-500">
              AI-generated summary of "{summary.book_title}" by {summary.author}
            </p>
          </div>
          <div className="border-t border-gray-200 px-8 py-6 sm:px-10">
            <p className="text-gray-700 whitespace-pre-line">{summary.summary}</p>
            {summary.chapters.map(({ number, title, summary: chapterSummary }) => (
              <details key={number} className="mt-4">
                <summary className="text-sm font-medium text-gray-900">{title}</summary>
                <p className="mt-1 text-gray-700 whitespace-pre-line text-sm">{chapterSummary}</p>
              </details>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default BookDetailPage;

import React from 'react';
import { Link } from 'react-router-dom';
import bookApi from '../api/bookApi';
import BookPage from './BookPage';
import Cover from './Cover';
import Top from './Top';
import WaitingBooks from './WaitingBooks';
import { chapterInText, chapterShort } from '../lib/chapters';
import { usePageColour } from '../lib/colours';
import { capitalized, lastSentences, recapPath, shortTitle, timeAgo } from '../lib/format';

/** The home page of someone with a bookmark: the page where they stopped, and their other books */
const WelcomeBack = ({ shelf, onRemove, children }) => {
  const [{ id, title, author, place, setting, savedAt }, ...others] = shelf;
  usePageColour(id, bookApi.coverUrl(id));

  const where = `${place.finished_chapter ? 'at the end of' : 'partway through'} ${chapterInText(place.chapter_title)}`;

  return (
    <>
      <Top bookId={id} className="back">
        <div className="hero">
          <div>
            <h1>Now, where were we?</h1>
            <p className="answer">{capitalized(setting || where)}, {timeAgo(savedAt)}.</p>
            <p className="which"><cite>{shortTitle(title)}</cite> by {author}{setting && `, ${where}`}</p>
            <div className="acts">
              <Link className="button cta" to={recapPath(id, place)}>Catch me up</Link>
              <Link to={`/books/${id}`}>I’ve read further</Link>
              <button type="button" className="link" onClick={() => onRemove(id)}>I’m done with it</button>
            </div>
          </div>
          <div className="open-book">
            <Cover key={id} bookId={id} title={title} lazy={false} />
            <BookPage
              title={title}
              chapter={chapterShort(place.chapter_title)}
              excerpt={lastSentences(place.excerpt, 340)}
              finished={place.finished_chapter}
            />
          </div>
        </div>
      </Top>
      <main className="wrap">
        {others.length > 0 && (
          <section className="block">
            <h2>Also waiting for you</h2>
            <WaitingBooks books={others} onRemove={onRemove} />
          </section>
        )}
        {children}
      </main>
    </>
  );
};

export default WelcomeBack;

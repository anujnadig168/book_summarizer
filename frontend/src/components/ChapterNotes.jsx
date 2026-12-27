import React, { useEffect, useRef, useState } from 'react';
import { chapterName } from '../lib/chapters';

/** What the AI wrote about one chapter, which opens under the strip */
const ChapterNotes = ({ book, open, place, chapters, characters, working, onOpen }) => {
  const [shown, setShown] = useState(null); // stays while the box closes
  const card = useRef(null);

  useEffect(() => {
    if (!open) return;
    setShown(open);
    // When the strip is at the top of the window, the box may be out of sight above it.
    if (card.current.getBoundingClientRect().top < 0) card.current.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [open]);

  const number = open ?? shown;
  const summary = chapters.find((chapter) => chapter.number === number)?.summary;
  const partly = number === place?.chapter && !place.finished_chapter;
  const names = characters.filter((who) => who.chapters.includes(number)).map(({ name }) => name);
  const nothing = working
    ? 'Dogear is still reading this chapter. Its notes will be here soon.'
    : 'You’ve only read a few lines of this chapter, so there are no notes on it yet.';

  const close = () => {
    onOpen(null);
    document.getElementById(`chapter-${number}`)?.focus();
  };

  return (
    <div className={`chapter-notes ${open ? 'open' : ''}`}>
      <div>
        <article className="card" ref={card} aria-live="polite">
          {number && (
            <>
              <p className="by-ai"><b>Dogear’s notes</b> <span>on {partly ? 'this chapter, up to where you stopped' : 'one chapter'}</span></p>
              <h2>{chapterName(book.chapters[number - 1].title)}</h2>
              <p className="summary">{summary ?? nothing}</p>
              {summary && names.length > 0 && <p className="hint">Mentioned: {names.join(', ')}</p>}
              <div className="turn">
                <button type="button" className="link" disabled={number === 1} onClick={() => onOpen(number - 1)}>Earlier chapter</button>
                <button type="button" className="link" disabled={number === place?.chapter} onClick={() => onOpen(number + 1)}>Later chapter</button>
                <button type="button" className="link" onClick={close}>Close</button>
              </div>
            </>
          )}
        </article>
      </div>
    </div>
  );
};

export default ChapterNotes;

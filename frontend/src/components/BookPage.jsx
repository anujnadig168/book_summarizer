import React from 'react';

/** A page of the book itself, up to the words where the reader stopped. Only what the author wrote goes on it. */
const BookPage = ({ title, chapter, excerpt, finished, rest }) => {
  const paragraphs = excerpt.split(/\n\s*\n/);
  return (
    <div className={`stack ${finished ? '' : 'middle'}`}>
      <div className="leaf">
        <p className="running"><span>{title}</span><span>{chapter}</span></p>
        <blockquote>
          {paragraphs.map((text, index) => (
            <p key={index}>
              {text.trim()}
              {/* The ribbon stays on the line of the last word. */}
              {!finished && index === paragraphs.length - 1 && <>{'\u2060'}<i className="stop" /></>}
            </p>
          ))}
        </blockquote>
        <p className="here">You stopped here</p>
        {rest && <p className="rest">{rest}</p>}
      </div>
    </div>
  );
};

export default BookPage;

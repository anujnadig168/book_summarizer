import React, { useEffect, useMemo, useRef, useState } from 'react';
import { chapterShort } from '../lib/chapters';
import { firstSentences, mentionedLabel } from '../lib/format';
import { nameFinder } from '../lib/names';

const LENGTHS = [
  ['short', 'In short'],
  ['full', 'In full'],
];

const Loading = ({ label }) => (
  <div className="lines" role="status" aria-label={label}><i /><i /><i /></div>
);

/** Who someone is, next to their name. On small screens, at the bottom of the window. */
const PersonNote = ({ person: { who, top, left }, chapterTitle, onClose }) => {
  const chapters = who.chapters.map((number) => chapterShort(chapterTitle(number)));
  return (
    <aside className="person" style={{ '--top': `${top}px`, '--left': `${left}px` }} role="status">
      <h3>{who.name}</h3>
      {who.about && <p>{firstSentences(who.about, 2)}</p>}
      <p className="hint">
        {chapters.length > 1 ? `From ${chapters[0]} to ${chapters[chapters.length - 1]}` : `Only in ${chapters[0]}`}, marked on the pages above.
      </p>
      <button type="button" className="close" aria-label="Close" onClick={onClose}>×</button>
    </aside>
  );
};

/** Everything that the AI wrote about the story up to the bookmark, on a card of its own */
const Notes = ({ recap, error, demo, chapterTitle, onRetry, onPerson }) => {
  const { place, scene, progress, paragraphs, story, characters, done } = recap;
  const [length, setLength] = useState('short');
  const [person, setPerson] = useState(null); // { id of the name that was clicked, who, top, left }
  const card = useRef(null);

  // Only when all characters are known is it certain whom a name like "Bennet" can mean.
  const find = useMemo(() => nameFinder(done ? characters : []), [done, characters]);

  const show = (next) => {
    setPerson(next);
    onPerson(next?.who ?? null);
  };

  useEffect(() => {
    if (!person) return undefined;
    const close = () => {
      setPerson(null);
      onPerson(null);
    };
    const handleKey = (e) => {
      if (e.key !== 'Escape') return;
      close();
      document.getElementById(person.id)?.focus();
    };
    const handleDown = (e) => !e.target.closest('.person, .name, .strip') && close();
    document.addEventListener('keydown', handleKey);
    document.addEventListener('pointerdown', handleDown);
    window.addEventListener('resize', close);
    return () => {
      document.removeEventListener('keydown', handleKey);
      document.removeEventListener('pointerdown', handleDown);
      window.removeEventListener('resize', close);
    };
  }, [person, onPerson]);

  const handleName = (e, id, who) => {
    if (person?.id === id) return show(null);
    const name = e.currentTarget.getBoundingClientRect();
    const box = card.current.getBoundingClientRect();
    return show({
      id,
      who,
      top: name.bottom - box.top + 6,
      left: Math.max(16, Math.min(name.left - box.left - 20, box.width - 316)),
    });
  };

  /** Texts of one section with the names of characters as buttons. The section makes their ids unique. */
  const withNames = (section, texts) => find(texts).map((parts, text) => parts.map((part, index) => {
    if (typeof part === 'string') return part;
    const id = `${section}-${text}-${index}`;
    return (
      <button key={id} id={id} type="button" className="name" aria-expanded={person?.id === id} onClick={(e) => handleName(e, id, part.who)}>
        {part.text}
      </button>
    );
  }));

  const [happening] = scene ? withNames('scene', [scene.happening]) : [];
  const people = scene ? withNames('people', scene.people.map(({ name }) => name)) : [];
  const full = withNames('full', story?.full ?? paragraphs);

  return (
    <div className="card notes" ref={card}>
      <p className="by-ai"><b>Dogear’s notes</b> <span>Written by AI from the chapters you’ve read. It can get things wrong.</span></p>

      {error && (
        <div className="notice error" role="alert">
          <p>{/[.!?]$/.test(error) ? error : `${error}.`}{place && ' Finished parts are saved, so trying again continues from here.'}</p>
          <button type="button" className="button" onClick={onRetry}>Try again</button>
        </div>
      )}

      {(scene || !error) && (
        <section>
          <h2>What was happening</h2>
          {scene ? (
            <div className="settle">
              {scene.setting && <p className="setting">{scene.setting}</p>}
              <p>{happening}</p>
              {scene.people.length > 0 && (
                <ul className="people" aria-label="Who is there">
                  {scene.people.map(({ name, note }, index) => (
                    <li key={name}><strong>{people[index]}</strong><span>{note}</span></li>
                  ))}
                </ul>
              )}
            </div>
          ) : <Loading label="Recalling the last scene" />}
        </section>
      )}

      {(progress || story) && (
        <section>
          <div className="section-head">
            <h2>The story so far</h2>
            <div className="segmented" role="group" aria-label="Length of the recap">
              {LENGTHS.map(([value, label]) => (
                <button key={value} type="button" aria-pressed={length === value} onClick={() => { setLength(value); show(null); }}>
                  {label}
                </button>
              ))}
            </div>
          </div>

          {!story && !error && progress && (
            <div className="progress">
              <label htmlFor="progress">
                {progress.done < progress.total
                  ? `Going over chapter ${progress.done + 1} of ${progress.total}`
                  : 'Putting it all together'}
              </label>
              <progress id="progress" value={progress.done} max={progress.total + 1} />
              <p className="hint">
                {demo ? 'This takes a few minutes in the full app.' : 'This takes a while the first time, and is quick after that.'}
                {progress.done > 0 && ' Finished chapters are ready above: click one to read about it.'}
              </p>
            </div>
          )}

          {length === 'short' && story && <p className="settle">{withNames('short', [story.short])[0]}</p>}
          {length === 'full' && <div className="story">{full.map((paragraph, index) => <p key={index}>{paragraph}</p>)}</div>}
        </section>
      )}

      {story && (characters.length > 0 || (!done && !error)) && (
        <section>
          <details className="who">
            <summary><h2>Who’s who</h2></summary>
            <ul>
              {characters.map(({ name, chapters, about }) => (
                <li key={name}>
                  <h3>{name}</h3>
                  <p className="hint">{mentionedLabel(chapters.map(chapterTitle))}</p>
                  {about && <p>{about}</p>}
                </li>
              ))}
            </ul>
            {!done && !error && <Loading label="Looking up the characters" />}
          </details>
        </section>
      )}

      {person && place && <PersonNote person={person} chapterTitle={chapterTitle} onClose={() => { show(null); document.getElementById(person.id)?.focus(); }} />}
    </div>
  );
};

export default Notes;

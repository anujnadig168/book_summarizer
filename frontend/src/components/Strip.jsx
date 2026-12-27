import React, { useEffect, useMemo, useRef, useState } from 'react';
import { chapterInText, chapterName, chapterShort, endOf, spotAt, spotOf, stoppedLabel } from '../lib/chapters';

const SNAP = 6; // pixels around the end of a chapter that mean its end
const DRAG = 4; // pixels that make a press on the ribbon a drag instead of a click
const NONE = [];
const MANY = 120; // chapters, from when there is no room to draw a line between them

const nearest = (spots, percent) =>
  spots.reduce((best, spot) => (Math.abs(spot.percent - percent) < Math.abs(best.percent - percent) ? spot : best));

/**
 * The book seen from the side: its chapters, and a ribbon where the reader stopped.
 *
 * - onOpen(chapter number) makes the chapters that were read into buttons.
 * - onMove(target, moved) gets a spot ({ number, percent, finished }) or, with stops, the place of the nearest one
 *   and whether that is somewhere else than where the ribbon was let go. The ribbon waits there for its promise.
 */
const Strip = ({ chapters, place, stops, open, marked = NONE, failed, help, onOpen, onMove }) => {
  const [aim, setAim] = useState(null); // where the ribbon is held: a spot with "by" the pointer, the keys or nothing any more
  const [tip, setTip] = useState(null);
  const [focused, setFocused] = useState(null);
  const [stuck, setStuck] = useState(false);
  const slot = useRef(null);
  const pages = useRef(null);
  const pressed = useRef(null);

  useEffect(() => {
    if (!onOpen) return undefined;
    const observer = new IntersectionObserver(([entry]) => {
      setStuck(!entry.isIntersecting && entry.boundingClientRect.top < 0);
    }, { rootMargin: '-1px 0px 0px' });
    observer.observe(slot.current);
    return () => observer.disconnect();
  }, [onOpen]);

  const spot = aim ?? (place && spotOf(chapters, place));
  const titleOf = (number) => chapters[number - 1].title;
  const isRead = (number) => place && number <= place.chapter;
  const nameOf = (number) => {
    if (!isRead(number)) return 'Not read yet';
    const partly = number === place.chapter && !place.finished_chapter;
    return `${chapterName(titleOf(number))}${partly ? ', read up to your ribbon' : ''}`;
  };

  const percentAt = (x) => {
    const { left, width } = pages.current.getBoundingClientRect();
    return { percent: Math.min(1, Math.max(0.001, (x - left) / width)) * 100, pixels: width / 100 };
  };

  const aimAt = (x) => {
    const { percent, pixels } = percentAt(x);
    const end = nearest(chapters, percent);
    return !stops && Math.abs(end.percent - percent) * pixels <= SNAP ? endOf(chapters, end.number) : spotAt(chapters, percent);
  };

  const letGoAt = async (target) => {
    setAim({ ...target, by: null });
    if (stops) {
      const stop = nearest(stops, target.percent);
      await onMove(stop, Math.abs(stop.percent - target.percent) > 1);
    } else {
      await onMove(target, false);
    }
    setAim(null);
  };

  const calmDown = () => {
    setTip(null);
    [...pages.current.children].forEach((page) => page.style.removeProperty('--lift'));
  };

  // The pages rise under the pointer, like when leafing through them.
  const handleHover = (e) => {
    if (aim || !onOpen || !place) return;
    const { percent, pixels } = percentAt(e.clientX);
    const most = stuck ? 5 : 13;
    let start = 0;
    chapters.forEach(({ number, percent: end }, index) => {
      const distance = Math.abs((start + end) / 2 - percent) * pixels;
      pages.current.children[index].style.setProperty('--lift', isRead(number) ? Math.max(0, 1 - distance / 64) * most : 0);
      start = end;
    });
    const overRibbon = e.target.closest('.ribbon');
    setTip({ text: nameOf(overRibbon ? place.chapter : spotAt(chapters, percent).number), at: percent });
  };

  // A click on the ribbon opens the chapter that it is in, and a drag moves it.
  const handleDown = (e) => {
    if (!place || e.button > 0) return;
    pressed.current = { x: e.clientX, dragging: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handleDrag = (e) => {
    const press = pressed.current;
    if (!press || (!press.dragging && Math.abs(e.clientX - press.x) <= DRAG)) return;
    if (!press.dragging) {
      press.dragging = true;
      calmDown();
    }
    const target = aimAt(e.clientX);
    setAim({ ...target, by: 'pointer' });
    if (onOpen) setTip({ text: `${chapterShort(titleOf(target.number))} · ${Math.round(target.percent)}%`, at: target.percent });
  };

  const handleUp = (e) => {
    const press = pressed.current;
    pressed.current = null;
    if (!press) return;
    if (press.dragging) {
      setTip(null);
      letGoAt(aimAt(e.clientX));
    } else {
      onOpen?.(place.chapter);
    }
  };

  const handleCancel = () => {
    pressed.current = null;
    setAim(null);
    setTip(null);
  };

  const handleRibbonKey = (e) => {
    if (!place) return;
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (step && stops) {
      const now = stops.findIndex(({ chapter, offset }) => chapter === place.chapter && offset === place.offset);
      if (stops[now + step]) onMove(stops[now + step], false);
    } else if (step) {
      const next = step > 0 && !spot.finished ? spot.number : spot.number + step;
      if (chapters[next - 1]) setAim({ ...endOf(chapters, next), by: 'keys' });
    } else if (e.key === 'Escape' && aim) {
      setAim(null);
    } else if (e.key === 'Enter' || e.key === ' ') {
      if (aim) letGoAt(aim);
      else onOpen?.(place.chapter);
    } else {
      return;
    }
    e.preventDefault();
  };

  const handlePageKey = (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step) return;
    e.preventDefault();
    const next = [...pages.current.children].indexOf(document.activeElement) + 1 + step;
    if (next > 0 && isRead(next)) {
      setFocused(next);
      pages.current.children[next - 1].focus();
    }
  };

  const pageList = useMemo(() => chapters.map(({ number, title, percent }, index) => {
    const partly = spot && number === spot.number && !spot.finished;
    const classes = ['chapter-pages'];
    if (!spot || number > spot.number) classes.push('unread');
    if (partly) classes.push('part');
    if (marked.includes(number)) classes.push('marked');
    const shared = {
      className: classes.join(' '),
      style: { '--w': Math.max(0.05, percent - (chapters[index - 1]?.percent ?? 0)), '--part': partly ? `${spot.part * 100}%` : '100%' },
    };
    if (!onOpen) return <span key={number} {...shared} />;
    return (
      <button
        key={number}
        id={`chapter-${number}`}
        type="button"
        {...shared}
        tabIndex={number === Math.min(focused ?? Infinity, place?.chapter ?? 0) ? 0 : -1}
        aria-label={nameOf(number)}
        aria-disabled={!isRead(number)}
        aria-expanded={isRead(number) ? open === number : undefined}
        onClick={() => isRead(number) && onOpen(number)}
      />
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- nameOf and isRead only depend on the place and the chapters
  }), [chapters, place, spot?.number, spot?.part, spot?.finished, open, marked, focused, onOpen]);

  const stopped = spot && `You stopped ${stoppedLabel(spot, titleOf(spot.number))} · ${Math.round(spot.percent)}%`;

  return (
    <>
      <div className={`slot ${stuck ? 'stuck' : ''} ${chapters.length > MANY ? 'many' : ''}`} ref={slot}>
        <div className="bar">
          <div
            className={`strip ${aim?.by === 'pointer' ? 'dragging' : ''}`}
            style={{ '--at': (spot?.percent ?? 0) / 100 }}
            onPointerMove={handleHover}
            onPointerLeave={() => !aim && calmDown()}
          >
            <div className="pages" ref={pages} role="group" aria-label="Chapters" onKeyDown={onOpen && handlePageKey}>{pageList}</div>
            {spot && (
              <button
                type="button"
                className="ribbon"
                role="slider"
                aria-label="Your bookmark"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(spot.percent)}
                aria-valuetext={`${Math.round(spot.percent)}%, ${chapterInText(titleOf(spot.number))}`}
                onPointerDown={handleDown}
                onPointerMove={handleDrag}
                onPointerUp={handleUp}
                onPointerCancel={handleCancel}
                onKeyDown={handleRibbonKey}
                onBlur={() => aim?.by === 'keys' && setAim(null)}
              />
            )}
            {tip && <div className="tip" style={{ '--x': tip.at }}>{tip.text}</div>}
          </div>
        </div>
      </div>
      <div className="where">
        <b aria-live={aim ? 'off' : 'polite'}>{stopped ?? (failed ? 'This bookmark didn’t open' : 'Opening your bookmark…')}</b>
        <span>{aim?.by === 'keys' ? 'Press Enter to move your bookmark here, or Esc to leave it where it was.' : help}</span>
      </div>
    </>
  );
};

export default Strip;

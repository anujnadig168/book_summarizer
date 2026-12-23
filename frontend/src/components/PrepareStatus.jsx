import React, { useEffect, useState } from 'react';
import bookApi from '../api/bookApi';
import { prepareLabel } from '../lib/format';

const FIRST_CHECK = 1000;
const NEXT_CHECKS = 4000;

/** A line about the chapters that the server summarizes ahead of the recap */
const PrepareStatus = ({ book }) => {
  const [status, setStatus] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    const check = async () => {
      if (!document.hidden) {
        const latest = await bookApi.prepareStatus(book.id, controller.signal).catch(() => null);
        if (controller.signal.aborted) return;
        setStatus(latest);
      }
      timer = setTimeout(check, NEXT_CHECKS);
    };
    timer = setTimeout(check, FIRST_CHECK);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [book]);

  const label = status && prepareLabel(status, book.chapters.length);
  return label ? <p className={`hint prepare ${status.state}`}>{label}</p> : null;
};

export default PrepareStatus;

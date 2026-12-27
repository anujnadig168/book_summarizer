import { useEffect, useLayoutEffect, useState } from 'react';

// The colour of each cover, kept in this browser as { [book id]: [hue, saturation in percent] }
const KEY = 'bookSummarizer.colours';
const SIZE = 40;

/** The colour that a cover is remembered by, from the red, green, blue and alpha of its pixels: [hue, saturation] */
export const mainColour = (pixels) => {
  const hues = Array(24).fill(0);
  let strength = 0;
  let count = 0;
  for (let i = 0; i < pixels.length; i += 4) {
    const [red, green, blue] = [pixels[i] / 255, pixels[i + 1] / 255, pixels[i + 2] / 255];
    const max = Math.max(red, green, blue);
    const range = max - Math.min(red, green, blue);
    // Black and grey have no hue. Black would also mean dividing by zero.
    if (max > 0 && range / max >= 0.15) {
      let hue = (red - green) / range + 4;
      if (max === red) hue = ((green - blue) / range + 6) % 6;
      else if (max === green) hue = (blue - red) / range + 2;
      // The dark, coloured parts say most about a cover.
      hues[Math.floor(hue * 4) % 24] += (range / max) * (1 - max) ** 1.5;
      strength += range / max;
      count += 1;
    }
  }
  const around = hues.map((weight, i) => weight + 0.6 * (hues[(i + 1) % 24] + hues[(i + 23) % 24]));
  const hue = around.indexOf(Math.max(...around)) * 15 + 7;
  return [hue, count ? Math.round(24 + (40 * strength) / count) : 0];
};

const getSaved = () => {
  try {
    return JSON.parse(localStorage.getItem(KEY)) ?? {};
  } catch {
    return {};
  }
};

const save = (bookId, colour) => {
  try {
    localStorage.setItem(KEY, JSON.stringify({ ...getSaved(), [bookId]: colour }));
  } catch {
    // Without storage, colours are read again next time.
  }
};

const readColour = async (url) => {
  const image = new Image();
  image.crossOrigin = 'anonymous';
  image.src = url;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = SIZE;
  canvas.height = SIZE;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  context.drawImage(image, 0, 0, SIZE, SIZE);
  return mainColour(context.getImageData(0, 0, SIZE, SIZE).data);
};

/** [hue, saturation] of a book's cover, or null while it is unknown. The url must be one that the browser may read. */
export const useColour = (bookId, url) => {
  const [colour, setColour] = useState(null);
  useEffect(() => {
    if (!bookId || getSaved()[bookId]) return undefined;
    let current = true;
    readColour(url)
      .then((found) => {
        save(bookId, found);
        if (current) setColour({ bookId, found });
      })
      .catch(() => {}); // No cover, no server or no canvas: the app's own colour does.
    return () => { current = false; };
  }, [bookId, url]);
  if (!bookId) return null;
  return getSaved()[bookId] ?? (colour?.bookId === bookId ? colour.found : null);
};

/** Gives the whole page the colour of a cover, or the app's own without one */
export const usePageColour = (bookId, url) => {
  const [hue, saturation] = useColour(bookId, url) ?? [];
  useLayoutEffect(() => {
    const { style } = document.documentElement;
    if (hue !== undefined) {
      style.setProperty('--h', hue);
      style.setProperty('--s', `${saturation}%`);
    }
    return () => {
      style.removeProperty('--h');
      style.removeProperty('--s');
    };
  }, [hue, saturation]);
};

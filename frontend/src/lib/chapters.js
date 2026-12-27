// Chapter titles come as they are printed in the book: "CHAPTER XIX", "PART I – CHAPTER II",
// "BOOK ONE THE COMING OF THE MARTIANS – IX. THE FIGHTING BEGINS". These make them easy to read.

const ROMAN = { I: 1, V: 5, X: 10, L: 50, C: 100 };
const ONES = ['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen',
  'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
const ORDINALS = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth'];
const TENS = ['twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];
const SMALL_WORDS = new Set(['a', 'an', 'and', 'at', 'by', 'for', 'from', 'in', 'of', 'on', 'or', 'the', 'to', 'with']);

const UNIT = new RegExp(
  '^(chapter|chap\\.|letter|stave|canto|scene|section|part|book|volume|vol\\.|act)\\s+'
  + `((?:the\\s+)?(?:(?:${TENS.join('|')})-\\w+|[^\\s.:,—–-]+))[\\s.:,—–-]*(.*)$`, 'i',
);
const BARE = /^([IVXLC]+|\d+)(?:[.:—–-]\s*(.*))?$/;

const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);
const small = (text) => text.charAt(0).toLowerCase() + text.slice(1);

const romanNumber = (text) => {
  if (!text || !/^C{0,3}(X[CL]|L?X{0,3})(I[XV]|V?I{0,3})$/i.test(text)) return null;
  const digits = [...text.toUpperCase()].map((digit) => ROMAN[digit]);
  return digits.reduce((sum, digit, i) => sum + (digit < (digits[i + 1] ?? 0) ? -digit : digit), 0);
};

const numberOf = (text) => {
  const word = text.toLowerCase().replace(/^the\s+/, '');
  if (/^\d+$/.test(word)) return Number(word);
  const [tens, ones] = word.split('-');
  if (TENS.includes(tens)) return (TENS.indexOf(tens) + 2) * 10 + ONES.indexOf(ones) + 1;
  return ONES.indexOf(word) + 1 || ORDINALS.indexOf(word) + 1 || romanNumber(word);
};

/** "THE FIGHTING BEGINS" -> "The Fighting Begins". Leaves titles alone that are not in capitals. */
const withoutCapitals = (text) => {
  const letters = text.match(/\p{L}/gu) ?? [];
  if (letters.filter((letter) => letter !== letter.toLowerCase()).length * 2 < letters.length) return text;
  let first = true;
  return text.replace(/[\p{L}’']+/gu, (word) => {
    const isFirst = first;
    first = false;
    if (word !== word.toUpperCase() || (word.length > 1 && romanNumber(word))) return word;
    const lower = word.toLowerCase();
    if (!isFirst && SMALL_WORDS.has(lower)) return lower;
    return capital(lower).replace(/^([DLO][’'])(\p{L})/u, (_, start, letter) => start + letter.toUpperCase());
  });
};

const readLabel = (text) => {
  const unit = UNIT.exec(text);
  const number = unit && numberOf(unit[2]);
  if (number) {
    const kind = unit[1].toLowerCase().replace('chap.', 'chapter').replace('vol.', 'volume');
    return { short: `${capital(kind)} ${number}`, title: withoutCapitals(unit[3]) };
  }
  const bare = BARE.exec(text);
  const bareNumber = bare && numberOf(bare[1]);
  return bareNumber ? { short: `Chapter ${bareNumber}`, title: withoutCapitals(bare[2] ?? '') } : null;
};

const describe = (text) => {
  // The part of the book comes first, if there is one: "PART I – CHAPTER II"
  const [first, ...rest] = text.split(' – ');
  const part = rest.length > 0 && readLabel(first);
  const chapter = readLabel(rest.length > 0 ? rest.join(' – ') : text);
  if (rest.length > 0 && chapter) {
    const start = part ? part.short : withoutCapitals(first);
    const inText = `${part ? small(start) : start}, ${small(chapter.short)}`;
    return { short: `${start}, ${small(chapter.short)}`, title: chapter.title, inText };
  }
  const plain = withoutCapitals(part ? rest.join(' – ') : text);
  if (part) return { short: `${part.short}: ${plain}`, title: '', inText: `${small(part.short)}: ${plain}` };
  return chapter ? { ...chapter, inText: small(chapter.short) } : { short: plain, title: '', inText: `“${plain}”` };
};

/** "Chapter 9: The Fighting Begins" */
export const chapterName = (text) => {
  const { short, title } = describe(text);
  return title ? `${short}: ${title}` : short;
};

/** "Chapter 9", or the whole title when there is no number */
export const chapterShort = (text) => describe(text).short;

/** The chapter in the middle of a sentence: "chapter 9" or "“The Dead”" */
export const chapterInText = (text) => describe(text).inText;

const startOf = (chapters, number) => chapters[number - 2]?.percent ?? 0;

/** How much of a chapter comes before a percentage of the book, from 0 to 1 */
const partBefore = (chapters, number, percent) => {
  const start = startOf(chapters, number);
  const length = chapters[number - 1].percent - start;
  return length > 0 ? Math.min(1, Math.max(0, (percent - start) / length)) : 1;
};

/** The spot at a percentage of the book: { number, percent, part, finished } */
export const spotAt = (chapters, percent) => {
  const index = chapters.findIndex((chapter) => chapter.percent >= percent);
  const number = index < 0 ? chapters.length : index + 1;
  return { number, percent, part: partBefore(chapters, number, percent), finished: false };
};

/** The spot at the end of a chapter */
export const endOf = (chapters, number) => ({ number, percent: chapters[number - 1].percent, part: 1, finished: true });

/** The spot of a place that came from the server */
export const spotOf = (chapters, { chapter, percent, finished_chapter: finished }) => ({
  number: chapter, percent, part: partBefore(chapters, chapter, percent), finished,
});

/** "partway through chapter 19" */
export const stoppedLabel = ({ part, finished }, title) => {
  let where = 'partway through';
  if (finished) where = 'at the end of';
  else if (part < 0.15) where = 'near the start of';
  else if (part > 0.85) where = 'near the end of';
  return `${where} ${chapterInText(title)}`;
};

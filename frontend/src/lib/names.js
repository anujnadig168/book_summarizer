const TITLES = /^(Mr|Mrs|Miss|Dr|Sir|Lady|Lord|Captain|Colonel)\.?$/;

const ownNames = (name) => name.split(' ').filter((word) => !TITLES.test(word) && /^\p{Lu}/u.test(word));

/** Every way to write each character's name that can only mean them */
const waysToSay = (characters) => {
  const count = new Map();
  characters.forEach(({ name }) => new Set(ownNames(name)).forEach((word) => count.set(word, (count.get(word) ?? 0) + 1)));
  const ways = new Map();
  characters.forEach((who) => {
    ways.set(who.name, who);
    const [first] = who.name.split(' ');
    const titles = TITLES.test(first) ? [first] : ['Mr.', 'Mrs.', 'Miss'];
    ownNames(who.name).filter((word) => word.length > 2 && count.get(word) === 1).forEach((word) => {
      ways.set(word, who);
      titles.forEach((title) => ways.set(`${title} ${word}`, who));
    });
  });
  return ways;
};

/**
 * Finds the characters in texts that belong together, each at their first mention only.
 * Gives a list of parts for each text: strings, and { who, text } for a name.
 */
export const nameFinder = (characters) => {
  if (characters.length === 0) return (texts) => texts.map((text) => [text]);
  const ways = waysToSay(characters);
  const names = [...ways.keys()].sort((a, b) => b.length - a.length).map((name) => name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const pattern = new RegExp(`(^|[^\\p{L}\\p{N}])(${names.join('|')})(?![\\p{L}\\p{N}])`, 'gu');
  return (texts) => {
    const seen = new Set();
    return texts.map((text) => {
      const parts = [];
      let end = 0;
      for (const match of text.matchAll(pattern)) {
        const start = match.index + match[1].length;
        const who = ways.get(match[2]);
        const before = text.slice(0, start).trimEnd().split(' ').pop();
        // "Miss Darcy" is not Mr. Darcy
        if (!seen.has(who) && !TITLES.test(before)) {
          seen.add(who);
          parts.push(text.slice(end, start), { who, text: match[2] });
          end = start + match[2].length;
        }
      }
      return [...parts, text.slice(end)].filter((part) => part !== '');
    });
  };
};

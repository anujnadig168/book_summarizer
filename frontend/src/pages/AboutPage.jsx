import React, { useEffect } from 'react';
import Top from '../components/Top';
import { DEMO } from '../lib/demo';

const AboutPage = () => {
  useEffect(() => {
    document.title = 'About · Dogear';
  }, []);

  return (
    <>
      <Top><div className="page-head"><h1>About Dogear</h1></div></Top>
      <main className="wrap prose">
        <p>
          You put a book down, life happened, and months later the bookmark is still there but the story is gone.
          Dogear brings you back up to speed so that you can turn the page instead of starting over.
        </p>

        <h2>How it works</h2>
        <ol>
          <li>Find your book. The library is Project Gutenberg’s collection of public domain books.</li>
          <li>Show us your bookmark: type a few words from the page, or pick a chapter or percentage.</li>
          <li>Get your “Previously on”: the last scene first, then the story so far in as much detail as you like.</li>
        </ol>

        <h2>No spoilers</h2>
        <p>
          Your recap is written only from the text up to your bookmark. A few chapters after it are summarized ahead of
          time for your next visit, but never used or shown before you get there. The AI may still know famous books from
          its training, so a stray detail can slip through.
        </p>

        <h2>Good to know</h2>
        <ul>
          {DEMO && <li>This is a demo with a few recaps that were made ahead of time. The rest of this list is about the full app.</li>}
          <li>Recaps are written by a language model running on your own computer with Ollama. It can mix up names or events.</li>
          <li>The first recap of a book takes a while. Finished chapters are saved, so later ones are much quicker.</li>
          <li>Chapters are detected automatically and can be off in unusually formatted books.</li>
          <li>Your bookmarks are stored only in this browser.</li>
        </ul>
      </main>
    </>
  );
};

export default AboutPage;

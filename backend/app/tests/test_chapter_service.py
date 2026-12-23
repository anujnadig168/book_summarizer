import io
import zipfile

import pytest

from app.services.chapter_service import chapters_from_epub, chapters_from_text, split_text

BODY = "Something happened in the story. " * 30


def make_epub(entries):
    """Build an EPUB from (label, body) pairs, with every label in the table of contents."""
    html = "".join(f'<h2 id="h{i}">{label}</h2><p>{body}</p>' for i, (label, body) in enumerate(entries))
    points = "".join(
        f'<navPoint><navLabel><text>{label}</text></navLabel><content src="a%20b.xhtml#h{i}"/></navPoint>'
        for i, (label, _) in enumerate(entries)
    )
    files = {
        "META-INF/container.xml": '<container xmlns="urn:c"><rootfiles><rootfile full-path="O/c.opf"/></rootfiles></container>',
        "O/c.opf": '<package xmlns="urn:o"><manifest>'
        '<item id="a" href="a%20b.xhtml" media-type="application/xhtml+xml"/>'
        '<item id="n" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
        '</manifest><spine><itemref idref="a"/></spine></package>',
        "O/toc.ncx": f'<ncx xmlns="urn:n"><navMap>{points}</navMap></ncx>',
        "O/a b.xhtml": f"<html><head><title/><style>css</style></head><body>{html}</body></html>",
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def titles(chapters):
    return [chapter.title for chapter in chapters]


def test_epub_skips_front_matter_and_license():
    chapters = chapters_from_epub(make_epub([
        ("My Book", "by Someone"),
        ("PREFACE", BODY),
        ("CHAPTER I. Start", BODY + "END-OF-ONE"),
        ("CHAPTER II. Middle", BODY),
        ("CHAPTER III. End", BODY),
        ("Epilogue", BODY),
        ("THE FULL PROJECT GUTENBERG™ LICENSE", BODY + "LEGAL"),
    ]))
    assert titles(chapters) == ["CHAPTER I. Start", "CHAPTER II. Middle", "CHAPTER III. End", "Epilogue"]
    assert chapters[0].text.startswith("CHAPTER I. Start")
    assert chapters[0].text.endswith("END-OF-ONE")
    assert "LEGAL" not in chapters[-1].text
    assert "css" not in chapters[0].text


def test_part_names_are_added_to_chapter_titles():
    chapters = chapters_from_epub(make_epub([
        ("PART I", ""), ("CHAPTER I", BODY), ("CHAPTER II", BODY),
        ("PART II", ""), ("CHAPTER I", BODY),
        ("EPILOGUE", ""), ("I", BODY), ("II", BODY),
    ]))
    assert titles(chapters) == [
        "PART I – CHAPTER I", "PART I – CHAPTER II", "PART II – CHAPTER I", "PART II – EPILOGUE",
    ]


def test_lone_numerals_are_subsections_or_chapters_depending_on_the_book():
    stories = [("I. A SCANDAL", ""), ("I.", BODY), ("II.", BODY), ("II. THE LEAGUE", BODY), ("III. A CASE", BODY)]
    assert titles(chapters_from_epub(make_epub(stories))) == ["I. A SCANDAL", "II. THE LEAGUE", "III. A CASE"]
    novel = [("The Novel", ""), ("I", BODY), ("II", BODY), ("III", BODY)]
    assert titles(chapters_from_epub(make_epub(novel))) == ["I", "II", "III"]


def test_caption_before_heading_is_removed_from_title():
    chapters = chapters_from_epub(make_epub([
        ("CHAPTER I.", BODY), ("“He rode a black horse.” CHAPTER II.", BODY), ("On the Stairs CHAPTERIII.", BODY),
    ]))
    assert titles(chapters) == ["CHAPTER I", "CHAPTER II", "CHAPTERIII"]


def test_illustration_captions_are_left_out():
    caption = '<div class="caption"><div>CAPTION</div><br/>CAPTION</div>'
    chapters = chapters_from_epub(make_epub([
        (f"CHAPTER {n}", f"Before {caption} after. {BODY}") for n in ("I", "II", "III")
    ]))
    assert len(chapters) == 3
    assert not any("CAPTION" in c.text for c in chapters)
    assert all("Before" in c.text and "after." in c.text for c in chapters)


def test_unnumbered_stories_are_chapters():
    entries = [("Contents", "a list"), ("ARABY", BODY), ("EVELINE", BODY)]
    assert titles(chapters_from_epub(make_epub(entries))) == ["ARABY", "EVELINE"]


@pytest.mark.parametrize("separator", ["\n", "\n\n"])
def test_text_ignores_contents_list_and_gutenberg_boilerplate(separator):
    numerals = ["I", "II", "III", "IV", "V"]
    contents = separator.join(f"CHAPTER {n}. Title" for n in numerals)
    body = "\n\n\n".join(f"CHAPTER {n}.\n\n{BODY}" for n in numerals)
    chapters = chapters_from_text(
        f"Header\n*** START OF THE EBOOK ***\n\n{contents}\n\n\n{body}\n\n*** END OF THE EBOOK ***\nLEGAL"
    )
    assert titles(chapters) == [f"CHAPTER {n}" for n in numerals]
    assert "LEGAL" not in chapters[-1].text


def test_late_non_story_heading_does_not_cut_off_later_chapters():
    parts = [f"CHAPTER {n}\n\n{BODY}" for n in ("I", "II", "III")]
    parts.insert(2, f"NOTE TO THE READER\n\n{BODY}")
    assert len(chapters_from_text("\n\n".join(parts + [f"APPENDIX\n\n{BODY}"]))) == 3


def test_text_without_headings_is_split_into_sections():
    chapters = chapters_from_text("\n\n".join([BODY] * 50))
    assert titles(chapters)[:2] == ["Section 1", "Section 2"]
    assert sum(chapter.text.count("Something") for chapter in chapters) == 50 * 30


@pytest.mark.parametrize("text", [
    "\n\n".join([BODY] * 5), BODY * 5, "x" * 5000, "é" * 3000, "word " * 1000, "漢字。" * 900,
])
def test_split_text_respects_limit_and_loses_nothing(text):
    parts = split_text(text, 1000)
    assert all(len(part.encode()) <= 1000 for part in parts)
    assert "".join("".join(parts).split()) == "".join(text.split())

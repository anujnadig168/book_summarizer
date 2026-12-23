"""Turn a Project Gutenberg EPUB or plain text file into an ordered list of chapters.

Both formats are reduced to the same thing, a text plus (label, offset) headings,
and `select_chapters` decides which of those headings are really chapters.
"""
import io
import posixpath
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote
from xml.etree import ElementTree

# Bump when chapter detection changes, so cached books are parsed again.
PARSER_VERSION = 2

FALLBACK_SECTION_CHARS = 20_000

Heading = Tuple[str, int]


@dataclass
class Chapter:
    title: str
    text: str


_ROMAN = r"(?=[IVXLC])(?:X[CL]|L?X{0,3}|C{1,3}(?:X[CL]|L?X{0,3}))(?:I[XV]|V?I{0,3})"
_WORDS = (
    r"(?:the\s+)?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)"
)
_NUMBER = rf"(?:\d+|{_ROMAN}|{_WORDS})\b"
_DIVISION = r"(?:part|book|volume|vol\.|act)"
_UNIT = r"(?:chapter|chap\.|letter|stave|canto|scene|section)"

# "CHAPTER IV. ..." at the start of a label or after a caption ("He rode a horse. CHAPTER III.").
# Captions may lack punctuation, so capitals are accepted anywhere.
_KEYWORD_RE = re.compile(
    rf"(?:(?i:(?:^|(?<=[.!?\]”\"]\s))(?:{_DIVISION}|{_UNIT})\s+{_NUMBER})|\bCHAPTER\s*{_NUMBER})"
)
_DIVISION_RE = re.compile(rf"{_DIVISION}\s", re.IGNORECASE)
_TITLED_NUMBER_RE = re.compile(rf"(?:\d+|{_ROMAN})\s*[.:—-]\s*\S")
_BARE_NUMBER_RE = re.compile(rf"(?:\d+|{_ROMAN})\.?$")
_PAGE_MARKER_RE = re.compile(r"[\[{(]\s*(?:pg?\.?\s*|page\s*)?[\divxlc]+\s*[\]})]", re.IGNORECASE)

_STORY_RE = re.compile(r"(?:prologue|epilogue|conclusion|finale|postscript|note$)", re.IGNORECASE)
_NON_STORY_RE = re.compile(
    r"(?:the\s+)?(?:(?:table of )?contents|(?:list of )?illustrations|"
    r"(?:\w+[’']?s?\s+)?(?:preface|foreword|introduction|note to)|introductory|dedication|"
    r"acknowledge?ments?|bibliography|index|footnotes|endnotes|appendix|copyright|"
    r"transcriber|etymology|extracts)\b",
    re.IGNORECASE,
)
_LICENSE_RE = re.compile(r"the full project gutenberg|project gutenberg.{0,10}license", re.IGNORECASE)
_START_RE = re.compile(r"^\*\*\* ?START OF.*$", re.MULTILINE)
_END_RE = re.compile(r"^\s*\*\*\* ?END OF.*", re.MULTILINE)


def chapters_from_epub(data: bytes) -> List[Chapter]:
    text, headings = _read_epub(data)
    return select_chapters(text, headings)


def chapters_from_text(raw: str) -> List[Chapter]:
    text = raw.replace("\r\n", "\n")
    if start := _START_RE.search(text):
        text = text[start.end():]
    if end := _END_RE.search(text):
        text = text[: end.start()]

    headings: List[Heading] = []
    # A heading is the first line of a paragraph of at most three lines.
    for match in re.finditer(r"(?:\A|\n[ \t]*\n)[ \t]*(\S[^\n]{0,79})(?=\n|\Z)", text):
        label = match.group(1).strip()
        if not (_kind(label) or _STORY_RE.match(label) or _NON_STORY_RE.match(label)):
            continue
        paragraph = re.split(r"\n[ \t]*\n", text[match.start(1):match.start(1) + 1000], maxsplit=1)[0]
        lines = paragraph.splitlines()
        in_contents_list = len(lines) > 1 and _kind(lines[1].strip()) is not None
        if len(lines) <= 3 and not in_contents_list:
            headings.append((label, match.start(1)))
    return select_chapters(text, _drop_contents_list(headings))


def select_chapters(text: str, headings: List[Heading]) -> List[Chapter]:
    """Choose the real chapters among the headings and slice the text between them."""
    entries = []
    for label, offset in sorted(headings, key=lambda h: h[1]):
        label = " ".join(label.split())
        if _LICENSE_RE.search(label):
            text = text[:offset]
            break
        if label and not _PAGE_MARKER_RE.fullmatch(label):
            entries.append((label, offset))
    if end := _END_RE.search(text):
        text = text[: end.start()]

    ends = [offset for _, offset in entries[1:]] + [len(text)]
    sized = [(label, start, end - start - len(label)) for (label, start), end in zip(entries, ends)]
    next_kinds = {start: _kind(label) for (_, start), (label, _) in zip(entries, entries[1:])}

    def is_divider(label: str, offset: int, size: int) -> bool:
        """"PART I" directly followed by its first chapter is not a chapter itself."""
        if size >= 300:
            return False
        if re.match(r"(?:\w+ )?epilogue\b", label, re.IGNORECASE):
            return next_kinds.get(offset) == "strong"
        match = _KEYWORD_RE.search(label)
        return bool(match and _DIVISION_RE.match(match.group()))

    strong = sum(_kind(l) == "strong" and not is_divider(l, o, s) for l, o, s in sized)
    bare = sum(_kind(l) == "bare" for l, _, _ in sized)
    # A lone "I." or "II." is a chapter only when that is how the book numbers its chapters.
    # Otherwise it is a subsection of the chapter around it.
    numbered_kind = "bare" if bare > strong else "strong"
    named = sum(
        not _kind(l) and size > 2000 and not _NON_STORY_RE.match(l) for l, _, size in sized
    )
    numbered_book = max(strong, bare) >= 3 and max(strong, bare) * 2 >= named

    last_numbered = max((offset for l, offset, _ in sized if _kind(l) == numbered_kind), default=0)
    starts: List[Heading] = []
    stop = len(text)
    prefix = ""
    prefix_offset: Optional[int] = None
    for label, offset, size in sized:
        kind = _kind(label)
        if is_divider(label, offset, size):
            prefix, prefix_offset = _clean_title(label), offset
            continue
        if not kind and _NON_STORY_RE.match(label):
            # Front matter precedes the story. After it, this is an appendix or the like.
            if starts and offset > max(last_numbered, len(text) * 0.5):
                stop = offset
                break
            continue
        if numbered_book:
            wanted = kind == numbered_kind or (kind == "strong") or bool(_STORY_RE.match(label))
        else:
            wanted = size >= 200
        if not wanted:
            continue
        title = _clean_title(label)
        if prefix:
            title = f"{prefix} – {title}"
        starts.append((title, prefix_offset if prefix_offset is not None else offset))
        # Later chapters of the same part keep its name, so that "Chapter I" stays unambiguous.
        prefix_offset = None

    chapters = []
    chapter_ends = [offset for _, offset in starts[1:]] + [stop]
    for (title, start), end in zip(starts, chapter_ends):
        body = _tidy(text[start:end])
        if body:
            chapters.append(Chapter(title, body))
    return chapters if len(chapters) >= 2 else _fixed_sections(text)


def _kind(label: str) -> Optional[str]:
    if _KEYWORD_RE.search(label) or _TITLED_NUMBER_RE.match(label):
        return "strong"
    return "bare" if _BARE_NUMBER_RE.match(label) else None


def _clean_title(label: str) -> str:
    match = _KEYWORD_RE.search(label)
    return (label[match.start():] if match else label).strip(" .]")


def _tidy(text: str) -> str:
    text = re.sub(r"\{\d+\}", "", text)
    return re.sub(r"\n\s*\n\s*", "\n\n", text).strip()


def _drop_contents_list(headings: List[Heading]) -> List[Heading]:
    """Remove runs of four or more headings with next to nothing between them."""
    def number(heading: Heading) -> str:
        match = _KEYWORD_RE.match(heading[0]) or re.match(r"\w+", heading[0])
        return match.group().lower() if match else heading[0]

    runs: List[List[Heading]] = []
    for heading in headings:
        if runs and heading[1] - runs[-1][-1][1] <= 200:
            runs[-1].append(heading)
        else:
            runs.append([heading])

    kept: List[Heading] = []
    for run in runs:
        if len(run) >= 4:
            # The book itself may start right below its contents list, repeating the first heading.
            restart = next((i for i in range(1, len(run)) if number(run[i]) == number(run[0])), len(run))
            run = run[restart:]
        kept += run
    return kept


def _fixed_sections(text: str) -> List[Chapter]:
    """Last resort for books without usable headings."""
    parts = split_text(_tidy(text), FALLBACK_SECTION_CHARS)
    return [Chapter(f"Section {i}", part) for i, part in enumerate(parts, 1)]


def split_text(text: str, max_bytes: int) -> List[str]:
    """Split text into pieces of at most max_bytes (UTF-8), without losing any of it.

    Breaks between paragraphs where possible, then sentences, then words.
    """
    return _pack(text, max_bytes, ["\n\n", "\n", ". ", " "])


def _size(text: str) -> int:
    return len(text.encode("utf-8"))


def _pack(text: str, max_bytes: int, separators: List[str]) -> List[str]:
    if _size(text) <= max_bytes:
        return [text] if text.strip() else []
    if not separators:
        step = max(1, max_bytes // 4)  # a character is at most 4 bytes
        return [text[i:i + step] for i in range(0, len(text), step)]
    separator, *rest = separators
    pieces = text.split(separator)
    pieces = [piece + separator for piece in pieces[:-1]] + pieces[-1:]
    packed: List[str] = []
    current, current_size = "", 0
    for piece in pieces:
        size = _size(piece)
        if current and current_size + size > max_bytes:
            packed.append(current)
            current, current_size = "", 0
        if size > max_bytes:
            packed += _pack(piece, max_bytes, rest)
        else:
            current += piece
            current_size += size
    if current.strip():
        packed.append(current)
    return packed


class _TextExtractor(HTMLParser):
    """Collects readable text and remembers where each element id occurs in it."""

    BLOCKS = {
        "p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "blockquote",
        "section", "table", "ul", "ol", "hr", "pre", "body",
    }
    SKIPPED = {"head", "style", "script"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.length = 0
        self.ids: Dict[str, int] = {}
        self._skip_depth = 0
        self._caption: Optional[List[str]] = None  # open tags of the caption being skipped

    def _add(self, text: str) -> None:
        if self._caption is None:
            self.parts.append(text)
            self.length += len(text)

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIPPED:
            self._skip_depth += 1
        if self._caption is not None:
            if tag == self._caption[0]:
                self._caption.append(tag)
        elif tag == "figcaption" or "caption" in (dict(attrs).get("class") or "").split():
            # Illustration captions would interrupt the story.
            self._caption = [tag]
        if tag in self.BLOCKS:
            self._add("\n\n")
        elif tag == "br":
            self._add("\n")
        attributes = dict(attrs)
        if attributes.get("id"):
            self.ids.setdefault(attributes["id"], self.length)
        # Decorated first letters are images: <img alt="I">t is a truth
        alt = attributes.get("alt") or ""
        if tag == "img" and len(alt) == 1:
            self._add(alt)

    def handle_startendtag(self, tag, attrs):
        # XHTML allows <script/> and <title/>, which have no end tag to undo the skip.
        if tag not in self.SKIPPED:
            self.handle_starttag(tag, attrs)
            if self._caption and self._caption[-1] == tag:
                self._close_caption()

    def _close_caption(self):
        self._caption.pop()
        if not self._caption:
            self._caption = None

    def handle_endtag(self, tag):
        if self._caption and self._caption[-1] == tag:
            self._close_caption()
        if tag in self.SKIPPED:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif tag in self.BLOCKS:
            self._add("\n\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self._add(re.sub(r"\s+", " ", data))


def _read_epub(data: bytes) -> Tuple[str, List[Heading]]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        container = ElementTree.fromstring(archive.read("META-INF/container.xml"))
        opf_path = container.find(".//{*}rootfile").attrib["full-path"]
        opf = ElementTree.fromstring(archive.read(opf_path))
        base = posixpath.dirname(opf_path)

        def resolve(href: str, folder: str) -> str:
            return posixpath.normpath(posixpath.join(folder, unquote(href)))

        manifest = {item.attrib["id"]: item.attrib for item in opf.iterfind(".//{*}manifest/{*}item")}
        text = ""
        positions: Dict[str, int] = {}
        for itemref in opf.iterfind(".//{*}spine/{*}itemref"):
            item = manifest.get(itemref.attrib["idref"])
            if not item or "html" not in item.get("media-type", ""):
                continue
            path = resolve(item["href"], base)
            extractor = _TextExtractor()
            extractor.feed(archive.read(path).decode("utf-8", errors="replace"))
            extractor.close()
            positions[path] = len(text)
            for element_id, offset in extractor.ids.items():
                positions[f"{path}#{element_id}"] = len(text) + offset
            text += "".join(extractor.parts) + "\n\n"

        headings: List[Heading] = []
        ncx = next((i for i in manifest.values() if i.get("media-type") == "application/x-dtbncx+xml"), None)
        if ncx:
            ncx_path = resolve(ncx["href"], base)
            tree = ElementTree.fromstring(archive.read(ncx_path))
            for point in tree.iterfind(".//{*}navPoint"):
                label = point.findtext("{*}navLabel/{*}text") or ""
                content = point.find("{*}content")
                if content is None:
                    continue
                path, _, fragment = content.attrib["src"].partition("#")
                path = resolve(path, posixpath.dirname(ncx_path))
                offset = positions.get(f"{path}#{fragment}", positions.get(path))
                if offset is not None:
                    headings.append((label, offset))
        return text, headings

import json
import logging
from typing import Callable, Iterator, List, Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from app.services import bookmark_service
from app.services.background_service import background
from app.services.book_service import BookNotFound, BookNotSupported, BookService
from app.services.cache import Cache
from app.services.catalogue_service import Catalogue, CatalogueUnavailable
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)


class ChapterInfo(BaseModel):
    number: int
    title: str
    percent: float = Field(description="How far into the book the chapter ends")


class BookInfo(BaseModel):
    id: int
    title: str
    author: str
    chapters: List[ChapterInfo]


class Place(BaseModel):
    chapter: int
    chapter_title: str
    offset: int
    finished_chapter: bool
    percent: float
    minutes_left: int = Field(description="Time to read the rest of the chapter")
    excerpt: str


class LocateRequest(BaseModel):
    """Exactly one of the fields says where the reader is"""
    phrase: Optional[str] = Field(None, max_length=500)
    percent: Optional[float] = Field(None, gt=0, le=100)
    chapter: Optional[int] = Field(None, ge=1, description="Last finished chapter, counted from 1")


class WelcomeBackRequest(BaseModel):
    chapter: int = Field(ge=1)
    offset: int = Field(ge=1, description="Characters read of that chapter")


class PrepareRequest(BaseModel):
    chapter: Optional[int] = Field(None, ge=1, description="Chapter of the last bookmark, if there is one")


class PrepareStatus(BaseModel):
    state: Literal["working", "paused", "battery", "ready", "idle"]
    done: int
    total: int


class RecapResponse(StreamingResponse):
    """Pauses the background summaries until the recap has been sent, or the reader has left.

    This is not up to the generator of the recap, which is not told when the reader leaves.
    """

    def __init__(self, lines: Iterator[str], when_done: Callable[[], None]):
        super().__init__(lines, media_type="application/x-ndjson")
        self.when_done = when_done

    async def __call__(self, scope, receive, send) -> None:
        try:
            with background.paused():
                await super().__call__(scope, receive, send)
        finally:
            self.when_done()


def get_cache() -> Cache:
    return Cache()


NO_CATALOGUE = "The library catalogue could not be downloaded. Check the internet connection and try again."


def get_catalogue() -> Catalogue:
    return Catalogue()


def load_book(book_id: int, cache: Cache = Depends(get_cache), catalogue: Catalogue = Depends(get_catalogue)) -> dict:
    try:
        return BookService.get_book_with_chapters(book_id, cache, catalogue)
    except BookNotSupported as e:
        raise HTTPException(status_code=422, detail=str(e))
    except BookNotFound:
        raise HTTPException(status_code=404, detail="Book not found")
    except CatalogueUnavailable as e:
        logger.warning("%s", e)
        raise HTTPException(status_code=502, detail=NO_CATALOGUE)
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Error downloading book: {e!r}")


# These endpoints do slow blocking work. Being plain functions, they run in a
# worker thread and don't hold up other requests.

@router.get("/books")
def get_books(
    search: str = "",
    page: int = Query(1, ge=1),
    stories: bool = Query(False, description="Only novels and short stories"),
    catalogue: Catalogue = Depends(get_catalogue),
):
    """Get a list of books from Project Gutenberg"""
    try:
        return catalogue.search(search, page, stories)
    except CatalogueUnavailable as e:
        logger.warning("%s", e)
        raise HTTPException(status_code=502, detail=NO_CATALOGUE)


@router.get("/books/{book_id}", response_model=BookInfo)
def get_book(book: dict = Depends(load_book)):
    """Get a book and its chapters"""
    chapters = [
        {"number": number, "title": chapter["title"], "percent": bookmark_service.describe(book, number)["percent"]}
        for number, chapter in enumerate(book["chapters"], 1)
    ]
    return {"id": book["id"], "title": book["title"], "author": book["author"], "chapters": chapters}


@router.get("/books/{book_id}/cover", response_class=Response)
def get_cover(book_id: int):
    """Get the cover of a book. The website takes its colours from it.

    Browsers do not let a website read the colours of a picture that comes straight from Project Gutenberg.
    """
    try:
        cover = BookService.get_cover(book_id)
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Error downloading the cover: {e!r}")
    if cover is None:
        raise HTTPException(status_code=404, detail="This book has no cover")
    return Response(cover, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=604800"})


@router.post("/books/{book_id}/locate", response_model=List[Place])
def locate(request: LocateRequest, book: dict = Depends(load_book)):
    """Find the reader's place. A phrase can match several places, or none."""
    if len(request.model_fields_set) != 1:
        raise HTTPException(status_code=422, detail="Give either a phrase, a percentage or a chapter")
    try:
        if request.phrase is not None:
            return bookmark_service.find_phrase(book, request.phrase)
        if request.percent is not None:
            return [bookmark_service.find_percent(book, request.percent)]
        return [bookmark_service.describe(book, request.chapter)]
    except bookmark_service.BadPlace as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/books/{book_id}/prepare", status_code=202)
def prepare(request: PrepareRequest, book: dict = Depends(load_book), cache: Cache = Depends(get_cache)) -> None:
    """Start summarizing chapters in the background, because the reader has opened the book"""
    background.prepare(book, request.chapter, cache)


@router.get("/books/{book_id}/prepare", response_model=PrepareStatus)
def prepare_status(book_id: int):
    """How far the background summaries of a book are"""
    return background.status(book_id)


@router.post("/books/{book_id}/welcome-back")
def welcome_back(
    book_id: int, request: WelcomeBackRequest, book: dict = Depends(load_book), cache: Cache = Depends(get_cache)
):
    """Remind the reader of the story up to their place.

    Streams one JSON object per line as each part is ready: place, scene, progress, chapter,
    paragraphs, story, character, done or error.
    """
    try:
        bookmark_service.describe(book, request.chapter, request.offset)
    except bookmark_service.BadPlace as e:
        raise HTTPException(status_code=400, detail=str(e))

    def lines():
        try:
            for event in SummaryService(LLMService(cache)).welcome_back(book, request.chapter, request.offset):
                yield json.dumps(event) + "\n"
        except Exception as e:
            # The response has already started, so an error status is no longer possible.
            logger.exception("Welcome back failed for book %s", book_id)
            message = str(e) if isinstance(e, RuntimeError) else "Something went wrong while preparing your recap"
            yield json.dumps({"type": "error", "message": message}) + "\n"

    return RecapResponse(lines(), lambda: background.prepare(book, request.chapter, cache))

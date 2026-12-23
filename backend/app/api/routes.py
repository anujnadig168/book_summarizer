from typing import List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.book_service import BookNotSupported, BookService
from app.services.cache import Cache
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService

router = APIRouter(prefix="/api")


class ChapterInfo(BaseModel):
    number: int
    title: str


class ChapterSummary(ChapterInfo):
    summary: str


class SummarizeRequest(BaseModel):
    book_id: int
    chapter: int = Field(ge=1, description="Last chapter to include, counted from 1")


class SummaryResponse(BaseModel):
    summary: str
    book_title: str
    author: str
    chapter: int
    chapters: List[ChapterSummary]


def get_cache() -> Cache:
    return Cache()


def load_book(book_id: int, cache: Cache) -> dict:
    try:
        return BookService.get_book_with_chapters(book_id, cache)
    except BookNotSupported as e:
        raise HTTPException(status_code=422, detail=str(e))
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Book not found")
        raise HTTPException(status_code=502, detail=f"Error downloading book: {e}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=502, detail=f"Error downloading book: {e!r}")


@router.get("/books")
async def get_books(search: Optional[str] = None, page: int = Query(1, ge=1)):
    """Get a list of books from Project Gutenberg"""
    try:
        return await BookService.get_books(search_query=search, page=page)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching books: {str(e)}")


@router.get("/books/{book_id}")
async def get_book(book_id: int):
    """Get details for a specific book"""
    try:
        return await BookService.get_book_by_id(book_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=f"Book not found: {str(e)}")


# The endpoints below do slow blocking work. Being plain functions, they run in a
# worker thread and don't hold up other requests.

@router.get("/books/{book_id}/chapters", response_model=List[ChapterInfo])
def get_chapters(book_id: int, cache: Cache = Depends(get_cache)):
    """List the chapters of a book"""
    book = load_book(book_id, cache)
    return [{"number": i, "title": chapter["title"]} for i, chapter in enumerate(book["chapters"], 1)]


@router.post("/summarize", response_model=SummaryResponse)
def summarize_book(request: SummarizeRequest, cache: Cache = Depends(get_cache)):
    """Summarize a book up to and including a chapter"""
    book = load_book(request.book_id, cache)
    if request.chapter > len(book["chapters"]):
        raise HTTPException(status_code=400, detail=f"This book has {len(book['chapters'])} chapters")
    try:
        result = SummaryService(LLMService(cache)).summarize(book, request.chapter)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=f"Error generating summary: {e}")
    return SummaryResponse(
        summary=result["summary"],
        book_title=book["title"],
        author=book["author"],
        chapter=request.chapter,
        chapters=result["chapters"],
    )

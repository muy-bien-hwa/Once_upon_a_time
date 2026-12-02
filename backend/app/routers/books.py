"""도서관 API 주소 (D-107)

펴내기 투표는 가지(= 끝 문장) 밑에 있다 → routers/sentences.py.
도서관은 이야기 하나에 매이지 않은 **모두의 책꽂이**라서 주소도 이야기 밑이 아닌 여기에 둔다.

낱말 주의: 펴내기·도서관이며, 약관 20·21조의 "출판"(운영자가 내는 종이책)과는 다른 일이다
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import DbSession, OptionalUser
from app.schemas.book import BookListOut, BookOut
from app.services import books as book_service

router = APIRouter(prefix="/api/books", tags=["books"])


@router.get("")
def list_books(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> BookListOut:
    """도서관 — 펴낸 책을 최근 순으로 (로그인 없이 누구나, 다른 목록과 같은 모양)"""
    return book_service.list_books(db, page, size)


@router.get("/{book_id}")
def get_book(book_id: int, db: DbSession, user: OptionalUser) -> BookOut:
    """책 한 권 전체 — 첫 문장부터 끝 문장까지 (읽기 화면이 쓰는 그 경로 조회를 그대로 씀)

    펴내기 전에 지워진 문장은 본문이 비어 와서 화면이 "(삭제된 문장입니다)"를 그린다
    """
    return book_service.read_book(db, book_id, user_id=user.id if user else None)

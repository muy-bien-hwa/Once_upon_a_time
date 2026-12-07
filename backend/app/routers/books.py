"""도서관 API 주소 (D-107)

펴내기 투표는 가지(= 끝 문장) 밑에 있다 → routers/sentences.py.
도서관은 이야기 하나에 매이지 않은 **모두의 책꽂이**라서 주소도 이야기 밑이 아닌 여기에 둔다.

낱말 주의: 펴내기·도서관이며, 약관 20·21조의 "출판"(운영자가 내는 종이책)과는 다른 일이다
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import ActiveUser, DbSession, OptionalUser
from app.schemas.book import BookListOut, BookOut, BookProposalListOut
from app.schemas.report import ReportCreate, ReportOut
from app.services import books as book_service
from app.services import reports as report_service

router = APIRouter(prefix="/api/books", tags=["books"])


@router.get("")
def list_books(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> BookListOut:
    """도서관 — 펴낸 책을 최근 순으로 (로그인 없이 누구나, 다른 목록과 같은 모양)"""
    return book_service.list_books(db, page, size)


@router.get("/proposals")
def list_proposals(
    db: DbSession,
    user: OptionalUser,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> BookProposalListOut:
    """도서관의 "펴내기 투표" 칸 — 지금 열려 있는 투표를 곧 닫히는 것부터

    로그인 없이도 볼 수 있고, 로그인했으면 내가 투표할 수 있는지·어떻게 눌렀는지도 함께 옴.
    읽는 김에 기한이 지난 투표를 닫아 주므로, 통과된 책이 책꽂이에 저절로 올라온다
    """
    return book_service.list_proposals(db, page, size, user_id=user.id if user else None)


@router.get("/{book_id}")
def get_book(book_id: int, db: DbSession, user: OptionalUser) -> BookOut:
    """책 한 권 전체 — 첫 문장부터 끝 문장까지 (읽기 화면이 쓰는 그 경로 조회를 그대로 씀)

    펴내기 전에 지워진 문장은 본문이 비어 와서 화면이 "(삭제된 문장입니다)"를 그린다.
    신고로 접힌 문장은 **책 안에서는 그대로 보인다** — 문장과 책은 별개 (D-19)
    """
    return book_service.read_book(db, book_id, user_id=user.id if user else None)


@router.post("/{book_id}/reports", status_code=201)
def report_book(book_id: int, data: ReportCreate, db: DbSession, user: ActiveUser) -> ReportOut:
    """책 신고 (#66, D-19)

    **자동으로 가려지지 않는다** — 신고는 쌓이기만 하고 운영자가 보고 가린다.
    책 한 권에 여러 작가의 문장이 통째로 들어 있어, 몇 사람이 짜면 남의 작품을 지울 수 있고
    작가들의 펴내기 투표(D-107)를 신고 몇 건이 뒤집는 모양이 되기 때문
    """
    report_service.report_book(db, user, book_id, data)
    return ReportOut()

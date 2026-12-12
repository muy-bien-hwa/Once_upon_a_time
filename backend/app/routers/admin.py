"""운영자 화면 (D-19) — 신고 처리

**모든 주소가 운영자에게만 열린다.** 운영자가 아니면 로그인 여부와 상관없이 404다
(403으로 답하면 주소를 찍어 본 사람에게 "그런 화면이 있다"를 알려 주는 셈이므로, deps.py 참고).

여기서만 나가는 것: 신고 수 · 사유 · 500자 설명 · 신고한 사람의 닉네임 (약관 제25조 ⑥).
다른 어떤 응답에도 이 값들을 넣지 않는다 (D-93)
"""

from fastapi import APIRouter, Query

from app.deps import DbSession, OperatorUser
from app.schemas.admin import (
    BookDetail,
    ModerateCreate,
    ModerationKind,
    PurgeOut,
    ReasonIn,
    ReportDetail,
    ReportPileList,
    SuspensionCreate,
    SuspensionOut,
)
from app.services import moderation

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/reports")
def list_reports(
    db: DbSession,
    user: OperatorUser,
    kind: ModerationKind | None = None,
    limit: int = Query(default=moderation.DEFAULT_LIMIT, ge=1, le=200),
) -> ReportPileList:
    """아직 처리하지 않은 신고가 쌓인 대상들 (#62) — 신고 많은 순

    `purgeable`도 함께 보냄: 석 달에 한 번 비우기를 **반드시** 해야 하는 일이라
    화면 위쪽에 수가 보여야 잊지 않는다 (처리방침 13조)
    """
    return moderation.pile(db, [kind] if kind else None, limit)


@router.get("/reports/{kind}/{target_id}")
def read_report(
    kind: ModerationKind, target_id: int, db: DbSession, user: OperatorUser
) -> ReportDetail:
    """대상 하나 — 내용 전문 + 신고 내역 전부 (#63)"""
    return moderation.detail(db, kind, target_id)


@router.post("/moderate")
def moderate(data: ModerateCreate, db: DbSession, user: OperatorUser) -> ReportDetail:
    """되돌리기·가리기·숨기기·그대로 두기 (#64)

    바뀐 모습을 그대로 돌려줌 → 화면이 그 자리에서 다시 그려진다 (다시 묻지 않음).
    접거나 숨기는 경우에는 사유를 받아 쓴 사람에게 알린다 (약관 제26조 ⑩)
    """
    return moderation.act(db, data.kind, data.id, data.action, data.reason)


@router.post("/reports/purge")
def purge_reports(db: DbSession, user: OperatorUser) -> PurgeOut:
    """처리한 지 90일이 지난 신고 기록을 지움 (#65) — **되돌릴 수 없음**

    화면은 몇 건을 지우는지 보여 주고 한 번 더 묻는다 (사본을 남기지 않기 때문, 처리방침 13조)
    """
    return PurgeOut(removed=moderation.purge(db))


# ── 책 (D-19) ──


@router.get("/books/{book_id}")
def read_book(book_id: int, db: DbSession, user: OperatorUser) -> BookDetail:
    """책 하나 — 지금 상태와 신고 내역 (#67)"""
    return moderation.book(db, book_id)


@router.put("/books/{book_id}/hidden")
def hide_book(book_id: int, data: ReasonIn, db: DbSession, user: OperatorUser) -> BookDetail:
    """책을 가림 (#68) — 책꽂이에서 빠지고 주소로 들어가면 안내만 뜬다

    가리는 것은 **책뿐**이다. 그 갈래를 이야기 쪽에서 읽는 것은 그대로 (문장과 책은 별개).
    사유는 비울 수 없고, 그 가지에 문장을 쓴 작가 **모두에게** 그대로 간다 (약관 제20조의2 ⑩)
    """
    return moderation.hide_book(db, book_id, data.reason, user.id)


@router.delete("/books/{book_id}/hidden")
def unhide_book(book_id: int, db: DbSession, user: OperatorUser) -> BookDetail:
    """가린 책을 다시 보이게 함 (#69)"""
    return moderation.unhide_book(db, book_id)


@router.delete("/books/{book_id}")
def take_back_book(book_id: int, db: DbSession, user: OperatorUser) -> BookDetail:
    """책을 거둠 (#70) — 회원에게는 없는 기능, 운영자만 (D-19)

    줄은 지우지 않고 거둔 때만 적는다. 그 갈래의 잠금도 함께 풀려 다시 쓸 수 있게 된다
    """
    return moderation.take_back_book(db, book_id)


# ── 이용 제한 (D-19, 약관 제26조 ⑦) ──


@router.put("/users/{user_id}/suspension")
def suspend_member(
    user_id: int, data: SuspensionCreate, db: DbSession, user: OperatorUser
) -> SuspensionOut:
    """회원의 이용을 제한함 (#71)

    사유는 비울 수 없다 — 약관이 사유 통지를 요구하므로. 기한을 비우면 무기한이다.
    막히는 것은 **새로 쓰거나 누르는 일**이고, 내 글 지우기·표 거두기·탈퇴·읽기는 그대로 (deps.py)
    """
    return moderation.suspend(db, user_id, data)


@router.delete("/users/{user_id}/suspension")
def lift_suspension(user_id: int, db: DbSession, user: OperatorUser) -> SuspensionOut:
    """제한을 풂 (#72) — 걸려 있지 않아도 그냥 성공"""
    return moderation.lift(db, user_id)

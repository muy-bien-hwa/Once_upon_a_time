"""운영자 화면 (D-19) — 신고 처리

**모든 주소가 운영자에게만 열린다.** 운영자가 아니면 로그인 여부와 상관없이 404다
(403으로 답하면 주소를 찍어 본 사람에게 "그런 화면이 있다"를 알려 주는 셈이므로, deps.py 참고).

여기서만 나가는 것: 신고 수 · 사유 · 500자 설명 · 신고한 사람의 닉네임 (약관 제25조 ⑥).
다른 어떤 응답에도 이 값들을 넣지 않는다 (D-93)
"""

from fastapi import APIRouter, Query

from app.deps import DbSession, OperatorUser
from app.schemas.admin import (
    ModerateCreate,
    ModerationKind,
    PurgeOut,
    ReportDetail,
    ReportPileList,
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

    바뀐 모습을 그대로 돌려줌 → 화면이 그 자리에서 다시 그려진다 (다시 묻지 않음)
    """
    return moderation.act(db, data.kind, data.id, data.action)


@router.post("/reports/purge")
def purge_reports(db: DbSession, user: OperatorUser) -> PurgeOut:
    """처리한 지 90일이 지난 신고 기록을 지움 (#65) — **되돌릴 수 없음**

    화면은 몇 건을 지우는지 보여 주고 한 번 더 묻는다 (사본을 남기지 않기 때문, 처리방침 13조)
    """
    return PurgeOut(removed=moderation.purge(db))

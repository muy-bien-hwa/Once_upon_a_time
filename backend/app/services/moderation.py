"""운영자(PM)의 신고 처리 (D-19, 약관 제25·26조)

**화면(`routers/admin.py`)과 터미널 도구(`scripts/moderate.py`)가 같은 함수를 쓴다.**
규칙이 두 곳으로 갈라지면 "화면에서는 되는데 터미널에서는 안 되는" 상태가 생긴다.
터미널 도구는 화면이 깨지거나 로그인이 막혔을 때의 뒷문으로 남겨 둔다 (D-19 결정 4).

누가 운영자인지는 여기서 정하지 않는다 — `.env`의 `OPERATOR_USER_IDS` (config.py · deps.py).
DB에 "관리자" 칸을 두지 않은 까닭도 거기 적혀 있다.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased

from app.errors import api_error
from app.models import ForumComment, ForumPost, Report, Sentence, Story, User
from app.models.report import REASONS
from app.schemas.admin import (
    ModerationAction,
    ModerationKind,
    ReportDetail,
    ReportPile,
    ReportPileList,
    ReportRow,
)
from app.services import reports as report_service
from app.services import users as user_service

# 목록에 한 번에 보여 줄 줄 수 (더 보려면 늘려서 다시 부름)
DEFAULT_LIMIT = 50

REASON_LABELS = dict(
    zip(
        REASONS,
        ("욕설·비방", "음란·선정성", "폭력·잔혹", "광고·도배", "개인정보 노출", "표절", "기타"),
        strict=True,
    )
)

STATUS_LABELS = {"active": "보임", "folded": "접힘", "deleted": "삭제", "removed": "숨김"}

# 조치 → 바꿔 놓을 상태 (done은 상태를 건드리지 않고 신고만 처리됨으로)
ACTIONS: dict[str, str | None] = {
    "unfold": "active",
    "fold": "folded",
    "hide": "removed",
    "done": None,
}

_post = aliased(ForumPost)


@dataclass(frozen=True)
class Target:
    model: type
    column: InstrumentedAttribute
    label: str


TARGETS: dict[str, Target] = {
    "sentence": Target(Sentence, Report.sentence_id, "문장"),
    "post": Target(ForumPost, Report.post_id, "글"),
    "comment": Target(ForumComment, Report.comment_id, "댓글"),
}


# ── 목록 ──


def pile(db: Session, kinds: list[str] | None = None, limit: int = DEFAULT_LIMIT) -> ReportPileList:
    """아직 처리하지 않은 신고가 쌓인 대상들 — 신고 많은 순 → 최근 순

    종류가 셋이라 질의도 셋이다 (종류마다 붙는 표가 달라 한 번에 묶을 수 없음).
    줄마다 다시 묻는 곳은 없다 — 이야기 제목까지 그 질의 안에서 함께 가져온다
    """
    chosen = kinds or list(TARGETS)
    rows = [row for kind in chosen for row in _piled(db, kind)]
    # 종류가 섞여 있어도 신고가 많은 것부터, 같으면 최근 신고부터
    rows.sort(key=lambda item: (item.report_count, item.last_reported_at), reverse=True)
    return ReportPileList(items=rows[:limit], total=len(rows), purgeable=purgeable(db))


def purgeable(db: Session, keep: timedelta = report_service.HANDLED_KEEP) -> int:
    """비우기로 지울 수 있는 신고 수 (처리한 지 90일이 지난 것)"""
    return db.scalar(
        select(func.count())
        .select_from(Report)
        .where(Report.resolved_at < datetime.now(UTC) - keep)
    )


def _piled(db: Session, kind: str) -> list[ReportPile]:
    count = func.count(Report.id)
    latest = func.max(Report.created_at)
    target = TARGETS[kind]
    rows = db.execute(
        _with_context(
            select(
                target.model, func.coalesce(User.nickname, user_service.WITHDRAWN), count, latest
            )
            .join(User, User.id == target.model.author_id)
            .join(Report, target.column == target.model.id)
            .where(Report.resolved_at.is_(None)),
            kind,
        )
        .group_by(target.model.id, User.nickname, Story.title, Story.id)
        .order_by(count.desc(), latest.desc())
    ).all()
    return [_to_pile(kind, row) for row in rows]


def _with_context(statement: Select, kind: str) -> Select:
    """이야기 제목을 함께 가져오는 조인 — 운영자가 맥락을 보고 판단하도록

    댓글은 이야기까지 두 다리를 건넌다 (댓글 → 글 → 이야기)
    """
    if kind == "sentence":
        return statement.add_columns(Story.id, Story.title).join(
            Story, Story.id == Sentence.story_id
        )
    if kind == "post":
        return statement.add_columns(Story.id, Story.title).join(
            Story, Story.id == ForumPost.story_id
        )
    return (
        statement.add_columns(Story.id, Story.title)
        .join(_post, _post.id == ForumComment.post_id)
        .join(Story, Story.id == _post.story_id)
    )


def _to_pile(kind: str, row) -> ReportPile:
    target, nickname, count, latest, story_id, story_title = row
    return ReportPile(
        kind=kind,
        kind_label=TARGETS[kind].label,
        id=target.id,
        status=target.status,
        status_label=STATUS_LABELS.get(target.status, target.status),
        title=target.title if kind == "post" else None,
        body=_body_of(kind, target),
        author_nickname=nickname,
        where=_where_of(kind, target, story_id, story_title),
        url=_url_of(kind, target),
        report_count=count,
        last_reported_at=latest,
    )


def _body_of(kind: str, target) -> str:
    """가려진 뒤에도 운영자에게는 본문이 그대로 보인다 — 판단하려면 글을 봐야 하므로"""
    return target.content if kind == "sentence" else (target.body or "")


def _where_of(kind: str, target, story_id: int, story_title: str) -> str:
    if kind == "sentence":
        return f"이야기 {story_id}번 「{story_title}」"
    if kind == "post":
        return f"이야기 {story_id}번 「{story_title}」 커뮤니티"
    return f"이야기 {story_id}번 「{story_title}」 커뮤니티 글 {target.post_id}번의 댓글"


def _url_of(kind: str, target) -> str:
    """앱에서 그 자리로 가는 주소 (댓글은 제 화면이 없어 달린 글로)"""
    if kind == "sentence":
        return f"/s/{target.id}"
    if kind == "post":
        return f"/forum/posts/{target.id}"
    return f"/forum/posts/{target.post_id}"


# ── 한 건 펼치기 ──


def detail(db: Session, kind: ModerationKind, target_id: int) -> ReportDetail:
    """대상 하나 — 내용 전문 + 신고 내역 전부 (사유·설명·신고자)

    **판단은 신고 내용이 아니라 글 자체를 보고 한다** — 여럿이 짜고 신고할 수 있으므로
    (08-moderation의 당부. 화면에도 같은 말을 한 줄 띄운다)
    """
    target = _find(db, kind, target_id)
    column = TARGETS[kind].column
    story_id, story_title = _story_of(db, kind, target)
    waiting, total = db.execute(
        select(
            func.count().filter(Report.resolved_at.is_(None)),
            func.count(),
        )
        .select_from(Report)
        .where(column == target_id)
    ).one()
    rows = db.execute(
        select(Report, func.coalesce(User.nickname, user_service.WITHDRAWN))
        .join(User, User.id == Report.reporter_id)
        .where(column == target_id)
        .order_by(Report.created_at)
    ).all()

    pile_row = _to_pile(
        kind,
        (
            target,
            user_service.name_of(_author_name(db, target)),
            waiting,
            _last(rows),
            story_id,
            story_title,
        ),
    )
    return ReportDetail(
        **pile_row.model_dump(),
        author_id=target.author_id,
        created_at=target.created_at,
        total_count=total,
        warning=_warning(kind, target),
        reports=[
            ReportRow(
                created_at=report.created_at,
                reporter_nickname=nickname,
                reason=report.reason,
                reason_label=REASON_LABELS.get(report.reason, report.reason),
                detail=report.detail,
                resolved_at=report.resolved_at,
            )
            for report, nickname in rows
        ],
    )


def _last(rows) -> datetime:
    """마지막으로 신고된 때 (신고가 하나도 없으면 글이 쓰인 때로 둠)"""
    return max((report.created_at for report, _ in rows), default=datetime.now(UTC))


def _author_name(db: Session, target) -> str | None:
    author = db.get(User, target.author_id)
    return author.nickname if author else None


def _story_of(db: Session, kind: str, target) -> tuple[int, str]:
    if kind == "comment":
        target = db.get(ForumPost, target.post_id)
    story = db.get(Story, target.story_id)
    return story.id, story.title


def _warning(kind: str, target) -> str | None:
    """숨기기 전에 알아야 할 것 (터미널 도구가 물어보던 그 경고)"""
    if kind == "sentence" and target.parent_id is None:
        return "이 문장은 이야기의 첫 문장이라, 숨기면 그 이야기가 목록에서 통째로 사라져요."
    return None


def _find(db: Session, kind: ModerationKind, target_id: int):
    target = db.get(TARGETS[kind].model, target_id)
    if target is None:
        raise api_error(404, "TARGET_NOT_FOUND", f"없는 {TARGETS[kind].label}이에요")
    return target


# ── 조치 ──


def act(
    db: Session, kind: ModerationKind, target_id: int, action: ModerationAction
) -> ReportDetail:
    """되돌리기·가리기·숨기기·그대로 두기 (D-19)

    어느 쪽이든 **그 대상에 쌓인 신고를 모두 "처리됨"으로 표시**한다 →
    목록에서 빠지고, 옛 신고 때문에 다시 접히지도 않는다 (새 신고가 기준만큼 모이면 다시 접힘)
    """
    target = _find(db, kind, target_id)
    status = ACTIONS[action]
    if status is not None and target.status == status and action != "unfold":
        raise api_error(409, "ALREADY_IN_STATE", f"이미 {STATUS_LABELS[status]} 상태예요")

    if status is not None:
        target.status = status
    # 상태를 바꾼 것도 이 안에서 함께 저장됨 (mark_handled가 commit한다)
    report_service.mark_handled(db, TARGETS[kind].column, target_id)
    return detail(db, kind, target_id)


def purge(db: Session, keep: timedelta = report_service.HANDLED_KEEP) -> int:
    """처리한 지 오래된 신고 기록을 지움 — **되돌릴 수 없고 사본도 없다**

    처리방침 13조에 "3개월 보관"이라고 적어 두었으므로, 실제로 돌려야 그 문서가 참이 된다.
    지우는 일 자체는 신고를 다루는 곳(services/reports.py)에 한 번만 두고 여기서는 부르기만 한다
    """
    return report_service.purge_handled(db, keep)

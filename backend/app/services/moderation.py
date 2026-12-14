"""운영자(PM)의 신고 처리 (D-19, 약관 제25·26조)

**화면(`routers/admin.py`)과 터미널 도구(`scripts/moderate.py`)가 같은 함수를 쓴다.**
규칙이 두 곳으로 갈라지면 "화면에서는 되는데 터미널에서는 안 되는" 상태가 생긴다.
터미널 도구는 화면이 깨지거나 로그인이 막혔을 때의 뒷문으로 남겨 둔다 (D-19 결정 4).

누가 운영자인지는 여기서 정하지 않는다 — `.env`의 `OPERATOR_USER_IDS` (config.py · deps.py).
DB에 "관리자" 칸을 두지 않은 까닭도 거기 적혀 있다.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased

from app.errors import api_error
from app.models import Book, ForumComment, ForumPost, Report, Sentence, Story, User
from app.models.report import REASONS
from app.schemas.admin import (
    NOTIFIED,
    BookDetail,
    BookPile,
    ModerationAction,
    ModerationKind,
    ReportDetail,
    ReportPile,
    ReportPileList,
    ReportRow,
    SuspensionCreate,
    SuspensionOut,
)
from app.services import branches, notifications
from app.services import reports as report_service
from app.services import users as user_service
from app.timeutil import KST

# 이야기를 시작한 작가 이름 (탈퇴하면 비므로 대신 쓸 이름을 넣어 둠)
_creator = func.coalesce(User.nickname, user_service.WITHDRAWN)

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
    return ReportPileList(
        items=rows[:limit],
        books=reported_books(db),
        total=len(rows),
        purgeable=purgeable(db),
    )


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
        return f"이야기 {story_id}번 「{story_title}」 소통 공간"
    return f"이야기 {story_id}번 「{story_title}」 소통 공간의 글 {target.post_id}번의 댓글"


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
        reports=[_to_report_row(report, nickname) for report, nickname in rows],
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
    db: Session,
    kind: ModerationKind,
    target_id: int,
    action: ModerationAction,
    reason: str = "",
) -> ReportDetail:
    """되돌리기·가리기·숨기기·그대로 두기 (D-19)

    어느 쪽이든 **그 대상에 쌓인 신고를 모두 "처리됨"으로 표시**한다 →
    목록에서 빠지고, 옛 신고 때문에 다시 접히지도 않는다 (새 신고가 기준만큼 모이면 다시 접힘)

    접거나 숨기면 **쓴 사람에게 사유를 알린다** (약관 제26조 ⑩) — 신고가 쌓여 저절로 접힐 때와
    같은 종류(content_folded)로 보내되, 운영자가 적은 사유를 함께 담는다.
    저절로 접힐 때에는 사람이 고른 말이 없어 사유가 비어 있다 (services/reports.py)
    """
    target = _find(db, kind, target_id)
    status = ACTIONS[action]
    if status is not None and target.status == status and action != "unfold":
        raise api_error(409, "ALREADY_IN_STATE", f"이미 {STATUS_LABELS[status]} 상태예요")

    if status is not None:
        target.status = status
    if kind == "sentence" and action in ("fold", "unfold"):
        # 자동 접힘과 **직접 가린 것**을 갈라 둔다 — 책 화면만 이 값을 본다 (D-19 결정 8)
        target.folded_by_operator_at = datetime.now(UTC) if action == "fold" else None
    if action in NOTIFIED:
        _notify_acted(db, kind, target, reason)
    # 상태를 바꾼 것도 이 안에서 함께 저장됨 (mark_handled가 commit한다)
    report_service.mark_handled(db, TARGETS[kind].column, target_id)
    return detail(db, kind, target_id)


def _notify_acted(db: Session, kind: ModerationKind, target, reason: str) -> None:
    """ "운영자가 내 글을 가렸고, 까닭은 이것이다"를 쓴 사람에게

    **누가 눌렀는지는 담지 않는다**(actor를 비움) — 신고 처리·이용 제한과 같다.
    되돌리기에는 보내지 않는다: 글이 그대로 다시 보이므로 화면이 곧 알림이다
    """
    story_id, _ = _story_of(db, kind, target)
    points_at = {"story_id": story_id, TARGETS[kind].column.key: target.id}
    if kind == "comment":
        # 댓글은 어느 글의 댓글인지까지 있어야 알림함에서 눌러 갈 수 있음 (reports.py와 같음)
        points_at["post_id"] = target.post_id
    notifications.notify(
        db, target.author_id, "content_folded", reason=reason.strip() or None, **points_at
    )


def purge(db: Session, keep: timedelta = report_service.HANDLED_KEEP) -> int:
    """처리한 지 오래된 신고 기록을 지움 — **되돌릴 수 없고 사본도 없다**

    처리방침 13조에 "3개월 보관"이라고 적어 두었으므로, 실제로 돌려야 그 문서가 참이 된다.
    지우는 일 자체는 신고를 다루는 곳(services/reports.py)에 한 번만 두고 여기서는 부르기만 한다
    """
    return report_service.purge_handled(db, keep)


# ── 책 (D-19) ──
#
# 책에는 **자동 접힘이 없다.** 신고는 쌓이기만 하고 운영자가 보고 가린다 (services/reports.py).
# 그래서 목록에서 문장·글·댓글과 따로 보여 준다 — 운영자가 보지 않으면 아무 일도 일어나지 않으므로


def reported_books(db: Session) -> list[BookPile]:
    """신고가 쌓인 책들 (아직 처리하지 않은 신고 기준, 많은 순)"""
    count = func.count(Report.id)
    latest = func.max(Report.created_at)
    rows = db.execute(
        select(Book, Story.title, _creator, count, latest)
        .join(Sentence, Sentence.id == Book.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == Story.creator_id)
        .join(Report, Report.book_id == Book.id)
        .where(Book.removed_at.is_(None), Report.resolved_at.is_(None))
        .group_by(Book.id, Story.title, User.nickname)
        .order_by(count.desc(), latest.desc())
    ).all()
    counted = branches.stats(db, [book.sentence_id for book, *_ in rows])
    return [
        _to_book_pile(book, title, creator, counted, number, last)
        for book, title, creator, number, last in rows
    ]


def book(db: Session, book_id: int) -> BookDetail:
    """책 하나 — 지금 상태와 신고 내역 (#67)"""
    row = db.execute(
        select(Book, Story.title, _creator)
        .join(Sentence, Sentence.id == Book.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == Story.creator_id)
        .where(Book.id == book_id)
    ).first()
    if row is None:
        raise api_error(404, "BOOK_NOT_FOUND", "없는 책이에요")

    found, title, creator = row
    counted = branches.stats(db, [found.sentence_id])
    stats = counted.get(found.sentence_id, branches.EMPTY)
    rows = db.execute(
        select(Report, func.coalesce(User.nickname, user_service.WITHDRAWN))
        .join(User, User.id == Report.reporter_id)
        .where(Report.book_id == book_id)
        .order_by(Report.created_at)
    ).all()
    waiting = sum(1 for report, _ in rows if report.resolved_at is None)

    return BookDetail(
        **_to_book_pile(found, title, creator, counted, waiting, _last(rows)).model_dump(),
        published_at=found.published_at,
        sentence_count=stats.sentences,
        author_count=stats.authors,
        removed_at=found.removed_at,
        reports=[_to_report_row(report, nickname) for report, nickname in rows],
    )


def hide_book(db: Session, book_id: int, reason: str, actor_id: int | None = None) -> BookDetail:
    """책을 가림 (#68) — 책꽂이에서 빠지고 주소로 들어가면 안내만 뜸

    **가리는 것은 책뿐**이다. 그 갈래를 이야기 쪽(`/s/번호`)에서 읽는 것은 그대로다 —
    문장과 책은 별개라는 결정과 같은 결 (D-19)

    그 가지에 문장을 쓴 작가 **모두에게** 사유와 함께 알린다 (2026-12-13 PM 결정).
    책 한 권은 여럿의 것이라 한 사람에게만 알릴 수가 없고, 책에는 자동 접힘이 없어
    이 일은 **늘 사람이 한 일**이므로 사유가 늘 있다
    """
    found = _living_book(db, book_id)
    if found.hidden_at is not None:
        raise api_error(409, "ALREADY_IN_STATE", "이미 가린 책이에요")
    found.hidden_at = datetime.now(UTC)
    _notify_book_hidden(db, found, reason, actor_id)
    report_service.mark_handled(db, Report.book_id, book_id)
    return book(db, book_id)


def _notify_book_hidden(db: Session, found: Book, reason: str, actor_id: int | None) -> None:
    """그 가지에 문장을 쓴 작가 모두에게 (한 사람에게는 한 줄)

    명단은 펴내기 투표의 명단과 **같은 길**을 본다 (services/books.py의 `_roster_ids`) —
    다만 이야기를 시작한 작가·관리자는 넣지 않는다. 가려진 것은 그 **가지**이고,
    알림을 받을 까닭은 "내 문장이 거기 들어 있다"는 것이기 때문.
    숨김(removed) 문장만 "쓴 적 없는 것"으로 본다 (가지 끝 알림과 같은 기준).

    **누른 사람(운영자)은 건너뛴다.** 그 사람도 이 가지에 문장을 썼을 수 있는데, 방금 자기가
    한 일을 자기에게 알릴 까닭이 없다. notify의 actor 걸러내기를 쓰지 않는 까닭은,
    actor를 담으면 "누가 가렸는지"가 알림에 드러나기 때문 (신고 처리·이용 제한과 같은 규칙)
    """
    ending = db.get(Sentence, found.sentence_id)
    writers = db.scalars(
        select(Sentence.author_id)
        .where(
            Sentence.id.in_(branches.path_ids(found.sentence_id)),
            Sentence.status != "removed",
        )
        .distinct()
    ).all()
    for user_id in sorted(writers):
        if user_id == actor_id:
            continue
        # 가리키는 곳은 **가지의 끝 문장** — 책은 가려져 열 수 없지만 가지는 그대로 읽히므로
        # (누가 눌렀는지는 담지 않는다: 신고 처리·이용 제한과 같다)
        notifications.notify(
            db,
            user_id,
            "book_hidden",
            story_id=ending.story_id,
            sentence_id=found.sentence_id,
            reason=reason.strip(),
        )


def unhide_book(db: Session, book_id: int) -> BookDetail:
    """가린 책을 다시 보이게 함 (#69)"""
    found = _living_book(db, book_id)
    found.hidden_at = None
    report_service.mark_handled(db, Report.book_id, book_id)
    return book(db, book_id)


def take_back_book(db: Session, book_id: int) -> BookDetail:
    """책을 거둠 (#70, D-19 — 회원에게는 없는 기능, 운영자만)

    줄은 **지우지 않는다** — 왜 사라졌는지 설명할 수 있는 유일한 기록이므로.
    거두면 그 갈래의 잠금도 함께 푼다: 잠근 까닭이 "책과 이야기가 달라지지 않게"인데
    책이 없어졌으므로 달라질 책이 없다 → 다시 삭제·끝 거두기·끼워넣기를 할 수 있다
    """
    found = _living_book(db, book_id)
    found.removed_at = datetime.now(UTC)
    _unlock_branch(db, found.sentence_id)
    report_service.mark_handled(db, Report.book_id, book_id)
    return book(db, book_id)


def _living_book(db: Session, book_id: int) -> Book:
    found = db.get(Book, book_id)
    if found is None or found.removed_at is not None:
        raise api_error(404, "BOOK_NOT_FOUND", "없는 책이에요")
    return found


def _unlock_branch(db: Session, sentence_id: int) -> None:
    """그 갈래의 잠금을 풂 — **다른 책이 아직 쓰고 있는 문장은 빼고**

    가지들은 앞부분을 함께 쓴다. 책 둘이 같은 앞 문장을 지나가는데 한 권을 거뒀다고
    그 문장까지 풀면 남은 책의 글자가 바뀔 수 있다. 책 수는 많지 않으므로
    살아 있는 책들의 길을 모아 빼는 것으로 충분하다
    """
    others = db.scalars(
        select(Book.sentence_id).where(Book.removed_at.is_(None), Book.sentence_id != sentence_id)
    ).all()
    keep: set[int] = set()
    for other in others:
        keep.update(db.scalars(branches.path_ids(other)))

    free = [sid for sid in db.scalars(branches.path_ids(sentence_id)) if sid not in keep]
    if free:
        db.execute(update(Sentence).where(Sentence.id.in_(free)).values(locked_at=None))


def _to_book_pile(found: Book, title: str, creator: str, counted, number: int, last) -> BookPile:
    stats = counted.get(found.sentence_id, branches.EMPTY)
    others = stats.authors - 1
    return BookPile(
        id=found.id,
        story_title=title,
        authors=f"{creator} 외 {others}명" if others > 0 else creator,
        hidden=found.hidden_at is not None,
        report_count=number,
        last_reported_at=last,
        url=f"/library/books/{found.id}",
    )


def _to_report_row(report: Report, nickname: str) -> ReportRow:
    return ReportRow(
        created_at=report.created_at,
        reporter_nickname=nickname,
        reason=report.reason,
        reason_label=REASON_LABELS.get(report.reason, report.reason),
        detail=report.detail,
        resolved_at=report.resolved_at,
    )


# ── 이용 제한 (D-19, 약관 제26조 ⑦) ──


def suspend(db: Session, user_id: int, data: SuspensionCreate) -> SuspensionOut:
    """회원의 이용을 제한함 (#71)

    막는 것은 **쓰기 전부**다 (문장·이야기·글·댓글·투표·추천·신고·후보 내기).
    읽기와 로그인은 그대로 둔다 — 제재 안내를 보려면 들어올 수 있어야 하기 때문.

    사유는 비울 수 없다 (약관 제26조 ⑦이 사유 통지를 요구) → 알림으로 바로 알리고,
    마이페이지의 띠에도 같은 글이 뜬다 (알림을 꺼 두었어도 띠는 뜸)
    """
    user = _member(db, user_id)
    user.suspended_at = datetime.now(UTC)
    user.suspended_until = data.until
    user.suspend_reason = data.reason
    # 그 일을 한 사람(운영자)은 담지 않는다 — 신고 처리와 같다 (누가 눌렀는지는 알리지 않음)
    notifications.notify(db, user.id, "account_suspended")
    db.commit()
    return _to_suspension(user)


def lift(db: Session, user_id: int) -> SuspensionOut:
    """제한을 풂 (#72) — 걸려 있지 않아도 그냥 성공 (표 거두기와 같은 방식)"""
    user = _member(db, user_id)
    user.suspended_at = None
    user.suspended_until = None
    user.suspend_reason = None
    db.commit()
    return _to_suspension(user)


def suspension_notice(user: User) -> str | None:
    """지금 막혀 있으면 본인에게 보여 줄 한 줄 (아니면 None)

    기한이 지나면 **저절로 풀린다** — 시계로 도는 일꾼이 없으므로 줄을 비우지 않고
    볼 때마다 견준다 (펴내기·끼워넣기가 기간을 다루는 방식과 같다)
    """
    if user.suspended_at is None:
        return None
    if user.suspended_until is not None and user.suspended_until <= datetime.now(UTC):
        return None
    when = (
        f"{user.suspended_until.astimezone(KST):%Y.%m.%d %H:%M}까지"
        if user.suspended_until
        else "따로 풀릴 때까지"
    )
    return f"이용이 제한되었어요 ({when}). 사유: {user.suspend_reason}"


def _member(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise api_error(404, "USER_NOT_FOUND", "없는 회원이에요")
    return user


def _to_suspension(user: User) -> SuspensionOut:
    return SuspensionOut(
        user_id=user.id,
        nickname=user_service.name_of(user.nickname),
        suspended_at=user.suspended_at,
        suspended_until=user.suspended_until,
        reason=user.suspend_reason,
    )

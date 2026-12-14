"""신고·자동 접기 (F-10, D-13·D-49·D-82·D-93)

- 1인 1회 (DB UNIQUE로 막음) · 자기 글은 신고 불가 · 접힘·삭제된 대상은 신고 불가
- 신고가 기준(기본 5건) 이상 쌓이면 **같은 처리 안에서** 바로 접힘(folded)
- 문장·소통 공간의 글·댓글이 같은 표(reports)를 씀 → 규칙도 한곳에서
- 접힘을 되돌리는 일은 PM이 직접 (운영 도구, D-19)
- 처리한 신고는 지우지 않고 "처리됨"으로 표시 → 3개월 뒤 정리 (운영정책 7조, D-95)
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased

from app.config import settings
from app.errors import api_error
from app.models import Book, ForumComment, ForumPost, Report, Sentence, User
from app.schemas.report import ReportCreate
from app.services import notifications
from app.services.forum import post_gone
from app.services.forum_comments import comment_gone, readable_post
from app.services.stories import find_visible_story

_root = aliased(Sentence)

# 처리한 신고를 남겨 두는 기간 (운영정책 7조)
HANDLED_KEEP = timedelta(days=90)


def report_sentence(db: Session, user: User, sentence_id: int, data: ReportCreate) -> None:
    """문장 신고 (#31)"""
    _check_detail(data)
    # 이야기(스토리)째 숨겨졌으면(첫 문장이 removed) 그 안의 문장도 없는 것으로 봄 (투표와 같은 기준)
    # 세는 동안 다른 신고가 끼어들지 못하게 문장 줄을 잠그고 읽음
    sentence = db.scalar(
        select(Sentence)
        .join(_root, and_(_root.story_id == Sentence.story_id, _root.parent_id.is_(None)))
        .where(Sentence.id == sentence_id, _root.status != "removed")
        .with_for_update(of=Sentence)
    )
    if sentence is None or sentence.status == "removed":
        raise api_error(404, "SENTENCE_NOT_FOUND", "없거나 사라진 문장이에요")
    _check_target(sentence, user, "문장")
    _save(db, user, sentence, Report.sentence_id, data, "문장", {"story_id": sentence.story_id})


def report_post(db: Session, user: User, post_id: int, data: ReportCreate) -> None:
    """소통 공간의 글 신고 (#32)"""
    _check_detail(data)
    post = db.scalar(select(ForumPost).where(ForumPost.id == post_id).with_for_update())
    if post is None or post.status == "removed":
        raise post_gone(db, post_id)
    find_visible_story(db, post.story_id)
    _check_target(post, user, "글")
    _save(db, user, post, Report.post_id, data, "글", {"story_id": post.story_id})


def report_comment(db: Session, user: User, comment_id: int, data: ReportCreate) -> None:
    """댓글 신고 (#33)"""
    _check_detail(data)
    comment = db.scalar(select(ForumComment).where(ForumComment.id == comment_id).with_for_update())
    if comment is None or comment.status == "removed":
        raise comment_gone(db, comment_id)
    # 글이 지워졌거나 이야기가 숨겨졌으면 그 안의 댓글도 보이지 않음
    post = readable_post(db, comment.post_id)
    _check_target(comment, user, "댓글")
    # 댓글 알림은 어느 글의 댓글인지까지 있어야 알림함에서 눌러 갈 수 있음
    _save(
        db,
        user,
        comment,
        Report.comment_id,
        data,
        "댓글",
        {"story_id": post.story_id, "post_id": post.id},
    )


def report_book(db: Session, user: User, book_id: int, data: ReportCreate) -> None:
    """도서관의 책 신고 (#66, D-19)

    **자동으로 가려지지 않는다.** 신고는 쌓이기만 하고 운영자가 보고 가린다 —
    책 한 권에는 여러 작가의 문장이 통째로 들어 있어 몇 사람이 짜면 남의 작품을 지울 수 있고,
    작가들의 펴내기 투표(D-107)를 신고 몇 건이 뒤집는 모양이 되기 때문.
    "자기 것은 신고 못 함" 규칙도 없다 — 책에는 주인이 한 사람이 아니다
    """
    _check_detail(data)
    book = db.get(Book, book_id)
    if book is None or book.removed_at is not None:
        raise api_error(404, "BOOK_NOT_FOUND", "없는 책이에요")
    if book.hidden_at is not None:
        # 이미 가려진 것에는 신고하지 않음 (문장·글과 같은 결, D-82)
        raise api_error(409, "REPORT_NOT_ALLOWED", "지금은 신고할 수 없는 책이에요")

    saved = db.scalar(
        insert(Report)
        .values(reporter_id=user.id, book_id=book_id, reason=data.reason, detail=data.detail)
        .on_conflict_do_nothing(index_elements=[Report.book_id, Report.reporter_id])
        .returning(Report.id)
    )
    if saved is None:
        raise api_error(409, "ALREADY_REPORTED", "이미 신고한 책이에요")
    db.commit()


def _check_detail(data: ReportCreate) -> None:
    """ "기타"는 무엇이 문제인지 알 수 없으므로 설명을 받음 (D-93)"""
    if data.reason == "other" and not data.detail:
        raise api_error(400, "REPORT_DETAIL_REQUIRED", "'기타'를 고르면 이유를 적어 주세요")


def _check_target(target: Sentence | ForumPost | ForumComment, user: User, label: str) -> None:
    """신고할 수 있는 대상인지 (내용이 가려졌으면 409 / 자기 것이면 403)"""
    if target.status != "active":
        # 이미 가려진 내용에는 신고도 하지 않음 (투표와 같은 이유, D-82)
        raise api_error(409, "REPORT_NOT_ALLOWED", f"지금은 신고할 수 없는 {label}이에요")
    if target.author_id == user.id:
        raise api_error(403, "SELF_REPORT", f"자기 {label}은 신고할 수 없어요")


def _save(
    db: Session,
    user: User,
    target: Sentence | ForumPost | ForumComment,
    column: InstrumentedAttribute,
    data: ReportCreate,
    label: str,
    points_at: dict[str, int],
) -> None:
    """신고를 저장하고, 기준만큼 쌓였으면 같은 처리 안에서 접음

    column = Report.sentence_id · Report.post_id · Report.comment_id 중 하나
    points_at = 접힘 알림이 가리킬 자리 (이야기 번호, 댓글이면 글 번호까지)
    """
    # 같은 사람이 두 번 보내도 DB가 거부 (UNIQUE) → 오류로 터지지 않게 "있으면 넘어가기"로 넣고
    # 새로 들어갔는지(id가 돌아왔는지)로 중복을 판단
    saved = db.scalar(
        insert(Report)
        .values(
            reporter_id=user.id,
            reason=data.reason,
            detail=data.detail,
            **{column.key: target.id},
        )
        .on_conflict_do_nothing(index_elements=[column, Report.reporter_id])
        .returning(Report.id)
    )
    if saved is None:
        raise api_error(409, "ALREADY_REPORTED", f"이미 신고한 {label}이에요")

    # 이미 처리한 신고는 빼고 셈 → 되돌린 글이 옛 신고 때문에 바로 다시 접히지 않음
    count = db.scalar(
        select(func.count())
        .select_from(Report)
        .where(column == target.id, Report.resolved_at.is_(None))
    )
    if count >= settings.reports_to_fold:
        # 내용을 가림 → 목록·화면에서 "신고 처리된 ..."만 보이고 그 뒤에 이어 쓸 수 없음 (D-69·D-70)
        #
        # **도서관에 펴낸 책의 문장(locked_at)도 여기서는 가려진다** (D-107):
        # 펴낸 책은 글자가 바뀌지 않아야 해서 지우기는 막지만(SENTENCE_LOCKED),
        # 신고로 가리는 일은 안전이 먼저라 막지 않는다. 자리와 길이는 그대로 남고
        # 글자만 "신고 처리된 문장입니다."로 바뀌므로 책의 뼈대는 흔들리지 않는다
        target.status = "folded"
        # 쓴 사람에게 접혔다는 사실을 알림 (D-104)
        # 누가 신고했는지는 넣지 않음(actor를 비움) — 신고한 사람은 아무에게도 보이지 않으므로 (D-93)
        notifications.notify(
            db,
            target.author_id,
            "content_folded",
            **points_at,
            **{column.key: target.id},
        )
    db.commit()


def mark_handled(db: Session, column: InstrumentedAttribute, target_id: int) -> int:
    """그 대상에 쌓인 신고를 "처리됨"으로 표시 (지우지는 않음)

    같은 처리 안에서 바꿔 둔 상태(active/folded/removed)도 함께 저장됨
    """
    handled = db.execute(
        update(Report)
        .where(column == target_id, Report.resolved_at.is_(None))
        .values(resolved_at=func.now())
    ).rowcount
    db.commit()
    return handled


def purge_handled(db: Session, keep: timedelta = HANDLED_KEEP) -> int:
    """처리한 지 오래된 신고를 지움 (사본은 남기지 않음, 운영정책 7조)"""
    gone = db.execute(delete(Report).where(Report.resolved_at < datetime.now(UTC) - keep)).rowcount
    db.commit()
    return gone

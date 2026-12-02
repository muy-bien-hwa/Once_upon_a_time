"""문장 조회·이어 쓰기: 개수 붙이기, status 처리, 정렬, 경로 (docs 04·07)"""

from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import ColumnElement, Row, func, select
from sqlalchemy.orm import Session, aliased

from app.config import settings
from app.errors import api_error
from app.models import Report, Sentence, SentenceVote, Story, User
from app.schemas.sentence import (
    PathOut,
    QuoteCandidate,
    QuoteCandidateListOut,
    SentenceOut,
    SentenceSort,
    StoryMapNode,
    StoryMapOut,
    StoryRef,
)
from app.services import levels, limits, notifications, users
from app.services.profiles import like_pattern
from app.services.ranking import rank_score
from app.timeutil import kst_now

_child = aliased(Sentence)

# 문장마다 붙이는 개수 (저장하지 않고 조회할 때 계산, docs 05 "캐시 컬럼 없음")
_up_count = (
    select(func.count())
    .where(SentenceVote.sentence_id == Sentence.id, SentenceVote.value == 1)
    .scalar_subquery()
)
_down_count = (
    select(func.count())
    .where(SentenceVote.sentence_id == Sentence.id, SentenceVote.value == -1)
    .scalar_subquery()
)
_child_count = (
    select(func.count())
    .select_from(_child)
    .where(_child.parent_id == Sentence.id, _child.status != "removed")
    .scalar_subquery()
)


def fetch_sentences(
    db: Session, *conditions: ColumnElement[bool], user_id: int | None = None
) -> list[SentenceOut]:
    """조건에 맞는 문장들을 개수 정보와 함께 가져옴 (removed는 항상 뺌)

    user_id를 주면 "내가 누른 표"도 함께 붙임 (F-07)
    """
    stmt = (
        select(
            Sentence,
            User.nickname,
            _up_count,
            _down_count,
            _child_count,
            _my_vote(user_id),
            _my_report(user_id),
        )
        .join(User, User.id == Sentence.author_id)
        .where(Sentence.status != "removed", *conditions)
    )
    return [_to_out(row) for row in db.execute(stmt)]


def _my_vote(user_id: int | None):
    """그 문장에 내가 누른 표 (없으면 NULL) / 로그인 안 했으면 아무에게도 안 맞는 번호로 조회"""
    return (
        select(SentenceVote.value)
        .where(
            SentenceVote.sentence_id == Sentence.id,
            SentenceVote.user_id == (user_id if user_id is not None else -1),
        )
        .scalar_subquery()
    )


def _my_report(user_id: int | None):
    """내가 이 문장을 신고했는지 (신고 수는 아무에게도 안 보임, D-93) / 로그인 전에는 항상 false"""
    return (
        select(Report.id)
        .where(
            Report.sentence_id == Sentence.id,
            Report.reporter_id == (user_id if user_id is not None else -1),
        )
        .exists()
    )


def count_authors(db: Session) -> int:
    """지금까지 문장을 한 번이라도 쓴 사람 수 (F-14)

    지운 문장은 세고(D-38), 관리자가 숨긴 문장은 뺌 → 옆에 적히는 문장 수와 기준을 맞춤
    """
    return db.scalar(
        select(func.count(func.distinct(Sentence.author_id))).where(Sentence.status != "removed")
    )


def count_sentences(db: Session) -> int:
    """지금까지 쌓인 문장 수 (F-14, 관리자가 숨긴 문장은 뺌)"""
    return db.scalar(select(func.count()).select_from(Sentence).where(Sentence.status != "removed"))


def get_sentence(db: Session, sentence_id: int, user_id: int | None = None) -> SentenceOut:
    """문장 1개. 없거나 숨김(removed)이면 404"""
    items = fetch_sentences(db, Sentence.id == sentence_id, user_id=user_id)
    if not items:
        raise _not_found()
    return items[0]


# 인용할 문장 찾기에서 한 번에 보여 주는 개수
QUOTE_SEARCH_SIZE = 10


def search_for_quote(db: Session, story_id: int, q: str, page: int = 1) -> QuoteCandidateListOut:
    """그 이야기(스토리) 안에서 낱말로 문장 찾기 (#38, D-102)

    인용할 수 있는 문장(보이는 문장)만, 최신순으로 10개씩 — 인용 규칙(_check_quote)과 같은 범위
    """
    size = QUOTE_SEARCH_SIZE
    q = q.strip()
    if not q:
        return QuoteCandidateListOut(items=[], page=page, size=size, total=0)
    where = (
        Sentence.story_id == story_id,
        Sentence.status == "active",
        Sentence.content.ilike(like_pattern(q), escape="\\"),
    )
    total = db.scalar(select(func.count()).select_from(Sentence).where(*where))
    rows = db.execute(
        select(Sentence.id, Sentence.content, User.nickname)
        .join(User, User.id == Sentence.author_id)
        .where(*where)
        .order_by(Sentence.created_at.desc(), Sentence.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    items = [
        QuoteCandidate(id=sentence_id, content=content, author_nickname=nickname)
        for sentence_id, content, nickname in rows
    ]
    return QuoteCandidateListOut(items=items, page=page, size=size, total=total)


def get_path(db: Session, sentence_id: int) -> PathOut:
    """첫 문장부터 이 문장까지 (#6)

    재귀 CTE: 이 문장에서 시작해 부모를 따라 첫 문장까지 올라가며 id를 모음
    """
    path = (
        select(Sentence.id, Sentence.parent_id)
        .where(Sentence.id == sentence_id)
        .cte("path", recursive=True)
    )
    path = path.union_all(
        select(Sentence.id, Sentence.parent_id).join(path, Sentence.id == path.c.parent_id)
    )
    ids = db.scalars(select(path.c.id)).all()
    items = sorted(fetch_sentences(db, Sentence.id.in_(ids)), key=lambda s: s.depth)
    # 없는 문장이거나, 경로 중간에 숨김(removed) 문장이 있으면 404
    if not ids or len(items) != len(ids):
        raise _not_found()
    story = db.get(Story, items[0].story_id)
    return PathOut(story=StoryRef(id=story.id, title=story.title), items=items)


# 지도 꼬리표에 쓰는 미리보기 길이 (F-16)
MAP_PREVIEW_LENGTH = 20


def build_story_map(db: Session, story_id: int) -> StoryMapOut:
    """이야기 한 편의 가지 모양 전체 (F-16)

    지도 화면은 이야기를 열 때 이것을 한 번만 받고, 그 뒤 확대·끌기는 받아 둔 것으로 처리함
    → 한 줄이 짧아(번호 셋 + 20자 미리보기) 문장 몇백 개짜리 이야기도 수십 KB 수준

    질의는 이야기 크기와 상관없이 두 번뿐: 이야기 확인(라우터) + 문장 전체 1번.
    문장이 depth를 들고 있어 재귀로 훑을 필요가 없고(docs 05: 트리는 story_id 하나로 통째 조회),
    부모·자식 관계는 아래에서 파이썬으로 한 번 훑으며 맞춤
    """
    rows = db.execute(
        select(
            Sentence.id,
            Sentence.parent_id,
            Sentence.depth,
            Sentence.status,
            Sentence.content,
            _up_count,
        )
        .where(Sentence.story_id == story_id)
        # 부모가 자식보다 먼저 나오도록 깊이 순 → 아래 한 번의 훑기로 숨김 가지를 잘라낼 수 있음
        .order_by(Sentence.depth, Sentence.id)
    )

    kept: set[int] = set()
    items: list[StoryMapNode] = []
    for sentence_id, parent_id, depth, status, content, up_count in rows:
        # 숨김(removed)은 아예 없는 문장이고, 그 아래 매달린 가지도 통째로 뺌
        # → 읽기 화면에서 길이 끊기는 모양(get_path)과 같게, 부모 없는 점이 지도에 떠 있지 않게
        if status == "removed" or (parent_id is not None and parent_id not in kept):
            continue
        kept.add(sentence_id)
        items.append(
            StoryMapNode(
                id=sentence_id,
                parent_id=parent_id,
                depth=depth,
                status=status,
                # 삭제·접힌 문장은 본문을 내보내지 않음 (D-63·D-69) → 지도도 다른 화면과 같은 규칙
                preview=None if status in ("deleted", "folded") else content[:MAP_PREVIEW_LENGTH],
                up_count=up_count,
            )
        )
    return StoryMapOut(items=items, total=len(items))


def list_children(
    db: Session, parent_id: int, sort: SentenceSort, user_id: int | None
) -> list[SentenceOut]:
    """이어진 문장들 (#7). 삭제·접힌 문장 아래의 이어진 문장도 볼 수 있음 (D-69)"""
    get_sentence(db, parent_id)  # 없거나 숨김이면 404
    items = fetch_sentences(db, Sentence.parent_id == parent_id, user_id=user_id)
    return order_sentences(items, sort, user_id)


def add_child(db: Session, user: User, parent_id: int, content: str) -> SentenceOut:
    """이어 쓰기 (#8)"""
    # 부모 문장을 잠그고 읽음 → 판단하는 동안 다른 요청(삭제·신고)이 끼어들지 못함
    parent = db.scalar(select(Sentence).where(Sentence.id == parent_id).with_for_update())
    if parent is None or parent.status == "removed":
        raise _not_found()
    if parent.status == "deleted":
        raise api_error(409, "PARENT_DELETED", "삭제된 문장 뒤에는 이어 쓸 수 없어요")
    if parent.status == "folded":
        raise api_error(409, "PARENT_FOLDED", "신고 처리된 문장 뒤에는 이어 쓸 수 없어요")
    limits.check_new_sentence(db, user, parent.story_id)

    # 이야기와 깊이는 요청으로 받지 않고 부모에서 계산 → 어긋날 수 없음
    child = Sentence(
        story_id=parent.story_id,
        parent_id=parent.id,
        author_id=user.id,
        content=content,
        depth=parent.depth + 1,
    )
    db.add(child)
    # 번호가 정해져야 알림이 "새로 쓰인 문장"을 가리킬 수 있어 먼저 흘려보냄 (저장은 아래에서 한 번에)
    db.flush()
    # 윗 문장을 쓴 사람에게 "누가 이어 썼어요" (D-104). 내 문장에 내가 이어 쓴 것이면 notify가 걸러냄
    notifications.notify(
        db,
        parent.author_id,
        "sentence_continued",
        actor_id=user.id,
        story_id=child.story_id,
        sentence_id=child.id,
    )
    # 문장 하나는 10점 → 이 문장으로 단계가 올랐으면 함께 알림 (D-104)
    notifications.check_level_up(db, user.id, levels.SENTENCE_POINTS)
    db.commit()
    return get_sentence(db, child.id)


def delete_sentence(db: Session, user: User, sentence_id: int) -> str:
    """내 문장 지우기 (F-09, D-06·D-47·D-92)

    - 뒤에 이어진 문장이 없으면 흔적 없이 사라짐(removed)
    - 있으면 "삭제된 문장" 자리만 남기고 뒷이야기는 유지(deleted)
    - 첫 문장은 이어진 문장이 하나라도 있으면 아예 지울 수 없음 (지우면 이야기가 통째로 사라지므로)
    돌려주는 값: "removed"(사라짐) 또는 "deleted"(자리만 남음)
    """
    # 판단하는 동안 누가 이어 쓰지 못하게 문장을 잠그고 읽음 (이어 쓰기도 같은 줄을 잠금)
    sentence = db.scalar(select(Sentence).where(Sentence.id == sentence_id).with_for_update())
    if sentence is None or sentence.status == "removed":
        raise _not_found()
    if sentence.status == "deleted":
        raise api_error(409, "ALREADY_DELETED", "이미 지운 문장이에요")
    if sentence.author_id != user.id:
        raise api_error(403, "NOT_MY_SENTENCE", "내가 쓴 문장만 지울 수 있어요")

    has_children = db.scalar(
        select(_child.id)
        .where(_child.parent_id == sentence.id, _child.status != "removed")
        .limit(1)
    )
    if has_children is None:
        # 아무도 이어 쓰지 않음 → 흔적 없이 (첫 문장이면 이야기도 목록에서 사라짐, D-92)
        sentence.status = "removed"
    elif sentence.parent_id is None:
        raise api_error(409, "ROOT_HAS_CHILDREN", "이어진 문장이 있어서 첫 문장은 지울 수 없어요")
    else:
        sentence.status = "deleted"

    db.commit()
    return sentence.status


def order_sentences(
    items: list[SentenceOut], sort: SentenceSort, user_id: int | None
) -> list[SentenceOut]:
    """보통 문장은 sort 기준으로 높은 것이 위 / 접힘·삭제된 문장은 맨 아래에 작성순 (04 규칙 2)"""
    normal = [s for s in items if s.status == "active"]
    bottom = sorted((s for s in items if s.status != "active"), key=lambda s: (s.created_at, s.id))
    return sorted(normal, key=_sort_key(sort, user_id), reverse=True) + bottom


def _sort_key(sort: SentenceSort, user_id: int | None) -> Callable[[SentenceOut], tuple]:
    if sort == "latest":
        return lambda s: (s.created_at, s.id)
    if sort == "votes":
        # 추천순 = 추천 − 비추천 (D-64), 같으면 최신순
        return lambda s: (s.up_count - s.down_count, s.created_at, s.id)

    # score: 투표 + 최신성 + 흔들기 (docs 04)
    now = datetime.now(UTC)
    kst_date = kst_now().date().isoformat()
    return lambda s: (
        rank_score(
            up=s.up_count,
            down=s.down_count,
            age_hours=max((now - s.created_at).total_seconds() / 3600, 0),
            user_id=user_id,
            item_id=s.id,
            kst_date=kst_date,
            b=settings.sentence_rank_b,
            h=settings.sentence_rank_h,
            j0=settings.sentence_rank_j0,
        ),
        s.id,
    )


def _to_out(row: Row) -> SentenceOut:
    sentence, nickname, up, down, children, mine, reported = row
    # 삭제된 문장·신고로 접힌 문장은 본문과 작성자를 보내지 않음 → 화면엔 문구만 (D-63·D-69)
    hidden = sentence.status in ("deleted", "folded")
    # 닉네임이 비어 있으면 탈퇴한 사람. 글자로 비교하지 않는 이유는 users.WITHDRAWN 참고
    gone = nickname is None
    return SentenceOut(
        id=sentence.id,
        story_id=sentence.story_id,
        parent_id=sentence.parent_id,
        depth=sentence.depth,
        content=None if hidden else sentence.content,
        status=sentence.status,
        author_nickname=None if hidden else users.name_of(nickname),
        author_withdrawn=gone,
        created_at=sentence.created_at,
        up_count=up,
        down_count=down,
        child_count=children,
        my_vote=mine,
        reported_by_me=reported,
    )


def _not_found():
    return api_error(404, "SENTENCE_NOT_FOUND", "없거나 사라진 문장이에요")

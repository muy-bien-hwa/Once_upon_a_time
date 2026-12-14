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
from app.services import branches, fills, levels, limits, notifications, users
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
    db: Session,
    *conditions: ColumnElement[bool],
    user_id: int | None = None,
    in_book: bool = False,
) -> list[SentenceOut]:
    """조건에 맞는 문장들을 개수 정보와 함께 가져옴 (removed는 항상 뺌)

    user_id를 주면 "내가 누른 표"도 함께 붙임 (F-07)
    in_book은 **도서관의 책 화면만** 참이다 (D-19) — 아래 _to_out 참고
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
    return [_to_out(row, user_id, in_book) for row in db.execute(stmt)]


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


def get_path(
    db: Session, sentence_id: int, user_id: int | None = None, in_book: bool = False
) -> PathOut:
    """첫 문장부터 이 문장까지 (#6)

    한 가지(branch)가 무엇인지 정하는 길은 services/branches.py에 있다 — 읽기 화면과
    가지 끝 알림, 펴내기 명단·도서관이 **같은 길**을 봐야 하므로 (D-105·D-107)

    보는 사람을 함께 받는 까닭: 끝맺기 버튼이 이 응답의 마지막 문장을 보고 그려지는데,
    **내가 끝맺었는지**(ended_by_me)를 알아야 [되돌리기]를 누구에게 보일지 가를 수 있다 (D-105)

    **끼워넣기가 여기에 얹혀 있다** (D-108): 이 앱에는 시계로 도는 일꾼이 없으므로, 기간이 지난
    모집은 누군가 그 가지를 읽을 때 결정되어야 한다. 빈자리를 보러 오는 자리가 바로 여기다.
    빈자리가 없는 가지에서는 질의가 하나도 늘지 않는다 (빈 목록이면 묻지 않으므로)
    """
    path = _read_path(db, sentence_id, user_id, in_book)
    holes = _holes(path)
    # 자리가 채워졌으면 옛 줄이 사라지고 새 문장이 그 자리에 들어간다 → 가지를 다시 읽는다
    if fills.settle_due(db, holes):
        path = _read_path(db, sentence_id, user_id, in_book)
        holes = _holes(path)
    path.fills = fills.summaries(db, holes)
    return path


def _holes(path: PathOut) -> list[int]:
    """가지 안의 "삭제된 문장" 자리들 (끼워넣을 수 있는 자리의 후보, D-108)"""
    return [item.id for item in path.items if item.status == "deleted"]


def _read_path(
    db: Session, sentence_id: int, user_id: int | None = None, in_book: bool = False
) -> PathOut:
    ids = db.scalars(branches.path_ids(sentence_id)).all()
    items = sorted(
        fetch_sentences(db, Sentence.id.in_(ids), user_id=user_id, in_book=in_book),
        key=lambda s: s.depth,
    )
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
            Sentence.ended_at,
            _up_count,
        )
        .where(Sentence.story_id == story_id)
        # 부모가 자식보다 먼저 나오도록 깊이 순 → 아래 한 번의 훑기로 숨김 가지를 잘라낼 수 있음
        .order_by(Sentence.depth, Sentence.id)
    )

    kept: set[int] = set()
    items: list[StoryMapNode] = []
    for sentence_id, parent_id, depth, status, content, ended_at, up_count in rows:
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
                # 끝맺은 가지는 지도에서 다른 모양으로 그림 (D-105)
                ended=ended_at is not None,
                ended_at=ended_at,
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
    # 부모 문장을 잠그고 읽음 → 판단하는 동안 다른 요청(삭제·신고·끝맺기)이 끼어들지 못함
    parent = locked(db, parent_id)
    if parent.status == "deleted":
        raise api_error(409, "PARENT_DELETED", "삭제된 문장 뒤에는 이어 쓸 수 없어요")
    if parent.status == "folded":
        raise api_error(409, "PARENT_FOLDED", "신고 처리된 문장 뒤에는 이어 쓸 수 없어요")
    if parent.ended_at is not None:
        # 끝맺은 문장 뒤는 완결된 소설의 바깥 — 끝 표시를 거두면 다시 쓸 수 있다 (D-105)
        raise api_error(409, "PARENT_ENDED", "여기서 가지가 끝났어요. 뒤에는 이어 쓸 수 없어요")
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

    끝 표시(D-105)는 지우기에 끼어들지 않는다 — 끝맺은 문장도 쓴 사람이 지울 수 있다.
    도서관에 펴낸 책의 문장(locked_at)은 다르다 — 아래 참고 (D-107)
    """
    # 판단하는 동안 누가 이어 쓰지 못하게 문장을 잠그고 읽음 (이어 쓰기도 같은 줄을 잠금)
    sentence = locked(db, sentence_id)
    if sentence.status == "deleted":
        raise api_error(409, "ALREADY_DELETED", "이미 지운 문장이에요")
    if sentence.locked_at is not None:
        # 책이 된 가지의 문장은 누구도 지울 수 없다 (쓴 사람도) — 지우면 도서관의 책이 바뀐다.
        # 누가 눌렀는지보다 먼저 보는 까닭: 이것은 "내 문장인가"가 아니라 **그 문장의 처지**다.
        #
        # 다만 **신고로 가리는 일(folded)은 이 잠금을 비켜 간다** (D-107):
        # 펴낸 책 안이라도 위험한 글은 가려야 한다 → 안전이 먼저.
        # 가리기는 지우기와 다른 길(services/reports.py)로 가므로 이 막음에 걸리지 않고,
        # 자리와 길이는 그대로 둔 채 글자만 "신고 처리된 문장입니다."로 바뀐다
        raise api_error(
            409,
            "SENTENCE_LOCKED",
            "도서관에 펴낸 책에 담긴 문장이에요. 책이 바뀌지 않도록 지울 수 없어요",
        )
    if sentence.author_id != user.id:
        raise api_error(403, "NOT_MY_SENTENCE", "내가 쓴 문장만 지울 수 있어요")

    if not _has_children(db, sentence.id):
        # 아무도 이어 쓰지 않음 → 흔적 없이 (첫 문장이면 이야기도 목록에서 사라짐, D-92)
        sentence.status = "removed"
    elif sentence.parent_id is None:
        raise api_error(409, "ROOT_HAS_CHILDREN", "이어진 문장이 있어서 첫 문장은 지울 수 없어요")
    else:
        sentence.status = "deleted"

    db.commit()
    return sentence.status


def end_branch(db: Session, user: User, sentence_id: int) -> SentenceOut:
    """이 문장을 자기 가지의 끝으로 표시 (D-105)

    이야기(스토리)는 갈라지므로 끝도 여러 개다 → 끝맺는 것은 **가지 하나**뿐이고,
    그 가지는 완결된 소설이 된다. 다른 가지는 그대로 자라고 이야기 전체는 닫히지 않는다
    """
    # 판단하는 동안 누가 이어 쓰거나 지우지 못하게 문장을 잠그고 읽음 (그 둘도 같은 줄을 잠금)
    sentence = locked(db, sentence_id)
    story = db.get(Story, sentence.story_id)
    # 문장을 쓴 작가와 이야기를 시작한 작가만. 이야기 관리자는 못 한다
    # (관리자가 하는 일은 소통 공간의 글 고정·해제뿐, D-91)
    if user.id not in (sentence.author_id, story.creator_id):
        raise api_error(
            403,
            "ENDING_NOT_ALLOWED",
            "문장을 쓴 작가와 이야기를 시작한 작가만 끝맺을 수 있어요",
        )
    if sentence.ended_at is not None:
        raise api_error(409, "ALREADY_ENDED", "이미 끝맺은 문장이에요")
    if sentence.status != "active":
        # 가려진 문장은 화면에 "신고 처리된 문장입니다."만 뜬다 → 그것을 끝으로 둔 가지는
        # 완결된 소설이라 부를 수 없고, 나중에 도서관에 펴낼 수도 없다 (D-107)
        raise api_error(
            409,
            "ENDING_NOT_READABLE",
            "가려진 문장은 끝으로 삼을 수 없어요. 읽을 수 있는 문장이어야 해요",
        )
    if _has_children(db, sentence.id):
        # 뒤에 이야기가 이어지고 있으면 끝이 아니다 → 끝 표시는 가지의 **잎**에만 붙는다
        raise api_error(
            409,
            "ENDING_HAS_CHILDREN",
            "뒤에 이어진 문장이 있어서 끝맺을 수 없어요. 가지의 마지막 문장만 끝맺을 수 있어요",
        )

    sentence.ended_at = datetime.now(UTC)
    sentence.ended_by_id = user.id
    _notify_branch_writers(db, user, sentence)
    db.commit()
    return get_sentence(db, sentence.id, user_id=user.id)


def reopen_branch(db: Session, user: User, sentence_id: int) -> SentenceOut:
    """끝 표시 거두기 (D-105) → 이 문장 뒤를 다시 이어 쓸 수 있게 됨

    표시한 사람 **또는** 이야기를 시작한 작가. 창시자에게도 열어 두는 까닭:
    표시한 사람이 나중에 탈퇴하면 그 가지를 아무도 되돌릴 수 없게 되므로
    """
    sentence = locked(db, sentence_id)
    if sentence.ended_at is None:
        raise api_error(409, "NOT_ENDED", "끝맺지 않은 문장이에요")
    if sentence.locked_at is not None:
        # 도서관이 "완결된 이야기 한 편"이라며 내건 책의 끝이다 → 끝 표시를 거두면
        # 그 뒤로 이어 쓸 수 있게 되어, 책은 그대로인데 원본 갈래만 자라난다 (D-107)
        raise api_error(
            409,
            "ENDING_LOCKED",
            "도서관에 펴낸 책의 끝이에요. 되돌리면 책과 이야기가 달라져서 거둘 수 없어요",
        )
    story = db.get(Story, sentence.story_id)
    if user.id not in (sentence.ended_by_id, story.creator_id):
        raise api_error(
            403,
            "ENDING_REMOVE_NOT_ALLOWED",
            "끝맺은 작가와 이야기를 시작한 작가만 되돌릴 수 있어요",
        )

    sentence.ended_at = None
    sentence.ended_by_id = None
    db.commit()
    return get_sentence(db, sentence.id, user_id=user.id)


def _notify_branch_writers(db: Session, user: User, sentence: Sentence) -> None:
    """끝맺은 가지에 문장을 쓴 작가 모두에게 "이 가지가 끝났어요" (D-105)

    가지 = 첫 문장부터 이 문장까지의 길 → 경로를 구하는 그 질의(branches.path_ids)를 그대로 쓴다.
    작가 번호를 겹치지 않게(distinct) 모으므로 한 사람이 그 가지에 몇 문장을 썼든 알림은 한 줄.
    표시한 사람·그 종류를 끈 사람·탈퇴한 계정은 문(notify)이 걸러 주므로 여기서 다시 보지 않음
    """
    writers = db.scalars(
        select(Sentence.author_id)
        .where(
            Sentence.id.in_(branches.path_ids(sentence.id)),
            # 숨김(removed) 문장은 없는 문장 → 그 작가는 이 가지에 쓴 적이 없는 것과 같다
            Sentence.status != "removed",
        )
        .distinct()
    ).all()
    for writer_id in writers:
        notifications.notify(
            db,
            writer_id,
            "branch_ended",
            actor_id=user.id,
            story_id=sentence.story_id,
            sentence_id=sentence.id,
        )


def locked(db: Session, sentence_id: int) -> Sentence:
    """문장 한 줄을 잠그고 읽음 (없거나 숨김이면 404)

    이어 쓰기·지우기·끝맺기·펴내기 제안이 **같은 줄**을 잠근다
    → 넷이 동시에 들어와도 서로 끼어들지 못함 (펴내기는 services/books.py, D-107)
    """
    sentence = db.scalar(select(Sentence).where(Sentence.id == sentence_id).with_for_update())
    if sentence is None or sentence.status == "removed":
        raise _not_found()
    return sentence


def _has_children(db: Session, sentence_id: int) -> bool:
    """뒤에 이어진 문장이 아직 있는지 (숨김(removed)은 없는 문장이라 세지 않음)"""
    found = db.scalar(
        select(_child.id)
        .where(_child.parent_id == sentence_id, _child.status != "removed")
        .limit(1)
    )
    return found is not None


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


def _to_out(row: Row, viewer_id: int | None = None, in_book: bool = False) -> SentenceOut:
    sentence, nickname, up, down, children, mine, reported = row
    # 삭제된 문장·신고로 접힌 문장은 본문과 작성자를 보내지 않음 → 화면엔 문구만 (D-63·D-69)
    #
    # **책 화면만 예외** (D-19 결정 8): 도서관의 책에서는 자동으로 접힌 문장도 그대로 보인다
    # — 문장과 책은 별개이고, 완성된 작품을 신고 다섯 건으로 구멍 내지 않기 위해서.
    # 운영자가 **직접** 가린 것은 책에서도 가린다 (사람이 두면 안 된다고 판단한 글이므로)
    stays_in_book = (
        in_book and sentence.status == "folded" and sentence.folded_by_operator_at is None
    )
    hidden = sentence.status in ("deleted", "folded") and not stays_in_book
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
        # 가지 끝 표시 (D-105) — 가려진 문장이어도 끝인지는 숨기지 않음 (본문이 아니라 모양이므로)
        ended=sentence.ended_at is not None,
        ended_at=sentence.ended_at,
        ended_by_me=viewer_id is not None and sentence.ended_by_id == viewer_id,
        locked=sentence.locked_at is not None,
    )


def _not_found():
    return api_error(404, "SENTENCE_NOT_FOUND", "없거나 사라진 문장이에요")

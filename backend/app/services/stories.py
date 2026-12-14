"""이야기(스토리) 조회·생성 (docs 07 #1~#3)

이야기 = 제목 + 첫 문장 1개 (D-65). 첫 문장은 이야기를 만들 때 함께 저장
"""

from sqlalchemy import Row, and_, func, select
from sqlalchemy.orm import Session, aliased

from app.errors import api_error
from app.models import ForumPost, Sentence, Story, StoryRecommendation, User
from app.schemas.story import StoryCreate, StoryCreateOut, StoryListOut, StoryOut, StorySort
from app.services import levels, limits, notifications, users
from app.services.sentences import get_sentence

# 이야기의 첫 문장 (이야기당 1개, D-65) → 이야기와 1:1로 붙여서 조회
_root = aliased(Sentence)
_root_join = (_root, and_(_root.story_id == Story.id, _root.parent_id.is_(None)))
# 보이는 이야기 = 첫 문장이 숨김(removed) 상태가 아님 (docs 05 "스토리 숨김")
_visible = _root.status != "removed"

# 이야기마다 붙이는 값 (저장하지 않고 조회할 때 계산)
_recommend_count = (
    select(func.count()).where(StoryRecommendation.story_id == Story.id).scalar_subquery()
)
# 참여한 작가 수: 문장을 한 번이라도 쓴 고유 유저, 지운 문장 포함 (D-24·D-38)
_author_count = (
    select(func.count(func.distinct(Sentence.author_id)))
    .where(Sentence.story_id == Story.id)
    .scalar_subquery()
)
# 소통 공간 탭에 적는 글 개수 (F-17·D-91)
_post_count = (
    select(func.count())
    .where(ForumPost.story_id == Story.id, ForumPost.status != "removed")
    .scalar_subquery()
)
_max_depth = (
    select(func.coalesce(func.max(Sentence.depth), 0))
    .where(Sentence.story_id == Story.id, Sentence.status != "removed")
    .scalar_subquery()
)
# 끝맺은 가지 수 = 이 이야기가 가진 결말 수 (D-105)
# 이야기는 갈라지므로 결말도 여럿 → "완결 여부"가 아니라 **개수**를 센다.
# 목록이 이미 돌리는 묶음 질의에 딸림 질의로 넣음 → 이야기가 몇 편이든 질의 수는 그대로
_ending_count = (
    select(func.count())
    .where(
        Sentence.story_id == Story.id,
        Sentence.ended_at.is_not(None),
        Sentence.status != "removed",
    )
    .scalar_subquery()
)


def _my_recommendation(user_id: int | None):
    """내가 이 이야기를 추천했는지 / 로그인 안 했으면 아무에게도 안 맞는 번호로 조회 (F-13)"""
    return (
        select(StoryRecommendation)
        .where(
            StoryRecommendation.story_id == Story.id,
            StoryRecommendation.user_id == (user_id if user_id is not None else -1),
        )
        .exists()
    )


# 정렬 (D-58): 같으면 최신순
_SORTS = {
    "latest": (Story.created_at.desc(), Story.id.desc()),
    "oldest": (Story.created_at.asc(), Story.id.asc()),
    "recommended": (_recommend_count.desc(), Story.created_at.desc(), Story.id.desc()),
    "deepest": (_max_depth.desc(), Story.created_at.desc(), Story.id.desc()),
    "shallowest": (_max_depth.asc(), Story.created_at.desc(), Story.id.desc()),
}


def list_stories(
    db: Session, sort: StorySort, page: int, size: int, user_id: int | None = None
) -> StoryListOut:
    total = db.scalar(select(func.count()).select_from(Story).join(*_root_join).where(_visible))
    rows = db.execute(
        _select_stories(user_id).order_by(*_SORTS[sort]).offset((page - 1) * size).limit(size)
    )
    return StoryListOut(items=[_to_out(row) for row in rows], page=page, size=size, total=total)


def get_story(db: Session, story_id: int, user_id: int | None = None) -> StoryOut:
    """이야기 1개. 없거나 숨겨진 이야기면 404"""
    row = db.execute(_select_stories(user_id).where(Story.id == story_id)).first()
    if row is None:
        raise _not_found()
    return _to_out(row)


def find_visible_story(db: Session, story_id: int) -> tuple[Story, str]:
    """보이는 이야기와 그 첫 문장 상태 (추천처럼 저장하기 전에 확인할 때 씀)"""
    row = db.execute(
        select(Story, _root.status).join(*_root_join).where(Story.id == story_id, _visible)
    ).first()
    if row is None:
        raise _not_found()
    return row[0], row[1]


def list_stories_by_ids(db: Session, story_ids: list[int]) -> list[StoryOut]:
    """id 목록으로 이야기를 가져옴 (숨겨진 이야기는 빠짐). 순서는 받은 id 순서대로"""
    if not story_ids:
        return []
    rows = db.execute(_select_stories().where(Story.id.in_(story_ids))).all()
    found = {row[0].id: _to_out(row) for row in rows}
    return [found[story_id] for story_id in story_ids if story_id in found]


def most_authors_story(db: Session) -> StoryOut | None:
    """참여 작가가 가장 많은 이야기 (홈 기록 칸). 이야기가 없으면 None"""
    row = db.execute(
        _select_stories()
        .order_by(_author_count.desc(), Story.created_at.asc(), Story.id.asc())
        .limit(1)
    ).first()
    return _to_out(row) if row else None


def create_story(db: Session, user: User, data: StoryCreate) -> StoryCreateOut:
    """이야기와 첫 문장을 한 번에 저장 (둘 다 저장되거나 둘 다 취소)"""
    limits.check_new_story(db, user)

    story = Story(title=data.title, creator_id=user.id)
    db.add(story)
    db.flush()
    first = Sentence(story_id=story.id, author_id=user.id, content=data.content, depth=0)
    db.add(first)
    db.flush()
    # 첫 문장도 문장 하나(10점)라 단계가 오를 수 있음 → 이어 쓰기와 같은 자리에서 확인 (D-104)
    notifications.check_level_up(db, user.id, levels.SENTENCE_POINTS)
    db.commit()
    return StoryCreateOut(
        story=get_story(db, story.id, user_id=user.id), sentence=get_sentence(db, first.id)
    )


def _select_stories(user_id: int | None = None):
    return (
        select(
            Story,
            _root.id,
            _root.content,
            _root.status,
            func.coalesce(User.nickname, users.WITHDRAWN),
            _recommend_count,
            _author_count,
            _max_depth,
            _post_count,
            _ending_count,
            _my_recommendation(user_id),
        )
        .join(*_root_join)
        .join(User, User.id == Story.creator_id)
        .where(_visible)
    )


def _to_out(row: Row) -> StoryOut:
    (
        story,
        root_id,
        root_content,
        root_status,
        creator,
        recommend_count,
        author_count,
        max_depth,
        post_count,
        ending_count,
        mine,
    ) = row
    return StoryOut(
        id=story.id,
        title=story.title,
        first_sentence_id=root_id,
        # 신고로 접힌 첫 문장은 내용을 보내지 않음 (D-69)
        first_sentence=root_content if root_status == "active" else None,
        first_sentence_status=root_status,
        creator_nickname=creator,
        recommend_count=recommend_count,
        author_count=author_count,
        max_depth=max_depth,
        post_count=post_count,
        ending_count=ending_count,
        my_recommendation=mine,
        created_at=story.created_at,
    )


def _not_found():
    return api_error(404, "STORY_NOT_FOUND", "없는 이야기예요")

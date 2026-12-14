"""이야기(스토리) API 주소 (docs 07 #1~#3, 추천 #12·#13)"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import ActiveUser, CurrentAuthor, CurrentUser, DbSession, OptionalUser
from app.schemas.sentence import QuoteCandidateListOut, StoryMapOut
from app.schemas.story import (
    StoryAuthorsOut,
    StoryCreate,
    StoryCreateOut,
    StoryListOut,
    StoryOut,
    StorySort,
)
from app.services import managers as manager_service
from app.services import recommendations as recommendation_service
from app.services import sentences as sentence_service
from app.services import stories as story_service

router = APIRouter(prefix="/api/stories", tags=["stories"])


@router.get("")
def list_stories(
    db: DbSession,
    user: OptionalUser,
    sort: StorySort = "latest",
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> StoryListOut:
    """이야기 목록 (#1). 로그인했으면 내가 추천한 이야기도 함께"""
    return story_service.list_stories(db, sort, page, size, user_id=user.id if user else None)


@router.post("", status_code=201)
def create_story(data: StoryCreate, db: DbSession, user: CurrentAuthor) -> StoryCreateOut:
    """새 이야기: 제목 + 첫 문장 (#2)"""
    return story_service.create_story(db, user, data)


@router.get("/{story_id}")
def get_story(story_id: int, db: DbSession, user: OptionalUser) -> StoryOut:
    """이야기 하나 (#3)"""
    return story_service.get_story(db, story_id, user_id=user.id if user else None)


@router.get("/{story_id}/sentences")
def search_sentences(
    story_id: int,
    db: DbSession,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    page: Annotated[int, Query(ge=1)] = 1,
) -> QuoteCandidateListOut:
    """그 이야기 안에서 문장 찾기 — 소통 공간의 글쓰기에서 인용할 문장을 고를 때 (#38, D-102)"""
    story_service.find_visible_story(db, story_id)
    return sentence_service.search_for_quote(db, story_id, q, page)


@router.get("/{story_id}/map")
def get_story_map(story_id: int, db: DbSession) -> StoryMapOut:
    """이야기 지도 (F-16) — 가지 모양 전체를 한 번에, 로그인 없이 누구나"""
    story_service.find_visible_story(db, story_id)  # 없거나 숨겨진 이야기면 404
    return sentence_service.build_story_map(db, story_id)


@router.put("/{story_id}/recommendation")
def add_recommendation(story_id: int, db: DbSession, user: ActiveUser) -> StoryOut:
    """추천 누르기 (F-13)"""
    return recommendation_service.add_recommendation(db, user, story_id)


@router.delete("/{story_id}/recommendation")
def remove_recommendation(story_id: int, db: DbSession, user: CurrentUser) -> StoryOut:
    """내 추천 취소 (F-13)"""
    return recommendation_service.remove_recommendation(db, user, story_id)


@router.get("/{story_id}/authors")
def list_authors(story_id: int, db: DbSession, user: OptionalUser) -> StoryAuthorsOut:
    """이야기 작가 목록 (누구나 볼 수 있음) + 내가 할 수 있는 일 (D-91)"""
    return manager_service.list_authors(db, story_id, user_id=user.id if user else None)


@router.put("/{story_id}/managers/{user_id}")
def appoint_manager(
    story_id: int, user_id: int, db: DbSession, user: ActiveUser
) -> StoryAuthorsOut:
    """관리자로 임명 (이야기를 시작한 작가만)"""
    return manager_service.appoint(db, user, story_id, user_id)


@router.delete("/{story_id}/managers/{user_id}")
def dismiss_manager(
    story_id: int, user_id: int, db: DbSession, user: ActiveUser
) -> StoryAuthorsOut:
    """관리자 권한 거두기"""
    return manager_service.dismiss(db, user, story_id, user_id)

"""기록 API 주소 (docs 07 #9)"""

from fastapi import APIRouter

from app.deps import DbSession
from app.schemas.stats import HotSentences, HotStories, RecordOut, TopAuthors
from app.services import hot as hot_service
from app.services import sentences as sentence_service
from app.services import standings as standing_service
from app.services import stories as story_service

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/record")
def get_record(db: DbSession) -> RecordOut:
    """지금까지 기록: 참여 작가가 가장 많은 이야기(스토리) + 전체 참여 작가 수 (#9)"""
    return RecordOut(
        most_authors_story=story_service.most_authors_story(db),
        total_authors=sentence_service.count_authors(db),
        total_sentences=sentence_service.count_sentences(db),
    )


@router.get("/top-stories")
def get_top_stories(db: DbSession) -> HotStories:
    """추천 많은 이야기 Top 5 · 일간·주간·월간 (#10)"""
    return hot_service.top_stories(db)


@router.get("/top-sentences")
def get_top_sentences(db: DbSession) -> HotSentences:
    """추천 많은 문장 Top 5 · 일간·주간·월간 (#11)"""
    return hot_service.top_sentences(db)


@router.get("/top-authors")
def get_top_authors(db: DbSession) -> TopAuthors:
    """작가 랭킹: 레벨·받은 추천·쓴 문장 Top 5 (F-15)

    홈 화면은 손님에게도 보이므로 다른 세 개와 마찬가지로 로그인을 묻지 않음
    """
    return standing_service.top_authors(db)

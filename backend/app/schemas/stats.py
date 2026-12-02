"""기록·Hot API가 보내는 데이터 모양 (docs 07 #9~#11)"""

from typing import Literal

from pydantic import BaseModel

from app.schemas.sentence import SentenceOut, StoryRef
from app.schemas.story import StoryOut

# 일간(오늘 0시부터) · 주간(7일) · 월간(30일), 한국 시간 기준
HotPeriod = Literal["day", "week", "month"]


class RecordOut(BaseModel):
    # 참여 작가가 가장 많은 이야기(스토리) (기네스 기록과 비교해서 보여줌) / 이야기가 없으면 null
    most_authors_story: StoryOut | None
    # 홈 제목 아래 한 줄 "n명의 작가가 n개의 문장을 만들었어요" (F-14·D-90)
    total_authors: int
    total_sentences: int


class HotStory(BaseModel):
    story: StoryOut
    # 그 기간에 받은 추천 수
    recommend_count: int


class HotStories(BaseModel):
    day: list[HotStory]
    week: list[HotStory]
    month: list[HotStory]


class HotSentence(BaseModel):
    sentence: SentenceOut
    # 어느 이야기에서 뻗어 나온 문장인지
    story: StoryRef
    # 그 기간에 받은 추천 − 비추천
    vote_count: int


class HotSentences(BaseModel):
    day: list[HotSentence]
    week: list[HotSentence]
    month: list[HotSentence]


class TopAuthor(BaseModel):
    """작가 랭킹 한 줄 (F-15)

    숫자는 레벨과 똑같은 범위(profiles.score_where)에서 셈 →
    여기 적힌 점수·단계는 그 작가의 작가 화면이 말하는 것과 늘 같다
    """

    nickname: str
    # 점수 = 쓴 문장 × 10 + 받은 추천 × 1 (levels.py)
    score: int
    level: int
    # 0단계(= 문장이 없는 사람)는 랭킹에 올라오지 않으므로 이름이 비는 일이 없다
    level_name: str
    level_label: str
    sentence_count: int
    received_up_count: int


class TopAuthors(BaseModel):
    """세 가지 기준으로 각각 Top 5 — 누적만 셈 (일간·주간은 나누지 않음, F-15)"""

    # 레벨(= 점수) 높은 순
    by_level: list[TopAuthor]
    # 받은 추천 많은 순
    by_ups: list[TopAuthor]
    # 쓴 문장 많은 순
    by_sentences: list[TopAuthor]

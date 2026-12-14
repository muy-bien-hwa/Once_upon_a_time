"""문장 API가 주고받는 데이터 모양 (docs 07)"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

# 문장 본문: 앞뒤 공백을 지운 뒤 1~100자, 줄바꿈 금지 (D-61)
SentenceText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\r\n]*$"),
]

# 문장 목록 정렬: score = 투표 + 최신성(기본) / votes = 추천순 / latest = 날짜순 (D-60)
SentenceSort = Literal["score", "votes", "latest"]


class SentenceCreate(BaseModel):
    content: SentenceText


class VoteCreate(BaseModel):
    # 1 = 추천, -1 = 비추천 (D-64)
    value: Literal[1, -1]


class SentenceOut(BaseModel):
    id: int
    story_id: int
    parent_id: int | None
    depth: int
    # 삭제된 문장·신고로 접힌 문장은 본문·작성자를 비움 (D-63·D-69)
    content: str | None
    status: Literal["active", "folded", "deleted"]
    author_nickname: str | None
    # 작성자가 탈퇴했는지 → 이름을 작가 화면 링크로 만들지 말지 (D-95)
    author_withdrawn: bool
    created_at: datetime
    up_count: int
    down_count: int
    # 내가 누른 표: 1 추천 · -1 비추천 · null 안 누름 (로그인 안 했으면 항상 null) (F-07)
    my_vote: int | None
    # 이어진 문장 수 → 화면 오른쪽 회색 박스 개수 (D-59)
    child_count: int
    # 내가 이 문장을 신고했는지 → 버튼이 "신고했어요"로 바뀜 (신고 수는 안 보냄, D-93)
    reported_by_me: bool
    # 이 문장이 자기 가지의 끝인지 (D-105) → 화면에 "완결" 표시, 이어 쓰기 칸을 닫음
    ended: bool
    # 끝맺은 때 / 끝이 아니면 null
    ended_at: datetime | None
    # 내가 끝맺었는지 → 화면이 [되돌리기]를 누구에게 보일지 정하는 데 씀 (누가 끝맺었는지 자체는 안 보냄)
    # 이게 없으면 화면은 "문장을 쓴 사람"에게 버튼을 보이게 되고, 남이 끝맺은 경우 눌러 봐야 거절을 받는다
    ended_by_me: bool
    # 도서관에 펴낸 책에 담긴 문장인지 (D-107) → 화면이 [삭제]를 아예 안 내보냄
    # 가지 **가운데** 문장도 잠겨 있으므로, 끝 문장에서만 숨기면 가운데에서는 눌러 봐야 거절을 받는다
    locked: bool


class SentenceListOut(BaseModel):
    items: list[SentenceOut]


class StoryRef(BaseModel):
    id: int
    title: str


class FillSummary(BaseModel):
    """읽기 화면(#6)의 빈자리 줄 하나 (끼워넣기, D-108)

    가지에 빈자리가 있을 때만 딸려 온다 → 보통 이야기는 빈 목록이고 질의도 안 나간다.
    자세한 것(후보 내용·내 표)은 겹침창을 열 때 #57로 따로 받는다

    끼워넣기 모양인데 이 파일에 둔 까닭: 아래 PathOut이 쓴다. schemas/fill.py는 문장 규칙
    (SentenceText)을 여기서 가져다 쓰므로, 반대 방향으로 가져오면 두 파일이 서로를 부른다
    """

    sentence_id: int
    # 채울 수 있는 자리인지 (펴낸 책에 담긴 빈자리는 false → 영영 빈자리다, D-107)
    fillable: bool
    # 열린 모집의 후보 수 (모집이 없으면 0)
    candidate_count: int
    # 열린 모집이 닫히는 때 (모집이 없으면 null)
    closes_at: datetime | None


class PathOut(BaseModel):
    """첫 문장부터 현재 문장까지 (공유 주소 /s/{id}가 쓰는 데이터)"""

    story: StoryRef
    items: list[SentenceOut]
    # 이 가지에 있는 "삭제된 문장" 자리들 (끼워넣기, D-108) — 빈자리가 없으면 빈 목록
    fills: list[FillSummary] = []


class StoryMapNode(BaseModel):
    """이야기(스토리) 지도에 찍히는 점 하나 (F-16)

    지도는 가지 모양만 그리므로 읽기 화면(SentenceOut)보다 훨씬 가볍게 — 꼭 필요한 것만 담음
    """

    id: int
    # 첫 문장만 null (지도의 뿌리)
    parent_id: int | None
    depth: int
    # 접힘·삭제는 지도에서 다르게 그려야 해서 상태를 함께 보냄 (D-63·D-69)
    status: Literal["active", "folded", "deleted"]
    # 말풍선·꼬리표에 쓰는 앞부분 / 접힘·삭제된 문장은 null (본문을 내보내지 않음)
    preview: str | None
    # 많이 추천받은 가지를 굵게 그리려고 — 추천만 셈 (비추천은 빼지 않음)
    up_count: int
    # 여기서 가지가 끝났는지 (D-105) → 지도는 끝난 가지의 점을 다르게 그림
    ended: bool
    # 끝맺은 때 / 끝이 아니면 null
    ended_at: datetime | None


class StoryMapOut(BaseModel):
    items: list[StoryMapNode]
    total: int


class QuoteCandidate(BaseModel):
    """소통 공간의 글쓰기에서 인용할 문장을 찾을 때 보여 주는 한 줄 (#38, D-102)"""

    id: int
    content: str
    # 탈퇴한 작가의 문장이면 null
    author_nickname: str | None


class QuoteCandidateListOut(BaseModel):
    items: list[QuoteCandidate]
    # [더 보기]용 — 다른 목록과 같은 모양 (D-57)
    page: int
    size: int
    total: int

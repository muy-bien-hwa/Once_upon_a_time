"""펴내기 투표·도서관이 주고받는 데이터 모양 (D-107)

**낱말 주의**: 펴내기(도서관에 책으로 들이기)와 약관 20·21조의 출판(운영자가 내는 종이책)은
전혀 다른 일이다 → 칸 이름에도 출판이라는 낱말을 쓰지 않는다 (services/books.py 참고)
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.sentence import SentenceOut, StoryRef

# 투표의 끝 (open = 아직 투표 중)
BookOutcome = Literal["open", "approved", "rejected"]


class BallotCreate(BaseModel):
    # true 찬성 · false 반대 (기권은 "아무것도 보내지 않기" — 보낼 값이 없다, D-107)
    approve: bool


class BookProposalOut(BaseModel):
    """펴내기 투표 한 건 (읽기 화면 아래 투표 칸이 쓰는 데이터)"""

    id: int
    story: StoryRef
    # 어느 가지인지 = 그 가지의 끝 문장 (이 번호로 /s/{id}를 열면 가지 전체를 읽을 수 있음)
    ending_sentence_id: int
    # 제안한 사람 (탈퇴했으면 "탈퇴한 작가")
    proposer_nickname: str
    opened_at: datetime
    closes_at: datetime
    outcome: BookOutcome
    decided_at: datetime | None
    # 투표할 수 있는 사람 수 (투표를 열 때 정해지고 그 뒤로 바뀌지 않음)
    roster_size: int
    # 지금까지 눌린 표 — 둘을 더한 수가 명단보다 적으면 나머지는 아직 안 누른 사람(기권)
    yes_count: int
    no_count: int
    # 내가 지금 표를 누를 수 있는지 (명단에 있고 투표가 열려 있을 때만)
    can_vote: bool
    # 내가 누른 표: true 찬성 · false 반대 · null 아직 안 누름(또는 명단에 없음)
    my_vote: bool | None
    # 이 가지에 들어 있는 "삭제된 문장" 자리 수 (D-107)
    # 투표하는 사람이 **구멍이 몇 개인 책인지 알고** 찬반을 누를 수 있어야 하므로 함께 보냄
    deleted_count: int
    # 통과해서 책이 되었으면 그 책 번호 (아니면 null)
    book_id: int | None


class BookProposalListOut(BaseModel):
    """열려 있는 펴내기 투표 목록 (도서관의 "펴내기 투표" 칸이 씀, D-107)

    줄 하나하나는 투표 한 건과 같은 모양이라, 목록에서 바로 찬반을 눌러도 화면이 그대로 쓴다
    """

    items: list[BookProposalOut]
    page: int
    size: int
    total: int


class BookListItem(BaseModel):
    """도서관 목록의 책 한 권 (도서관 화면 카드, D-107)"""

    id: int
    story: StoryRef
    # 이야기를 시작한 작가 (탈퇴했으면 "탈퇴한 작가") — 책꽂이의 책등에 "○○ 외 n명"으로 적힘
    creator_nickname: str
    ending_sentence_id: int
    # 가지의 끝 문장 본문 / 신고로 가려졌으면 null (D-69, 다른 화면과 같은 규칙)
    ending: str | None
    ending_status: Literal["active", "folded", "deleted"]
    sentence_count: int
    author_count: int
    deleted_count: int
    published_at: datetime


class BookListOut(BaseModel):
    items: list[BookListItem]
    page: int
    size: int
    total: int


class BookOut(BookListItem):
    """책 한 권 전체 — 첫 문장부터 끝 문장까지 차례대로

    items는 읽기 화면(#6 경로)과 **같은 모양·같은 질의**다 → 화면이 읽기 화면을 그대로 쓴다.
    펴내기 전에 지워진 문장은 content가 null로 와서 화면이 "(삭제된 문장입니다)"를 그린다
    """

    items: list[SentenceOut]

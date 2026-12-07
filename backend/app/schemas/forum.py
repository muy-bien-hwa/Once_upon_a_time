"""포럼 API가 주고받는 데이터 모양 (docs 07 포럼, D-42·D-91)"""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

# 글 제목 100자 · 본문 5,000자 (D-51) / 제목은 줄바꿈 금지
PostTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\r\n]*$"),
]
PostBody = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]
# 댓글 1,000자 (D-51)
CommentBody = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]

# 목록 정렬: new = 최신순(기본) / hot = 점수순 (D-42·D-91)
PostSort = Literal["new", "hot"]


class PostCreate(BaseModel):
    title: PostTitle
    body: PostBody
    # 문장 1개 인용 (D-42). 읽기 화면에서 넘어오면 채워져 있음
    quoted_sentence_id: int | None = None


class QuotedSentence(BaseModel):
    """글에 끌어온 문장 (누르면 그 문장으로 이동)"""

    id: int
    content: str


class PostSummary(BaseModel):
    """목록에 보이는 글 (본문은 빼고 보냄 → 목록이 가벼움)"""

    id: int
    story_id: int
    # 신고로 접히면 제목·작성자·인용을 비움 (D-69와 같은 방식)
    title: str | None
    author_nickname: str | None
    # 작성자가 탈퇴했는지 → 이름을 작가 화면 링크로 만들지 말지 (D-95)
    author_withdrawn: bool
    # 이름 옆에 붙이는 레벨 딱지 (D-100) — 작가 화면이 말하는 그 사람의 레벨과 같은 값
    # 레벨이 없거나(0단계) 작성자를 비운 줄(접힘)이면 이름이 없음 / 탈퇴한 사람은 그대로 보냄
    author_level_name: str | None
    # 화면에 그대로 적는 말 ("「가」 단계" 또는 "아직 레벨이 없어요")
    author_level_label: str
    # 운영 계정(관리자 봇)이 쓴 글인지 (D-108) → 화면은 레벨 딱지 자리에 "운영"을 그린다
    # 닉네임으로 가를 수 없는 까닭: 닉네임 중복 금지는 글자가 똑같을 때만이라 "관리자봇" 같은
    # 비슷한 이름은 회원도 만들 수 있다 → 사칭을 이름이 아니라 **계정 종류**로 가른다
    author_system: bool
    status: Literal["active", "folded"]
    created_at: datetime
    up_count: int
    down_count: int
    # 내가 누른 표: 1·-1·null (로그인 안 했으면 항상 null)
    my_vote: int | None
    comment_count: int
    # 1·2 = 고정 자리 / null = 보통 글 (이야기(스토리)당 2개까지, D-91)
    pin_slot: int | None
    # 내가 이 글을 신고했는지 → 버튼이 "신고했어요"로 바뀜 (신고 수는 안 보냄, D-93)
    reported_by_me: bool
    quoted_sentence: QuotedSentence | None


class PostOut(PostSummary):
    """글 하나 화면"""

    # 접힌 글은 본문도 비움
    body: str | None
    # 내가 이 글을 고정·해제할 수 있는지 (창시자·관리자만, D-91)
    can_pin: bool


class PostListOut(BaseModel):
    items: list[PostSummary]
    # 이 이야기에서 내가 글을 고정할 수 있는지 (목록 전체에 한 번만)
    can_pin: bool
    page: int
    size: int
    total: int


class CommentCreate(BaseModel):
    body: CommentBody
    # 답글이면 그 댓글 번호 (답글에 다는 답글도 받음 → 서버가 윗 댓글로 올려 붙임, D-91)
    parent_id: int | None = None


class CommentOut(BaseModel):
    id: int
    post_id: int
    # 답글이 매달린 윗 댓글 (null이면 맨 위 댓글)
    parent_id: int | None
    # 신고로 접히면 내용·작성자를 비움 (D-69와 같은 방식)
    body: str | None
    author_nickname: str | None
    # 작성자가 탈퇴했는지 (D-95)
    author_withdrawn: bool
    # 이름 옆에 붙이는 레벨 딱지 (D-100, PostSummary와 같은 규칙)
    author_level_name: str | None
    author_level_label: str
    status: Literal["active", "folded"]
    # 누구에게 한 말인지 (@닉네임) — 지금 닉네임으로 보냄 (D-91)
    reply_to_nickname: str | None
    # 내가 이 댓글을 신고했는지 (D-93)
    reported_by_me: bool
    created_at: datetime


class CommentListOut(BaseModel):
    items: list[CommentOut]


class VoteCreate(BaseModel):
    # 1 = 추천, -1 = 비추천
    value: Literal[1, -1]

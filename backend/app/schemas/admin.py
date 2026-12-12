"""운영자 화면이 주고받는 데이터 모양 (D-19)

이 화면은 **운영자 한 사람만** 봅니다 (약관 제25조 ⑥ — 신고 수·설명은 운영자만 확인).
그래서 여기에는 다른 어떤 응답에도 넣지 않는 것이 담깁니다: 신고 수 · 신고 사유 · 설명 ·
신고한 사람의 닉네임. 이 스키마를 다른 라우터에서 쓰지 마세요.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# 조치할 수 있는 대상 (책은 자동 접힘이 없어 따로 다룸, D-19)
ModerationKind = Literal["sentence", "post", "comment"]

# 되돌리기 · 가리기 · 숨기기 · 그대로 두기 (터미널 도구의 네 가지와 같음)
ModerationAction = Literal["unfold", "fold", "hide", "done"]


class ReportPile(BaseModel):
    """신고가 쌓인 대상 한 줄 (목록)"""

    kind: ModerationKind
    kind_label: str
    id: int
    status: str
    status_label: str
    # 글은 제목이 따로 있음 / 문장·댓글은 null
    title: str | None
    body: str
    # 쓴 사람 (탈퇴했으면 "탈퇴한 작가")
    author_nickname: str
    # 어디에 있는 글인지 — 이야기 제목까지 (운영자가 맥락을 보고 판단하도록)
    where: str
    # 앱에서 그 자리로 가는 주소
    url: str
    # 아직 처리하지 않은 신고 수
    report_count: int
    last_reported_at: datetime


class ReportRow(BaseModel):
    """신고 한 건 — **운영자만 보는 내용** (D-93)"""

    created_at: datetime
    reporter_nickname: str
    reason: str
    reason_label: str
    detail: str
    # 처리한 때 (아직이면 null)
    resolved_at: datetime | None


class ReportDetail(ReportPile):
    """대상 하나를 펼친 모습 — 내용 전문 + 신고 내역 전부"""

    author_id: int
    created_at: datetime
    # 처리한 것까지 포함한 전체 신고 수 (report_count는 아직 처리 안 한 것)
    total_count: int
    reports: list[ReportRow]
    # 조치하기 전에 알아야 할 것 (첫 문장을 숨기면 이야기가 통째로 사라짐 등). 없으면 null
    warning: str | None


class BookPile(BaseModel):
    """신고가 쌓인 책 한 줄 (D-19)

    문장·글·댓글과 **따로** 보여 준다. 책에는 자동 접힘이 없어 운영자가 보지 않으면
    아무 일도 일어나지 않기 때문에, 목록에서 묻히면 안 된다
    """

    id: int
    story_title: str
    # "시작한 작가 외 n명" — 책 한 권이 여러 사람의 것이라는 사실이 판단에 들어가야 함
    authors: str
    hidden: bool
    report_count: int
    last_reported_at: datetime
    url: str


class BookDetail(BookPile):
    """책 하나를 펼친 모습 (#67)"""

    published_at: datetime
    sentence_count: int
    author_count: int
    # 거둔 책이면 그 때 (거둔 책은 목록에 뜨지 않지만 주소로는 볼 수 있음)
    removed_at: datetime | None
    reports: list[ReportRow]


def _written(reason: str) -> str:
    """앞뒤 공백을 턴 사유. 빈칸만 적은 것은 안 적은 것과 같다

    `min_length=1`만으로는 띄어쓰기 한 칸이 통과해 "사유:   "가 그대로 통지된다
    """
    written = reason.strip()
    if not written:
        raise ValueError("사유를 적어 주세요")
    return written


class ReasonIn(BaseModel):
    """조치 사유만 받는 몸통 (#68 책 가리기)

    비울 수 없다 — 적은 글이 그대로 통지되므로 (약관 제20조의2 ⑩ · 제26조 ⑩)
    """

    reason: str = Field(max_length=500)

    _strip = field_validator("reason")(_written)


class SuspensionCreate(BaseModel):
    """이용 제한 걸기 (#71, 약관 제26조 ⑦)"""

    # 비워 두면 **무기한**
    until: datetime | None = None
    # 사유는 본인에게 그대로 보여 주므로 비울 수 없음 (띄어쓰기만 적은 것도 안 됨)
    reason: str = Field(max_length=500)

    _strip = field_validator("reason")(_written)


class SuspensionOut(BaseModel):
    user_id: int
    nickname: str
    # 안 걸려 있으면 셋 다 null
    suspended_at: datetime | None
    suspended_until: datetime | None
    reason: str | None


class ReportPileList(BaseModel):
    items: list[ReportPile]
    # 신고가 쌓인 책 (자동으로 가려지지 않으므로 운영자가 직접 봐야 함, D-19)
    books: list[BookPile]
    total: int
    # 비우기(purge)로 지울 수 있는 신고 수 — 석 달에 한 번 **반드시** 해야 하는 일이라
    # 화면 위쪽에 수가 보여야 잊지 않는다 (처리방침 13조의 3개월 보관을 참으로 만드는 일)
    purgeable: int


# 조치 사유를 **반드시** 적어야 하는 조치 (작성자에게 그대로 통지되므로, 약관 제26조 ⑩)
NOTIFIED = ("fold", "hide")


class ModerateCreate(BaseModel):
    kind: ModerationKind
    id: int
    action: ModerationAction
    # 접거나 숨기는 경우에만 쓰이고 작성자에게 그대로 전해짐.
    # 되돌리기·그대로 두기에서는 보내도 쓰이지 않는다 (알릴 일이 없으므로)
    reason: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _reason_when_notified(self) -> "ModerateCreate":
        if self.action in NOTIFIED and not self.reason.strip():
            raise ValueError("사유를 적어 주세요")
        return self


class PurgeOut(BaseModel):
    """지운 신고 기록 수 (되돌릴 수 없음)"""

    removed: int

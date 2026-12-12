"""알림함이 주고받는 데이터 모양 (D-104)

아래 종류·묶음 이름은 services/notifications.py의 KINDS와 **글자까지 같아야** 함
(test_notifications_api에서 확인 — 신고 사유(ReportReason)를 다루는 방식과 같다)
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# 알림 열다섯 가지 (D-104, D-105, D-107, D-108, D-19)
NotificationKind = Literal[
    "sentence_continued",
    "branch_ended",
    "book_vote_opened",
    "book_published",
    "fill_opened",
    "fill_decided",
    "sentence_up",
    "post_up",
    "post_comment",
    "comment_reply",
    "manager_appointed",
    "content_folded",
    "book_hidden",
    "account_suspended",
    "level_up",
]

# 알림함 위쪽 거르개 묶음
NotificationGroup = Literal["sentence", "up", "forum", "report", "level"]

# 거르개 버튼이 보내는 값 ("all"이 기본 — 묶음을 고르지 않은 상태)
NotificationFilter = Literal["all", "sentence", "up", "forum", "report", "level"]


class NotificationOut(BaseModel):
    """알림함 한 줄"""

    id: int
    kind: NotificationKind
    # 거르개 묶음 — 화면이 종류마다 다시 외우지 않도록 함께 보냄
    group: NotificationGroup
    created_at: datetime
    read_at: datetime | None
    # read_at이 비었는지 (화면이 날짜를 비교하지 않도록)
    unread: bool
    # 그 일을 한 사람. 레벨이 오른 일처럼 사람이 없는 알림이거나,
    # 가리키는 대상이 가려진 줄(삭제·접힘)이면 비워 보냄 (가린 사람이 누구인지 좁혀지므로, D-69)
    actor_nickname: str | None
    # 그 사람이 탈퇴했는지 → 이름을 작가 화면 링크로 만들지 말지 (D-95)
    actor_withdrawn: bool
    # 아래 네 칸은 종류가 가리키는 자리만 채움 (나머지는 null)
    story_id: int | None
    story_title: str | None
    sentence_id: int | None
    post_id: int | None
    comment_id: int | None
    # 한 줄에 붙여 보여 줄 글자 (문장 본문 · 글 제목 · 댓글 내용)
    # 대상이 지워졌거나 접혔으면 null — 그 대상의 화면이 따르는 규칙과 같게 (D-69, 약관 26조)
    preview: str | None
    # 운영자가 조치와 함께 적어 보낸 사유 (D-19, 약관 제26조 ⑩). 다른 알림에서는 늘 null
    # (신고가 쌓여 저절로 접힌 경우에도 null — 사람이 고른 말이 없으므로)
    reason: str | None
    # 펴내기 투표가 열렸다는 알림에만 채워지는 수 — 그 가지에 있는 "삭제된 문장" 자리 수 (D-107)
    # 찬성을 누르기 전에 **구멍이 몇 개인 책인지** 알 수 있어야 하므로 (PM 결정).
    # 다른 종류에서는 늘 null (알림 표에 적어 두는 값이 아니라 읽을 때 세는 값, notifications.py)
    deleted_count: int | None


class NotificationListOut(BaseModel):
    items: list[NotificationOut]
    page: int
    size: int
    # 지금 고른 묶음에 해당하는 알림 수
    total: int
    # 안 읽은 알림 수 — 묶음과 **상관없이** 내 전체 수 (종 옆 숫자와 같아야 하므로)
    unread_count: int


class UnreadCountOut(BaseModel):
    """종 옆 숫자 (모든 화면에서 부름)"""

    count: int


class NotificationReadOut(BaseModel):
    """알림 하나 읽음 표시 — 종 옆 숫자를 바로 고칠 수 있게 새 수를 함께 보냄"""

    status: Literal["read"] = "read"
    unread_count: int


class ReadAllOut(BaseModel):
    """읽음으로 바꾼 알림 수"""

    count: int


class NotificationSettingOut(BaseModel):
    kind: NotificationKind
    group: NotificationGroup
    # 직접 고른 적이 없으면 코드에 있는 기본값 (D-104)
    enabled: bool


class NotificationSettingsOut(BaseModel):
    items: list[NotificationSettingOut]


class NotificationSettingUpdate(BaseModel):
    enabled: bool

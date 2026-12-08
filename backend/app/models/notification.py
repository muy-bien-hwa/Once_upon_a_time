"""알림함 (D-104)

- 알림은 "받는 사람 한 줄"로 쌓임 → 목록·안 읽은 수를 그 사람 것만 훑으면 됨
- 가리키는 대상(이야기(스토리)·문장·글·댓글)은 종류(kind)마다 다름 → 쓰는 칸만 채우고 나머지는 비움
- 본문·제목은 복사해 두지 않음: 대상이 지워지거나 접히면 그 화면의 규칙대로 가려야 하므로
  (복사해 두면 접힌 글의 제목이 알림함에만 남아 버린다, D-69)
- 딱 하나 글자를 담는 칸이 reason이다 — 운영자가 조치와 함께 적어 보낸 사유 (아래 설명)
"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class Notification(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        # 내 알림함: 내 것만 최신순으로 (id까지 넣어 둬야 같은 시각끼리도 쪽 넘김 순서가 흔들리지 않음)
        Index("ix_notifications_user_id_created_at_id", "user_id", "created_at", "id"),
        # 종 옆의 안 읽은 수: 안 읽은 줄만 모아 둔 인덱스 → 읽은 알림이 쌓여도 세는 값이 가벼움
        Index(
            "ix_notifications_user_id_unread",
            "user_id",
            postgresql_where=text("read_at IS NULL"),
        ),
    )

    # 알림을 받는 사람 (알림함은 늘 "내 것"만 읽는다)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(30))
    # 그 일을 한 사람. 레벨이 오른 일처럼 **한 사람이 없는** 알림도 있어서 비워 둘 수 있음
    actor_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    # 아래 넷은 kind가 가리키는 자리만 채움 (문장 알림이면 sentence_id, 댓글 알림이면 comment_id …)
    story_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("stories.id"))
    sentence_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("sentences.id"))
    post_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("forum_posts.id"))
    comment_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("forum_comments.id"))
    # 운영자가 조치와 함께 적어 보낸 사유 (D-19, 약관 제26조 ⑩)
    #
    # **알림 표에서 글자를 담아 두는 칸은 이것뿐이다.** 다른 알림은 본문을 복사하지 않고 읽을 때
    # 대상에서 가져오는데(맨 위 설명), 이 글은 대상의 내용이 아니라 운영자가 그 사람에게 하는 말이다.
    # 게다가 가려진 글의 사유는 **가려진 뒤에 읽혀야** 하므로 대상에서 가져올 수가 없다.
    # 조치와 함께 쓰이지 않는 알림에서는 늘 비어 있다
    reason: Mapped[str | None] = mapped_column(String(500))
    # 읽은 시각. 비어 있으면 아직 안 읽음 (종 옆 숫자가 세는 줄)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NotificationSetting(Base):
    """알림 종류별 켜고 끄기 (D-104)

    **직접 고른 것만** 한 줄로 남긴다 → 줄이 없으면 코드에 있는 기본값(notifications.KINDS)을 따름.
    기본값을 바꿀 때 저장된 줄을 건드리지 않아도 되고, 안 건드린 사람은 새 기본값을 바로 받는다
    """

    __tablename__ = "notification_settings"

    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean)

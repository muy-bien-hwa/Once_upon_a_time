"""내 정보·닉네임·마이페이지·알림함 (docs 07 인증·#34·#35, F-06·D-104)"""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Response
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.deps import CurrentUser, DbSession
from app.errors import api_error
from app.models import User
from app.schemas.notification import (
    NotificationFilter,
    NotificationListOut,
    NotificationReadOut,
    NotificationSettingOut,
    NotificationSettingsOut,
    NotificationSettingUpdate,
    ReadAllOut,
    UnreadCountOut,
)
from app.schemas.profile import (
    MeSummaryOut,
    ProfileFilter,
    ProfileSentenceListOut,
    ProfileSort,
    ScoreHistoryOut,
)
from app.schemas.user import MeOut, NicknameUpdate
from app.security import COOKIE_NAME
from app.services import moderation
from app.services import notifications as notification_service
from app.services import profiles as profile_service
from app.services import users as user_service

router = APIRouter(prefix="/api/me", tags=["me"])

# 닉네임을 바꾼 뒤 다음에 바꿀 수 있을 때까지 (D-85)
COOLDOWN = timedelta(days=14)


@router.get("")
def get_me(user: CurrentUser) -> MeOut:
    """로그인한 내 정보 (닉네임이 null이면 아직 안 정한 상태)"""
    return _to_out(user)


@router.put("/nickname")
def set_nickname(data: NicknameUpdate, db: DbSession, user: CurrentUser) -> MeOut:
    """닉네임 정하기·바꾸기 (2~12자·중복 금지 D-84, 2주에 한 번 D-85)"""
    if data.nickname == user.nickname:
        return _to_out(user)

    editable_at = _editable_at(user)
    if editable_at is not None:
        days = max((editable_at - datetime.now(UTC)).days + 1, 1)
        raise api_error(
            429,
            "NICKNAME_COOLDOWN",
            f"닉네임은 2주에 한 번만 바꿀 수 있어요. {days}일 뒤에 다시 해 주세요",
        )

    user.nickname = data.nickname
    user.nickname_changed_at = datetime.now(UTC)
    try:
        db.commit()
    except IntegrityError:
        # DB의 UNIQUE 규칙에 걸림 = 같은 닉네임을 쓰는 사람이 이미 있음
        db.rollback()
        raise api_error(409, "NICKNAME_TAKEN", "이미 쓰고 있는 닉네임이에요") from None
    return _to_out(user)


def _editable_at(user: User) -> datetime | None:
    """아직 못 바꾸면 '바꿀 수 있게 되는 시각', 지금 바꿀 수 있으면 None

    처음 정하는 것(닉네임이 비어 있음)은 제한 없음
    """
    if user.nickname is None or user.nickname_changed_at is None:
        return None
    editable_at = user.nickname_changed_at + COOLDOWN
    return editable_at if editable_at > datetime.now(UTC) else None


def _to_out(user: User) -> MeOut:
    return MeOut(
        id=user.id,
        nickname=user.nickname,
        nickname_editable_at=_editable_at(user),
        is_operator=user.id in settings.operator_ids,
        suspension_notice=moderation.suspension_notice(user),
    )


@router.delete("")
def delete_me(response: Response, db: DbSession, user: CurrentUser) -> dict[str, str]:
    """계정 삭제 (6-4)

    쓴 문장은 남고 작성자 표시만 "탈퇴한 작가"가 됨 — 뒤에 이어진 이야기가 무너지지 않도록
    """
    user_service.withdraw(db, user)
    # 로그인 표도 바로 거둠 (서버는 이미 탈퇴자로 보지만 브라우저에 남겨 둘 이유가 없음)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"status": "deleted"}


@router.get("/summary")
def my_summary(db: DbSession, user: CurrentUser) -> MeSummaryOut:
    """마이페이지 맨 위 칸 — 가입일과 숫자 셋 (#34)"""
    return profile_service.summary(db, user)


@router.get("/sentences")
def my_sentences(
    db: DbSession,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
    sort: ProfileSort = "latest",
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: ProfileFilter = "all",
) -> ProfileSentenceListOut:
    """내가 쓴 문장 (#35). 지운 문장·접힌 문장도 나오지만 본문은 비어 있음"""
    return profile_service.my_sentences(db, user, page, size, sort, q, status)


@router.get("/score-history")
def my_score_history(
    db: DbSession,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ScoreHistoryOut:
    """내 점수가 어디서 왔는지 (D-100) — 문장 쓴 일 10점, 추천 받은 일 1점씩 최신순"""
    return profile_service.score_history(db, user, page, size)


@router.get("/notifications")
def my_notifications(
    db: DbSession,
    user: CurrentUser,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=50)] = 20,
    group: NotificationFilter = "all",
) -> NotificationListOut:
    """내 알림함 (D-104) — 최신순, 묶음으로 거를 수 있음

    unread_count는 거르개와 상관없이 **내 전체** 안 읽은 수 (종 옆 숫자와 같아야 하므로)
    """
    return notification_service.inbox(db, user, page, size, group)


@router.get("/notifications/unread-count")
def my_unread_count(db: DbSession, user: CurrentUser) -> UnreadCountOut:
    """종 옆 숫자 (D-104). 모든 화면이 부르므로 세기 한 번만"""
    return UnreadCountOut(count=notification_service.unread_count(db, user.id))


@router.post("/notifications/{notification_id}/read")
def read_notification(
    notification_id: int, db: DbSession, user: CurrentUser
) -> NotificationReadOut:
    """알림 하나 읽음 표시 (이미 읽은 것도 그냥 성공 / 남의 알림은 404)"""
    left = notification_service.mark_read(db, user, notification_id)
    return NotificationReadOut(unread_count=left)


@router.post("/notifications/read-all")
def read_all_notifications(db: DbSession, user: CurrentUser) -> ReadAllOut:
    """안 읽은 알림을 모두 읽음으로 — 그렇게 바꾼 수를 알려 줌"""
    return ReadAllOut(count=notification_service.mark_all_read(db, user))


@router.get("/notification-settings")
def my_notification_settings(db: DbSession, user: CurrentUser) -> NotificationSettingsOut:
    """알림 설정 — 종류 전부 (고른 적 없는 것은 기본값, D-104)"""
    return notification_service.settings_of(db, user)


@router.put("/notification-settings/{kind}")
def set_notification_setting(
    kind: str, data: NotificationSettingUpdate, db: DbSession, user: CurrentUser
) -> NotificationSettingOut:
    """알림 한 종류 켜고 끄기 (없는 종류는 404)

    kind를 글자(str)로 받는 까닭: 없는 종류를 422가 아니라 404로 알려 주기 위해 (D-57)
    """
    return notification_service.set_setting(db, user, kind, data.enabled)

"""의존성: 요청마다 FastAPI가 먼저 실행해서 결과를 API 함수에 넘겨주는 함수들"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.errors import api_error
from app.models import User
from app.security import COOKIE_NAME, read_token
from app.services import moderation


def get_db() -> Iterator[Session]:
    """요청마다 DB 세션을 열고, 응답이 끝나면 닫음"""
    with SessionLocal() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]


def find_user(db: Session, request: Request) -> User | None:
    """로그인 쿠키로 유저를 찾음. 쿠키가 없거나 가짜면 None"""
    token = request.cookies.get(COOKIE_NAME)
    user_id = read_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None
    # 탈퇴한 사람은 쿠키가 남아 있어도 로그인 상태가 아님
    return None if user is None or user.deleted_at is not None else user


def get_optional_user(db: DbSession, request: Request) -> User | None:
    """로그인 안 해도 되는 화면에서 씀 (로그인했으면 내 표를 함께 보여주려고)"""
    return find_user(db, request)


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(db: DbSession, request: Request) -> User:
    """로그인한 유저 (쿠키의 로그인 표를 읽음)"""
    user = find_user(db, request)
    if user is None:
        raise api_error(401, "AUTH_REQUIRED", "로그인이 필요해요")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_active_user(user: CurrentUser) -> User:
    """쓰기를 할 수 있는 회원 — 이용이 제한되지 않은 사람 (D-19, 약관 제26조 ⑦)

    규칙 한 줄: **제재 중에는 새로 쓰거나 누를 수 없고, 이미 한 것을 거두거나 지우는 것은 된다.**
    - 막음: 이야기·문장·글·댓글 쓰기 · 후보 내기 · 표 주기 · 추천 · 신고 · 끝맺기 · 고정 · 관리자 지정
    - 그대로: 내 글 지우기(약관 제22조 ①은 삭제를 회원의 권리로 둔다) · 표 거두기 · 탈퇴 · 읽기

    읽기와 로그인을 막지 않는 까닭: **제재 안내를 보려면 들어올 수 있어야** 하기 때문이다
    (사유 통지는 약관이 요구하는 일) → 마이페이지·알림함은 그대로 열어 둔다
    """
    notice = moderation.suspension_notice(user)
    if notice is not None:
        raise api_error(403, "ACCOUNT_SUSPENDED", notice)
    return user


ActiveUser = Annotated[User, Depends(get_active_user)]


def get_current_author(user: ActiveUser) -> User:
    """글을 쓰려면 닉네임까지 정한 상태여야 함 (D-48) → 닉네임이 없으면 403"""
    if user.nickname is None:
        raise api_error(403, "NICKNAME_REQUIRED", "닉네임을 먼저 정해 주세요")
    return user


CurrentAuthor = Annotated[User, Depends(get_current_author)]


def get_operator(user: OptionalUser) -> User:
    """운영자(PM)만 들어오는 문 (D-19)

    **운영자가 아니면 로그인 여부와 상관없이 404**다. 401·403으로 답하면 주소를 찍어 본 사람에게
    "여기에 관리자 화면이 있다"를 알려 주는 셈이기 때문 (D-19 결정 2).
    화면에서 메뉴를 숨기는 것은 가림막일 뿐이고, 자물쇠는 **이 검사**다 — 요청마다 다시 본다.

    누가 운영자인지는 **표가 아니라 설정**(`.env`의 `OPERATOR_USER_IDS`)에 있다 →
    DB에 켜는 칸이 없으면 앱의 어떤 버그로도 관리자가 될 수 없다.
    설정이 비어 있으면 **아무도 운영자가 아니다** (config.py의 `operator_ids`)
    """
    if user is None or user.id not in settings.operator_ids:
        raise api_error(404, "NOT_FOUND", "없는 쪽이에요")
    return user


OperatorUser = Annotated[User, Depends(get_operator)]

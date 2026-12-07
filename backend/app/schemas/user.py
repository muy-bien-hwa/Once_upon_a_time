"""내 정보 API가 주고받는 데이터 모양 (docs 07 인증)"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

# 닉네임: 앞뒤 공백을 지운 뒤 2~12자, 줄바꿈 금지 (D-84)
Nickname = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=12, pattern=r"^[^\r\n]*$"),
]


class MeOut(BaseModel):
    id: int
    # 첫 로그인 직후에는 아직 없음 → 화면에서 닉네임 정하기로 보냄 (D-48)
    nickname: str | None
    # 운영자(PM)인지 (D-19) — 화면이 마이페이지에 관리자 링크를 보일지 정하는 데만 씀.
    # 이 값이 참이어도 서버는 `/api/admin/*` 요청마다 다시 확인한다 (deps.py — 가림막과 자물쇠)
    is_operator: bool
    # 이용이 제한되어 있으면 본인에게 보여 줄 한 줄 (기한·사유 포함) / 아니면 null (D-19)
    # 알림을 꺼 두었어도 이 띠는 뜬다 — 사유 통지는 약관 제26조 ⑦이 요구하는 일이므로
    suspension_notice: str | None
    # 다음에 닉네임을 바꿀 수 있는 시각 / null이면 지금 바꿀 수 있음 (D-85)
    nickname_editable_at: datetime | None


class NicknameUpdate(BaseModel):
    nickname: Nickname

"""끼워넣기가 주고받는 데이터 모양 (D-108)

**후보를 낸 사람 이름은 어디에도 담지 않는다.** PM 결정은 "결과 글의 낙선 후보에 이름을 빼기"
였지만(지울 수 없는 글에 이름이 영구히 박히므로), 모집 중에도 같게 둔다:
- 같은 글을 놓고 투표가 이름으로 흐르지 않게 (투표는 문장을 고르는 일이다)
- 당선된 글은 **문장이 되면서** 작가 이름이 붙는다 → 이름이 드러나는 자리는 거기 한 곳뿐
내 후보인지는 `mine`으로만 알려 준다 (거두기 버튼과 자기 후보 투표 막기에 필요)
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.sentence import SentenceText

# 모집의 끝 (open = 모집 중 / filled = 1등이 자리에 들어감 / empty = 아무것도 안 들어감)
FillOutcome = Literal["open", "filled", "empty"]


class FillCandidateCreate(BaseModel):
    # 뽑히면 그대로 문장이 되므로 문장과 **같은 규칙** (앞뒤 공백 깎고 1~100자, 줄바꿈 금지)
    content: SentenceText


class FillVoteCreate(BaseModel):
    candidate_id: int


class FillCandidateOut(BaseModel):
    """후보 한 개 (이름은 담지 않음 — 이 파일 맨 위 설명 참고)"""

    id: int
    content: str
    vote_count: int
    # 내가 낸 후보인지 → [거두기] 버튼, 그리고 자기 후보에는 표를 못 주는 규칙 안내
    mine: bool


class FillRoundOut(BaseModel):
    """모집 한 건 (빈자리 겹침창이 쓰는 데이터)"""

    id: int
    # 모집이 열린 때 = 첫 후보가 들어온 때 (여는 버튼이 따로 없다)
    opened_at: datetime
    closes_at: datetime
    outcome: FillOutcome
    decided_at: datetime | None
    # 표를 많이 받은 순서 → 같으면 먼저 낸 순서 (SQL은 안 시킨 순서를 약속하지 않음)
    candidates: list[FillCandidateOut]
    # 지금까지 눌린 표 전체 (후보별 수를 다 더한 값)
    vote_count: int
    my_candidate_id: int | None
    my_vote_candidate_id: int | None
    # 내가 지금 표를 누를 수 있는지 (로그인했고 모집이 열려 있을 때만)
    can_vote: bool


class FillOut(BaseModel):
    """빈자리 하나의 상태 (#57)

    모집이 없으면 `round`가 null → 화면은 "첫 후보를 내 보세요"를 그린다.
    끝난 모집(empty)은 그대로 보인다 → "성립되지 않았어요, 다시 모집할 수 있어요".
    성립한(filled) 모집은 이 주소로 볼 수 없다 — 그 순간 옛 줄이 사라지므로 404가 된다
    (결과는 관리자 봇 글과 알림에 남는다)
    """

    sentence_id: int
    story_id: int
    depth: int
    # 채울 수 있는 자리인지 (펴낸 책에 담긴 빈자리는 false → 영영 빈자리다, D-107)
    fillable: bool
    locked: bool
    round: FillRoundOut | None

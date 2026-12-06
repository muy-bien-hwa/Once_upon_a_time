"""끼워넣기 — 지워진 문장 자리를 다른 작가의 문장으로 채우기 (D-07·D-23·D-108)

자리가 생기는 곳은 **뒤에 이어진 문장이 있어서 "삭제된 문장" 표시만 남은 자리**(`deleted`)뿐이다.
거기에 후보를 모아 투표하고, 기간이 끝나면 1등이 그 자리에 들어간다.

표를 셋으로 나눈 까닭: 모집 한 건(fill_rounds) · 후보 한 개(fill_candidates) · 표 한 개(fill_votes).
펴내기(book_proposals·book_ballots)와 달리 **명단을 미리 깔 수 없다** — 투표인단이
"로그인한 누구나"라서(D-108) 누가 올지 모른다. 그래서 명단 없이 누른 사람만 줄로 쌓인다.

후보를 `sentences`에 섞지 않는 까닭: 떨어진 후보가 문장 표에 있으면 작가 수·점수·목록을 세는
모든 질의가 그것을 걸러 내야 한다. 한 군데라도 빠뜨리면 아무도 고른 적 없는 글이 이야기에 섞인다.
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class FillRound(IdMixin, CreatedAtMixin, Base):
    """빈자리 하나를 채우기 위한 **모집 한 건** (D-108)

    created_at이 곧 "모집이 열린 때"다. 따로 여는 칸을 두지 않는 까닭은 **여는 버튼이 없기** 때문:
    첫 후보를 내는 순간 이 줄이 생기고 창이 열린다. 그래서 "후보가 0개인 모집"은 존재할 수 없다.
    """

    __tablename__ = "fill_rounds"
    __table_args__ = (
        CheckConstraint("outcome IN ('open', 'filled', 'empty')", name="outcome_valid"),
        # 끝난 모집에는 결정한 때가 있고, 열린 모집에는 없다 (한쪽만 채워진 줄은 없음)
        CheckConstraint("(outcome = 'open') = (decided_at IS NULL)", name="decision_pair"),
        # 당선 후보가 있는 모집 = 성립한 모집. 둘은 늘 한 쌍이다
        CheckConstraint("(winner_id IS NOT NULL) = (outcome = 'filled')", name="winner_pair"),
        Index(
            # 한 자리에 **열린** 모집은 하나뿐 (DB가 막아 준다).
            # 끝난 모집은 몇 건이든 남는다 → 실패한 자리를 곧바로 다시 모집할 수 있다 (D-108)
            "uq_fill_rounds_one_open_per_sentence",
            "sentence_id",
            unique=True,
            postgresql_where=text("outcome = 'open'"),
        ),
    )

    # 채우려는 빈자리 = "삭제된 문장" 줄 자체 (status = 'deleted')
    sentence_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sentences.id"))
    # 모집이 닫히는 때 (열린 때 + 7일). 시계로 도는 일꾼이 없으므로, 이 시각이 지난 뒤
    # **누군가 읽을 때** 그 요청 안에서 결정한다 (펴내기 _settle_if_due와 같은 방식)
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # open(모집 중) · filled(1등이 들어감) · empty(아무도 안 들어감 — 0표이거나 1등이 여럿)
    outcome: Mapped[str] = mapped_column(String(10), server_default="open")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # 당선된 후보. 표를 세고 나면 바뀌지 않으므로 적어 둔다 (셀 때마다 다시 세지 않게)
    # use_alter: 두 표가 서로를 가리켜서, 표를 다 만든 뒤에 이 관계를 건다
    winner_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("fill_candidates.id", use_alter=True)
    )


class FillCandidate(IdMixin, CreatedAtMixin, Base):
    """후보 한 개 (D-108)

    아직 문장이 아니다 — 뽑히면 그때 `sentences`에 문장으로 들어간다.
    떨어진 후보는 문장이 되지 않으므로 점수도 작가 수도 건드리지 않는다.
    """

    __tablename__ = "fill_candidates"
    __table_args__ = (
        CheckConstraint(r"content ~ '\S'", name="content_not_blank"),
        # 한 자리에 한 사람은 후보 **하나**. 도배를 막는 것이 이것뿐이라(하루 제한에 안 셈, D-108)
        # 이 규칙은 DB가 지킨다. 모집 중에는 거두고 다시 낼 수 있다
        UniqueConstraint("round_id", "author_id"),
    )

    round_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("fill_rounds.id"))
    author_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    # 문장과 같은 100자 (D-51) — 뽑히면 이 글자가 그대로 문장이 된다
    content: Mapped[str] = mapped_column(String(100))


class FillVote(CreatedAtMixin, Base):
    """표 한 개 (D-108)

    열쇠를 (모집, 사람)으로 둔 까닭: 후보를 열쇠로 하면 한 사람이 여러 후보에 표를 줄 수 있다.
    이렇게 두면 **한 사람 한 표**이고, candidate_id만 바꾸면 표를 옮기는 것이 된다.

    펴내기처럼 명단을 미리 깔지 않는다 — 투표인단이 "로그인한 누구나"라 명단이 없다.
    그래서 이 표의 줄 수 = 지금까지 누른 사람 수다
    """

    __tablename__ = "fill_votes"

    round_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("fill_rounds.id"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), primary_key=True)
    candidate_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("fill_candidates.id"))

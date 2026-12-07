"""도서관에 펴내기 (D-107)

끝맺은 가지(D-105)는 완결된 소설이다 → 회원들이 투표해서 **도서관**에 책으로 들인다.

**낱말 주의**: 이 일의 이름은 **펴내기**이고 들어가는 곳은 **도서관**이다.
약관 제20·21조의 **출판**은 전혀 다른 일(운영자가 종이책을 내는 것 — 30일 사전 고지·거부권·
수익 배분)이므로, 회원이 "출판 찬성"으로 읽고 종이책 계약에 동의했다고 오해하지 않도록
표·칸·코드 어디에도 출판이라는 낱말을 쓰지 않는다.

표를 셋으로 나눈 까닭: 투표 한 건(book_proposals) · 그 투표의 명단 겸 표(book_ballots) ·
통과해서 생긴 책(books). 책은 투표가 끝난 뒤에만 생기므로 셋을 한 표에 섞으면 빈 칸이 많아진다
"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class BookProposal(IdMixin, CreatedAtMixin, Base):
    """가지 하나를 도서관에 펴내자는 제안 = 투표 한 건 (D-107)

    created_at이 곧 "투표가 열린 때"다 → 여는 때를 따로 적는 칸을 두지 않는다
    """

    __tablename__ = "book_proposals"
    __table_args__ = (
        CheckConstraint("outcome IN ('open', 'approved', 'rejected')", name="outcome_valid"),
        # 끝난 투표에는 결정한 때가 있고, 열린 투표에는 없다 (한쪽만 채워진 줄은 없음)
        CheckConstraint("(outcome = 'open') = (decided_at IS NULL)", name="decision_pair"),
        Index(
            # 한 가지에 **열린** 투표는 하나뿐 (DB가 막아 준다).
            # 끝난 투표는 몇 건이든 남는다 → 부결된 가지를 곧바로 다시 올릴 수 있다 (D-107)
            "uq_book_proposals_one_open_per_sentence",
            "sentence_id",
            unique=True,
            postgresql_where=text("outcome = 'open'"),
        ),
    )

    # 어느 가지인지 = 그 가지의 **끝 문장** (끝 문장 하나가 첫 문장까지의 길을 정한다, D-105)
    sentence_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sentences.id"))
    proposer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    # 투표가 닫히는 때 (여는 때 + 7일). 시계로 도는 일꾼이 없으므로, 이 시각이 지난 뒤
    # **누군가 읽을 때** 그 요청 안에서 결정한다 (services/books.py)
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # open(아직 투표 중) · approved(통과) · rejected(부결)
    outcome: Mapped[str] = mapped_column(String(10), server_default="open")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BookBallot(CreatedAtMixin, Base):
    """투표할 수 있는 사람 한 명 = 한 줄 (D-107)

    명단과 표를 **한 표에** 둔 까닭: 명단은 투표를 열 때 정해지고 그 뒤로 바뀌지 않아야 한다
    (나중에 관리자가 늘거나 줄어도 그 투표의 명단은 그대로). 그래서 투표를 열 때
    명단 사람 수만큼 줄을 미리 깔아 두고, 표를 누르면 그 줄의 approve를 채운다 →
    "투표할 수 있는 사람인가"와 "어떻게 눌렀나"를 한 번에 알 수 있고, 명단 수·찬성·반대를
    질의 하나로 센다.

    approve가 비어 있는 줄 = 아직 안 누른 사람 = **기권**. 기권은 반대가 아니라 셈에서 빠진다
    """

    __tablename__ = "book_ballots"
    __table_args__ = (
        # 표를 누른 줄에만 누른 때가 있다 (끝 표시 ending_pair와 같은 모양)
        CheckConstraint("(approve IS NULL) = (voted_at IS NULL)", name="ballot_pair"),
    )

    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("book_proposals.id"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), primary_key=True)
    # true 찬성 · false 반대 · 비어 있음 아직 안 누름(기권)
    approve: Mapped[bool | None] = mapped_column(Boolean)
    voted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Book(IdMixin, Base):
    """도서관에 들어간 책 한 권 (D-107)

    책 = 통과한 가지. 가지 하나당 책 하나(uq) — 한 가지가 두 번 책이 되지는 않는다
    """

    __tablename__ = "books"
    __table_args__ = (
        Index(
            # 한 가지가 **살아 있는 책**으로 두 번 올라오지는 않는다.
            # 거둔 책(removed_at)은 빼고 세는 까닭: 운영자가 거둔 갈래는 다시 펴낼 수 있고(D-19),
            # 그때 같은 끝 문장으로 새 줄이 생긴다 (부결된 가지를 다시 올리는 것과 같은 결)
            "uq_books_sentence_id",
            "sentence_id",
            unique=True,
            postgresql_where=text("removed_at IS NULL"),
        ),
        Index("uq_books_proposal_id", "proposal_id", unique=True),
        Index("ix_books_published_at_id", "published_at", "id"),
    )

    # 어느 가지인지 = 그 가지의 끝 문장 (투표와 같은 방식)
    sentence_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sentences.id"))
    # 어느 투표로 들어왔는지 (책마다 그 책을 들인 투표가 하나씩)
    proposal_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("book_proposals.id"))
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── 운영자 조치 (D-19) ──
    # 신고를 보고 **가린** 때. 가려진 책은 책꽂이에서 빠지고, 주소로 들어가면 안내만 뜬다.
    # 가리는 것은 책뿐 — 그 갈래를 이야기 쪽(/s/번호)에서 읽는 것은 그대로다 (문장과 책은 별개)
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # **거둔** 때. 줄은 지우지 않는다 — 왜 사라졌는지 설명할 수 있는 유일한 기록이므로.
    # 거두면 그 갈래의 잠금(sentences.locked_at)도 함께 풀린다 (잠근 까닭이 "책과 달라지지
    # 않게"인데 책이 없어졌으므로) → 다시 삭제·끝 거두기·끼워넣기를 할 수 있다
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

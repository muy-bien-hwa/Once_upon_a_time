from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import STATUS_CHECK, Base, CreatedAtMixin, IdMixin


class Sentence(
    IdMixin, CreatedAtMixin, Base
):  # 파이썬 클래스 1개 = 테이블 1개. id·created_at은 공통 부품에서 받아옴
    __tablename__ = "sentences"  # DB에 만들어질 테이블 이름
    __table_args__ = (  # 테이블 전체에 거는 규칙
        CheckConstraint(
            r"content ~ '\S'", name="content_not_blank"
        ),  # PostgreSQL 정규식 비교: content에 "공백(스페이스·탭·줄바꿈)이 아닌 글자 1개라도 있는가?
        CheckConstraint("depth >= 0", name="depth_non_negative"),
        CheckConstraint(
            "(parent_id IS NULL) = (depth = 0)", name="root_iff_depth_zero"
        ),  # 부모 없음 ⇔ 깊이 0
        CheckConstraint(
            "parent_id IS NOT NULL OR status <> 'deleted'", name="root_not_deleted"
        ),  # 첫 문장은 삭제될 수 없음 (D-66)
        CheckConstraint(STATUS_CHECK, name="status_valid"),
        CheckConstraint(  # 끝 표시는 "언제"와 "누가"가 한 쌍 (D-105) — 한쪽만 채워진 줄은 없음
            "(ended_at IS NULL) = (ended_by_id IS NULL)", name="ending_pair"
        ),
        Index("ix_sentences_parent_id", "parent_id"),  # 인덱스 만들기
        Index("ix_sentences_story_id_depth", "story_id", "depth"),
        Index("ix_sentences_author_id_story_id_created_at", "author_id", "story_id", "created_at"),
        Index(  # 이야기(스토리)당 첫 문장(parent_id가 빈 문장)은 1개만 (D-65)
            "uq_sentences_one_root_per_story",
            "story_id",
            unique=True,
            postgresql_where=text("parent_id IS NULL"),
        ),
    )

    story_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("stories.id")
    )  # 필수 + stories 테이블 참조
    parent_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("sentences.id")
    )  # `| None` = 비어도 됨 (첫 문장)
    author_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    content: Mapped[str] = mapped_column(String(100))  # 최대 100자
    depth: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(
        String(10), server_default="active"
    )  # 값을 안 주면 'active'

    # ── 가지 끝 표시 (D-105) ──
    # 이야기(스토리)는 갈라지므로 끝도 여러 개다. 작가는 **가지 하나**의 끝을 표시할 수 있고,
    # 그 가지는 완결된 소설이 된다. 나머지 가지는 계속 자란다 (이야기 전체는 닫히지 않음).
    # 둘 중 하나라도 비어 있지 않으면 = 이 문장이 자기 가지의 끝 (ending_pair 제약으로 늘 한 쌍)
    #
    # 곁테이블이 아니라 **칸**으로 둔 까닭: 이 표시는 문장 목록·이야기 지도·이야기 목록
    # — 문장을 읽는 거의 모든 화면에서 함께 읽힌다. 곁테이블이면 그 화면마다 조인이 하나씩
    # 더 붙고, 얻는 것은 "표시가 없는 문장의 빈 칸 두 개"뿐이라 바꿈값이 맞지 않는다
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_by_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))

    # ── 도서관에 펴낸 책의 문장 (D-107) ──
    # 가지가 투표를 통과해 책이 되면 그 가지의 **모든 문장**에 이 시각이 찍히고, 다시 비우지 않는다.
    # 책이 된 뒤에도 글자가 바뀌면 도서관의 책과 앱에서 읽는 이야기가 달라지기 때문.
    #
    # 곁테이블(books)을 두고도 **칸**으로 둔 까닭: 문장 하나를 지울 때마다
    # "이 문장이 어느 책에 들어 있나"를 알아야 하는데, 그것을 책 표로 알아내려면
    # 문장마다 가지를 거슬러 올라가 봐야 한다(재귀 질의). 칸이면 그 줄만 보면 끝난다
    # — 지우기는 이미 그 줄을 잠그고 읽으므로(services/sentences.py의 locked) 값이 공짜로 따라온다.
    #
    # **F-18 끼워넣기를 만들 때 이 칸을 똑같이 봐야 한다**: 책 안에 남아 있는
    # "삭제된 문장" 자리는 빈 칸으로 그대로 두어야 하는데, 끼워넣기가 이 칸을 보지 않으면
    # 이미 펴낸 책의 빈 자리에 나중에 글이 채워져 책 내용이 바뀐다
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # ── 운영자가 **직접** 가린 문장 (D-19) ──
    # 접히는 길은 둘이다: 신고가 기준만큼 쌓여 **자동으로** 접히는 것과, 운영자가 글을 읽고
    # "이건 두면 안 된다"고 **직접** 가리는 것. status만으로는 둘이 구분되지 않아 칸을 하나 둔다.
    #
    # 쓰는 곳은 **책 화면 하나뿐**이다 (D-19 결정 8): 도서관의 책에서는 자동으로 접힌 문장도
    # 그대로 보인다(문장과 책은 별개) — 완성된 작품을 다수결로 구멍 내지 않으려고.
    # 하지만 운영자가 직접 가린 것은 보통 불법 정보·개인정보라, 그것까지 도서관에 남으면
    # 가릴 방법이 책 전체를 가리는 것뿐이 되고 죄 없는 작가들의 글까지 함께 사라진다
    folded_by_operator_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SentenceVote(CreatedAtMixin, Base):
    __tablename__ = "sentence_votes"
    __table_args__ = (
        CheckConstraint("value IN (1, -1)", name="value_valid"),
        Index("ix_sentence_votes_sentence_id", "sentence_id"),
    )

    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), primary_key=True)
    sentence_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("sentences.id"), primary_key=True
    )
    value: Mapped[int] = mapped_column(SmallInteger)

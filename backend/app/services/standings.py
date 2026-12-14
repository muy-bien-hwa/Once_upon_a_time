"""레벨 분포·여러 사람의 레벨·작가 랭킹 (D-100, F-15)

/levels 화면은 로그인 없이 누구나 봄 → 단계마다 몇 명인지만 보내고, 누가 몇 단계인지는 보내지 않음.
한 사람씩 조회하면 사람 수만큼 쿼리가 늘어나므로, 작가별 합계를 SQL에서 두 번에 묶고
레벨 계산만 파이썬에서 함 (레벨 규칙은 levels.py 한 곳에만 두어야 하므로)

홈의 작가 랭킹(top_authors)도 분포와 **같은** 두 번의 합계를 쓴다 → 세 화면의 레벨이 어긋날 수 없다
"""

from collections import Counter
from collections.abc import Callable, Iterable
from typing import NamedTuple

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Sentence, SentenceVote, Story, User
from app.schemas.level import LevelCountOut, LevelDistributionOut
from app.schemas.stats import TopAuthor, TopAuthors
from app.services import levels
from app.services.hot import TOP_LIMIT
from app.services.profiles import score_where, visible_where

# 셀 사람: 닉네임이 있고 탈퇴하지 않은 사람 (find_author가 "있는 작가"로 보는 기준과 같음)
WRITER = (User.nickname.is_not(None), User.deleted_at.is_(None))

# 점수의 두 재료 — 작가별로 쓴 문장 수 / 받은 추천 수 (D-100)
# 여기 두 개를 아래 두 함수가 함께 써야 "분포에서 본 레벨"과 "글 옆의 레벨"이 어긋날 수 없다
_WRITTEN = select(Sentence.author_id, func.count(Sentence.id))
_RECEIVED = (
    select(Sentence.author_id, func.count())
    .select_from(SentenceVote)
    .join(Sentence, Sentence.id == SentenceVote.sentence_id)
    .where(SentenceVote.value == 1)
)


def distribution(db: Session) -> LevelDistributionOut:
    """단계마다 몇 명인지 — 한 명도 없는 단계는 보내지 않음"""
    written = _per_author(db, _WRITTEN, *WRITER)
    received = _per_author(db, _RECEIVED, *WRITER)

    found: Counter[int] = Counter()
    # 문장이 하나도 없는 사람은 0단계라 written에 애초에 없음 (문장 없이 추천만 받을 수는 없으므로)
    for author_id, sentence_count in written.items():
        level = levels.level_of(levels.score(sentence_count, received.get(author_id, 0)))
        if level >= 1:
            found[level] += 1

    return LevelDistributionOut(
        items=[
            LevelCountOut(level=level, name=levels.name_of(level), count=found[level])
            for level in sorted(found)
        ],
        total_writers=sum(found.values()),
    )


class _Writer(NamedTuple):
    """랭킹을 매기는 데 쓰는 한 사람 분량 (점수·단계는 levels.py가 계산한 그대로)"""

    author_id: int
    # 남에게 보이는 수 — 화면에 적고 줄도 이것으로 세움 (작가 화면의 숫자와 같음)
    sentence_count: int
    received_up_count: int
    # 점수·단계는 지운 것까지 센 범위에서 나옴 (지워도 안 내려가야 하므로, D-100)
    score: int
    level: int


def top_authors(db: Session) -> TopAuthors:
    """홈의 작가 랭킹 — 레벨·받은 추천·쓴 문장 세 기준으로 각각 Top 5 (F-15)

    **두 범위를 함께 센다** (PM 결정 2026-11-23)
    - 점수·단계: 지운 것·접힌 것까지 (score_where) → 지워도 단계가 안 내려감 (D-100)
    - 화면에 적는 문장 수·추천 수: 남에게 보이는 것만 (visible_where) → 작가 화면·프로필 창의
      숫자와 글자 그대로 같음. 한 사람의 숫자가 화면마다 다르면 둘 중 하나는 거짓말이 되므로

    정렬만 파이썬에서 함 (작가는 백 명 단위라 메모리에서 줄 세우는 편이 더 묻는 것보다 싸다).
    닉네임은 Top에 오른 사람(많아도 15명)만 한 번 더 물음 → 작가가 몇 명이든 질의는 다섯 번
    """
    written = _per_author(db, _WRITTEN, *WRITER)
    received = _per_author(db, _RECEIVED, *WRITER)
    shown_written = _per_author(db, _WRITTEN, *WRITER, span=visible_where())
    shown_received = _per_author(db, _RECEIVED, *WRITER, span=visible_where())

    people: list[_Writer] = []
    # 문장이 하나도 없는 사람은 written에 애초에 없음 = 0단계
    # (닉네임이 없는 사람·탈퇴한 사람도 _per_author가 건 WRITER 조건에서 이미 빠졌음)
    for author_id, sentence_count in written.items():
        points = levels.score(sentence_count, received.get(author_id, 0))
        level = levels.level_of(points)
        if level >= 1:
            # 쓴 것이 전부 가려진 사람은 보이는 수가 0 — 단계는 있으므로 레벨 칸에는 남는다
            people.append(
                _Writer(
                    author_id,
                    shown_written.get(author_id, 0),
                    shown_received.get(author_id, 0),
                    points,
                    level,
                )
            )

    columns = {
        "by_level": _ranked(people, lambda writer: writer.score),
        "by_ups": _ranked(people, lambda writer: writer.received_up_count),
        "by_sentences": _ranked(people, lambda writer: writer.sentence_count),
    }
    names = _nicknames(db, {writer.author_id for top in columns.values() for writer in top})
    return TopAuthors(
        **{
            column: [_to_top(writer, names[writer.author_id]) for writer in top]
            for column, top in columns.items()
        }
    )


def _ranked(people: list[_Writer], measure: Callable[[_Writer], int]) -> list[_Writer]:
    """그 칸의 기준으로 높은 순 Top 5

    같은 수인 사람끼리는 점수 → 문장 수 → 사람 번호까지 내려가며 순서를 가른다.
    사람 번호는 겹치지 않으므로 여기까지 오면 순서가 하나로 정해진다 →
    이렇게 끝까지 가르지 않으면 똑같은 요청에도 목록이 매번 뒤바뀌어 보인다
    (SQL은 정렬을 말하지 않은 줄의 순서를 보장하지 않고, 파이썬 사전 순서도 기댈 것이 아니므로)
    """
    return sorted(
        people,
        key=lambda writer: (
            -measure(writer),
            -writer.score,
            -writer.sentence_count,
            writer.author_id,
        ),
    )[:TOP_LIMIT]


def _nicknames(db: Session, author_ids: set[int]) -> dict[int, str]:
    """Top에 오른 사람들의 닉네임 (한 번에 — 세 칸을 합쳐도 15명을 넘지 않음)"""
    if not author_ids:
        # 아직 쓴 사람이 없으면 DB를 한 번 덜 건드림
        return {}
    rows = db.execute(select(User.id, User.nickname).where(User.id.in_(author_ids))).all()
    return dict(rows)


def _to_top(writer: _Writer, nickname: str) -> TopAuthor:
    return TopAuthor(
        nickname=nickname,
        score=writer.score,
        level=writer.level,
        # 1단계부터만 올라오므로 이름이 None일 수 없음
        level_name=levels.name_of(writer.level) or "",
        level_label=levels.label_of(writer.level),
        sentence_count=writer.sentence_count,
        received_up_count=writer.received_up_count,
    )


def levels_of(db: Session, author_ids: Iterable[int]) -> dict[int, dict]:
    """여러 사람의 레벨을 한 번에 — levels.standing()이 주는 묶음을 사람 번호별로 (D-100)

    소통 공간의 글·댓글 옆에 작성자 레벨을 붙일 때 씀. 한 줄씩 물으면 글 수만큼 쿼리가 늘어나므로
    distribution()과 똑같이 두 번으로 묶는다. 세는 범위도 같은 score_where()라서
    여기서 보이는 레벨은 /api/me/summary·/api/users/{nickname}이 말하는 레벨과 늘 같다.

    탈퇴한 사람은 빼지 않음 — 탈퇴해도 그때 쓴 글이 사라지지는 않으므로 (D-95).
    그래서 WRITER 조건을 쓰지 않는다 (분포는 "지금 있는 작가"를 세는 것이라 거기서만 씀)
    """
    wanted = set(author_ids)
    if not wanted:
        # 물어볼 사람이 없으면 DB를 건드리지 않음 (글이 하나도 없는 목록)
        return {}

    mine = Sentence.author_id.in_(wanted)
    written = _per_author(db, _WRITTEN, mine)
    received = _per_author(db, _RECEIVED, mine)
    # 세는 범위 안에 문장이 하나도 없는 사람은 written에 없음 → 0단계(레벨 없음)
    return {
        author_id: levels.standing(written.get(author_id, 0), received.get(author_id, 0))
        for author_id in wanted
    }


def _per_author(db: Session, query: Select, *conditions, span=None) -> dict[int, int]:
    """작가별 수를 한 번에

    span을 주지 않으면 점수를 세는 범위(score_where) — 분포·레벨이 쓰는 기본값.
    랭킹의 "보이는 수" 칸만 visible_where를 넘겨 같은 집계를 한 번 더 돈다
    """
    rows = db.execute(
        query.join(Story, Sentence.story_id == Story.id)
        .join(User, User.id == Sentence.author_id)
        .where(*(span if span is not None else score_where()), *conditions)
        .group_by(Sentence.author_id)
    ).all()
    return dict(rows)

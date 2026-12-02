"""가지(branch)가 무엇인지 정하는 길 — 첫 문장부터 어떤 문장까지 (D-105·D-107)

이야기(스토리)는 갈라지므로 "가지 하나"는 **끝 문장 하나**가 정한다: 그 문장에서 부모를 따라
첫 문장까지 올라간 길. 읽기 화면(get_path)·가지 끝 알림·펴내기 명단·도서관 목록이 모두
이 길을 봐야 하므로, 길을 구하는 질의는 **여기 한 곳에만** 둔다 (서로 다른 길을 보면
"그 가지의 작가"와 "그 책의 문장"이 어긋난다).

모델만 바라보는 아래쪽 부품이다 → 문장·알림·펴내기 서비스가 모두 가져다 쓸 수 있다
(서로를 불러 쓰는 고리가 생기지 않도록)
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.models import Sentence

_up = aliased(Sentence)


@dataclass(frozen=True)
class BranchStats:
    """가지 하나에 들어 있는 수 (도서관 목록 카드와 펴내기 투표가 함께 씀)"""

    sentences: int
    authors: int
    # 펴내기 전에 지워져 "삭제된 문장" 자리만 남은 문장 수 (D-107)
    # 책에서는 빈 자리로 남고 아무것도 채워지지 않는다 → 투표 전에 알려 줘야 하는 수
    deleted: int


EMPTY = BranchStats(sentences=0, authors=0, deleted=0)


def _path_cte(sentence_id: int):
    """이 문장에서 시작해 부모를 따라 첫 문장까지 올라가는 재귀 CTE"""
    path = (
        select(Sentence.id, Sentence.parent_id)
        .where(Sentence.id == sentence_id)
        .cte("path", recursive=True)
    )
    return path.union_all(
        select(Sentence.id, Sentence.parent_id).join(path, Sentence.id == path.c.parent_id)
    )


def path_ids(sentence_id: int):
    """그 가지에 든 문장 번호들 — 다른 질의에 그대로 끼워 넣는 조각 (IN · UPDATE … WHERE)"""
    return select(_path_cte(sentence_id).c.id)


def stats(db: Session, ending_ids: Sequence[int]) -> dict[int, BranchStats]:
    """여러 가지의 문장 수·작가 수·삭제된 문장 수를 **질의 한 번으로** (D-107)

    도서관 목록은 책마다 가지를 거슬러 올라가야 한다 → 책 하나에 질의 하나면 책이 늘수록
    질의가 늘어난다. 그래서 끝 문장 여럿을 한꺼번에 씨앗으로 넣고, 올라온 줄마다
    "어느 가지에서 왔는지"(ending_id)를 달고 다니게 해 묶어서 센다.

    숨김(removed) 문장은 없는 문장이라 세지 않는다 (앱의 다른 모든 셈과 같은 기준)
    """
    if not ending_ids:
        # 책이 한 권도 없는 쪽에서는 질의도 보내지 않는다
        return {}

    seed = select(
        Sentence.id.label("ending_id"),
        Sentence.parent_id.label("parent_id"),
        Sentence.author_id.label("author_id"),
        Sentence.status.label("status"),
    ).where(Sentence.id.in_(ending_ids))
    paths = seed.cte("branch_paths", recursive=True)
    paths = paths.union_all(
        select(paths.c.ending_id, _up.parent_id, _up.author_id, _up.status)
        .select_from(paths)
        .join(_up, _up.id == paths.c.parent_id)
    )

    alive = paths.c.status != "removed"
    rows = db.execute(
        select(
            paths.c.ending_id,
            func.count().filter(alive),
            func.count(func.distinct(paths.c.author_id)).filter(alive),
            func.count().filter(paths.c.status == "deleted"),
        ).group_by(paths.c.ending_id)
    ).all()
    return {
        ending_id: BranchStats(sentences=total, authors=authors, deleted=deleted)
        for ending_id, total, authors, deleted in rows
    }


def one_stats(db: Session, ending_id: int) -> BranchStats:
    """가지 하나 (위와 같은 질의 — 세는 기준이 둘로 갈라지지 않게)"""
    return stats(db, [ending_id]).get(ending_id, EMPTY)

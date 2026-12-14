"""끼워넣기 — 지워진 문장 자리를 다른 작가의 문장으로 채우기 (D-07·D-23 → 세부는 D-108)

자리가 생기는 곳은 **뒤에 이어진 문장이 있어서 "삭제된 문장" 표시만 남은 자리**(`deleted`)뿐이다.
거기에 후보를 모아 투표하고, 기간(7일)이 끝나면 1등이 그 자리에 들어간다.

- **여는 버튼이 없다** — 첫 후보를 내는 순간 모집이 열린다 → "후보 0개인 모집"은 존재하지 않는다
- 투표할 수 있는 사람 = **로그인한 누구나** (명단을 미리 깔 수 없는 까닭, models/fill.py 참고)
- 성립 = **표를 가장 많이 받은 후보가 하나뿐일 때만**. 0표거나 1등이 여럿이면 빈자리로 남고
  곧바로 다시 모집할 수 있다 (열린 모집만 하나로 막히므로)
- 신고로 접힌(`folded`) 자리는 **열지 않는다** — 열면 신고가 자리를 빼앗는 수단이 된다 (D-82와 같은 결)
- 펴낸 책에 담긴 빈자리(`locked_at`)는 **영영 빈자리**다 — 채우면 도서관의 책이 바뀐다 (D-107)

**시계로 도는 일꾼이 없다.** 기간이 지난 모집은 **누군가 그 가지를 읽을 때** 그 요청 안에서
결정된다 (펴내기 books._settle_if_due와 같은 방식). 읽기 화면(#6)이 그 자리이므로,
빈자리가 있는 가지를 누가 열면 그때 결정이 일어난다.

**줄 잠그는 순서는 늘 빈자리 → 모집**이다. 두 곳에서 순서가 엇갈리면 서로를 기다리다 막힌다
(mutator는 빈자리를 먼저 잠그고, 결정도 빈자리를 먼저 잠근다)
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.errors import api_error
from app.models import (
    FillCandidate,
    FillRound,
    FillVote,
    ForumPost,
    Sentence,
    User,
)
from app.schemas.fill import FillCandidateOut, FillOut, FillRoundOut
from app.schemas.sentence import FillSummary
from app.services import levels, notifications
from app.timeutil import KST

# 모집이 열려 있는 기간 (D-108 — 펴내기와 같은 7일, 설명·상수·조문이 한 벌로 가게)
FILL_DAYS = timedelta(days=7)

# 결과 글에 적는 낙선 후보 수의 한도 (글은 5000자까지라 100개가 오면 넘친다)
POST_CANDIDATE_LIMIT = 20

_root = aliased(Sentence)


# ── 읽기 ──


def read(db: Session, sentence_id: int, user_id: int | None = None) -> FillOut:
    """빈자리 하나의 상태 (#57)

    기간이 지난 모집은 **이 요청 안에서** 결정한다. 성립하면 그 순간 옛 줄이 사라지므로
    이 주소는 404가 된다 — 화면은 그 404를 보고 가지를 다시 받으면 된다
    """
    _settle_if_due(db, _latest_round(db, sentence_id))
    slot = _hole(db, sentence_id)
    found = _latest_round(db, sentence_id)
    return FillOut(
        sentence_id=slot.id,
        story_id=slot.story_id,
        depth=slot.depth,
        fillable=slot.locked_at is None,
        locked=slot.locked_at is not None,
        round=_to_round_out(db, found, user_id) if found is not None else None,
    )


def settle_due(db: Session, hole_ids: list[int]) -> bool:
    """이 가지의 빈자리 가운데 기간이 지난 모집을 결정한다 → 가지 모양이 바뀌었는지 알려 줌 (D-108)

    읽기 화면(#6)이 부른다. 빈자리가 없는 가지에서는 **질의도 나가지 않는다** →
    보통 이야기를 읽을 때 질의 수는 예전과 같다.

    돌려주는 값이 True면 자리가 채워져 **가지의 문장 번호가 달라졌다**는 뜻이다
    (옛 줄은 사라지고 새 문장이 그 자리에 들어가므로) → 부르는 쪽은 가지를 다시 읽어야 한다
    """
    if not hole_ids:
        return False
    due = db.scalars(
        select(FillRound).where(
            FillRound.sentence_id.in_(hole_ids),
            FillRound.outcome == "open",
            FillRound.closes_at <= datetime.now(UTC),
        )
    ).all()
    # 하나라도 성립하면 True지만 **먼저 전부 결정한다** — any()로 바로 돌려주면 뒤의 모집이
    # 열린 채 남는다 (한 가지에 빈자리가 둘 이상일 수 있다)
    decided = [_settle_if_due(db, found).outcome for found in due]
    return "filled" in decided


def summaries(db: Session, hole_ids: list[int]) -> list[FillSummary]:
    """읽기 화면(#6)의 빈자리 줄들 (D-108)

    빈자리마다 "채울 수 있는지 · 후보가 몇 개인지 · 언제 닫히는지"만. 자세한 것은 겹침창이
    #57로 따로 받는다 → 읽기 화면은 가지에 빈자리가 몇 개든 **질의 하나**만 더 쓴다
    """
    if not hole_ids:
        return []
    rows = db.execute(
        select(
            FillRound.sentence_id,
            FillRound.closes_at,
            func.count(FillCandidate.id),
        )
        .outerjoin(FillCandidate, FillCandidate.round_id == FillRound.id)
        .where(FillRound.sentence_id.in_(hole_ids), FillRound.outcome == "open")
        .group_by(FillRound.sentence_id, FillRound.closes_at)
    ).all()
    open_rounds = {row[0]: (row[1], row[2]) for row in rows}
    # 잠긴 자리(펴낸 책 안)는 채울 수 없다 → 한 번에 물어 둔다
    locked = set(
        db.scalars(
            select(Sentence.id).where(Sentence.id.in_(hole_ids), Sentence.locked_at.is_not(None))
        ).all()
    )
    return [
        FillSummary(
            sentence_id=hole_id,
            fillable=hole_id not in locked,
            candidate_count=open_rounds.get(hole_id, (None, 0))[1],
            closes_at=open_rounds.get(hole_id, (None, 0))[0],
        )
        for hole_id in hole_ids
    ]


# ── 후보 ──


def add_candidate(db: Session, user: User, sentence_id: int, content: str) -> FillOut:
    """후보 내기 (#58) — 첫 후보면 모집이 열린다 (D-108)

    하루 문장 제한에는 **세지 않는다** (D-108 8-나): 후보는 아직 문장이 아니고, 한 자리에
    한 사람 하나로만 막는다 (그 규칙은 DB가 지킨다 → 거의 동시에 두 번 눌려도 하나만 남는다)
    """
    # 기간이 지난 옛 모집이 남아 있으면 **먼저** 결정한다. 결정은 스스로 저장(commit)하므로
    # 자리를 잠그기 전에 해야 한다 (잠근 뒤에 하면 잠금이 풀려 버린다 — 펴내기 propose와 같은 순서)
    _settle_if_due(db, _latest_round(db, sentence_id))

    slot = _hole(db, sentence_id, lock=True)
    _require_fillable(slot)
    found = _latest_round(db, sentence_id)
    if found is None or found.outcome != "open":
        # 여는 버튼이 없다 — 첫 후보가 창을 연다 (그래서 후보 0개인 모집이 생길 수 없다)
        found = FillRound(sentence_id=slot.id, closes_at=datetime.now(UTC) + FILL_DAYS)
        db.add(found)
        db.flush()
        _notify_opened(db, user, slot)
    elif db.scalar(
        select(FillCandidate.id).where(
            FillCandidate.round_id == found.id, FillCandidate.author_id == user.id
        )
    ):
        raise api_error(
            409,
            "ALREADY_CANDIDATE",
            "이 자리에는 이미 후보를 냈어요. 거두고 다시 낼 수 있어요",
        )

    db.add(FillCandidate(round_id=found.id, author_id=user.id, content=content))
    db.commit()
    return read(db, sentence_id, user_id=user.id)


def withdraw_candidate(db: Session, user: User, sentence_id: int, candidate_id: int) -> FillOut:
    """내 후보 거두기 (#59) — 모집 중에만 (D-108)

    마지막 후보가 거둬지면 **모집 줄까지 지운다**: 후보 0개인 모집은 없다는 규칙을 지키기 위해서다.
    대가는 기간이 다시 7일부터 시작되는 것 — 혼자 낸 후보를 거두고 다시 내면 창이 새로 열린다
    (새 모집이니 그래야 맞고, 자리를 혼자 오래 잡아 둘 수는 없다: 후보가 없는 동안은 아무 자리도 아니다)
    """
    _settle_if_due(db, _latest_round(db, sentence_id))

    slot = _hole(db, sentence_id, lock=True)
    found = _open_round(db, slot.id)
    candidate = db.get(FillCandidate, candidate_id)
    if candidate is None or candidate.round_id != found.id:
        raise api_error(404, "CANDIDATE_NOT_FOUND", "없는 후보예요")
    if candidate.author_id != user.id:
        raise api_error(403, "NOT_MY_CANDIDATE", "내가 낸 후보만 거둘 수 있어요")

    # 그 후보에 모인 표도 함께 사라진다 (가리키던 줄이 없어지므로)
    db.execute(delete(FillVote).where(FillVote.candidate_id == candidate.id))
    db.delete(candidate)
    db.flush()
    left = db.scalar(
        select(func.count()).select_from(FillCandidate).where(FillCandidate.round_id == found.id)
    )
    if left == 0:
        db.delete(found)
    db.commit()
    return read(db, sentence_id, user_id=user.id)


# ── 표 ──


def set_vote(db: Session, user: User, sentence_id: int, candidate_id: int) -> FillOut:
    """표 주기·옮기기 (#60) — 한 사람 한 표, 모집 중에는 몇 번이고 옮길 수 있다 (D-108)

    **자기 후보에는 표를 줄 수 없다** (D-52 "자기 문장에는 투표할 수 없다"와 같은 결).
    이것은 D-108에 없던 판단이다 — 허용하면 혼자 자기에게 한 표를 주고 다른 표가 없어도
    1등이 하나뿐이라 그 자리를 가져간다. "애매하면 비워 둔다"는 D-108의 방향과 어긋나므로 막았다
    (PM이 뒤집으려면 이 검사 한 줄만 지우면 된다)
    """
    _settle_if_due(db, _latest_round(db, sentence_id))

    slot = _hole(db, sentence_id, lock=True)
    found = _open_round(db, slot.id)
    candidate = db.get(FillCandidate, candidate_id)
    if candidate is None or candidate.round_id != found.id:
        raise api_error(404, "CANDIDATE_NOT_FOUND", "없는 후보예요")
    if candidate.author_id == user.id:
        raise api_error(403, "SELF_FILL_VOTE", "자기 후보에는 표를 줄 수 없어요")

    # 같은 요청이 거의 동시에 두 번 와도 중복으로 터지지 않게 DB가 한 번에 처리 (문장 투표와 같은 방식)
    db.execute(
        insert(FillVote)
        .values(round_id=found.id, user_id=user.id, candidate_id=candidate.id)
        .on_conflict_do_update(
            index_elements=[FillVote.round_id, FillVote.user_id],
            set_={"candidate_id": candidate.id},
        )
    )
    db.commit()
    return read(db, sentence_id, user_id=user.id)


def clear_vote(db: Session, user: User, sentence_id: int) -> FillOut:
    """내 표 거두기 (#61) — 안 눌렀어도 그냥 성공 (문장 투표와 같은 방식)"""
    _settle_if_due(db, _latest_round(db, sentence_id))

    slot = _hole(db, sentence_id, lock=True)
    found = _open_round(db, slot.id)
    db.execute(delete(FillVote).where(FillVote.round_id == found.id, FillVote.user_id == user.id))
    db.commit()
    return read(db, sentence_id, user_id=user.id)


# ── 결정 ──


def _settle_if_due(db: Session, found: FillRound | None) -> FillRound | None:
    """기간이 지난 모집을 **읽는 그 요청 안에서** 결정한다 (D-108)

    성립 셈: **표를 가장 많이 받은 후보가 하나뿐일 때만** 그 자리에 들어간다.
    - 아무도 표를 못 받았으면(모두 0표) 아무것도 안 들어간다
    - 1등이 여럿이면 가릴 수 없으므로 안 들어간다 (후보 2개에 각 1표 → 빈자리로 남음)
    - 그 사이 그 가지가 도서관에 펴내어졌으면(`locked_at`) 역시 안 들어간다 — 책이 바뀌므로
    """
    if found is None or found.outcome != "open" or found.closes_at > datetime.now(UTC):
        return found

    # 늘 빈자리 → 모집 순서로 잠근다 (이 파일 맨 위 설명 참고)
    slot = db.scalar(select(Sentence).where(Sentence.id == found.sentence_id).with_for_update())
    locked = db.scalar(select(FillRound).where(FillRound.id == found.id).with_for_update())
    if locked.outcome != "open":
        # 같은 순간에 두 사람이 읽었다 — 먼저 온 쪽이 이미 결정했다
        return locked

    # 자리를 넘겨받을 사람들을 **채우기 전에** 모아 둔다 (채우면 자식이 새 문장으로 옮겨 가므로)
    interested = _interested(db, slot)
    winner = _winner(db, locked.id)
    blocked = slot.status != "deleted" or slot.locked_at is not None
    if winner is None or blocked:
        locked.outcome = "empty"
    else:
        locked.outcome = "filled"
        locked.winner_id = winner.id
    locked.decided_at = datetime.now(UTC)

    new_id = _fill(db, slot, winner) if locked.outcome == "filled" else None
    _announce(db, locked, slot, winner, new_id, blocked, interested)
    db.commit()
    return locked


def _winner(db: Session, round_id: int) -> FillCandidate | None:
    """표를 가장 많이 받은 후보 — **하나뿐일 때만** (0표거나 1등이 여럿이면 None)"""
    votes = func.count(FillVote.user_id)
    rows = db.execute(
        select(FillCandidate, votes)
        .outerjoin(FillVote, FillVote.candidate_id == FillCandidate.id)
        .where(FillCandidate.round_id == round_id)
        .group_by(FillCandidate.id)
        .order_by(votes.desc(), FillCandidate.id)
    ).all()
    if not rows or rows[0][1] == 0:
        return None
    if len(rows) > 1 and rows[1][1] == rows[0][1]:
        return None
    return rows[0][0]


def _fill(db: Session, slot: Sentence, winner: FillCandidate) -> int:
    """당선된 후보를 그 자리의 문장으로 만든다 (D-108)

    **깊이와 뒷문장 번호는 바뀌지 않는다**: 새 문장이 빈자리와 똑같은 자리(같은 부모·같은 깊이)에
    들어가고, 빈자리에 매달려 있던 문장들의 부모만 새 문장으로 옮긴다 →
    이미 공유된 `/s/번호` 링크도 그대로 열린다 (옛 빈자리를 직접 가리킨 링크만 404가 된다)

    옛 줄은 `removed`가 된다 (D-108 6-다, PM이 점수 내려감을 받아들이고 고른 길) →
    그 문장은 점수·작가 수·내 문장 목록에서 빠진다 (D-100의 `removed` 예외 세 번째 경우)
    """
    added = Sentence(
        story_id=slot.story_id,
        parent_id=slot.parent_id,
        author_id=winner.author_id,
        content=winner.content,
        depth=slot.depth,
    )
    db.add(added)
    # 번호가 정해져야 자식들이 새 부모를 가리킬 수 있어 먼저 흘려보냄
    db.flush()
    db.execute(update(Sentence).where(Sentence.parent_id == slot.id).values(parent_id=added.id))
    slot.status = "removed"
    # 문장 하나는 10점 → 이 문장으로 단계가 올랐으면 함께 알림 (이어 쓰기와 같은 방식, D-104)
    notifications.check_level_up(db, winner.author_id, levels.SENTENCE_POINTS)
    return added.id


def _interested(db: Session, slot: Sentence) -> set[int]:
    """그 빈자리에 **맞닿은** 사람들 (D-108에 없던 판단 — 아래 까닭)

    = 그 자리를 지운 작가 + 빈자리 **바로 아래** 문장을 쓴 작가들.
    - 지운 작가: 자리가 채워지면 그 줄이 `removed`가 되어 **점수가 내려간다** → 빼놓을 수 없다
    - 바로 아래 작가: 자기 문장 바로 위의 "삭제된 문장"이 글로 바뀐다 → 자기 글의 앞말이 달라진다

    가지 전체에 알리지 않는 까닭: 끼워넣기는 가지 하나의 운명(펴내기)이 아니라 **자리 하나**의
    일이고, 투표는 "로그인한 누구나"라 명단에게 투표권을 통지하는 알림이 아니다
    """
    kids = db.scalars(
        select(Sentence.author_id)
        .where(Sentence.parent_id == slot.id, Sentence.status != "removed")
        .distinct()
    ).all()
    return {slot.author_id, *kids}


def _notify_opened(db: Session, user: User, slot: Sentence) -> None:
    """ "이 빈자리에 끼워넣기 모집이 열렸어요" (D-108)

    **그 일을 한 사람을 담지 않는다.** 모집을 여는 버튼이 없으니 여는 사람 = 첫 후보를 낸 사람인데,
    이름을 담으면 "그 사람이 후보를 냈다"가 드러난다 — 후보 이름은 어디에도 담지 않는다
    (schemas/fill.py 맨 위). 그래서 notify의 actor 걸러내기를 쓸 수 없고, 자기 일은 여기서 건너뛴다.
    가리키는 것은 **빈자리 그 줄**이다: 그 번호로 가지를 열면 모집 창이 그 자리에 있다
    """
    for user_id in _interested(db, slot):
        if user_id == user.id:
            continue
        notifications.notify(
            db,
            user_id,
            "fill_opened",
            story_id=slot.story_id,
            sentence_id=slot.id,
        )


def _announce(
    db: Session,
    found: FillRound,
    slot: Sentence,
    winner: FillCandidate | None,
    new_id: int | None,
    blocked: bool,
    interested: set[int],
) -> None:
    """결과를 소통 공간에 글로 남기고, 맞닿은 사람과 후보들에게 알린다 (D-108)

    성립·실패 **둘 다** 글을 남긴다 — 기록이므로. 글쓴이는 관리자 봇이고 아무도 지울 수 없다
    (글 삭제는 작성자 본인만인데 봇으로는 로그인할 수 없다)
    """
    post_id = _bot_post(db, found, slot, winner, new_id, blocked)
    authors = set(
        db.scalars(select(FillCandidate.author_id).where(FillCandidate.round_id == found.id)).all()
    )
    for user_id in interested | authors:
        # 그 일을 한 사람을 담지 않는 까닭: 아무도 누르지 않았다 — 기간이 끝나서 결정된 것이다
        # (읽다가 결정을 몰고 온 사람은 아무 일도 하지 않았다 — 펴내기 book_published와 같다)
        notifications.notify(
            db,
            user_id,
            "fill_decided",
            story_id=slot.story_id,
            post_id=post_id,
        )


def _bot_post(
    db: Session,
    found: FillRound,
    slot: Sentence,
    winner: FillCandidate | None,
    new_id: int | None,
    blocked: bool,
) -> int:
    """관리자 봇이 쓰는 결과 글 한 개 (D-108)

    `quoted_sentence_id`를 그대로 쓴다 → "해당 문장으로 이동"은 새로 만들 것이 없다 (D-102의
    인용이 이미 `/s/번호` 링크로 그려진다). 성립했으면 **들어간 문장**을, 실패했으면
    **빈자리 바로 앞 문장**을 인용한다 (빈자리 자체는 지워진 줄이라 인용이 그려지지 않는다)

    글쓰기 문(forum.create_post)을 지나지 않는 까닭: 하루 제한·로그인 검사가 봇에게는 뜻이 없고,
    이 글은 사람이 쓰는 글이 아니라 **기록**이다
    """
    nth = slot.depth + 1
    rows = db.execute(
        select(FillCandidate.id, FillCandidate.content, func.count(FillVote.user_id))
        .outerjoin(FillVote, FillVote.candidate_id == FillCandidate.id)
        .where(FillCandidate.round_id == found.id)
        .group_by(FillCandidate.id)
        .order_by(func.count(FillVote.user_id).desc(), FillCandidate.id)
    ).all()
    total_votes = sum(row[2] for row in rows)

    if winner is not None:
        title = f"끼워넣기 — {nth}번째 문장 자리가 채워졌어요"
        head = (
            f"비어 있던 {nth}번째 문장 자리에 아래 문장이 들어갔어요.\n\n"
            f"　“{winner.content}”\n\n"
            f"받은 표: {_votes_of(rows, winner.id)}표 (전체 {total_votes}표)"
        )
        tail = "위에 인용된 문장을 누르면 그 자리로 갈 수 있어요."
    else:
        title = f"끼워넣기 — {nth}번째 문장 자리는 빈자리로 남았어요"
        head = (
            f"{nth}번째 문장 자리는 아무 문장도 들어가지 않고 빈자리로 남았어요.\n"
            f"{_why_empty(rows, blocked)}"
        )
        tail = (
            "이 자리는 다시 모집할 수 있어요. 위에 인용된 문장 **다음**이 그 자리예요."
            if not blocked
            else "이 자리는 이제 채울 수 없어요."
        )

    body = "\n\n".join(
        [
            head,
            f"모집: {_kst(found.created_at)} ~ {_kst(found.closes_at)} · 후보 {len(rows)}개",
            _candidate_list(rows, winner),
            tail,
        ]
    )
    post = ForumPost(
        story_id=slot.story_id,
        author_id=_bot_id(db),
        title=title[:100],
        body=body[:5000],
        # 성립: 들어간 문장 / 실패: 빈자리 바로 앞 문장 (그 자리로 가는 길)
        quoted_sentence_id=new_id if new_id is not None else slot.parent_id,
    )
    db.add(post)
    db.flush()
    return post.id


def _candidate_list(rows: list, winner: FillCandidate | None) -> str:
    """결과 글에 적는 후보 목록 — **낸 사람 이름은 적지 않는다** (D-108, PM 결정)

    이 글은 아무도 지울 수 없다 → 떨어진 후보에 이름이 영구히 박히고 본인이 그것을 고른 적이 없다.
    (당선된 글은 문장이 되면서 작가 이름이 붙으므로, 이름이 드러나는 자리는 거기 한 곳뿐이다)
    """
    others = [row for row in rows if winner is None or row[0] != winner.id]
    if not others:
        return "다른 후보는 없었어요."
    shown = others[:POST_CANDIDATE_LIMIT]
    lines = [f"- “{content}” — {votes}표" for _, content, votes in shown]
    if len(others) > len(shown):
        lines.append(f"- … 그 밖에 {len(others) - len(shown)}개")
    head = "뽑히지 않은 후보" if winner is not None else "후보"
    return f"{head} (낸 사람 이름은 적지 않아요)\n" + "\n".join(lines)


def _why_empty(rows: list, blocked: bool) -> str:
    if blocked:
        return "그 사이 이 갈래가 도서관에 펴내어져 자리가 잠겼어요."
    if not rows or all(row[2] == 0 for row in rows):
        return "표를 받은 후보가 없었어요."
    return "가장 많은 표를 받은 후보가 둘 이상이어서 가릴 수 없었어요."


def _votes_of(rows: list, candidate_id: int) -> int:
    return next((votes for cid, _, votes in rows if cid == candidate_id), 0)


def _kst(when: datetime) -> str:
    """한국 시간으로 적음 (앱에서 시각을 말하는 기준은 모두 KST, docs 05)"""
    return f"{when.astimezone(KST):%Y-%m-%d %H:%M}"


def _bot_id(db: Session) -> int:
    """관리자 봇 계정 번호 (D-108)

    마이그레이션이 만들어 두는 한 줄이다 (`provider='system'`) → 없으면 배포가 잘못된 것이므로
    조용히 넘기지 않는다. 조용히 넘기면 결과 글이 안 남고도 결정이 끝나 버린다
    """
    found = db.scalar(
        select(User.id).where(User.provider == "system", User.provider_user_id == "bot")
    )
    if found is None:
        raise RuntimeError("관리자 봇 계정이 없습니다 (마이그레이션 8f36c153d82d를 확인하세요)")
    return found


# ── 조각 ──


def _hole(db: Session, sentence_id: int, lock: bool = False) -> Sentence:
    """빈자리 한 줄 (없거나 숨김이면 404 / 빈자리가 아니면 404)

    이야기째 숨겨졌으면(첫 문장이 `removed`) 그 안의 자리도 없는 것으로 본다 (D-82).
    `lock=True`면 줄을 잠그고 읽는다 → 후보·표·결정이 서로 끼어들지 못한다
    """
    stmt = (
        select(Sentence)
        .join(_root, and_(_root.story_id == Sentence.story_id, _root.parent_id.is_(None)))
        .where(Sentence.id == sentence_id, _root.status != "removed")
    )
    # 조인한 질의에는 잠글 줄을 짚어 줘야 한다 (첫 문장까지 잠그지 않도록)
    slot = db.scalar(stmt.with_for_update(of=Sentence) if lock else stmt)
    if slot is None or slot.status != "deleted":
        # "빈자리가 아니다"와 "없는 문장이다"를 가르지 않는다 — 둘 다 채울 수 없는 자리다
        raise api_error(404, "FILL_NOT_FOUND", "끼워넣을 수 있는 빈자리가 아니에요")
    return slot


def _require_fillable(slot: Sentence) -> None:
    """펴낸 책에 담긴 빈자리는 영영 빈자리다 (D-107·D-108)"""
    if slot.locked_at is not None:
        raise api_error(
            409,
            "FILL_LOCKED",
            "도서관에 펴낸 책의 빈자리예요. 책이 바뀌지 않도록 채울 수 없어요",
        )


def _latest_round(db: Session, sentence_id: int) -> FillRound | None:
    """그 자리의 가장 최근 모집 (없으면 None)

    실패한 자리는 곧바로 다시 모집할 수 있어 모집이 여러 건일 수 있다 → 화면이 보는 것은
    늘 가장 최근 한 건이다 (열린 모집이 있으면 그것이 가장 최근 것이다)
    """
    return db.scalar(
        select(FillRound)
        .where(FillRound.sentence_id == sentence_id)
        .order_by(FillRound.id.desc())
        .limit(1)
    )


def _open_round(db: Session, sentence_id: int) -> FillRound:
    """열려 있는 모집 (없거나 끝났으면 409)"""
    found = _latest_round(db, sentence_id)
    if found is None or found.outcome != "open":
        raise api_error(409, "FILL_NOT_OPEN", "지금 모집 중인 자리가 아니에요")
    return found


def _to_round_out(db: Session, found: FillRound, user_id: int | None = None) -> FillRoundOut:
    """모집 한 건을 화면 모양으로 — 질의 하나 (후보와 표를 함께 셈)"""
    votes = func.count(FillVote.user_id)
    rows = db.execute(
        select(FillCandidate.id, FillCandidate.content, FillCandidate.author_id, votes)
        .outerjoin(FillVote, FillVote.candidate_id == FillCandidate.id)
        .where(FillCandidate.round_id == found.id)
        .group_by(FillCandidate.id)
        # 표가 많은 순 → 같으면 먼저 낸 순 (SQL은 안 시킨 순서를 약속하지 않는다)
        .order_by(votes.desc(), FillCandidate.id)
    ).all()
    mine = db.scalar(
        select(FillVote.candidate_id).where(
            FillVote.round_id == found.id,
            FillVote.user_id == (user_id if user_id is not None else -1),
        )
    )
    return FillRoundOut(
        id=found.id,
        # 모집이 열린 때 = 줄이 생긴 때 (따로 적는 칸을 두지 않음)
        opened_at=found.created_at,
        closes_at=found.closes_at,
        outcome=found.outcome,
        decided_at=found.decided_at,
        candidates=[
            FillCandidateOut(id=cid, content=content, vote_count=count, mine=author_id == user_id)
            for cid, content, author_id, count in rows
        ],
        vote_count=sum(row[3] for row in rows),
        my_candidate_id=next((cid for cid, _, author_id, _ in rows if author_id == user_id), None),
        my_vote_candidate_id=mine,
        can_vote=user_id is not None and found.outcome == "open",
    )

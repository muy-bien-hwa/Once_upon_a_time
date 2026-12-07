"""펴내기 투표와 도서관 (D-107)

끝맺은 가지(D-105)는 완결된 소설이다 → 회원들이 투표해서 **도서관**에 책으로 들인다.
책이 된 가지는 잠긴다 (글자가 바뀌면 도서관의 책과 앱에서 읽는 이야기가 달라지므로).

**낱말 주의**: 이 일의 이름은 **펴내기**이고 들어가는 곳은 **도서관**이다.
약관 제20·21조의 **출판**은 전혀 다른 일 — 운영자가 종이책을 내는 것이고 30일 사전 고지·
거부권·수익 배분이 딸린다. 회원이 "출판 찬성"을 읽고 종이책 계약에 동의한 것으로 오해하면
안 되므로, 화면 문구·칸 이름·알림 어디에도 출판이라는 낱말을 쓰지 않는다.

- 제안할 수 있는 사람: 이야기를 시작한 작가 · 그 이야기의 관리자 (그 밖에는 아무도)
- 명단(투표할 수 있는 사람)은 **투표를 열 때** 정해지고 그 뒤로 바뀌지 않는다
- 창은 7일. 시계로 도는 일꾼이 없으므로 창이 지난 투표는 **누군가 읽을 때** 그 요청 안에서
  결정한다 (알림 청소 notifications.purge와 같은 방식)
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, func, insert, select, update
from sqlalchemy.orm import Session

from app.errors import api_error
from app.models import Book, BookBallot, BookProposal, Sentence, Story, User
from app.schemas.book import (
    BookListItem,
    BookListOut,
    BookOut,
    BookProposalListOut,
    BookProposalOut,
)
from app.schemas.sentence import StoryRef
from app.services import branches, managers, notifications, sentences, users

# 투표가 열려 있는 기간 (D-107)
VOTE_DAYS = timedelta(days=7)

# 이야기를 시작한 작가 이름 (탈퇴하면 닉네임이 비므로 대신 쓸 이름을 넣어 둠 — 이야기 목록과 같은 방식)
_creator = func.coalesce(User.nickname, users.WITHDRAWN)


def propose(db: Session, user: User, sentence_id: int) -> BookProposalOut:
    """이 가지를 도서관에 펴낼지 묻는 투표를 연다 (D-107)"""
    # 창이 지난 옛 투표가 남아 있으면 **먼저** 결정한다 → 그 결과(통과·부결)를 보고 판단하게 됨
    # (잠그기 전에 하는 까닭: 결정은 스스로 저장(commit)하므로 문장 잠금이 풀려 버린다)
    settled = _settle_if_due(db, _latest_proposal(db, sentence_id))

    # 판단하는 동안 누가 이어 쓰거나 지우지 못하게 문장을 잠그고 읽음 (그 둘과 같은 줄을 잠금)
    sentence = sentences.locked(db, sentence_id)
    story = db.get(Story, sentence.story_id)
    allowed = {story.creator_id} | managers.manager_ids(db, story.id)
    if user.id not in allowed:
        raise api_error(
            403,
            "PROPOSE_NOT_ALLOWED",
            "이야기를 시작한 작가와 관리자만 펴내기를 제안할 수 있어요",
        )
    if sentence.ended_at is None:
        # 끝맺지 않은 가지는 아직 자라는 중 → 완결된 소설이 아니다 (D-105)
        raise api_error(409, "BRANCH_NOT_ENDED", "끝맺은 가지만 펴낼 수 있어요")
    if settled is not None and settled.outcome == "open":
        raise api_error(409, "PROPOSAL_ALREADY_OPEN", "이 가지는 이미 펴내기 투표 중이에요")
    if _book_id_of(db, sentence_id) is not None:
        raise api_error(409, "ALREADY_PUBLISHED", "이미 도서관에 있는 가지예요")

    opened = BookProposal(
        sentence_id=sentence_id,
        proposer_id=user.id,
        closes_at=datetime.now(UTC) + VOTE_DAYS,
    )
    db.add(opened)
    # 번호가 정해져야 명단 줄과 알림이 이 투표를 가리킬 수 있어 먼저 흘려보냄
    db.flush()

    roster = _roster_ids(db, sentence_id, allowed)
    # 명단 사람 수만큼 줄을 미리 깔아 둔다 → 이 줄이 곧 "투표할 수 있는 사람"이고,
    # 표를 누르면 같은 줄이 채워진다 (명단이 나중에 바뀌어도 이 투표의 명단은 그대로, D-107)
    db.execute(
        insert(BookBallot),
        [{"proposal_id": opened.id, "user_id": voter_id} for voter_id in roster],
    )
    _notify_roster(db, opened, "book_vote_opened", story.id, actor_id=user.id)
    db.commit()
    return _to_proposal_out(db, opened, user_id=user.id)


def read_proposal(db: Session, sentence_id: int, user_id: int | None = None) -> BookProposalOut:
    """그 가지의 가장 최근 펴내기 투표 (D-107)

    가지는 부결된 뒤 다시 올릴 수 있으므로 투표가 여러 건일 수 있다 → 화면이 보는 것은
    늘 **가장 최근 한 건**이다 (열려 있는 투표가 있으면 그것이 가장 최근 것이다)
    """
    proposal = _latest_proposal(db, sentence_id)
    if proposal is None:
        raise api_error(404, "PROPOSAL_NOT_FOUND", "이 가지에는 펴내기 투표가 없어요")
    # 창이 지났으면 **지금 이 요청 안에서** 결정한다 (읽는 사람이 결정을 몰고 온다)
    return _to_proposal_out(db, _settle_if_due(db, proposal), user_id)


def cast_ballot(db: Session, user: User, sentence_id: int, approve: bool) -> BookProposalOut:
    """찬성·반대 누르기 (D-107)

    창이 닫히기 전에는 **몇 번이고 바꿀 수 있다**. 그렇게 둔 까닭: 이 투표의 뜻은
    "알고 찬성하기"다 — 가지를 읽어 보고 구멍(삭제된 문장) 수를 보고 마음이 바뀔 수 있고,
    창이 닫히기 전에는 아무것도 정해지지 않으므로 앞서 누른 표를 믿고 무언가 벌어진 일이 없다
    """
    proposal = _latest_proposal(db, sentence_id)
    if proposal is None:
        raise api_error(404, "PROPOSAL_NOT_FOUND", "이 가지에는 펴내기 투표가 없어요")
    proposal = _settle_if_due(db, proposal)
    if proposal.outcome != "open":
        raise api_error(409, "PROPOSAL_CLOSED", "이미 끝난 투표예요")

    ballot = db.get(BookBallot, {"proposal_id": proposal.id, "user_id": user.id})
    if ballot is None:
        # 명단에 없는 사람 — 옆 가지에만 문장을 쓴 사람도 여기에 걸린다 (D-107)
        raise api_error(
            403,
            "NOT_ON_ROSTER",
            "이 가지에 문장을 쓴 작가와 이야기를 시작한 작가·관리자만 투표할 수 있어요",
        )

    ballot.approve = approve
    ballot.voted_at = datetime.now(UTC)
    db.commit()
    return _to_proposal_out(db, proposal, user_id=user.id)


def list_proposals(
    db: Session, page: int, size: int, user_id: int | None = None
) -> BookProposalListOut:
    """지금 열려 있는 펴내기 투표들 — 곧 닫히는 것부터 (D-107)

    **읽는 김에 기한이 지난 것을 먼저 결정한다.** 이 프로젝트에는 시계로 도는 일꾼이 없어서,
    아무도 그 가지를 따로 열어 보지 않으면 통과된 책이 영영 책꽂이에 안 올라온다.
    이 칸이 투표를 보러 오는 자리이므로 여기서 치워 주는 것이 가장 자연스럽다
    (알림함을 열 때 오래된 알림을 치우는 것과 같은 방식, D-104)
    """
    now = datetime.now(UTC)
    # 기한이 지났는데 아직 열린 채인 것들을 먼저 닫는다 (한 쪽 분량만 — 끝없이 돌지 않게)
    for due in db.scalars(
        select(BookProposal)
        .where(BookProposal.outcome == "open", BookProposal.closes_at <= now)
        .order_by(BookProposal.closes_at)
        .limit(size)
    ).all():
        _settle_if_due(db, due)

    still_open = BookProposal.outcome == "open"
    total = db.scalar(select(func.count()).select_from(BookProposal).where(still_open))
    rows = db.execute(
        select(BookProposal, Story.id, Story.title, User.nickname)
        .join(Sentence, Sentence.id == BookProposal.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == BookProposal.proposer_id)
        .where(still_open)
        .order_by(BookProposal.closes_at, BookProposal.id)
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    if not rows:
        return BookProposalListOut(items=[], page=page, size=size, total=total)

    # 줄마다 따로 물으면 투표 하나에 질의 다섯 개가 된다 → 한 쪽 분량을 통째로 묶어서 센다
    proposal_ids = [row[0].id for row in rows]
    tallies = {
        proposal_id: (roster, yes, no)
        for proposal_id, roster, yes, no in db.execute(
            select(
                BookBallot.proposal_id,
                func.count(),
                func.count().filter(BookBallot.approve.is_(True)),
                func.count().filter(BookBallot.approve.is_(False)),
            )
            .where(BookBallot.proposal_id.in_(proposal_ids))
            .group_by(BookBallot.proposal_id)
        )
    }
    ballots = (
        dict(
            db.execute(
                select(BookBallot.proposal_id, BookBallot.approve).where(
                    BookBallot.proposal_id.in_(proposal_ids), BookBallot.user_id == user_id
                )
            ).all()
        )
        if user_id is not None
        else {}
    )
    counted = branches.stats(db, [row[0].sentence_id for row in rows])

    items = [
        BookProposalOut(
            id=proposal.id,
            story=StoryRef(id=story_id, title=story_title),
            ending_sentence_id=proposal.sentence_id,
            proposer_nickname=users.name_of(proposer),
            opened_at=proposal.created_at,
            closes_at=proposal.closes_at,
            outcome=proposal.outcome,
            decided_at=proposal.decided_at,
            roster_size=tallies.get(proposal.id, (0, 0, 0))[0],
            yes_count=tallies.get(proposal.id, (0, 0, 0))[1],
            no_count=tallies.get(proposal.id, (0, 0, 0))[2],
            can_vote=proposal.id in ballots,
            my_vote=ballots.get(proposal.id),
            deleted_count=counted[proposal.sentence_id].deleted,
            # 열려 있는 투표는 아직 책이 아니다 → 책 번호를 물을 일이 없다
            book_id=None,
        )
        for proposal, story_id, story_title, proposer in rows
    ]
    return BookProposalListOut(items=items, page=page, size=size, total=total)


def list_books(db: Session, page: int, size: int) -> BookListOut:
    """도서관 — 펴낸 책을 최근 순으로 (D-107)

    책이 몇 권이든 질의 수는 셋이다: 세기 한 번 · 목록 한 번 · 가지 셈 한 번.
    (가지마다 거슬러 올라가면 책 수만큼 질의가 늘어나므로 한 번에 묶어 센다 → branches.stats)
    """
    # 숨김(removed) 문장이 끝인 책은 보이지 않음 — 다른 화면의 "없는 문장" 규칙과 같게.
    # 운영자가 가렸거나(hidden_at) 거둔(removed_at) 책도 책꽂이에서 빠진다 (D-19)
    visible = and_(
        Sentence.status != "removed", Book.hidden_at.is_(None), Book.removed_at.is_(None)
    )
    total = db.scalar(
        select(func.count())
        .select_from(Book)
        .join(Sentence, Sentence.id == Book.sentence_id)
        .where(visible)
    )
    rows = db.execute(
        select(Book, Sentence.content, Sentence.status, Story.id, Story.title, _creator)
        .join(Sentence, Sentence.id == Book.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == Story.creator_id)
        .where(visible)
        .order_by(Book.published_at.desc(), Book.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()

    counted = branches.stats(db, [row[0].sentence_id for row in rows])
    items = [
        _to_list_item(book, content, status, story_id, title, creator, counted)
        for book, content, status, story_id, title, creator in rows
    ]
    return BookListOut(items=items, page=page, size=size, total=total)


def read_book(db: Session, book_id: int, user_id: int | None = None) -> BookOut:
    """책 한 권 — 첫 문장부터 끝 문장까지 차례대로 (D-107)

    문장은 읽기 화면이 쓰는 그 경로 조회(sentences.get_path)를 그대로 쓴다 →
    같은 가지를 두 가지 방법으로 긁어모아 서로 어긋나는 일이 없다.
    펴내기 전에 지워진 문장은 자리만 남고 본문이 비어 온다 (화면이 "(삭제된 문장입니다)"를 그림)
    """
    row = db.execute(
        select(Book, Sentence.content, Sentence.status, Story.id, Story.title, _creator)
        .join(Sentence, Sentence.id == Book.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == Story.creator_id)
        .where(Book.id == book_id, Sentence.status != "removed")
    ).first()
    if row is None:
        raise api_error(404, "BOOK_NOT_FOUND", "없는 책이에요")

    book, content, status, story_id, title, creator = row
    if book.removed_at is not None:
        raise api_error(404, "BOOK_NOT_FOUND", "없는 책이에요")
    if book.hidden_at is not None:
        # 가려진 책은 책꽂이에서 빠지고, 주소를 아는 사람에게는 까닭을 알려 줌 (D-19)
        raise api_error(404, "BOOK_HIDDEN", "신고 처리된 책이에요")
    # 책 화면에서는 **자동으로 접힌 문장도 그대로 보인다** — 문장과 책은 별개 (D-19 결정 8).
    # 운영자가 직접 가린 문장만 책에서도 가려진다
    path = sentences.get_path(db, book.sentence_id, user_id=user_id, in_book=True)
    counted = branches.stats(db, [book.sentence_id])
    item = _to_list_item(book, content, status, story_id, title, creator, counted)
    return BookOut(**item.model_dump(), items=path.items)


def _to_list_item(
    book: Book,
    content: str,
    status: str,
    story_id: int,
    title: str,
    creator: str,
    counted: dict[int, branches.BranchStats],
) -> BookListItem:
    stats = counted.get(book.sentence_id, branches.EMPTY)
    return BookListItem(
        id=book.id,
        story=StoryRef(id=story_id, title=title),
        creator_nickname=creator,
        ending_sentence_id=book.sentence_id,
        # 가려진 끝 문장은 본문을 보내지 않음 (D-69)
        ending=content if status == "active" else None,
        ending_status=status,
        sentence_count=stats.sentences,
        author_count=stats.authors,
        deleted_count=stats.deleted,
        published_at=book.published_at,
    )


def _latest_proposal(db: Session, sentence_id: int) -> BookProposal | None:
    """그 가지의 가장 최근 투표 한 건 (없으면 None)"""
    return db.scalar(
        select(BookProposal)
        .where(BookProposal.sentence_id == sentence_id)
        .order_by(BookProposal.id.desc())
        .limit(1)
    )


def _settle_if_due(db: Session, proposal: BookProposal | None) -> BookProposal | None:
    """창이 지난 투표를 **읽는 그 요청 안에서** 결정한다 (D-107)

    이 프로젝트에는 시계로 도는 일꾼이 없다 → 아무도 읽지 않으면 할 일도 없고,
    누군가 읽는 순간 결정된다 (알림 청소 notifications.purge와 같은 방식).

    통과 셈: **찬성이 반대보다 많으면** 통과.
    - 기권(아직 안 누른 줄)은 반대가 아니라 **어느 쪽도 아니다** → 셈에서 빠진다
    - 그래서 명단 크기는 셈에 들어가지 않는다: 열 명 중 1:0이어도 통과
    - "찬성이 하나라도 있어야 한다"는 조건은 이 식에 이미 들어 있다 —
      아무도 안 누르면 0:0이라 찬성이 더 많지 않으므로 부결
    - 3:3처럼 같은 수도 부결 (찬성이 **더** 많아야 한다)
    """
    if proposal is None or proposal.outcome != "open" or proposal.closes_at > datetime.now(UTC):
        return proposal

    # 같은 순간에 두 사람이 읽어도 한 번만 결정되게 줄을 잠그고 다시 본다
    locked = db.scalar(select(BookProposal).where(BookProposal.id == proposal.id).with_for_update())
    if locked.outcome != "open":
        return locked

    _, yes, no = _counts(db, locked.id)
    approved = yes > no
    locked.outcome = "approved" if approved else "rejected"
    locked.decided_at = datetime.now(UTC)
    if approved:
        _publish(db, locked)
    # 부결이면 이 가지를 **곧바로 다시** 제안할 수 있다 (열린 투표만 하나로 막히므로).
    # PM이 "부결된 가지가 다시 올라올 수 있다"는 것을 알고 고른 길이다 (D-107)
    db.commit()
    return locked


def _publish(db: Session, proposal: BookProposal) -> None:
    """통과한 가지를 책으로 만들고 가지의 모든 문장을 잠근다 (D-107)"""
    book = Book(sentence_id=proposal.sentence_id, proposal_id=proposal.id)
    db.add(book)

    # 가지의 **모든 문장**에 잠금 시각을 찍는다 (이미 찍힌 문장은 그대로 — 한 번 잠그면 풀지 않음).
    # 앞 문장들은 옆 가지와 함께 쓰는 길이라 옆 가지도 그 문장만큼은 잠긴다 — 당연하다:
    # 그 글자가 바뀌면 이미 펴낸 책이 바뀐다
    db.execute(
        update(Sentence)
        .where(
            Sentence.id.in_(branches.path_ids(proposal.sentence_id)),
            Sentence.locked_at.is_(None),
        )
        .values(locked_at=datetime.now(UTC))
    )

    story_id = db.scalar(select(Sentence.story_id).where(Sentence.id == proposal.sentence_id))
    # 알림에 "그 일을 한 사람"을 넣지 않는 까닭: 아무도 누르지 않았다 — 창이 닫혀서 결정된 것이다
    # (읽다가 결정을 몰고 온 사람은 아무 일도 하지 않았으므로 그 사람 이름이 뜨면 거짓이 된다)
    _notify_roster(db, proposal, "book_published", story_id)


def _notify_roster(
    db: Session,
    proposal: BookProposal,
    kind: str,
    story_id: int,
    actor_id: int | None = None,
) -> None:
    """그 투표 명단 모두에게 한 줄씩 (D-107)

    제안한 사람·그 종류를 끈 사람·탈퇴한 계정은 문(notify)이 걸러 주므로 여기서 다시 보지 않음
    (투표가 열렸다는 알림에서 제안한 사람이 빠지는 것도 그 걸러짐이다 — 자기가 한 일이므로)
    """
    for voter_id in db.scalars(
        select(BookBallot.user_id).where(BookBallot.proposal_id == proposal.id)
    ).all():
        notifications.notify(
            db,
            voter_id,
            kind,
            actor_id=actor_id,
            story_id=story_id,
            sentence_id=proposal.sentence_id,
        )


def _roster_ids(db: Session, ending_id: int, starter_and_managers: set[int]) -> list[int]:
    """투표할 수 있는 사람 (D-107)

    = 이야기를 시작한 작가 + 그 이야기의 관리자 + **그 가지에** 문장을 쓴 작가 모두.
    한 사람이 여러 자격을 겹쳐 가져도 한 번만 들어간다 (집합으로 모으므로).
    옆 가지에만 쓴 사람은 들어가지 않는다 — 그 사람의 이야기가 책이 되는 것이 아니므로.

    지운 문장(deleted)을 쓴 작가도 명단에 든다: 그 자리는 책에 빈 칸으로 남고, 그 사람은
    이 가지를 함께 쓴 사람이다. 숨김(removed)만 "쓴 적 없는 것"으로 본다 (가지 끝 알림과 같은 기준)
    """
    writers = db.scalars(
        select(Sentence.author_id)
        .where(
            Sentence.id.in_(branches.path_ids(ending_id)),
            Sentence.status != "removed",
        )
        .distinct()
    ).all()
    everyone = {*starter_and_managers, *writers}
    # 탈퇴한 계정은 투표할 화면이 없다 → 명단에 넣으면 영원히 기권으로 남아 "몇 명 중 몇 표"가
    # 뜻을 잃는다 (셈에는 영향이 없지만 화면에 적히는 명단 수가 거짓이 된다)
    return sorted(
        db.scalars(select(User.id).where(User.id.in_(everyone), User.deleted_at.is_(None))).all()
    )


def _counts(db: Session, proposal_id: int) -> tuple[int, int, int]:
    """명단 수 · 찬성 · 반대 — 질의 한 번 (기권은 approve가 빈 줄이라 어느 쪽에도 안 들어감)"""
    return db.execute(
        select(
            func.count(),
            func.count().filter(BookBallot.approve.is_(True)),
            func.count().filter(BookBallot.approve.is_(False)),
        )
        .select_from(BookBallot)
        .where(BookBallot.proposal_id == proposal_id)
    ).one()


def _book_id_of(db: Session, sentence_id: int) -> int | None:
    """그 가지가 이미 책이 되었는지 (됐으면 책 번호)

    거둔 책은 세지 않는다 (D-19) → 운영자가 거둔 갈래는 **다시 펴낼 수 있고**,
    읽기 화면의 도서관 칸도 "도서관에 있는 책"이라고 말하지 않는다
    """
    return db.scalar(
        select(Book.id).where(Book.sentence_id == sentence_id, Book.removed_at.is_(None))
    )


def _to_proposal_out(
    db: Session, proposal: BookProposal, user_id: int | None = None
) -> BookProposalOut:
    story_id, story_title, proposer = db.execute(
        select(Story.id, Story.title, User.nickname)
        .select_from(BookProposal)
        .join(Sentence, Sentence.id == BookProposal.sentence_id)
        .join(Story, Story.id == Sentence.story_id)
        .join(User, User.id == BookProposal.proposer_id)
        .where(BookProposal.id == proposal.id)
    ).one()
    roster_size, yes, no = _counts(db, proposal.id)
    # 명단에 있는지와 어떻게 눌렀는지를 한 번에 — 줄이 없으면 명단에 없는 사람,
    # 줄은 있고 값이 비어 있으면 아직 안 누른 사람(기권)
    mine = db.execute(
        select(BookBallot.approve).where(
            BookBallot.proposal_id == proposal.id,
            BookBallot.user_id == (user_id if user_id is not None else -1),
        )
    ).first()

    return BookProposalOut(
        id=proposal.id,
        story=StoryRef(id=story_id, title=story_title),
        ending_sentence_id=proposal.sentence_id,
        proposer_nickname=users.name_of(proposer),
        # 투표가 열린 때 = 줄이 생긴 때 (따로 적는 칸을 두지 않음)
        opened_at=proposal.created_at,
        closes_at=proposal.closes_at,
        outcome=proposal.outcome,
        decided_at=proposal.decided_at,
        roster_size=roster_size,
        yes_count=yes,
        no_count=no,
        can_vote=mine is not None and proposal.outcome == "open",
        my_vote=mine[0] if mine is not None else None,
        deleted_count=branches.one_stats(db, proposal.sentence_id).deleted,
        book_id=_book_id_of(db, proposal.sentence_id),
    )

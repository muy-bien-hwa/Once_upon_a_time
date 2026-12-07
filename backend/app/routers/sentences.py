"""문장 API 주소 (docs 07 #6~#8)"""

from fastapi import APIRouter

from app.deps import ActiveUser, CurrentAuthor, CurrentUser, DbSession, OptionalUser
from app.schemas.book import BallotCreate, BookProposalOut
from app.schemas.fill import FillCandidateCreate, FillOut, FillVoteCreate
from app.schemas.report import ReportCreate, ReportOut
from app.schemas.sentence import (
    PathOut,
    SentenceCreate,
    SentenceListOut,
    SentenceOut,
    SentenceSort,
    VoteCreate,
)
from app.services import books as book_service
from app.services import fills as fill_service
from app.services import reports as report_service
from app.services import sentences as sentence_service
from app.services import votes as vote_service

router = APIRouter(prefix="/api/sentences", tags=["sentences"])


@router.get("/{sentence_id}/path")
def get_path(sentence_id: int, db: DbSession, user: OptionalUser) -> PathOut:
    """첫 문장부터 이 문장까지 (#6) — 공유 주소 /s/{id} 화면이 씀

    로그인은 필요 없지만, 로그인했으면 내가 끝맺은 문장인지도 함께 알려 줌 (D-105)
    """
    return sentence_service.get_path(db, sentence_id, user_id=user.id if user else None)


@router.get("/{sentence_id}/children")
def list_children(
    sentence_id: int, db: DbSession, user: OptionalUser, sort: SentenceSort = "score"
) -> SentenceListOut:
    """이어진 문장들 (#7). 로그인했으면 내가 누른 표도 함께"""
    items = sentence_service.list_children(db, sentence_id, sort, user_id=user.id if user else None)
    return SentenceListOut(items=items)


@router.post("/{sentence_id}/children", status_code=201)
def add_child(
    sentence_id: int, data: SentenceCreate, db: DbSession, user: CurrentAuthor
) -> SentenceOut:
    """이어 쓰기 (#8)"""
    return sentence_service.add_child(db, user, sentence_id, data.content)


@router.delete("/{sentence_id}")
def delete_sentence(sentence_id: int, db: DbSession, user: CurrentUser) -> dict[str, str]:
    """내 문장 지우기 (F-09) — "removed"(사라짐) 또는 "deleted"(자리만 남음)를 알려 줌"""
    return {"status": sentence_service.delete_sentence(db, user, sentence_id)}


@router.post("/{sentence_id}/ending")
def end_branch(sentence_id: int, db: DbSession, user: ActiveUser) -> SentenceOut:
    """가지 끝맺기 (D-105) — 첫 문장부터 여기까지가 완결된 소설이 됨

    돌려주는 모양은 문장 하나와 같음 → 화면이 그 문장만 바꿔 끼우면 끝
    """
    return sentence_service.end_branch(db, user, sentence_id)


@router.delete("/{sentence_id}/ending")
def reopen_branch(sentence_id: int, db: DbSession, user: CurrentUser) -> SentenceOut:
    """끝 표시 거두기 (D-105) — 이 문장 뒤를 다시 이어 쓸 수 있게 됨"""
    return sentence_service.reopen_branch(db, user, sentence_id)


@router.post("/{sentence_id}/book-proposal", status_code=201)
def propose_book(sentence_id: int, db: DbSession, user: ActiveUser) -> BookProposalOut:
    """이 가지를 도서관에 펴낼지 묻는 투표 열기 (D-107)

    주소가 문장 밑에 있는 까닭: 가지 하나는 그 **끝 문장**이 정한다 (D-105) →
    읽기 화면이 이미 들고 있는 번호로 그대로 부를 수 있다.
    낱말 주의: 펴내기·도서관이며 약관 20·21조의 "출판"(종이책)과는 다른 일이다
    """
    return book_service.propose(db, user, sentence_id)


@router.get("/{sentence_id}/book-proposal")
def get_book_proposal(sentence_id: int, db: DbSession, user: OptionalUser) -> BookProposalOut:
    """그 가지의 가장 최근 펴내기 투표 (없으면 404) — 로그인 없이도 볼 수 있음

    로그인했으면 "내가 투표할 수 있는지·어떻게 눌렀는지"도 함께.
    창이 지난 투표는 **이 요청 안에서** 결정된다 (시계로 도는 일꾼이 없으므로, D-107)
    """
    return book_service.read_proposal(db, sentence_id, user_id=user.id if user else None)


@router.put("/{sentence_id}/book-proposal/ballot")
def cast_ballot(
    sentence_id: int, data: BallotCreate, db: DbSession, user: ActiveUser
) -> BookProposalOut:
    """찬성·반대 누르기 (명단에 있는 사람만, 창이 닫히기 전에는 바꿀 수 있음, D-107)"""
    return book_service.cast_ballot(db, user, sentence_id, data.approve)


@router.get("/{sentence_id}/fill")
def get_fill(sentence_id: int, db: DbSession, user: OptionalUser) -> FillOut:
    """이 빈자리의 끼워넣기 상태 (#57, D-108) — 로그인 없이도 볼 수 있음

    빈자리가 아니면 404. 모집이 없으면 `round`가 null → 화면은 "첫 후보를 내 보세요"를 그린다.
    기간이 지난 모집은 **이 요청 안에서** 결정된다 (시계로 도는 일꾼이 없으므로) →
    그때 자리가 채워지면 옛 줄이 사라져 이 주소가 404가 된다 (화면은 가지를 다시 받으면 됨)
    """
    return fill_service.read(db, sentence_id, user_id=user.id if user else None)


@router.post("/{sentence_id}/fill/candidates", status_code=201)
def add_fill_candidate(
    sentence_id: int, data: FillCandidateCreate, db: DbSession, user: CurrentAuthor
) -> FillOut:
    """이 빈자리에 후보 내기 (#58, D-108) — 첫 후보면 7일 모집이 열린다

    닉네임이 있어야 하는 까닭: 뽑히면 그대로 **내 문장**이 된다 (문장 쓰기와 같은 조건, D-48).
    하루 문장 제한에는 세지 않고, 한 자리에 한 사람 하나로만 막는다 (D-108 8-나)
    """
    return fill_service.add_candidate(db, user, sentence_id, data.content)


@router.delete("/{sentence_id}/fill/candidates/{candidate_id}")
def withdraw_fill_candidate(
    sentence_id: int, candidate_id: int, db: DbSession, user: CurrentUser
) -> FillOut:
    """내 후보 거두기 (#59, D-108) — 모집 중에만. 마지막 후보면 모집도 함께 닫힌다"""
    return fill_service.withdraw_candidate(db, user, sentence_id, candidate_id)


@router.put("/{sentence_id}/fill/vote")
def set_fill_vote(
    sentence_id: int, data: FillVoteCreate, db: DbSession, user: ActiveUser
) -> FillOut:
    """후보에 표 주기·옮기기 (#60, D-108) — 로그인한 누구나, 한 사람 한 표

    자기 후보에는 줄 수 없다 (D-52와 같은 결) → 403 `SELF_FILL_VOTE`
    """
    return fill_service.set_vote(db, user, sentence_id, data.candidate_id)


@router.delete("/{sentence_id}/fill/vote")
def clear_fill_vote(sentence_id: int, db: DbSession, user: CurrentUser) -> FillOut:
    """내 표 거두기 (#61, D-108) — 안 눌렀어도 그냥 성공"""
    return fill_service.clear_vote(db, user, sentence_id)


@router.put("/{sentence_id}/vote")
def set_vote(sentence_id: int, data: VoteCreate, db: DbSession, user: ActiveUser) -> SentenceOut:
    """추천·비추천 누르기 (F-07)"""
    return vote_service.set_vote(db, user, sentence_id, data.value)


@router.delete("/{sentence_id}/vote")
def clear_vote(sentence_id: int, db: DbSession, user: CurrentUser) -> SentenceOut:
    """내 표 취소 (F-07)"""
    return vote_service.clear_vote(db, user, sentence_id)


@router.post("/{sentence_id}/reports", status_code=201)
def report_sentence(
    sentence_id: int, data: ReportCreate, db: DbSession, user: ActiveUser
) -> ReportOut:
    """문장 신고 (#31, F-10). 신고 수는 아무에게도 보여주지 않음 (D-93)"""
    report_service.report_sentence(db, user, sentence_id, data)
    return ReportOut()

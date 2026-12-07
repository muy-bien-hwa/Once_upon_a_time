"""DB가 데이터 모델 규칙(docs 05-data-model)을 직접 지키는지 확인"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

INSERT_SENTENCE = text(
    "INSERT INTO sentences (story_id, author_id, content, depth, status) "
    "VALUES (:story, :author, :content, :depth, :status) RETURNING id"
)


def add_sentence(conn, seed, content="옛날 옛적에", depth=0, status="active"):
    params = {**seed, "content": content, "depth": depth, "status": status}
    return conn.execute(INSERT_SENTENCE, params).scalar_one()


def rejected_by(conn, sql, params):
    """SQL을 실행했을 때 DB가 거부하면, 거부한 제약조건 이름을 돌려줌"""
    with pytest.raises(IntegrityError) as exc:
        conn.execute(sql, params)
    return exc.value.orig.diag.constraint_name


def test_valid_first_sentence_is_saved(db_conn, seed):
    assert add_sentence(db_conn, seed) is not None


@pytest.mark.parametrize(
    ("content", "depth", "status", "constraint"),
    [
        ("   ", 0, "active", "ck_sentences_content_not_blank"),
        ("옛날 옛적에", 1, "active", "ck_sentences_root_iff_depth_zero"),
        ("옛날 옛적에", 0, "hidden", "ck_sentences_status_valid"),
    ],
    ids=["blank-content", "root-with-depth-1", "unknown-status"],
)
def test_invalid_sentence_is_rejected(db_conn, seed, content, depth, status, constraint):
    params = {**seed, "content": content, "depth": depth, "status": status}

    assert rejected_by(db_conn, INSERT_SENTENCE, params) == constraint


def test_story_has_only_one_first_sentence(db_conn, seed):
    # 스토리당 첫 문장은 1개 (D-65)
    add_sentence(db_conn, seed, content="첫 문장")
    params = {**seed, "content": "두 번째 첫 문장", "depth": 0, "status": "active"}

    assert rejected_by(db_conn, INSERT_SENTENCE, params) == "uq_sentences_one_root_per_story"


def test_first_sentence_cannot_be_deleted(db_conn, seed):
    # 첫 문장은 삭제 상태가 될 수 없음 (D-66)
    params = {**seed, "content": "첫 문장", "depth": 0, "status": "deleted"}

    assert rejected_by(db_conn, INSERT_SENTENCE, params) == "ck_sentences_root_not_deleted"


def test_report_needs_exactly_one_target(db_conn, seed):
    sql = text("INSERT INTO reports (reporter_id, reason) VALUES (:voter, 'abuse')")

    assert rejected_by(db_conn, sql, seed) == "ck_reports_one_target"


def test_report_reason_must_be_one_of_the_seven(db_conn, seed):
    """사유 7종 밖의 값은 DB가 거부 (D-93)"""
    sentence_id = add_sentence(db_conn, seed)
    sql = text(
        "INSERT INTO reports (reporter_id, sentence_id, reason) VALUES (:voter, :sentence, '아무거나')"
    )

    assert rejected_by(db_conn, sql, {**seed, "sentence": sentence_id}) == "ck_reports_reason_valid"


def test_same_user_cannot_vote_twice(db_conn, seed):
    sentence_id = add_sentence(db_conn, seed)
    vote = text("INSERT INTO sentence_votes (user_id, sentence_id, value) VALUES (:u, :s, 1)")
    params = {"u": seed["voter"], "s": sentence_id}
    db_conn.execute(vote, params)

    assert rejected_by(db_conn, vote, params) == "pk_sentence_votes"


# ── 운영자 조치 (D-19) ──


def add_book(conn, seed, sentence_id):
    """책 한 권 (투표 한 건 → 통과한 책)"""
    proposal_id = conn.execute(
        text(
            "INSERT INTO book_proposals (sentence_id, proposer_id, closes_at, outcome, decided_at) "
            "VALUES (:s, :u, now(), 'approved', now()) RETURNING id"
        ),
        {"s": sentence_id, "u": seed["author"]},
    ).scalar_one()
    return conn.execute(
        text("INSERT INTO books (sentence_id, proposal_id) VALUES (:s, :p) RETURNING id"),
        {"s": sentence_id, "p": proposal_id},
    ).scalar_one()


def test_a_branch_has_only_one_living_book(db_conn, seed):
    """한 가지가 살아 있는 책으로 두 번 올라오지는 않는다 (D-107)"""
    sentence_id = add_sentence(db_conn, seed)
    add_book(db_conn, seed, sentence_id)

    proposal_id = db_conn.execute(
        text(
            "INSERT INTO book_proposals (sentence_id, proposer_id, closes_at, outcome, decided_at) "
            "VALUES (:s, :u, now(), 'approved', now()) RETURNING id"
        ),
        {"s": sentence_id, "u": seed["author"]},
    ).scalar_one()
    again = text("INSERT INTO books (sentence_id, proposal_id) VALUES (:s, :p)")

    assert (
        rejected_by(db_conn, again, {"s": sentence_id, "p": proposal_id}) == "uq_books_sentence_id"
    )


def test_a_branch_can_be_published_again_after_the_operator_takes_the_book_back(db_conn, seed):
    """거둔 책은 유일 규칙에서 빠진다 → 같은 갈래를 다시 펴낼 수 있다 (D-19)

    거둔 줄을 지우지 않고 남기므로(왜 사라졌는지 설명하려고) 부분 색인이 아니면 막혔을 자리다
    """
    sentence_id = add_sentence(db_conn, seed)
    db_conn.execute(
        text("UPDATE books SET removed_at = now() WHERE id = :id"),
        {"id": add_book(db_conn, seed, sentence_id)},
    )

    assert add_book(db_conn, seed, sentence_id) is not None


def test_a_book_can_be_reported(db_conn, seed):
    """책도 신고 대상이다 (D-19) — 같은 사람이 같은 책을 두 번 신고하지는 못한다"""
    book_id = add_book(db_conn, seed, add_sentence(db_conn, seed))
    report = text(
        "INSERT INTO reports (reporter_id, book_id, reason) VALUES (:voter, :book, 'abuse')"
    )
    params = {**seed, "book": book_id}
    db_conn.execute(report, params)

    assert rejected_by(db_conn, report, params) == "uq_reports_book_id_reporter_id"


def test_a_report_still_points_at_exactly_one_thing(db_conn, seed):
    """대상이 넷으로 늘었어도 **하나만** 채운다 (문장과 책을 함께 가리키는 신고는 없음)"""
    sentence_id = add_sentence(db_conn, seed)
    sql = text(
        "INSERT INTO reports (reporter_id, sentence_id, book_id, reason) "
        "VALUES (:voter, :sentence, :book, 'abuse')"
    )
    params = {**seed, "sentence": sentence_id, "book": add_book(db_conn, seed, sentence_id)}

    assert rejected_by(db_conn, sql, params) == "ck_reports_one_target"


# ── 이용 제한 (D-19, 약관 제26조 ⑦) ──

SUSPEND = text(
    "UPDATE users SET suspended_at = now(), suspended_until = :until, suspend_reason = :why "
    "WHERE id = :id"
)


def test_a_suspension_always_carries_its_reason(db_conn, seed):
    """사유 없이 막을 수 없다 — 약관이 사유 통지를 요구하므로 DB가 먼저 막는다"""
    params = {"until": None, "why": None, "id": seed["voter"]}

    assert rejected_by(db_conn, SUSPEND, params) == "ck_users_suspend_pair"


def test_an_open_ended_suspension_is_allowed(db_conn, seed):
    """푸는 때가 비어 있으면 **무기한**이다 (제재 없음과는 suspended_at으로 갈린다)"""
    db_conn.execute(SUSPEND, {"until": None, "why": "반복 위반", "id": seed["voter"]})

    assert db_conn.execute(
        text(
            "SELECT suspended_at IS NOT NULL AND suspended_until IS NULL FROM users WHERE id = :id"
        ),
        {"id": seed["voter"]},
    ).scalar_one()


def test_an_end_without_a_start_is_rejected(db_conn, seed):
    """푸는 때만 있고 건 때가 없는 줄은 없다"""
    sql = text("UPDATE users SET suspended_until = now() WHERE id = :id")

    assert rejected_by(db_conn, sql, {"id": seed["voter"]}) == "ck_users_suspend_until_needs_start"

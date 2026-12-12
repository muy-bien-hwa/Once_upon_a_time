"""도서관에 펴내기 (D-107)

끝맺은 가지(D-105)는 완결된 소설이다 → 회원들이 투표해서 도서관에 책으로 들인다.

**낱말 주의**: 펴내기·도서관이다. 약관 20·21조의 "출판"(운영자가 내는 종이책 — 30일 사전
고지·거부권·수익 배분)과는 전혀 다른 일이므로, 회원이 "출판 찬성"으로 읽고 종이책 계약에
동의했다고 오해하지 않도록 어디에도 출판이라는 낱말을 쓰지 않는다.

- 제안할 수 있는 사람: 이야기를 시작한 작가 · 그 이야기의 관리자 (그 밖에는 아무도)
- 명단 = 창시자 + 관리자 + **그 가지에** 문장을 쓴 작가 (옆 가지에만 쓴 사람은 못 투표)
- 통과 = 찬성이 반대보다 많음. 기권은 반대가 아니라 셈에서 빠진다
- 창(7일)이 지난 투표는 **누군가 읽을 때** 그 요청 안에서 결정된다 (시계로 도는 일꾼이 없음)
- 통과하면 가지의 모든 문장이 잠긴다 → 지울 수 없지만, 신고로 가리는 일은 막지 않는다
"""

from contextlib import contextmanager

import pytest
from sqlalchemy import event, text

from app.config import settings

ADD_USER = text(
    "INSERT INTO users (provider, provider_user_id, nickname) "
    "VALUES ('google', :sub, :nickname) RETURNING id"
)
ADD_SENTENCE = text(
    "INSERT INTO sentences (story_id, parent_id, author_id, content, depth) "
    "VALUES (:story, :parent, :author, :content, :depth) RETURNING id"
)
MAKE_MANAGER = text("INSERT INTO story_managers (story_id, user_id) VALUES (:story, :user)")
# 창을 지난 것으로 만들어 "7일 뒤"를 흉내 냄 (테스트가 7일을 기다릴 수는 없으므로)
CLOSE_WINDOW = text("UPDATE book_proposals SET closes_at = now() - interval '1 day' WHERE id = :id")
LOCKS = text("SELECT id, locked_at FROM sentences WHERE story_id = :story")


@pytest.fixture
def acting(client, db_session, seed):
    """로그인한 사람을 테스트 중간에 바꿈 (펴내기는 "누가 눌렀는지"가 규칙의 전부다)"""
    from app.deps import get_current_user, get_optional_user
    from app.main import app
    from app.models import User

    def act_as(user_id: int) -> None:
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, user_id)
        app.dependency_overrides[get_optional_user] = lambda: db_session.get(User, user_id)

    yield act_as
    act_as(seed["author"])


@pytest.fixture
def branch(client, db_conn, seed, acting):
    """펴낼 가지 하나와, 그와 상관없는 옆 가지들

    root(창시자) ─┬─ mid(이어쓴이) ── gap(구멍이, 지워짐) ── tail(이어쓴이)  ← 펴낼 가지
                  ├─ side(옆가지이)
                  └─ boss_leaf(관리자이)

    명단에 들어야 하는 사람: 창시자 · 관리자이(관리자) · 이어쓴이 · 구멍이(지운 문장의 작가)
    들어가면 안 되는 사람: 옆가지이(옆 가지에만 씀) · 남이(아무 상관 없음)
    """
    story = client.post("/api/stories", json={"title": "제목", "content": "첫 문장이다."}).json()
    story_id, root = story["story"]["id"], story["sentence"]["id"]

    def person(name: str) -> int:
        return db_conn.execute(ADD_USER, {"sub": f"sub-{name}", "nickname": name}).scalar_one()

    def write(author: int, parent: int, content: str, depth: int) -> int:
        return db_conn.execute(
            ADD_SENTENCE,
            {
                "story": story_id,
                "parent": parent,
                "author": author,
                "content": content,
                "depth": depth,
            },
        ).scalar_one()

    writer = person("이어쓴이")
    gapper = person("구멍이")
    sider = person("옆가지이")
    boss = person("관리자이")
    mid = write(writer, root, "이어 쓴 가운데 문장이다.", 1)
    gap = write(gapper, mid, "나중에 지워질 문장이다.", 2)
    made = {
        "story": story_id,
        "root": root,
        "creator": seed["author"],
        "writer": writer,
        "gapper": gapper,
        "sider": sider,
        "boss": boss,
        "other": person("남이"),
        "mid": mid,
        "gap": gap,
        "tail": write(writer, gap, "그리고 이야기는 여기서 끝났다.", 3),
        "side": write(sider, root, "옆 가지로 이야기가 갈라졌다.", 1),
        "boss_leaf": write(boss, root, "관리자도 한 문장 썼다.", 1),
        "person": person,
        "write": write,
    }
    db_conn.execute(MAKE_MANAGER, {"story": story_id, "user": boss})

    # 가운데 문장을 지워 "삭제된 문장" 자리를 만든다 (뒤에 이어진 문장이 있어 자리만 남음)
    acting(gapper)
    assert client.delete(f"/api/sentences/{gap}").json() == {"status": "deleted"}
    acting(seed["author"])
    return made


# ── 손놀림 ──


def end(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.post(f"/api/sentences/{sentence_id}/ending")


def propose(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.post(f"/api/sentences/{sentence_id}/book-proposal")


def read_proposal(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.get(f"/api/sentences/{sentence_id}/book-proposal")


def vote(client, acting, who: int, sentence_id: int, approve: bool):
    acting(who)
    return client.put(
        f"/api/sentences/{sentence_id}/book-proposal/ballot", json={"approve": approve}
    )


def library(client) -> dict:
    return client.get("/api/books").json()


def code(response) -> str:
    return response.json()["detail"]["code"]


def close_window(db_conn, db_session, proposal_id: int) -> None:
    """투표 창이 지난 것으로 만든다 (7일을 기다릴 수 없으므로)"""
    db_conn.execute(CLOSE_WINDOW, {"id": proposal_id})
    # 테스트는 요청끼리 세션을 함께 쓰므로, 앞 요청이 읽어 둔 값을 잊게 한다
    # (실제 서비스는 요청마다 새 세션이라 이럴 일이 없다)
    db_session.expire_all()


def ended_and_proposed(client, acting, branch, who: int | None = None) -> dict:
    """끝맺고 바로 투표를 연 상태 (거의 모든 테스트가 여기서 시작한다)"""
    assert end(client, acting, branch["writer"], branch["tail"]).status_code == 200
    opened = propose(client, acting, who or branch["creator"], branch["tail"])
    assert opened.status_code == 201, opened.text
    return opened.json()


def publish(client, acting, db_conn, db_session, branch, leaf: int) -> dict:
    """끝맺기 → 제안 → 찬성 한 표 → 창 닫힘 → 읽는 순간 통과 (책 한 권이 생긴다)"""
    assert end(client, acting, branch["creator"], leaf).status_code == 200
    opened = propose(client, acting, branch["creator"], leaf)
    assert opened.status_code == 201, opened.text
    assert vote(client, acting, branch["creator"], leaf, True).status_code == 200
    close_window(db_conn, db_session, opened.json()["id"])
    decided = read_proposal(client, acting, branch["creator"], leaf)
    assert decided.json()["outcome"] == "approved", decided.text
    return decided.json()


def open_votes(client) -> dict:
    return client.get("/api/books/proposals").json()


# ── 0. 열려 있는 투표 목록 (도서관의 "펴내기 투표" 칸) ──


def test_the_open_votes_list_shows_what_is_still_open(client, acting, branch):
    """도서관의 투표 칸은 **지금 고를 수 있는 것만** 보여 줘야 한다"""
    opened = ended_and_proposed(client, acting, branch)

    acting(branch["writer"])
    listed = open_votes(client)

    assert [item["id"] for item in listed["items"]] == [opened["id"]]
    only = listed["items"][0]
    assert only["ending_sentence_id"] == branch["tail"]
    # 목록에서 바로 찬반을 누를 수 있도록, 줄마다 "내가 투표할 수 있는지"가 함께 온다
    assert (only["can_vote"], only["my_vote"]) == (True, None)
    assert only["deleted_count"] == 1  # 가지 가운데 지워진 자리가 하나 있다


def test_someone_off_the_roster_sees_the_vote_but_cannot_use_it(client, acting, branch):
    ended_and_proposed(client, acting, branch)

    acting(branch["sider"])

    assert open_votes(client)["items"][0]["can_vote"] is False


def test_reading_the_list_settles_a_vote_whose_week_has_passed(
    client, acting, db_conn, db_session, branch
):
    """시계로 도는 일꾼이 없으므로, 투표를 보러 온 김에 기한 지난 것을 닫는다 (D-107)

    이 칸이 닫아 주지 않으면 아무도 그 가지를 따로 열지 않는 한 통과된 책이
    책꽂이에 영영 안 올라온다
    """
    opened = ended_and_proposed(client, acting, branch)
    vote(client, acting, branch["creator"], branch["tail"], True)
    close_window(db_conn, db_session, opened["id"])

    listed = open_votes(client)

    # 닫혔으므로 "열린 투표" 목록에서는 사라지고
    assert listed["items"] == []
    assert listed["total"] == 0
    # 책꽂이에 올라와 있다
    shelf = client.get("/api/books").json()["items"]
    assert [book["ending_sentence_id"] for book in shelf] == [branch["tail"]]


def test_more_open_votes_do_not_mean_more_queries(client, acting, db_conn, db_session, branch):
    """투표가 늘어도 질의 수는 그대로여야 한다

    줄마다 명단·표·가지를 따로 물으면 투표 하나에 다섯 개씩 늘어난다 → 한 쪽을 묶어서 센다
    """
    ended_and_proposed(client, acting, branch)
    acting(branch["creator"])
    with counting(db_conn) as one:
        assert len(open_votes(client)["items"]) == 1

    # 옆 가지들도 끝맺어 투표를 연다
    for leaf in ("side", "boss_leaf"):
        assert end(client, acting, branch["creator"], branch[leaf]).status_code == 200
        assert propose(client, acting, branch["creator"], branch[leaf]).status_code == 201
    acting(branch["creator"])
    with counting(db_conn) as three:
        assert len(open_votes(client)["items"]) == 3

    assert len(three) == len(one)


# ── 1. 제안할 수 있는 사람 ──


def test_the_story_starter_can_propose(client, acting, branch):
    """이야기를 시작한 작가는 자기 이야기의 끝난 가지를 올릴 수 있다"""
    end(client, acting, branch["writer"], branch["tail"])

    response = propose(client, acting, branch["creator"], branch["tail"])

    assert response.status_code == 201, response.text
    body = response.json()
    assert (body["ending_sentence_id"], body["outcome"]) == (branch["tail"], "open")
    assert body["proposer_nickname"] == "author"
    assert body["story"]["title"] == "제목"
    # 창은 7일 (연 때보다 뒤)
    assert body["closes_at"] > body["opened_at"]
    assert body["book_id"] is None


def test_a_story_manager_can_propose(client, acting, branch):
    """관리자도 올릴 수 있다 — 끝맺기(D-105)와 달리 펴내기는 관리자에게 열려 있다"""
    end(client, acting, branch["writer"], branch["tail"])

    response = propose(client, acting, branch["boss"], branch["tail"])

    assert response.status_code == 201, response.text
    assert response.json()["proposer_nickname"] == "관리자이"


def test_a_writer_on_the_branch_cannot_propose(client, acting, branch):
    """가지에 문장을 쓴 작가는 투표에는 끼지만 **올리지는** 못한다 (D-107)"""
    end(client, acting, branch["writer"], branch["tail"])

    response = propose(client, acting, branch["writer"], branch["tail"])

    assert response.status_code == 403
    assert code(response) == "PROPOSE_NOT_ALLOWED"


def test_a_stranger_cannot_propose(client, acting, branch):
    """지나가는 사람이 남의 이야기를 책으로 올릴 수 있으면 안 된다"""
    end(client, acting, branch["writer"], branch["tail"])

    response = propose(client, acting, branch["other"], branch["tail"])

    assert response.status_code == 403
    assert code(response) == "PROPOSE_NOT_ALLOWED"


def test_proposing_needs_login(client, acting, branch):
    from app.deps import get_current_user
    from app.main import app

    end(client, acting, branch["writer"], branch["tail"])
    app.dependency_overrides.pop(get_current_user)
    client.cookies.clear()

    assert client.post(f"/api/sentences/{branch['tail']}/book-proposal").status_code == 401


# ── 2. 끝맺지 않은 가지 · 두 번째 투표 ──


def test_a_branch_that_is_not_ended_cannot_be_proposed(client, acting, branch):
    """끝맺지 않은 가지는 아직 자라는 중이다 → 완결된 소설이 아니다 (D-105)"""
    response = propose(client, acting, branch["creator"], branch["tail"])

    assert response.status_code == 409
    assert code(response) == "BRANCH_NOT_ENDED"

    # 끝맺으면 바로 올릴 수 있다 — 막는 것은 상태다
    end(client, acting, branch["writer"], branch["tail"])
    assert propose(client, acting, branch["creator"], branch["tail"]).status_code == 201


def test_no_second_proposal_while_one_is_open(client, acting, branch):
    """같은 가지에 투표가 둘이면 어느 쪽 결과를 따를지 알 수 없다"""
    ended_and_proposed(client, acting, branch)

    again = propose(client, acting, branch["boss"], branch["tail"])

    assert again.status_code == 409
    assert code(again) == "PROPOSAL_ALREADY_OPEN"


def test_a_branch_with_no_proposal_has_nothing_to_read(client, acting, branch):
    response = read_proposal(client, acting, branch["creator"], branch["tail"])

    assert response.status_code == 404
    assert code(response) == "PROPOSAL_NOT_FOUND"


# ── 3. 명단 ──


def test_the_roster_is_the_branch_writers_plus_the_starter_and_managers(client, acting, branch):
    """명단 = 창시자 + 관리자 + 그 가지에 쓴 작가. 한 사람은 한 번만 (창시자는 첫 문장도 썼다)

    옆 가지에만 쓴 사람은 자기 이야기가 책이 되는 것이 아니므로 명단에 없다
    """
    opened = ended_and_proposed(client, acting, branch)

    # 창시자 · 관리자이 · 이어쓴이 · 구멍이 = 네 명 (창시자는 "시작한 작가"와 "첫 문장 작가"를
    # 겹쳐 가지지만 한 줄이다)
    assert opened["roster_size"] == 4
    for who in (branch["creator"], branch["boss"], branch["writer"], branch["gapper"]):
        seen = read_proposal(client, acting, who, branch["tail"]).json()
        assert seen["can_vote"] is True, who
        assert seen["my_vote"] is None
    for outsider in (branch["sider"], branch["other"]):
        seen = read_proposal(client, acting, outsider, branch["tail"]).json()
        assert seen["can_vote"] is False, outsider


def test_a_writer_from_another_branch_cannot_vote(client, acting, branch):
    """옆 가지에만 쓴 사람의 표를 받으면 "그 소설을 쓴 사람들의 결정"이 아니게 된다"""
    ended_and_proposed(client, acting, branch)

    refused = vote(client, acting, branch["sider"], branch["tail"], True)

    assert refused.status_code == 403
    assert code(refused) == "NOT_ON_ROSTER"
    assert read_proposal(client, acting, branch["creator"], branch["tail"]).json()["yes_count"] == 0


def test_the_writer_of_a_deleted_sentence_stays_on_the_roster(client, acting, branch):
    """지운 문장도 책에 빈 자리로 남는다 → 그 작가는 이 가지를 함께 쓴 사람이다 (D-107)"""
    ended_and_proposed(client, acting, branch)

    cast = vote(client, acting, branch["gapper"], branch["tail"], True)

    assert cast.status_code == 200, cast.text
    assert cast.json()["yes_count"] == 1


def test_a_ballot_can_be_changed_until_the_window_closes(client, acting, branch):
    """투표의 뜻은 "알고 찬성하기"다 → 가지를 읽어 보고 마음을 바꿀 수 있어야 한다 (D-107)"""
    ended_and_proposed(client, acting, branch)

    first = vote(client, acting, branch["writer"], branch["tail"], True).json()
    assert (first["yes_count"], first["no_count"], first["my_vote"]) == (1, 0, True)

    changed = vote(client, acting, branch["writer"], branch["tail"], False).json()
    # 줄은 하나뿐이다 — 바꿔도 표가 둘이 되지 않는다
    assert (changed["yes_count"], changed["no_count"], changed["my_vote"]) == (0, 1, False)


# ── 4. 창이 닫히면 결정된다 ──


def test_an_open_window_decides_nothing(client, acting, branch):
    """창이 열려 있는 동안에는 찬성이 많아도 아직 책이 아니다"""
    ended_and_proposed(client, acting, branch)
    vote(client, acting, branch["creator"], branch["tail"], True)

    seen = read_proposal(client, acting, branch["creator"], branch["tail"]).json()

    assert (seen["outcome"], seen["decided_at"], seen["book_id"]) == ("open", None, None)
    assert library(client)["total"] == 0


def test_the_closed_window_approves_on_the_next_read(client, acting, db_conn, db_session, branch):
    """기권은 반대가 아니다 — 네 명 중 한 사람만 찬성해도 통과한다 (D-107)

    시계로 도는 일꾼이 없으므로, 창이 지난 뒤 **읽는 사람이** 결정을 몰고 온다
    """
    opened = ended_and_proposed(client, acting, branch)
    vote(client, acting, branch["creator"], branch["tail"], True)
    close_window(db_conn, db_session, opened["id"])

    decided = read_proposal(client, acting, branch["other"], branch["tail"]).json()

    assert (decided["yes_count"], decided["no_count"], decided["roster_size"]) == (1, 0, 4)
    assert decided["outcome"] == "approved"
    assert decided["decided_at"] is not None
    assert decided["book_id"] is not None
    # 한 번 결정된 뒤에는 다시 읽어도 그대로 (두 번 결정되지 않는다)
    again = read_proposal(client, acting, branch["creator"], branch["tail"]).json()
    assert (again["outcome"], again["book_id"]) == ("approved", decided["book_id"])
    assert library(client)["total"] == 1


def test_a_tie_is_a_rejection(client, acting, db_conn, db_session, branch):
    """찬성이 **더** 많아야 통과다 → 3:3도, 1:1도 부결 (D-107)"""
    opened = ended_and_proposed(client, acting, branch)
    vote(client, acting, branch["creator"], branch["tail"], True)
    vote(client, acting, branch["writer"], branch["tail"], False)
    close_window(db_conn, db_session, opened["id"])

    decided = read_proposal(client, acting, branch["creator"], branch["tail"]).json()

    assert (decided["yes_count"], decided["no_count"]) == (1, 1)
    assert decided["outcome"] == "rejected"
    assert decided["book_id"] is None
    assert library(client)["total"] == 0


def test_nobody_voting_is_a_rejection(client, acting, db_conn, db_session, branch):
    """아무도 안 누르면 0:0 → 찬성이 더 많지 않으므로 부결 ("찬성 한 표 이상"이 여기 들어 있다)"""
    opened = ended_and_proposed(client, acting, branch)
    close_window(db_conn, db_session, opened["id"])

    decided = read_proposal(client, acting, branch["creator"], branch["tail"]).json()

    assert decided["outcome"] == "rejected"
    assert library(client)["total"] == 0


def test_voting_after_the_window_is_refused(client, acting, db_conn, db_session, branch):
    """창이 지난 뒤 누른 표는 셈에 들어갈 자리가 없다 → 조용히 받지 않고 까닭을 알려 준다"""
    opened = ended_and_proposed(client, acting, branch)
    close_window(db_conn, db_session, opened["id"])

    refused = vote(client, acting, branch["creator"], branch["tail"], True)

    assert refused.status_code == 409
    assert code(refused) == "PROPOSAL_CLOSED"


def test_a_rejected_branch_can_be_proposed_again_at_once(
    client, acting, db_conn, db_session, branch
):
    """부결된 가지는 곧바로 다시 올릴 수 있다 — PM이 "다시 올라올 수 있다"를 알고 고른 길 (D-107)"""
    opened = ended_and_proposed(client, acting, branch)
    close_window(db_conn, db_session, opened["id"])
    assert read_proposal(client, acting, branch["creator"], branch["tail"]).json()["outcome"] == (
        "rejected"
    )

    again = propose(client, acting, branch["creator"], branch["tail"])

    assert again.status_code == 201, again.text
    assert again.json()["id"] != opened["id"]
    assert again.json()["outcome"] == "open"
    # 읽는 쪽은 늘 가장 최근 투표를 본다 (부결된 옛 투표가 화면에 남지 않게)
    seen = read_proposal(client, acting, branch["creator"], branch["tail"]).json()
    assert seen["id"] == again.json()["id"]


def test_a_published_branch_cannot_be_proposed_again(client, acting, db_conn, db_session, branch):
    """이미 도서관에 있는 가지를 또 올리면 책이 둘이 된다"""
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    again = propose(client, acting, branch["creator"], branch["tail"])

    assert again.status_code == 409
    assert code(again) == "ALREADY_PUBLISHED"


# ── 5. 통과하면 가지가 잠긴다 ──


def locks_of(db_conn, db_session, story_id: int) -> dict[int, bool]:
    db_session.expire_all()
    return {
        sentence_id: locked_at is not None
        for sentence_id, locked_at in db_conn.execute(LOCKS, {"story": story_id})
    }


def test_publishing_locks_the_branch_and_nothing_off_it(
    client, acting, db_conn, db_session, branch
):
    """책이 된 가지의 **모든** 문장이 잠긴다 (지운 문장 자리까지) — 옆 가지는 그대로"""
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    locked = locks_of(db_conn, db_session, branch["story"])

    # 가지 = 첫 문장 → mid → gap(지워진 자리) → tail
    for on_branch in ("root", "mid", "gap", "tail"):
        assert locked[branch[on_branch]] is True, on_branch
    # 옆 가지는 책에 들어가지 않았으므로 잠기지 않는다
    for off_branch in ("side", "boss_leaf"):
        assert locked[branch[off_branch]] is False, off_branch


def test_the_end_of_a_published_book_cannot_be_reopened(
    client, acting, db_conn, db_session, branch
):
    """끝 표시를 거두면 그 뒤로 이어 쓸 수 있게 된다 → 책은 그대로인데 원본만 자란다 (D-107)

    지우기만 막아서는 이 구멍이 닫히지 않는다: 도서관은 "완결된 이야기 한 편"이라며 내걸었는데
    같은 갈래가 계속 자라면, 책과 이야기가 서로 다른 것이 되어 버린다
    """
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    # 끝맺은 사람에게도, 이야기를 시작한 작가에게도 막힌다
    for who in ("writer", "creator"):
        acting(branch[who])

        refused = client.delete(f"/api/sentences/{branch['tail']}/ending")

        assert refused.status_code == 409, f"{who}: {refused.text}"
        assert code(refused) == "ENDING_LOCKED"

    # 펴내지 않은 갈래의 끝은 여전히 거둘 수 있다 — 막는 것은 잠금이지 끝 표시가 아니다
    acting(branch["creator"])
    assert client.post(f"/api/sentences/{branch['side']}/ending").status_code == 200
    assert client.delete(f"/api/sentences/{branch['side']}/ending").status_code == 200


def test_every_sentence_of_a_book_says_it_is_locked(client, acting, db_conn, db_session, branch):
    """화면이 [삭제]를 안 내보내려면 **문장마다** 잠김을 알아야 한다 (D-107)

    가지 가운데 문장도 잠기는데, 그건 바깥에서 알 길이 없다 →
    끝 문장에서만 숨기면 가운데 문장에서는 눌러 봐야 거절을 받는다
    """
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    acting(branch["writer"])
    on_branch = client.get(f"/api/sentences/{branch['tail']}/path").json()["items"]
    off_branch = client.get(f"/api/sentences/{branch['side']}/path").json()["items"]

    assert [item["locked"] for item in on_branch] == [True] * len(on_branch)
    # 옆 가지는 책에 안 들어갔으므로 그 끝은 잠기지 않는다 (첫 문장은 공통이라 잠김)
    assert off_branch[-1]["locked"] is False


def test_a_locked_sentence_cannot_be_deleted(client, acting, db_conn, db_session, branch):
    """쓴 사람도 못 지운다 — 지우면 도서관의 책이 바뀐다 (D-107)"""
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    acting(branch["writer"])
    refused = client.delete(f"/api/sentences/{branch['tail']}")

    assert refused.status_code == 409
    assert code(refused) == "SENTENCE_LOCKED"
    # 옆 가지 문장은 여전히 지울 수 있다 (잠금은 가지에만 걸렸다)
    acting(branch["sider"])
    assert client.delete(f"/api/sentences/{branch['side']}").json() == {"status": "removed"}


def test_a_sentence_folded_by_reports_stays_readable_inside_the_book(
    client, acting, db_conn, db_session, branch
):
    """신고로 접혀도 **책 안에서는 그대로 보인다** (D-19 — PM 결정 2026-12-07)

    문장과 책은 별개다: 이야기 쪽(`/s/번호`)에서는 가려지지만, 완성된 작품을 신고 다섯 건으로
    구멍 내지는 않는다. 가려야 할 글이면 **책째로** 가린다 (운영자가 판단, D-19 결정 5·6).
    이 규칙은 D-107 때와 반대다 — 약관 제20조의2 ⑦도 함께 바뀐다
    """
    book = publish(client, acting, db_conn, db_session, branch, branch["tail"])

    for number in range(settings.reports_to_fold):
        reporter = branch["person"](f"신고이{number}")
        acting(reporter)
        sent = client.post(
            f"/api/sentences/{branch['tail']}/reports",
            json={"reason": "abuse", "detail": "욕을 했어요"},
        )
        assert sent.status_code == 201, sent.text

    db_session.expire_all()
    acting(branch["creator"])
    folded = client.get(f"/api/books/{book['book_id']}").json()
    last = folded["items"][-1]

    assert (last["id"], last["status"]) == (branch["tail"], "folded")
    assert last["content"] is not None
    # 같은 문장이 이야기 쪽에서는 가려진다 (책만 예외)
    in_story = client.get(f"/api/sentences/{branch['tail']}/path").json()["items"][-1]
    assert in_story["content"] is None
    # 가려도 책의 문장 수는 그대로 (자리가 사라지지 않았다)
    assert len(folded["items"]) == 4


# ── 6. 도서관 ──


def test_the_library_lists_the_published_books_newest_first(
    client, acting, db_conn, db_session, branch
):
    """목록 한 줄에 카드가 필요한 것이 다 있어야 한다 (제목 · 끝 문장 · 문장 수 · 작가 수 · 펴낸 때)"""
    publish(client, acting, db_conn, db_session, branch, branch["tail"])
    publish(client, acting, db_conn, db_session, branch, branch["boss_leaf"])

    listed = library(client)

    assert listed["total"] == 2
    assert (listed["page"], listed["size"]) == (1, 20)
    # 나중에 펴낸 것이 위 (옆 가지 책 → 긴 가지 책 순서로 펴냈다)
    assert [item["ending_sentence_id"] for item in listed["items"]] == [
        branch["boss_leaf"],
        branch["tail"],
    ]
    novel = listed["items"][1]
    assert novel["story"]["title"] == "제목"
    assert novel["ending"] == "그리고 이야기는 여기서 끝났다."
    assert novel["ending_status"] == "active"
    # 첫 문장 → mid → gap(지워진 자리) → tail = 네 문장, 작가는 창시자·이어쓴이·구멍이 셋
    assert (novel["sentence_count"], novel["author_count"]) == (4, 3)
    assert novel["deleted_count"] == 1
    assert novel["published_at"] is not None


def test_one_book_is_the_whole_branch_in_order(client, acting, db_conn, db_session, branch):
    """책을 펴면 첫 문장부터 끝까지 차례대로 — 읽기 화면이 쓰는 그 경로와 같은 모양 (D-107)

    펴내기 전에 지워진 문장은 자리만 남고 본문이 비어 온다
    → 화면이 "(삭제된 문장입니다)"를 그릴 수 있다
    """
    book = publish(client, acting, db_conn, db_session, branch, branch["tail"])

    opened = client.get(f"/api/books/{book['book_id']}")

    assert opened.status_code == 200, opened.text
    body = opened.json()
    assert body["story"]["title"] == "제목"
    assert [item["id"] for item in body["items"]] == [
        branch["root"],
        branch["mid"],
        branch["gap"],
        branch["tail"],
    ]
    assert [item["depth"] for item in body["items"]] == [0, 1, 2, 3]
    hole = body["items"][2]
    assert (hole["status"], hole["content"], hole["author_nickname"]) == ("deleted", None, None)
    assert body["items"][-1]["content"] == "그리고 이야기는 여기서 끝났다."
    assert (body["sentence_count"], body["deleted_count"]) == (4, 1)


def test_a_missing_book_is_a_404(client):
    response = client.get("/api/books/999999")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "BOOK_NOT_FOUND"


@contextmanager
def counting(db_conn):
    """이 블록 안에서 DB로 나간 질의를 센다 (거래 표시는 질의가 아니므로 뺌)

    가지를 거슬러 올라가는 질의는 WITH RECURSIVE로 시작한다 → **WITH도 세야** 한다.
    (다른 테스트의 같은 손놀림은 SELECT만 세는데, 그러면 가지 질의가 책마다 하나씩 늘어도 안 보인다)
    """
    sent: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith(("SELECT", "INSERT", "UPDATE", "DELETE", "WITH")):
            sent.append(statement)

    event.listen(db_conn.engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(db_conn.engine, "before_cursor_execute", record)


def test_the_counting_helper_sees_the_branch_queries(client, acting, db_conn, db_session, branch):
    """이 파일의 질의 세기가 가지 질의(WITH RECURSIVE)를 놓치지 않는지 — 아래 두 테스트의 바탕

    이것이 거짓이면 "질의가 늘지 않는다"는 아래 테스트가 아무것도 지키지 못한다
    """
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    with counting(db_conn) as sent:
        library(client)

    assert any(statement.lstrip().upper().startswith("WITH") for statement in sent)


def test_more_books_do_not_mean_more_queries(client, acting, db_conn, db_session, branch):
    """책마다 가지를 거슬러 올라가면 책 수만큼 질의가 늘어난다 → 한 번에 묶어 세야 한다

    책 1권일 때와 4권일 때를 **견주어** 센다 (외울 숫자가 없어도 늘어난 것은 보인다)
    """
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    with counting(db_conn) as few:
        assert library(client)["total"] == 1

    for number in range(3):
        leaf = branch["write"](branch["creator"], branch["root"], f"{number + 1}번째 끝이다.", 1)
        publish(client, acting, db_conn, db_session, branch, leaf)

    with counting(db_conn) as more:
        assert library(client)["total"] == 4

    assert len(more) == len(few)


# ── 7. 알림 (열째·열한째 종류, D-107) ──


def inbox_of(client, acting, who: int, kind: str) -> list[dict]:
    acting(who)
    items = client.get("/api/me/notifications").json()["items"]
    return [item for item in items if item["kind"] == kind]


def test_the_vote_opened_notice_reaches_the_roster_with_the_hole_count(client, acting, branch):
    """PM 결정: 투표하는 사람은 **구멍이 몇 개인 책인지** 알고 찬반을 눌러야 한다 (D-107)

    명단 모두에게 한 줄씩, 올린 사람만 빼고 (자기가 한 일이므로)
    """
    ended_and_proposed(client, acting, branch)

    told = inbox_of(client, acting, branch["writer"], "book_vote_opened")
    assert len(told) == 1
    assert (told[0]["sentence_id"], told[0]["story_id"]) == (branch["tail"], branch["story"])
    assert told[0]["actor_nickname"] == "author"
    assert (told[0]["group"], told[0]["unread"]) == ("sentence", True)
    # 이 가지에는 지워진 문장이 한 자리 있다 → 투표 전에 알려 준다
    assert told[0]["deleted_count"] == 1

    # 명단의 나머지에게도 한 줄씩
    for who in (branch["boss"], branch["gapper"]):
        assert len(inbox_of(client, acting, who, "book_vote_opened")) == 1
    # 올린 사람(창시자)에게는 없고, 명단 밖에도 없다
    assert inbox_of(client, acting, branch["creator"], "book_vote_opened") == []
    for outsider in (branch["sider"], branch["other"]):
        assert inbox_of(client, acting, outsider, "book_vote_opened") == []


def test_other_kinds_carry_no_hole_count(client, acting, branch):
    """구멍 수는 펴내기 투표 알림에만 붙는다 (다른 줄에 숫자가 붙으면 화면이 뜻을 오해한다)"""
    end(client, acting, branch["writer"], branch["tail"])

    told = inbox_of(client, acting, branch["gapper"], "branch_ended")

    assert len(told) == 1
    assert told[0]["deleted_count"] is None


def test_a_switched_off_vote_notice_stays_quiet(client, acting, branch):
    """끈 사람에게는 쌓이지 않는다 — 문(notify)이 막는 일을 펴내기가 비켜 가지 않는지"""
    acting(branch["writer"])
    client.put("/api/me/notification-settings/book_vote_opened", json={"enabled": False})

    ended_and_proposed(client, acting, branch)

    assert inbox_of(client, acting, branch["writer"], "book_vote_opened") == []


def test_the_published_notice_reaches_the_whole_roster(client, acting, db_conn, db_session, branch):
    """책이 되었다는 소식은 명단 모두에게 — 올린 사람도 받는다

    창이 닫혀서 결정된 일이라 "그 일을 한 사람"이 없다 (읽다가 결정을 몰고 온 사람은
    아무 일도 하지 않았으므로 그 사람 이름이 뜨면 거짓이 된다)
    """
    publish(client, acting, db_conn, db_session, branch, branch["tail"])

    for who in (branch["creator"], branch["writer"], branch["boss"], branch["gapper"]):
        told = inbox_of(client, acting, who, "book_published")
        assert len(told) == 1, who
        assert told[0]["sentence_id"] == branch["tail"]
        assert told[0]["actor_nickname"] is None
        assert told[0]["group"] == "sentence"
    assert inbox_of(client, acting, branch["sider"], "book_published") == []


ADD_VOTE_NOTICE = text(
    "INSERT INTO notifications (user_id, kind, actor_id, story_id, sentence_id) "
    "VALUES (:user, 'book_vote_opened', :actor, :story, :sentence)"
)


def test_more_vote_notices_do_not_mean_more_queries(client, acting, db_conn, db_session, branch):
    """구멍 수는 알림함을 **읽을 때** 세므로, 줄마다 세면 알림 수만큼 질의가 늘어난다

    → 쪽에 실린 가지를 한 번에 묶어 센다. 한 줄일 때와 세 줄일 때를 견주어 센다
    """

    def notice(sentence_id: int) -> None:
        db_conn.execute(
            ADD_VOTE_NOTICE,
            {
                "user": branch["other"],
                "actor": branch["creator"],
                "story": branch["story"],
                "sentence": sentence_id,
            },
        )

    acting(branch["other"])
    notice(branch["tail"])
    with counting(db_conn) as one:
        assert len(client.get("/api/me/notifications").json()["items"]) == 1

    notice(branch["side"])
    notice(branch["boss_leaf"])
    with counting(db_conn) as three:
        assert len(client.get("/api/me/notifications").json()["items"]) == 3

    assert len(three) == len(one)


# ── 7. 운영자 조치 (D-19) ──
#
# 책에는 자동 접힘이 없다 — 신고는 쌓이기만 하고 **운영자가 보고 가린다**.
# 책 한 권에 여러 작가의 문장이 통째로 들어 있어, 몇 사람이 짜면 남의 작품을 지울 수 있고
# 작가들의 펴내기 투표를 신고 몇 건이 뒤집는 모양이 되기 때문


@pytest.fixture
def operator(monkeypatch, branch, acting):
    """창시자를 운영자로 둠 (설정 한 줄 — DB에 관리자 칸이 없다, D-19)"""
    monkeypatch.setattr(settings, "operator_user_ids", str(branch["creator"]))
    acting(branch["creator"])
    return branch["creator"]


def report_book(client, acting, who, book_id, detail="신고 사유입니다"):
    acting(who)
    return client.post(
        f"/api/books/{book_id}/reports", json={"reason": "privacy", "detail": detail}
    )


def shelf(client) -> list[int]:
    return [book["id"] for book in client.get("/api/books").json()["items"]]


def test_a_member_can_report_a_book_but_it_does_not_hide_itself(
    client, acting, db_conn, db_session, branch, monkeypatch
):
    """신고는 **쌓이기만** 한다 — 문장·글과 달리 기준을 넘겨도 저절로 가려지지 않는다"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]

    for number in range(settings.reports_to_fold + 1):
        who = branch["person"](f"책신고이{number}")
        assert report_book(client, acting, who, book_id).status_code == 201

    acting(branch["creator"])
    assert book_id in shelf(client)
    assert client.get(f"/api/books/{book_id}").status_code == 200


def test_the_same_member_reports_a_book_once(client, acting, db_conn, db_session, branch):
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    who = branch["person"]("한번만")
    report_book(client, acting, who, book_id)

    again = report_book(client, acting, who, book_id)

    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "ALREADY_REPORTED"


def test_reported_books_wait_in_their_own_line(
    client, acting, db_conn, db_session, branch, operator
):
    """운영자 목록에서 문장·글과 **따로** 뜬다 (보지 않으면 아무 일도 일어나지 않으므로)"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    report_book(client, acting, branch["person"]("책신고이"), book_id)

    acting(branch["creator"])
    books = client.get("/api/admin/reports").json()["books"]

    assert [(row["id"], row["report_count"], row["hidden"]) for row in books] == [
        (book_id, 1, False)
    ]
    # 책이 여러 사람의 것이라는 사실이 판단에 들어가야 한다
    assert "외" in books[0]["authors"]


def test_the_operator_hides_a_book_and_can_let_it_back(
    client, acting, db_conn, db_session, branch, operator
):
    """가려진 책은 책꽂이에서 빠지고, 주소를 아는 사람에게는 까닭을 알려 준다"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]

    hidden = client.put(f"/api/admin/books/{book_id}/hidden", json={"reason": "확인용"})
    assert hidden.json()["hidden"] is True
    assert shelf(client) == []
    gone = client.get(f"/api/books/{book_id}")
    assert gone.status_code == 404
    assert gone.json()["detail"]["code"] == "BOOK_HIDDEN"
    # 가린 것은 책뿐 — 그 갈래를 이야기 쪽에서 읽는 것은 그대로다 (문장과 책은 별개)
    assert client.get(f"/api/sentences/{branch['tail']}/path").status_code == 200

    client.delete(f"/api/admin/books/{book_id}/hidden")
    assert shelf(client) == [book_id]


def test_hiding_a_book_tells_everyone_who_wrote_in_it(
    client, acting, db_conn, db_session, branch, operator
):
    """책을 가리면 그 가지에 문장을 쓴 작가 **모두에게** 사유와 함께 간다 (2026-12-13 PM 결정)

    책 한 권은 여럿의 것이라 한 사람에게만 알릴 수가 없다.
    가리킬 곳은 가지의 **끝 문장** — 책은 열 수 없지만 가지는 그대로 읽히므로
    """
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    acting(operator)

    client.put(f"/api/admin/books/{book_id}/hidden", json={"reason": "광고가 섞여 있어요"})

    for who in ("writer", "gapper"):
        told = inbox_of(client, acting, branch[who], "book_hidden")
        assert len(told) == 1, who
        assert told[0]["reason"] == "광고가 섞여 있어요"
        # 누가 가렸는지는 담지 않는다 (신고 처리·이용 제한과 같은 규칙)
        assert told[0]["actor_nickname"] is None
        assert told[0]["sentence_id"] == branch["tail"]
    # 옆 가지에만 쓴 사람의 책이 아니다
    assert inbox_of(client, acting, branch["sider"], "book_hidden") == []
    # 누른 사람에게는 자기가 한 일을 알리지 않는다 (운영자도 이 가지의 작가다)
    assert inbox_of(client, acting, operator, "book_hidden") == []


def test_a_book_cannot_be_hidden_without_a_reason(
    client, acting, db_conn, db_session, branch, operator
):
    """사유가 없으면 가리지 않는다 — 통지할 말이 없는 조치를 만들지 않기 위해 (빈칸도 안 됨)"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    acting(operator)

    refused = client.put(f"/api/admin/books/{book_id}/hidden", json={"reason": "   "})

    assert refused.status_code == 422
    assert shelf(client) == [book_id]
    assert inbox_of(client, acting, branch["writer"], "book_hidden") == []


def test_letting_a_book_back_tells_nobody(client, acting, db_conn, db_session, branch, operator):
    """다시 보이게 할 때는 알리지 않는다 — 책꽂이에 돌아와 있는 것이 곧 알림이다"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    acting(operator)
    client.put(f"/api/admin/books/{book_id}/hidden", json={"reason": "확인용"})

    acting(operator)
    client.delete(f"/api/admin/books/{book_id}/hidden")

    # 가릴 때 간 한 줄뿐
    assert len(inbox_of(client, acting, branch["writer"], "book_hidden")) == 1


def test_taking_a_book_back_unlocks_the_branch(
    client, acting, db_conn, db_session, branch, operator
):
    """거두면 잠금도 함께 풀린다 — 잠근 까닭(책과 달라지지 않게)이 사라졌으므로"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    acting(branch["writer"])
    assert client.delete(f"/api/sentences/{branch['tail']}").status_code == 409

    acting(branch["creator"])
    assert client.delete(f"/api/admin/books/{book_id}").json()["removed_at"] is not None

    assert shelf(client) == []
    acting(branch["writer"])
    assert client.delete(f"/api/sentences/{branch['tail']}").status_code == 200


def test_a_branch_whose_book_was_taken_back_can_be_published_again(
    client, acting, db_conn, db_session, branch, operator
):
    """거둔 갈래는 **다시 펴낼 수 있다** (부결된 가지를 다시 올리는 것과 같은 결)"""
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]
    acting(branch["creator"])
    client.delete(f"/api/admin/books/{book_id}")

    again = propose(client, acting, branch["creator"], branch["tail"])

    assert again.status_code == 201, again.text


def test_a_sentence_the_operator_hid_is_hidden_in_the_book_too(
    client, acting, db_conn, db_session, branch, operator
):
    """자동 접힘은 책에 남지만, **운영자가 직접 가린 것**은 책에서도 가린다 (D-19 결정 8)

    운영자가 가린 글은 보통 불법 정보·개인정보다. 그것까지 도서관에 남으면 가릴 방법이
    책 전체를 가리는 것뿐이 되고, 죄 없는 작가들의 글까지 함께 사라진다
    """
    book_id = publish(client, acting, db_conn, db_session, branch, branch["tail"])["book_id"]

    acting(branch["creator"])
    client.post(
        "/api/admin/moderate",
        json={"kind": "sentence", "id": branch["tail"], "action": "fold", "reason": "확인용"},
    )

    db_session.expire_all()
    last = client.get(f"/api/books/{book_id}").json()["items"][-1]
    assert (last["status"], last["content"]) == ("folded", None)

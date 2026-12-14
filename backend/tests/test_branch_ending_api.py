"""가지 끝맺기 (D-105)

이야기(스토리)는 갈라지므로 끝도 여러 개다 → 끝맺는 것은 **가지 하나**이고, 다른 가지는 계속 자란다.

- 끝맺을 수 있는 사람: 그 문장을 쓴 작가 · 이야기를 시작한 작가 (이야기 관리자는 못 함, D-91)
- 끝은 가지의 **잎**에만 붙는다 (뒤에 살아 있는 문장이 있으면 끝이 아니다)
- 끝맺은 문장 뒤에는 이어 쓸 수 없고, 표시를 거두면 다시 쓸 수 있다
- 끝맺으면 그 가지에 문장을 쓴 작가 모두에게 한 번씩 알린다 (옆 가지 작가에게는 알리지 않음)
- 이야기 목록은 그 이야기가 가진 결말 수를 함께 보낸다 — 결말이 늘어도 질의 수는 그대로여야 한다
"""

from contextlib import contextmanager

import pytest
from sqlalchemy import event, text

ADD_USER = text(
    "INSERT INTO users (provider, provider_user_id, nickname) "
    "VALUES ('google', :sub, :nickname) RETURNING id"
)
ADD_SENTENCE = text(
    "INSERT INTO sentences (story_id, parent_id, author_id, content, depth) "
    "VALUES (:story, :parent, :author, :content, :depth) RETURNING id"
)
MAKE_MANAGER = text("INSERT INTO story_managers (story_id, user_id) VALUES (:story, :user)")
SET_STATUS = text("UPDATE sentences SET status = :status WHERE id = :id")


@pytest.fixture
def acting(client, db_session, seed):
    """로그인한 사람을 테스트 중간에 바꿈 (끝맺기는 "누가 눌렀는지"가 규칙의 전부다)"""
    from app.deps import get_current_user
    from app.main import app
    from app.models import User

    def act_as(user_id: int) -> None:
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, user_id)

    yield act_as
    act_as(seed["author"])


@pytest.fixture
def branch(client, db_conn, seed, acting):
    """가지가 둘인 이야기 — 끝맺을 가지와, 끝과 상관없는 옆 가지

    root(창시자) ─┬─ mid(이어쓴이) ── tail(이어쓴이)
                  └─ side(옆가지이)

    창시자는 seed의 author(로그인한 사람)이고, 문장은 API를 거치지 않고 심는다
    (하루 제한·알림을 끌어들이지 않고 가지 모양만 만들려고)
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
    sider = person("옆가지이")
    mid = write(writer, root, "이어 쓴 가운데 문장이다.", 1)
    return {
        "story": story_id,
        "root": root,
        "creator": seed["author"],
        "writer": writer,
        "sider": sider,
        "other": person("남이"),
        "mid": mid,
        "tail": write(writer, mid, "그리고 이야기는 여기서 끝났다.", 2),
        "side": write(sider, root, "옆 가지로 이야기가 갈라졌다.", 1),
        "person": person,
        "write": write,
    }


def end(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.post(f"/api/sentences/{sentence_id}/ending")


def undo(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.delete(f"/api/sentences/{sentence_id}/ending")


def code(response) -> str:
    return response.json()["detail"]["code"]


def children_of(client, parent_id: int) -> dict[int, dict]:
    items = client.get(f"/api/sentences/{parent_id}/children").json()["items"]
    return {item["id"]: item for item in items}


# ── 1. 끝맺을 수 있는 사람 ──


def test_the_author_of_the_sentence_can_mark_it(client, acting, branch):
    """자기가 쓴 문장은 자기 손으로 끝맺을 수 있다 (D-105의 출발점)"""
    response = end(client, acting, branch["writer"], branch["tail"])

    assert response.status_code == 200, response.text
    body = response.json()
    # 돌려주는 모양이 문장 하나와 같아야 화면이 그 자리만 바꿔 끼울 수 있다
    assert (body["id"], body["ended"]) == (branch["tail"], True)
    assert body["ended_at"] is not None
    assert body["content"] == "그리고 이야기는 여기서 끝났다."


def test_the_story_starter_can_mark_someone_elses_sentence(client, acting, branch):
    """이야기를 시작한 작가는 남이 쓴 잎도 끝맺을 수 있다"""
    response = end(client, acting, branch["creator"], branch["tail"])

    assert response.status_code == 200, response.text
    assert response.json()["ended"] is True


def test_a_third_party_cannot_mark_it(client, acting, branch):
    """지나가는 사람이 남의 이야기를 끝낼 수 있으면 그것은 더 이상 릴레이가 아니다"""
    response = end(client, acting, branch["other"], branch["tail"])

    assert response.status_code == 403
    assert code(response) == "ENDING_NOT_ALLOWED"
    assert children_of(client, branch["mid"])[branch["tail"]]["ended"] is False


def test_a_story_manager_cannot_mark_it(client, db_conn, acting, branch):
    """관리자가 하는 일은 소통 공간의 글 고정·해제뿐이다 (D-91) — 이야기를 끝내는 권한이 아니다"""
    boss = branch["person"]("관리자이")
    branch["write"](boss, branch["root"], "관리자도 한 문장 썼다.", 1)
    db_conn.execute(MAKE_MANAGER, {"story": branch["story"], "user": boss})

    response = end(client, acting, boss, branch["tail"])

    assert response.status_code == 403
    assert code(response) == "ENDING_NOT_ALLOWED"


def test_marking_the_same_sentence_twice_is_refused(client, acting, branch):
    """이미 끝인 문장을 또 끝맺으면 끝맺은 사람·시각이 조용히 덮인다 → 막는다"""
    first = end(client, acting, branch["writer"], branch["tail"]).json()
    again = end(client, acting, branch["creator"], branch["tail"])

    assert again.status_code == 409
    assert code(again) == "ALREADY_ENDED"
    # 처음 표시가 그대로 남아 있어야 한다 (덮이지 않았다)
    assert children_of(client, branch["mid"])[branch["tail"]]["ended_at"] == first["ended_at"]


def test_a_missing_or_hidden_sentence_is_404(client, db_conn, acting, branch):
    """없는 문장과 숨겨진(removed) 문장은 다른 문장 API와 같은 404"""
    db_conn.execute(SET_STATUS, {"status": "removed", "id": branch["side"]})

    for response in (
        end(client, acting, branch["creator"], 999999),
        end(client, acting, branch["creator"], branch["side"]),
    ):
        assert response.status_code == 404
        assert code(response) == "SENTENCE_NOT_FOUND"


# ── 2. 끝은 잎에만 ──


def test_a_hidden_sentence_cannot_be_the_end(client, acting, db_conn, db_session, branch):
    """끝이 "신고 처리된 문장입니다."인 가지를 완결된 소설이라 부를 수는 없다

    나중에 도서관에 펴낼 단위가 바로 이 가지이므로(D-107), 끝은 읽을 수 있는 문장이어야 한다
    """

    def set_status(status: str) -> None:
        db_conn.execute(SET_STATUS, {"status": status, "id": branch["tail"]})
        # 테스트는 요청끼리 세션을 함께 쓰므로, 앞 요청이 읽어 둔 값을 잊게 한다
        # (실제 서비스는 요청마다 새 세션이라 이럴 일이 없다)
        db_session.expire_all()

    for hidden in ("folded", "deleted"):
        set_status(hidden)

        response = end(client, acting, branch["writer"], branch["tail"])

        assert response.status_code == 409, f"{hidden}: {response.text}"
        assert code(response) == "ENDING_NOT_READABLE"

    # 다시 보이게 하면 끝맺을 수 있다 — 막는 것은 상태이지 문장이 아니다
    set_status("active")
    again = end(client, acting, branch["writer"], branch["tail"])
    assert again.status_code == 200, again.text


def test_a_sentence_with_a_living_child_cannot_be_marked(client, acting, branch):
    """뒤로 이야기가 이어지고 있으면 그 문장은 끝이 아니다"""
    response = end(client, acting, branch["writer"], branch["mid"])

    assert response.status_code == 409
    assert code(response) == "ENDING_HAS_CHILDREN"


def test_a_sentence_whose_only_child_was_removed_can_be_marked(client, acting, branch):
    """지워져 흔적도 없는(removed) 문장은 없는 문장 → 그 앞 문장은 다시 잎이 된다"""
    acting(branch["writer"])
    gone = client.delete(f"/api/sentences/{branch['tail']}")
    assert gone.json() == {"status": "removed"}

    response = end(client, acting, branch["writer"], branch["mid"])

    assert response.status_code == 200, response.text
    assert response.json()["ended"] is True


# ── 3. 끝맺은 문장 뒤에는 이어 쓸 수 없음 ──


def test_writing_past_an_ending_is_refused_until_the_mark_is_taken_back(client, acting, branch):
    """끝 표시의 쓸모가 여기 다 들어 있다 — 막고, 거두면 다시 열린다"""
    end(client, acting, branch["writer"], branch["tail"])

    acting(branch["other"])
    refused = client.post(
        f"/api/sentences/{branch['tail']}/children", json={"content": "끝난 뒤에 이어 쓴다."}
    )

    assert refused.status_code == 409
    assert code(refused) == "PARENT_ENDED"
    assert "끝" in refused.json()["detail"]["message"]

    undone = undo(client, acting, branch["writer"], branch["tail"])
    assert (undone.status_code, undone.json()["ended"], undone.json()["ended_at"]) == (
        200,
        False,
        None,
    )

    acting(branch["other"])
    written = client.post(
        f"/api/sentences/{branch['tail']}/children", json={"content": "끝난 뒤에 이어 쓴다."}
    )
    assert written.status_code == 201, written.text


def test_deleting_is_untouched_by_the_mark(client, acting, branch):
    """끝맺기는 지우기에 끼어들지 않는다 (D-105) — 끝맺은 문장도 쓴 사람이 지울 수 있다"""
    end(client, acting, branch["writer"], branch["tail"])

    acting(branch["writer"])
    assert client.delete(f"/api/sentences/{branch['tail']}").json() == {"status": "removed"}


# ── 4. 거두는 사람 ──


def test_only_the_marker_or_the_story_starter_can_undo_it(client, acting, branch):
    """표시한 사람이 아니면 못 거둔다 — 다만 창시자에게는 열려 있다

    창시자에게도 열어 두는 까닭: 표시한 사람이 나중에 탈퇴하면
    그 가지를 아무도 되돌릴 수 없게 되므로 (D-105)
    """
    end(client, acting, branch["writer"], branch["tail"])

    stranger = undo(client, acting, branch["other"], branch["tail"])
    assert stranger.status_code == 403
    assert code(stranger) == "ENDING_REMOVE_NOT_ALLOWED"

    assert undo(client, acting, branch["creator"], branch["tail"]).status_code == 200


def test_the_sentences_author_cannot_undo_someone_elses_mark(client, acting, branch):
    """창시자가 끝맺었다면, 그 문장을 쓴 작가라도 혼자 되돌릴 수는 없다 (표시한 사람 기준)"""
    end(client, acting, branch["creator"], branch["tail"])

    response = undo(client, acting, branch["writer"], branch["tail"])

    assert response.status_code == 403
    assert code(response) == "ENDING_REMOVE_NOT_ALLOWED"


def test_undoing_what_was_never_marked_is_refused(client, acting, branch):
    """표시가 없으면 거둘 것도 없다 → 조용히 성공하지 않고 까닭을 알려 준다"""
    response = undo(client, acting, branch["creator"], branch["tail"])

    assert response.status_code == 409
    assert code(response) == "NOT_ENDED"


# ── 5. 알림 (아홉째 종류, D-105) ──


def inbox_of(client, acting, who: int, kind: str = "branch_ended") -> list[dict]:
    acting(who)
    items = client.get("/api/me/notifications").json()["items"]
    return [item for item in items if item["kind"] == kind]


def test_marking_tells_each_writer_on_the_branch_exactly_once(client, acting, branch):
    """끝난 가지에 문장을 쓴 사람들에게만, 한 사람에게 한 줄씩

    이어쓴이는 그 가지에 세 문장을 썼지만 알림은 한 줄 (세 줄이면 알림함이 같은 소식으로 찬다).
    옆 가지에만 쓴 사람은 자기 이야기가 끝난 것이 아니므로 알림이 없어야 한다
    """
    second = branch["person"]("보탠이")
    deeper = branch["write"](second, branch["tail"], "한 사람이 더 보탰다.", 3)
    last = branch["write"](branch["writer"], deeper, "이어쓴이가 또 썼다.", 4)

    marked = end(client, acting, branch["creator"], last)
    assert marked.status_code == 200, marked.text

    told = inbox_of(client, acting, branch["writer"])
    assert len(told) == 1
    assert (told[0]["sentence_id"], told[0]["story_id"]) == (last, branch["story"])
    assert told[0]["actor_nickname"] == "author"
    assert (told[0]["group"], told[0]["unread"]) == ("sentence", True)
    assert told[0]["preview"] == "이어쓴이가 또 썼다."

    assert len(inbox_of(client, acting, second)) == 1
    # 끝맺은 사람(창시자)은 그 가지에 첫 문장을 썼지만 자기가 한 일이므로 알림이 없다
    assert inbox_of(client, acting, branch["creator"]) == []
    # 옆 가지에만 쓴 사람에게는 알리지 않는다
    assert inbox_of(client, acting, branch["sider"]) == []


def test_a_switched_off_branch_ending_notification_stays_quiet(client, acting, branch):
    """끈 사람에게는 쌓이지 않는다 — 문(notify)이 막는 일을 끝맺기가 비켜 가지 않는지"""
    acting(branch["writer"])
    client.put("/api/me/notification-settings/branch_ended", json={"enabled": False})

    end(client, acting, branch["creator"], branch["tail"])

    assert inbox_of(client, acting, branch["writer"]) == []


# ── 6. 이야기가 가진 결말 수 ──


def ending_count(client, story_id: int) -> tuple[int, int]:
    """목록이 말하는 수와 이야기 하나가 말하는 수 (둘이 다르면 어느 쪽이 거짓말이 된다)"""
    listed = next(
        item for item in client.get("/api/stories").json()["items"] if item["id"] == story_id
    )
    one = client.get(f"/api/stories/{story_id}").json()
    return listed["ending_count"], one["ending_count"]


def test_the_story_reports_how_many_endings_it_has(client, acting, branch):
    """갈라진 이야기에는 결말이 여럿이다 → "완결 여부"가 아니라 개수를 센다"""
    assert ending_count(client, branch["story"]) == (0, 0)

    end(client, acting, branch["writer"], branch["tail"])
    assert ending_count(client, branch["story"]) == (1, 1)

    end(client, acting, branch["sider"], branch["side"])
    assert ending_count(client, branch["story"]) == (2, 2)

    # 표시를 거두면 결말도 하나 줄어든다
    undo(client, acting, branch["sider"], branch["side"])
    assert ending_count(client, branch["story"]) == (1, 1)


@contextmanager
def counting(db_conn):
    """이 블록 안에서 DB로 나간 질의를 센다

    SAVEPOINT 같은 거래 표시는 질의가 아니므로 뺌 — 테스트 세션이 맨 처음 한 번만 남기는 것이라,
    세지 않으면 "먼저 센 쪽"만 한 줄 많아져 비교가 어긋난다
    """
    sent: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith(("SELECT", "INSERT", "UPDATE", "DELETE")):
            sent.append(statement)

    event.listen(db_conn.engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(db_conn.engine, "before_cursor_execute", record)


def test_more_endings_do_not_mean_more_queries(client, db_conn, acting, branch):
    """결말마다 한 번 물으면 결말 수만큼 질의가 늘어난다 → 목록의 묶음 질의에 딸려 와야 한다

    결말 1개일 때와 4개일 때를 **견주어** 센다 (외울 숫자가 없어도 늘어난 것은 보인다)
    """
    end(client, acting, branch["writer"], branch["tail"])

    with counting(db_conn) as few:
        assert ending_count(client, branch["story"])[0] == 1

    for number in range(3):
        leaf = branch["write"](branch["creator"], branch["root"], f"{number + 1}번째 끝이다.", 1)
        assert end(client, acting, branch["creator"], leaf).status_code == 200

    with counting(db_conn) as more:
        assert ending_count(client, branch["story"])[0] == 4

    assert len(more) == len(few)


# ── 7. 표시가 화면까지 오는지 ──


def test_the_mark_shows_up_on_the_sentence_and_on_the_map(client, acting, branch):
    """표시가 읽기 화면과 지도에 함께 와야 "완결"을 그릴 수 있다 (지도는 점을 다르게 그림)"""
    marked = end(client, acting, branch["writer"], branch["tail"]).json()

    shown = children_of(client, branch["mid"])[branch["tail"]]
    assert (shown["ended"], shown["ended_at"]) == (True, marked["ended_at"])

    path = client.get(f"/api/sentences/{branch['tail']}/path").json()["items"]
    assert [item["ended"] for item in path] == [False, False, True]

    nodes = {
        node["id"]: node
        for node in client.get(f"/api/stories/{branch['story']}/map").json()["items"]
    }
    assert (nodes[branch["tail"]]["ended"], nodes[branch["tail"]]["ended_at"]) == (
        True,
        marked["ended_at"],
    )
    # 끝맺지 않은 점에는 표시가 없다 (지도 전체가 끝난 것처럼 보이면 안 된다)
    assert (nodes[branch["root"]]["ended"], nodes[branch["root"]]["ended_at"]) == (False, None)
    assert nodes[branch["side"]]["ended"] is False

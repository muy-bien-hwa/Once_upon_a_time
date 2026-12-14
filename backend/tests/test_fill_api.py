"""끼워넣기 — 지워진 문장 자리를 다른 작가의 문장으로 채우기 (D-108)

- 자리: `deleted`이면서 잠기지 않은 자리만 (펴낸 책 안의 빈자리는 영영 빈자리, D-107)
- **여는 버튼이 없다** — 첫 후보가 7일 모집을 연다 → 후보 0개인 모집은 존재하지 않는다
- 투표할 수 있는 사람 = 로그인한 누구나 / 한 사람 한 표 / 자기 후보에는 못 줌
- 성립 = **1등이 하나뿐일 때만**. 0표거나 동점이면 빈자리로 남고 곧바로 다시 모집할 수 있다
- 기간이 지난 모집은 **누군가 그 가지를 읽을 때** 그 요청 안에서 결정된다 (일꾼이 없으므로)
- 성립하면 옛 줄은 `removed` → 그 작가의 점수가 내려간다 (D-108 6-다, PM이 알고 고른 길)
- 결과는 관리자 봇이 소통 공간에 글로 남긴다 (낙선 후보는 **내용만**, 이름은 안 적음)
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
# 기간이 지난 것으로 만들어 "7일 뒤"를 흉내 냄 (테스트가 7일을 기다릴 수는 없으므로)
CLOSE_WINDOW = text("UPDATE fill_rounds SET closes_at = now() - interval '1 day' WHERE id = :id")
LOCK_BRANCH = text("UPDATE sentences SET locked_at = now() WHERE id = :id")
SLOT = text("SELECT status, locked_at FROM sentences WHERE id = :id")
KIDS = text("SELECT id, parent_id, depth FROM sentences WHERE parent_id = :id")
ROUNDS = text("SELECT id, outcome, winner_id FROM fill_rounds WHERE sentence_id = :id ORDER BY id")


@pytest.fixture
def acting(client, db_session, seed):
    """로그인한 사람을 테스트 중간에 바꿈 (끼워넣기는 "누가 눌렀는지"가 규칙의 전부다)"""
    from app.deps import get_current_user, get_optional_user
    from app.main import app
    from app.models import User

    def act_as(user_id: int) -> None:
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, user_id)
        app.dependency_overrides[get_optional_user] = lambda: db_session.get(User, user_id)

    yield act_as
    act_as(seed["author"])


@pytest.fixture
def hole(client, db_conn, seed, acting):
    """빈자리 하나가 있는 가지

    root(창시자) ── mid(이어쓴이) ── gap(구멍이, **지워짐**) ── tail(이어쓴이)

    gap이 빈자리다: 뒤에 tail이 이어져 있어 "삭제된 문장" 자리만 남았다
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
    mid = write(writer, root, "이어 쓴 가운데 문장이다.", 1)
    gap = write(gapper, mid, "나중에 지워질 문장이다.", 2)
    made = {
        "story": story_id,
        "root": root,
        "creator": seed["author"],
        "writer": writer,
        "gapper": gapper,
        "first": person("후보이"),
        "second": person("후보둘"),
        "voter": person("투표이"),
        "other": person("남이"),
        "mid": mid,
        "gap": gap,
        "tail": write(writer, gap, "그리고 이야기는 여기서 끝났다.", 3),
        "person": person,
        "write": write,
    }

    # 가운데 문장을 지워 빈자리를 만든다 (뒤에 이어진 문장이 있어 자리만 남음)
    acting(gapper)
    assert client.delete(f"/api/sentences/{gap}").json() == {"status": "deleted"}
    acting(seed["author"])
    return made


# ── 손놀림 ──


def read_fill(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.get(f"/api/sentences/{sentence_id}/fill")


def offer(client, acting, who: int, sentence_id: int, content: str):
    acting(who)
    return client.post(f"/api/sentences/{sentence_id}/fill/candidates", json={"content": content})


def withdraw(client, acting, who: int, sentence_id: int, candidate_id: int):
    acting(who)
    return client.delete(f"/api/sentences/{sentence_id}/fill/candidates/{candidate_id}")


def vote(client, acting, who: int, sentence_id: int, candidate_id: int):
    acting(who)
    return client.put(
        f"/api/sentences/{sentence_id}/fill/vote", json={"candidate_id": candidate_id}
    )


def unvote(client, acting, who: int, sentence_id: int):
    acting(who)
    return client.delete(f"/api/sentences/{sentence_id}/fill/vote")


def path(client, acting, who: int, sentence_id: int) -> dict:
    acting(who)
    return client.get(f"/api/sentences/{sentence_id}/path").json()


def posts(client, story_id: int) -> list[dict]:
    return client.get(f"/api/stories/{story_id}/forum/posts").json()["items"]


def code(response) -> str:
    return response.json()["detail"]["code"]


def close_window(db_conn, db_session, round_id: int) -> None:
    """모집 기간이 지난 것으로 만든다 (7일을 기다릴 수 없으므로)"""
    db_conn.execute(CLOSE_WINDOW, {"id": round_id})
    # 테스트는 요청끼리 세션을 함께 쓰므로, 앞 요청이 읽어 둔 값을 잊게 한다
    # (실제 서비스는 요청마다 새 세션이라 이럴 일이 없다)
    db_session.expire_all()


def candidate_of(response) -> int:
    """방금 낸 후보의 번호

    후보는 표가 많은 순 → 같으면 먼저 낸 순으로 오고, 낼 때는 모두 0표이므로
    **맨 뒤가 방금 낸 것**이다 (앞에는 먼저 낸 사람들이 있다)
    """
    return response.json()["round"]["candidates"][-1]["id"]


def settled(client, acting, db_conn, db_session, hole, *, votes: list[tuple[int, int]]) -> dict:
    """후보 둘을 받고 표를 준 뒤 기간을 닫고, 읽어서 결정까지 몰고 온다

    votes = [(누가, 몇 번째 후보)] — 후보는 낸 순서(후보이, 후보둘)
    """
    first = offer(client, acting, hole["first"], hole["gap"], "첫 번째 후보 문장이다.")
    second = offer(client, acting, hole["second"], hole["gap"], "두 번째 후보 문장이다.")
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    ids = [candidate_of(first), candidate_of(second)]
    for who, which in votes:
        assert vote(client, acting, who, hole["gap"], ids[which]).status_code == 200

    round_id = second.json()["round"]["id"]
    close_window(db_conn, db_session, round_id)
    # 읽는 사람이 결정을 몰고 온다 (성립하면 빈자리가 사라져 404가 온다)
    read_fill(client, acting, hole["voter"], hole["gap"])
    rows = db_conn.execute(ROUNDS, {"id": hole["gap"]}).all()
    return {"round": round_id, "candidates": ids, "outcome": rows[-1][1]}


@contextmanager
def counting(db_conn):
    """이 블록 안에서 DB로 나간 질의를 센다 (가지 질의는 WITH로 시작하므로 WITH도 셈)"""
    sent: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith(("SELECT", "INSERT", "UPDATE", "DELETE", "WITH")):
            sent.append(statement)

    event.listen(db_conn.engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(db_conn.engine, "before_cursor_execute", record)


# ── 1. 어떤 자리를 채울 수 있나 ──


def test_only_a_deleted_place_is_a_hole(client, acting, hole):
    """빈자리 = "삭제된 문장" 자리뿐. 멀쩡한 문장·없는 번호는 같은 404로 돌려준다

    둘을 가르지 않는 까닭: 어느 쪽이든 채울 수 없는 자리이고, 번호를 넣어 보며
    "이 문장은 있는데 빈자리가 아니다"를 알아낼 수 있게 할 이유가 없다
    """
    assert read_fill(client, acting, hole["first"], hole["gap"]).status_code == 200
    for not_a_hole in (hole["root"], hole["mid"], hole["tail"], 9_999_999):
        response = read_fill(client, acting, hole["first"], not_a_hole)
        assert response.status_code == 404
        assert code(response) == "FILL_NOT_FOUND"


def test_a_fresh_hole_has_no_round_yet(client, acting, hole):
    """아직 아무도 후보를 내지 않은 빈자리 — 화면은 "첫 후보를 내 보세요"를 그린다"""
    body = read_fill(client, acting, hole["first"], hole["gap"]).json()

    assert body["round"] is None
    assert body["fillable"] is True
    assert body["locked"] is False
    # 깊이를 함께 보냄 → 결과 글의 "몇 번째 문장 자리"와 화면 표시가 같은 값을 쓴다
    assert body["depth"] == 2


def test_a_hole_inside_a_published_book_can_never_be_filled(client, acting, db_conn, hole):
    """펴낸 책에 담긴 빈자리는 영영 빈자리 — 채우면 도서관의 책이 바뀐다 (D-107)"""
    db_conn.execute(LOCK_BRANCH, {"id": hole["gap"]})

    body = read_fill(client, acting, hole["first"], hole["gap"]).json()
    assert (body["fillable"], body["locked"]) == (False, True)

    blocked = offer(client, acting, hole["first"], hole["gap"], "책 속 빈자리를 채워 본다.")
    assert blocked.status_code == 409
    assert code(blocked) == "FILL_LOCKED"


# ── 2. 첫 후보가 모집을 연다 ──


def test_the_first_candidate_opens_the_round(client, acting, hole):
    """여는 버튼이 없다 → 첫 후보를 내는 순간 창이 열린다 (후보 0개인 모집이 생길 수 없다)"""
    response = offer(client, acting, hole["first"], hole["gap"], "빈자리를 채울 문장이다.")

    assert response.status_code == 201, response.text
    found = response.json()["round"]
    assert found["outcome"] == "open"
    assert [c["content"] for c in found["candidates"]] == ["빈자리를 채울 문장이다."]
    assert found["candidates"][0]["mine"] is True
    assert (found["vote_count"], found["my_vote_candidate_id"]) == (0, None)
    # 기간은 7일 (펴내기와 같은 숫자)
    from datetime import datetime

    from app.services.fills import FILL_DAYS

    opened = datetime.fromisoformat(found["opened_at"])
    assert abs((datetime.fromisoformat(found["closes_at"]) - opened) - FILL_DAYS).seconds < 5


def test_one_candidate_per_person_per_hole(client, acting, hole):
    """한 자리에 한 사람은 후보 하나 — 도배를 막는 것이 이것뿐이다 (하루 제한에 안 세므로)"""
    assert offer(client, acting, hole["first"], hole["gap"], "첫 번째다.").status_code == 201

    again = offer(client, acting, hole["first"], hole["gap"], "두 번째를 내 본다.")

    assert again.status_code == 409
    assert code(again) == "ALREADY_CANDIDATE"


def test_other_people_join_the_same_round(client, acting, hole):
    """두 번째 사람부터는 열려 있는 그 모집에 들어간다 (자리마다 모집은 하나)"""
    offer(client, acting, hole["first"], hole["gap"], "첫 번째 후보다.")
    second = offer(client, acting, hole["second"], hole["gap"], "두 번째 후보다.")

    assert second.status_code == 201
    assert len(second.json()["round"]["candidates"]) == 2
    # 남이 낸 후보는 mine이 아니다 → [거두기] 버튼이 안 뜬다 (먼저 낸 사람이 앞에 온다)
    assert [c["mine"] for c in second.json()["round"]["candidates"]] == [False, True]


def test_a_candidate_does_not_count_against_the_daily_sentence_limit(client, acting, hole):
    """후보는 아직 문장이 아니다 → 하루 문장 제한에 안 센다 (D-108 8-나)"""
    offer(client, acting, hole["first"], hole["gap"], "후보를 하나 낸다.")
    # 같은 이야기에 바로 이어 쓸 수 있다 (후보가 그날 몫을 먹지 않았으므로)
    acting(hole["first"])
    written = client.post(
        f"/api/sentences/{hole['tail']}/children", json={"content": "그래도 이어 쓸 수 있다."}
    )
    assert written.status_code == 201, written.text


def test_a_candidate_needs_a_nickname(client, acting, db_conn, hole):
    """뽑히면 그대로 내 문장이 된다 → 문장 쓰기와 같은 조건 (닉네임 먼저, D-48)"""
    nameless = db_conn.execute(
        text(
            "INSERT INTO users (provider, provider_user_id) VALUES ('google', 'no-name') "
            "RETURNING id"
        )
    ).scalar_one()

    response = offer(client, acting, nameless, hole["gap"], "이름 없이 내 본다.")

    assert response.status_code == 403
    assert code(response) == "NICKNAME_REQUIRED"


# ── 3. 후보 거두기 ──


def test_withdrawing_the_last_candidate_closes_the_round(client, acting, hole):
    """마지막 후보를 거두면 모집 줄까지 사라진다 — 후보 0개인 모집은 없다"""
    opened = offer(client, acting, hole["first"], hole["gap"], "혼자 낸 후보다.")

    gone = withdraw(client, acting, hole["first"], hole["gap"], candidate_of(opened))

    assert gone.status_code == 200
    # 모집이 없는 처음 상태로 돌아간다 → 다음 사람이 다시 첫 후보가 된다
    assert gone.json()["round"] is None
    assert read_fill(client, acting, hole["first"], hole["gap"]).json()["round"] is None


def test_withdrawing_one_of_two_keeps_the_round(client, acting, hole):
    """후보가 남아 있으면 모집은 그대로 (기간도 그대로)"""
    first = offer(client, acting, hole["first"], hole["gap"], "첫 번째 후보다.")
    offer(client, acting, hole["second"], hole["gap"], "두 번째 후보다.")

    left = withdraw(client, acting, hole["first"], hole["gap"], candidate_of(first)).json()

    assert left["round"]["id"] == first.json()["round"]["id"]
    assert [c["content"] for c in left["round"]["candidates"]] == ["두 번째 후보다."]


def test_only_my_own_candidate_can_be_withdrawn(client, acting, hole):
    """남의 후보를 거둘 수 있으면 경쟁자를 지워 혼자 남을 수 있다"""
    first = offer(client, acting, hole["first"], hole["gap"], "남의 후보다.")

    response = withdraw(client, acting, hole["second"], hole["gap"], candidate_of(first))

    assert response.status_code == 403
    assert code(response) == "NOT_MY_CANDIDATE"


def test_withdrawing_takes_the_votes_with_it(client, acting, hole):
    """후보가 사라지면 그 후보에 모인 표도 함께 사라진다 (가리키던 줄이 없어지므로)"""
    first = offer(client, acting, hole["first"], hole["gap"], "표를 받을 후보다.")
    second = offer(client, acting, hole["second"], hole["gap"], "표를 못 받을 후보다.")
    assert vote(client, acting, hole["voter"], hole["gap"], candidate_of(first)).status_code == 200

    withdraw(client, acting, hole["first"], hole["gap"], candidate_of(first))

    left = read_fill(client, acting, hole["voter"], hole["gap"]).json()["round"]
    assert left["vote_count"] == 0
    assert left["candidates"] == [
        {
            "id": candidate_of(second),
            "content": "표를 못 받을 후보다.",
            "vote_count": 0,
            "mine": False,
        }
    ]
    # 표가 사라졌으니 그 사람은 남은 후보에 새로 줄 수 있다
    assert left["my_vote_candidate_id"] is None


# ── 4. 표 ──


def test_anyone_signed_in_can_vote(client, acting, hole):
    """투표인단이 따로 없다 — 로그인한 누구나 (D-108 2-가, 명단을 미리 깔 수 없는 까닭)"""
    opened = offer(client, acting, hole["first"], hole["gap"], "후보 문장이다.")
    picked = candidate_of(opened)

    # 이 이야기에 문장을 쓴 적이 없는 사람도 누를 수 있다
    response = vote(client, acting, hole["other"], hole["gap"], picked)

    assert response.status_code == 200
    body = response.json()["round"]
    assert (body["vote_count"], body["my_vote_candidate_id"]) == (1, picked)
    assert body["can_vote"] is True


def test_one_person_one_vote_that_moves(client, acting, hole):
    """같은 사람이 다른 후보를 누르면 **표가 옮겨 간다** (표가 둘로 늘지 않는다)"""
    first = offer(client, acting, hole["first"], hole["gap"], "첫 번째 후보다.")
    second = offer(client, acting, hole["second"], hole["gap"], "두 번째 후보다.")
    vote(client, acting, hole["voter"], hole["gap"], candidate_of(first))

    moved = vote(client, acting, hole["voter"], hole["gap"], candidate_of(second)).json()["round"]

    assert moved["vote_count"] == 1
    assert moved["my_vote_candidate_id"] == candidate_of(second)
    assert {c["id"]: c["vote_count"] for c in moved["candidates"]} == {
        candidate_of(first): 0,
        candidate_of(second): 1,
    }


def test_nobody_votes_for_their_own_candidate(client, acting, hole):
    """자기 후보에는 표를 줄 수 없다 (D-52 "자기 문장에는 투표할 수 없다"와 같은 결)

    허용하면 혼자 자기에게 한 표를 주고 다른 표가 없어도 1등이 하나뿐이라 그 자리를 가져간다
    → "애매하면 비워 둔다"는 D-108의 방향과 어긋난다 (D-108에 없던 판단이므로 PM이 뒤집을 수 있음)
    """
    opened = offer(client, acting, hole["first"], hole["gap"], "내가 낸 후보다.")

    response = vote(client, acting, hole["first"], hole["gap"], candidate_of(opened))

    assert response.status_code == 403
    assert code(response) == "SELF_FILL_VOTE"


def test_a_vote_can_be_taken_back(client, acting, hole):
    """표 거두기 — 안 눌렀어도 그냥 성공 (문장 투표와 같은 방식)"""
    opened = offer(client, acting, hole["first"], hole["gap"], "후보 문장이다.")
    vote(client, acting, hole["voter"], hole["gap"], candidate_of(opened))

    cleared = unvote(client, acting, hole["voter"], hole["gap"]).json()["round"]
    assert (cleared["vote_count"], cleared["my_vote_candidate_id"]) == (0, None)

    assert unvote(client, acting, hole["voter"], hole["gap"]).status_code == 200


def test_a_vote_needs_an_open_round(client, acting, hole):
    """모집 중이 아닌 자리에는 표를 줄 수도 거둘 수도 없다"""
    for response in (
        vote(client, acting, hole["voter"], hole["gap"], 1),
        unvote(client, acting, hole["voter"], hole["gap"]),
    ):
        assert response.status_code == 409
        assert code(response) == "FILL_NOT_OPEN"


def test_a_vote_only_counts_for_this_rounds_candidates(client, acting, hole, db_conn):
    """옆 빈자리의 후보 번호를 보내도 받지 않는다 (번호만 바꿔 남의 모집을 흔들 수 없게)"""
    other_gap = hole["write"](hole["other"], hole["mid"], "옆에 생길 빈자리다.", 2)
    hole["write"](hole["other"], other_gap, "그 뒤를 잇는 문장이다.", 3)
    acting(hole["other"])
    client.delete(f"/api/sentences/{other_gap}")
    elsewhere = offer(client, acting, hole["first"], other_gap, "옆 자리 후보다.")
    offer(client, acting, hole["second"], hole["gap"], "이 자리 후보다.")

    response = vote(client, acting, hole["voter"], hole["gap"], candidate_of(elsewhere))

    assert response.status_code == 404
    assert code(response) == "CANDIDATE_NOT_FOUND"


# ── 5. 결정 ──


def test_the_single_top_candidate_takes_the_place(client, acting, db_conn, db_session, hole):
    """1등이 하나뿐 → 그 글이 **빈자리와 똑같은 자리**에 문장으로 들어간다

    깊이도 부모도 그대로이고, 빈자리에 매달려 있던 문장의 부모만 새 문장으로 옮겨진다 →
    이미 공유된 뒷문장 `/s/번호` 링크가 그대로 열린다 (D-108)
    """
    done = settled(
        client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0), (hole["other"], 0)]
    )
    assert done["outcome"] == "filled"

    # 옛 줄은 사라지고(removed), 뒷문장은 새 문장을 부모로 가진다
    assert db_conn.execute(SLOT, {"id": hole["gap"]}).one()[0] == "removed"
    assert db_conn.execute(KIDS, {"id": hole["gap"]}).all() == []
    branch = path(client, acting, hole["creator"], hole["tail"])
    assert [item["id"] for item in branch["items"]][0] == hole["root"]
    assert [item["id"] for item in branch["items"]][-1] == hole["tail"]
    assert [item["depth"] for item in branch["items"]] == [0, 1, 2, 3]
    added = branch["items"][2]
    assert added["content"] == "첫 번째 후보 문장이다."
    assert added["author_nickname"] == "후보이"
    assert added["parent_id"] == hole["mid"]
    # 빈자리가 사라졌으므로 읽기 화면의 빈자리 줄도 사라진다
    assert branch["fills"] == []


def test_nobody_voted_so_the_place_stays_empty(client, acting, db_conn, db_session, hole):
    """표를 받은 후보가 없으면 아무것도 안 들어간다 (0표 후보가 하나뿐이어도)"""
    done = settled(client, acting, db_conn, db_session, hole, votes=[])

    assert done["outcome"] == "empty"
    assert db_conn.execute(SLOT, {"id": hole["gap"]}).one()[0] == "deleted"


def test_a_tie_leaves_the_place_empty(client, acting, db_conn, db_session, hole):
    """1등이 여럿이면 가릴 수 없으므로 빈자리로 남는다

    ⚠️ PM이 알고 고른 결과다 — 후보 2개에 각 1표면 아무것도 안 들어간다 (D-108 4-다+5-나)
    """
    done = settled(
        client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0), (hole["other"], 1)]
    )

    assert done["outcome"] == "empty"
    assert db_conn.execute(SLOT, {"id": hole["gap"]}).one()[0] == "deleted"


def test_an_empty_result_can_be_tried_again_at_once(client, acting, db_conn, db_session, hole):
    """실패한 자리는 곧바로 다시 모집할 수 있다 (열린 모집만 하나로 막히므로)"""
    settled(client, acting, db_conn, db_session, hole, votes=[])

    again = offer(client, acting, hole["other"], hole["gap"], "다시 내 보는 후보다.")

    assert again.status_code == 201, again.text
    assert again.json()["round"]["outcome"] == "open"
    # 끝난 모집은 지우지 않고 남겨 둔다 (기록) → 자리 하나에 모집 줄이 둘
    assert [row[1] for row in db_conn.execute(ROUNDS, {"id": hole["gap"]})] == ["empty", "open"]


def test_a_book_published_mid_round_blocks_the_fill(client, acting, db_conn, db_session, hole):
    """모집 중에 그 갈래가 도서관에 펴내어지면, 표가 몰렸어도 자리는 비워 둔다 (D-107이 먼저)"""
    opened = offer(client, acting, hole["first"], hole["gap"], "표를 받을 후보다.")
    vote(client, acting, hole["voter"], hole["gap"], candidate_of(opened))
    # 그 사이 책이 되어 자리가 잠긴다
    db_conn.execute(LOCK_BRANCH, {"id": hole["gap"]})
    close_window(db_conn, db_session, opened.json()["round"]["id"])

    read_fill(client, acting, hole["voter"], hole["gap"])

    assert db_conn.execute(ROUNDS, {"id": hole["gap"]}).all()[-1][1] == "empty"
    assert db_conn.execute(SLOT, {"id": hole["gap"]}).one()[0] == "deleted"


def test_reading_the_branch_settles_a_due_round(client, acting, db_conn, db_session, hole):
    """시계로 도는 일꾼이 없다 → **읽기 화면이 결정을 몰고 온다** (빈자리를 보러 오는 자리이므로)"""
    opened = offer(client, acting, hole["first"], hole["gap"], "읽을 때 들어갈 문장이다.")
    vote(client, acting, hole["voter"], hole["gap"], candidate_of(opened))
    close_window(db_conn, db_session, opened.json()["round"]["id"])

    # 가지를 읽기만 했는데 자리가 채워져서, 돌려받는 가지에 이미 새 문장이 들어 있다
    branch = path(client, acting, hole["other"], hole["tail"])

    assert [item["content"] for item in branch["items"]][2] == "읽을 때 들어갈 문장이다."
    assert db_conn.execute(ROUNDS, {"id": hole["gap"]}).all()[-1][1] == "filled"


def test_the_old_link_to_the_filled_place_is_gone(client, acting, db_conn, db_session, hole):
    """옛 빈자리를 **직접** 가리킨 링크만 404가 된다 (뒷문장 링크는 그대로)

    D-108이 받아들인 대가다 — 옛 줄은 removed가 되므로 그 번호로는 더 못 들어간다
    """
    settled(client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0)])

    acting(hole["other"])
    assert client.get(f"/api/sentences/{hole['gap']}/path").status_code == 404
    assert client.get(f"/api/sentences/{hole['tail']}/path").status_code == 200


# ── 6. 점수 (D-108 6-다) ──


def test_filling_moves_the_score_from_one_author_to_another(
    client, acting, db_conn, db_session, hole
):
    """자리를 넘겨준 옛 줄은 removed → **지운 작가의 점수가 내려가고** 당선자가 10점을 얻는다

    PM이 셋을 알고 고른 길이다 (D-108 6-다): 그 문장은 마이페이지에서도 통째로 사라지고,
    그 사람의 유일한 문장이었다면 홈의 전체 작가 수도 하나 줄어든다
    """

    def score_of(user_id: int) -> int:
        acting(user_id)
        return client.get("/api/me/summary").json()["score"]

    gapper_before = score_of(hole["gapper"])
    winner_before = score_of(hole["first"])

    settled(client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0)])

    assert score_of(hole["gapper"]) == gapper_before - 10
    assert score_of(hole["first"]) == winner_before + 10
    # 내 문장 목록에서도 사라진다 (화면 어디에도 없는 문장이 점수에 잡히지 않게, D-100)
    acting(hole["gapper"])
    mine = client.get("/api/me/sentences?status=all").json()
    assert hole["gap"] not in [item["id"] for item in mine["items"]]


def test_the_total_author_count_can_drop(client, acting, db_conn, db_session, hole):
    """⚠️ 기네스 지표가 줄 수 있다 — 그 문장이 그 사람의 유일한 문장이었으면 작가 수에서 빠진다

    여기서는 **이미 작가인 사람**이 자리를 가져가므로 들어오는 사람이 없다 → 수가 하나 줄어든다.
    약관 제22조 ⑥("참여한 작가의 수를 산정")과 어긋나는 지점이라 조문도 함께 손봐야 한다
    """
    before = client.get("/api/stats/record").json()["total_authors"]

    opened = offer(client, acting, hole["writer"], hole["gap"], "이미 작가인 사람의 후보다.")
    vote(client, acting, hole["voter"], hole["gap"], candidate_of(opened))
    close_window(db_conn, db_session, opened.json()["round"]["id"])
    read_fill(client, acting, hole["voter"], hole["gap"])

    assert client.get("/api/stats/record").json()["total_authors"] == before - 1


# ── 7. 관리자 봇의 결과 글 ──


def test_the_bot_writes_the_result_when_a_place_is_filled(
    client, acting, db_conn, db_session, hole
):
    """성립하면 그 이야기 소통 공간에 글 1개 — 들어간 문장·표·다른 후보들·이동 링크 (D-108)"""
    settled(client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0)])

    found = posts(client, hole["story"])
    assert len(found) == 1
    post = client.get(f"/api/forum/posts/{found[0]['id']}").json()

    assert post["author_nickname"] == "관리자 봇"
    # 봇은 0점이라 레벨 딱지가 「가」로 떠서 이상하다 → 화면은 그 자리에 "운영"을 그린다
    assert (post["author_system"], post["author_level_name"]) == (True, None)
    assert "3번째 문장 자리가 채워졌어요" in post["title"]
    assert "첫 번째 후보 문장이다." in post["body"]
    assert "1표" in post["body"]
    # 낙선 후보는 **내용만** — 낸 사람 이름은 적지 않는다 (지울 수 없는 글이므로, PM 결정)
    assert "두 번째 후보 문장이다." in post["body"]
    assert "후보둘" not in post["body"]
    # "해당 문장으로 이동"은 인용으로 끝난다 (D-102가 이미 /s/번호 링크로 그려 준다)
    assert post["quoted_sentence"]["content"] == "첫 번째 후보 문장이다."


def test_the_bot_writes_the_result_when_a_place_stays_empty(
    client, acting, db_conn, db_session, hole
):
    """실패해도 글을 남긴다 — 기록이므로. 인용은 **빈자리 바로 앞 문장**이다"""
    settled(
        client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0), (hole["other"], 1)]
    )

    found = posts(client, hole["story"])
    assert len(found) == 1
    post = client.get(f"/api/forum/posts/{found[0]['id']}").json()

    assert "빈자리로 남았어요" in post["title"]
    assert "둘 이상이어서" in post["body"]
    assert "후보이" not in post["body"] and "후보둘" not in post["body"]
    assert post["quoted_sentence"]["id"] == hole["mid"]


def test_nobody_can_delete_the_bots_post(client, acting, db_conn, db_session, hole):
    """글 삭제는 작성자 본인만인데(D-91) 봇으로는 로그인할 수 없다 → 기록이 남는다"""
    settled(client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0)])
    post_id = posts(client, hole["story"])[0]["id"]

    for who in (hole["creator"], hole["gapper"], hole["first"]):
        acting(who)
        response = client.delete(f"/api/forum/posts/{post_id}")
        assert response.status_code == 403
        assert code(response) == "NOT_MY_POST"


def test_the_result_post_caps_the_candidate_list(client, acting, db_conn, db_session, hole):
    """후보가 많아도 글은 5000자를 넘을 수 없다 → 적는 수를 끊고 "그 밖에 n개"로 적는다"""
    from app.services.fills import POST_CANDIDATE_LIMIT

    for index in range(POST_CANDIDATE_LIMIT + 3):
        who = hole["person"](f"후보{index:02d}")
        assert (
            offer(client, acting, who, hole["gap"], f"{index}번 후보의 문장이다.").status_code
            == 201
        )
    opened = read_fill(client, acting, hole["voter"], hole["gap"]).json()["round"]
    vote(client, acting, hole["voter"], hole["gap"], opened["candidates"][0]["id"])
    close_window(db_conn, db_session, opened["id"])
    read_fill(client, acting, hole["voter"], hole["gap"])

    post = client.get(f"/api/forum/posts/{posts(client, hole['story'])[0]['id']}").json()

    assert "그 밖에 2개" in post["body"]
    assert len(post["body"]) <= 5000


# ── 8. 알림 ──


def test_opening_a_round_tells_the_people_next_to_the_hole(client, acting, hole):
    """모집이 열리면 **그 자리를 지운 작가**와 **바로 아래 문장을 쓴 작가**에게 알린다

    지운 작가: 자리가 채워지면 점수가 내려간다 / 아래 작가: 자기 글의 앞말이 달라진다.
    (D-108에 없던 판단 — 가지 전체에 알리지 않는 까닭은 services/fills.py 참고)
    """
    offer(client, acting, hole["first"], hole["gap"], "모집을 여는 후보다.")

    def rows_of(user_id: int) -> list[dict]:
        acting(user_id)
        return client.get("/api/me/notifications").json()["items"]

    opened = rows_of(hole["gapper"])
    assert [row["kind"] for row in opened] == ["fill_opened"]
    # 가리키는 것은 빈자리 그 줄 → 그 번호로 가지를 열면 모집 창이 거기 있다
    assert opened[0]["sentence_id"] == hole["gap"]
    # **첫 후보를 낸 사람 이름을 담지 않는다** — 여는 버튼이 없어 "열었다 = 후보를 냈다"이므로
    # 이름을 담으면 후보를 숨긴 뜻이 없어진다 (schemas/fill.py 맨 위)
    assert opened[0]["actor_nickname"] is None
    assert [row["kind"] for row in rows_of(hole["writer"])] == ["fill_opened"]
    # 상관없는 사람과 후보를 낸 본인에게는 안 간다 (자기가 한 일은 자기에게 안 알림)
    assert rows_of(hole["other"]) == []
    assert rows_of(hole["first"]) == []


def test_the_result_notification_points_at_the_bots_post(client, acting, db_conn, db_session, hole):
    """결과 알림은 봇 글을 가리킨다 → 한 번 눌러 전부 본다 (D-108)

    후보를 낸 사람 모두에게도 간다 (떨어진 사람도 결과를 알아야 하므로)
    """
    settled(client, acting, db_conn, db_session, hole, votes=[(hole["voter"], 0)])
    post_id = posts(client, hole["story"])[0]["id"]

    def decided_of(user_id: int) -> list[dict]:
        acting(user_id)
        items = client.get("/api/me/notifications").json()["items"]
        return [item for item in items if item["kind"] == "fill_decided"]

    for who in (hole["gapper"], hole["writer"], hole["first"], hole["second"]):
        rows = decided_of(who)
        assert len(rows) == 1, who
        assert rows[0]["post_id"] == post_id
        # 아무도 누르지 않았다 — 기간이 끝나서 결정된 것이므로 "그 일을 한 사람"이 없다
        assert rows[0]["actor_nickname"] is None

    assert decided_of(hole["other"]) == []


# ── 9. 읽기 화면의 빈자리 줄 ──


def test_the_branch_carries_its_holes(client, acting, hole):
    """읽기 화면은 빈자리 줄을 함께 받는다 (겹침창을 열기 전에 후보 수·남은 기간을 보여 주려고)"""
    before = path(client, acting, hole["other"], hole["tail"])["fills"]
    assert before == [
        {
            "sentence_id": hole["gap"],
            "fillable": True,
            "candidate_count": 0,
            "closes_at": None,
        }
    ]

    offer(client, acting, hole["first"], hole["gap"], "후보 하나를 낸다.")

    after = path(client, acting, hole["other"], hole["tail"])["fills"][0]
    assert after["candidate_count"] == 1
    assert after["closes_at"] is not None


def test_a_branch_without_holes_asks_nothing_extra(client, acting, db_conn, hole):
    """빈자리가 없는 가지에서는 질의가 하나도 늘지 않는다 — 읽기 화면은 가장 자주 도는 질의다"""
    clean = hole["write"](hole["other"], hole["root"], "빈자리 없는 옆 가지다.", 1)

    with counting(db_conn) as sent:
        body = path(client, acting, hole["other"], clean)

    assert body["fills"] == []
    # 가지를 읽는 질의(WITH)와 문장 조회뿐 — fill_rounds를 묻는 질의가 없다
    assert not any("fill_rounds" in statement for statement in sent)


def test_two_holes_in_one_branch_cost_one_query(client, acting, db_conn, hole):
    """빈자리가 둘이어도 묻는 질의 수는 같다 (한 번에 묶어 셈)"""
    second_gap = hole["write"](hole["other"], hole["tail"], "두 번째로 지워질 문장이다.", 4)
    hole["write"](hole["other"], second_gap, "그 뒤를 잇는 문장이다.", 5)
    acting(hole["other"])
    client.delete(f"/api/sentences/{second_gap}")

    with counting(db_conn) as sent:
        body = path(client, acting, hole["other"], second_gap)

    assert [row["sentence_id"] for row in body["fills"]] == [hole["gap"], second_gap]
    assert len([s for s in sent if "fill_rounds" in s]) == 2  # 기한 지난 것 확인 1 + 묶음 셈 1

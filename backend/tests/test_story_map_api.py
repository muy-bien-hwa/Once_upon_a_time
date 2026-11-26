"""스토리 지도 (F-16)

- 가지 모양이 **한 번의 요청**으로 전부 와야 한다 (지도는 스토리를 열 때 한 번만 부름)
- 숨김(removed) 문장은 없는 문장이고, 그 **아래 가지도 함께** 사라져야 한다 (뜬 점이 생기면 안 됨)
- 접힘·삭제된 문장은 자리만 남고 글은 가려진다 (다른 화면과 같은 규칙, D-63·D-69)
- 추천만 센다 (비추천 한 표에 가지가 얇아지면 안 됨)
- 손님(쿠키 없음)도 볼 수 있고, 없는·숨겨진 스토리는 다른 스토리 API와 같은 404
- 문장이 몇 개든, 얼마나 깊든 **질의 수가 늘지 않아야** 한다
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
ADD_VOTE = text("INSERT INTO sentence_votes (user_id, sentence_id, value) VALUES (:user, :s, :v)")
SET_STATUS = text("UPDATE sentences SET status = :status WHERE id = :id")

# 미리보기(20자)가 잘리는지 보려고 일부러 20자보다 긴 첫 문장
ROOT_TEXT = "옛날 옛적에 등대지기가 혼자 살고 있었다."
PREVIEW_LENGTH = 20

# tree 픽스처가 심어 두는 문장들 (위에서 아래로)
PLANTED = ("root", "left", "right", "deep", "deepest")


@pytest.fixture
def tree(db_conn, seed):
    """둘로 갈라지고 한쪽이 더 깊은 스토리 (가지 모양이 그대로 오는지 보려면 갈라져야 한다)

    root ─┬─ left ── deep ── deepest
          └─ right
    """

    def write(parent: int | None, content: str, depth: int) -> int:
        return db_conn.execute(
            ADD_SENTENCE,
            {
                "story": seed["story"],
                "parent": parent,
                "author": seed["author"],
                "content": content,
                "depth": depth,
            },
        ).scalar_one()

    root = write(None, ROOT_TEXT, 0)
    left = write(root, "등대지기는 왼쪽 바다로 배를 띄웠다.", 1)
    right = write(root, "등대지기는 오른쪽 숲으로 걸어갔다.", 1)
    deep = write(left, "배는 안개 속으로 들어갔다.", 2)
    deepest = write(deep, "그리고 아무도 돌아오지 않았다.", 3)
    return {
        "story": seed["story"],
        "write": write,
        "root": root,
        "left": left,
        "right": right,
        "deep": deep,
        "deepest": deepest,
    }


def story_map(client, story_id: int) -> dict:
    response = client.get(f"/api/stories/{story_id}/map")
    assert response.status_code == 200, response.text
    return response.json()


def by_id(body: dict) -> dict[int, dict]:
    return {node["id"]: node for node in body["items"]}


def test_the_whole_branching_story_comes_back_once(client, tree):
    """문장 하나가 빠지거나 두 번 오거나, 부모·깊이가 틀리면 지도가 다른 이야기를 그린다"""
    body = story_map(client, tree["story"])
    found = by_id(body)

    # 같은 문장이 두 줄로 오면 len이 어긋난다
    assert len(body["items"]) == len(found) == body["total"] == 5
    assert found[tree["root"]]["parent_id"] is None  # 첫 문장만 부모가 없다
    # (부모, 깊이)를 한 줄씩 — 심어 둔 가지 모양과 똑같아야 한다
    assert [(found[tree[name]]["parent_id"], found[tree[name]]["depth"]) for name in PLANTED] == [
        (None, 0),
        (tree["root"], 1),
        (tree["root"], 1),
        (tree["left"], 2),
        (tree["deep"], 3),
    ]
    assert found[tree["root"]]["status"] == "active"
    assert found[tree["root"]]["up_count"] == 0
    # 꼬리표용 앞 20자만 (지도에 본문을 다 실어 보내지 않는다)
    assert found[tree["root"]]["preview"] == ROOT_TEXT[:PREVIEW_LENGTH]
    assert len(found[tree["root"]]["preview"]) == PREVIEW_LENGTH


def test_a_removed_sentence_takes_everything_below_it(client, db_conn, tree):
    """숨김 문장 아래 가지를 남기면 부모 없는 점이 지도에 떠 버린다 (읽기 화면도 없는 길로 본다)"""
    db_conn.execute(SET_STATUS, {"status": "removed", "id": tree["left"]})

    body = story_map(client, tree["story"])

    # left 하나를 숨겼는데 그 아래 deep·deepest까지 두 단계가 함께 빠진다
    assert [node["id"] for node in body["items"]] == [tree["root"], tree["right"]]
    assert body["total"] == 2


def test_folded_and_deleted_sentences_keep_their_place_without_the_text(client, db_conn, tree):
    """접힘·삭제는 '가려진 문장'이라 자리는 그리되 글은 보내지 않는다 (D-63·D-69)"""
    db_conn.execute(SET_STATUS, {"status": "folded", "id": tree["left"]})
    db_conn.execute(SET_STATUS, {"status": "deleted", "id": tree["right"]})

    found = by_id(story_map(client, tree["story"]))

    assert len(found) == 5
    assert (found[tree["left"]]["status"], found[tree["left"]]["preview"]) == ("folded", None)
    assert (found[tree["right"]]["status"], found[tree["right"]]["preview"]) == ("deleted", None)
    # 접힌 문장 아래 이야기는 그대로 보인다 (D-69·D-70) — 숨김과 다른 점
    assert found[tree["deepest"]]["preview"] is not None


def test_up_count_counts_ups_only(client, db_conn, seed, tree):
    """비추천이 추천을 깎으면, 미움받은 가지가 아니라 안 쓰인 가지처럼 얇아진다"""
    booer = db_conn.execute(ADD_USER, {"sub": "map-booer", "nickname": "비추천이"}).scalar_one()
    # 한 사람은 한 문장에 한 표뿐 → 추천 2표는 두 사람이 나눠 누름
    for user, value in ((seed["author"], 1), (seed["voter"], 1), (booer, -1)):
        db_conn.execute(ADD_VOTE, {"user": user, "s": tree["root"], "v": value})
    db_conn.execute(ADD_VOTE, {"user": booer, "s": tree["right"], "v": -1})

    found = by_id(story_map(client, tree["story"]))

    assert found[tree["root"]]["up_count"] == 2  # 비추천 1표가 빼지 않는다
    assert found[tree["right"]]["up_count"] == 0  # 비추천만 받은 문장도 0 (음수가 아니다)


def test_a_guest_can_see_the_map(client, tree):
    """지도는 로그인 없이 열린다 (공유 주소로 들어온 손님이 가장 먼저 보는 화면)"""
    from app.deps import get_current_user, get_optional_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    app.dependency_overrides.pop(get_optional_user)
    client.cookies.clear()

    assert story_map(client, tree["story"])["total"] == 5


def test_missing_or_hidden_story_is_404(client, db_conn, tree):
    """다른 스토리 API와 같은 404 (첫 문장이 숨겨지면 스토리째 사라짐, docs 05)"""
    db_conn.execute(SET_STATUS, {"status": "removed", "id": tree["root"]})

    for response in (
        client.get("/api/stories/999999/map"),
        client.get(f"/api/stories/{tree['story']}/map"),
    ):
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "STORY_NOT_FOUND"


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


def test_more_sentences_do_not_mean_more_queries(client, db_conn, tree):
    """문장 수·깊이가 늘어도 질의 수가 그대로여야 한다

    문장마다 한 번 묻거나 부모를 따라 재귀로 올라가면 문장 수(또는 깊이)만큼 질의가 늘어난다.
    그 실수가 다시 들어와도 걸리도록, 5개짜리 스토리와 25개짜리(20단계 더 깊은) 스토리를 견준다
    """
    with counting(db_conn) as few:
        assert story_map(client, tree["story"])["total"] == 5

    parent = tree["deepest"]
    for number in range(20):
        parent = tree["write"](parent, f"{number + 1}번째로 더 이어 쓴 문장이다.", 4 + number)

    with counting(db_conn) as more:
        assert story_map(client, tree["story"])["total"] == 25

    assert len(more) == len(few)
    # 스토리 확인 1번 + 문장 전체 1번 — 깊이 23단계여도 이 둘뿐
    assert len(more) == 2

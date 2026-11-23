"""홈의 작가 랭킹 (F-15)

- 칸마다 **자기 기준**으로 줄을 세운다 (레벨 / 받은 추천 / 쓴 문장) → 세 줄의 순서가 서로 달라야 정상
- 여기 적힌 점수·단계는 그 작가의 작가 화면이 말하는 것과 **늘 같아야** 한다
- 레벨 없는 사람·탈퇴한 사람·닉네임 없는 사람은 어느 칸에도 없어야 한다
- 같은 수인 사람끼리의 순서가 요청마다 바뀌면 안 된다 (목록이 혼자 뒤바뀐 것처럼 보임)
- 손님(쿠키 없음)도 볼 수 있어야 한다 (홈은 로그인 없이 열림)
- 작가가 몇 명이든 **질의 수가 늘지 않아야** 한다
"""

from contextlib import contextmanager
from urllib.parse import quote

import pytest
from sqlalchemy import event, text

ADD_USER = text(
    "INSERT INTO users (provider, provider_user_id, nickname) "
    "VALUES ('google', :sub, :nickname) RETURNING id"
)
ADD_STORY = text("INSERT INTO stories (title, creator_id) VALUES (:title, :author) RETURNING id")
ADD_SENTENCE = text(
    "INSERT INTO sentences (story_id, parent_id, author_id, content, depth) "
    "VALUES (:story, :parent, :author, :content, :depth) RETURNING id"
)
ADD_UP = text("INSERT INTO sentence_votes (user_id, sentence_id, value) VALUES (:user, :s, 1)")
# 진짜 탈퇴 (닉네임을 비우고 탈퇴 시각을 남김)
WITHDRAW = text("UPDATE users SET nickname = NULL, deleted_at = now() WHERE id = :id")
# 두 조건을 따로따로 확인하려고 한쪽씩만 건드리는 손놀림
LEAVE = text("UPDATE users SET deleted_at = now() WHERE id = :id")
DROP_NICKNAME = text("UPDATE users SET nickname = NULL WHERE id = :id")


@pytest.fixture
def board(db_conn):
    """세 기준의 순서가 **서로 다르게** 나오도록 맞춘 작가 셋 + 표만 누른 독자들

    - 글많은이: 문장 6 · 추천 0 → 60점
    - 추천많은이: 문장 2 · 추천 20 → 40점
    - 중간이: 문장 3 · 추천 2 → 32점

    점수 순서와 추천 순서와 문장 순서가 셋 다 다르다 →
    한 칸이 다른 칸의 기준으로 줄을 서 있으면 바로 들킨다.
    (표만 누른 독자는 문장이 없어 0단계 → 어느 칸에도 나오면 안 되는 사람들이기도 하다)
    """
    made: list[int] = []

    def person(name: str) -> int:
        user_id = db_conn.execute(ADD_USER, {"sub": f"sub-{name}", "nickname": name}).scalar_one()
        made.append(user_id)
        return user_id

    many = person("글많은이")
    story = db_conn.execute(ADD_STORY, {"title": "작가 랭킹 시험", "author": many}).scalar_one()
    root = db_conn.execute(
        ADD_SENTENCE,
        {
            "story": story,
            "parent": None,
            "author": many,
            "content": "옛날 옛적에 등대가 하나 있었다.",
            "depth": 0,
        },
    ).scalar_one()

    def write(author: int, count: int) -> list[int]:
        """첫 문장 뒤에 이어 쓴 문장 몇 개 (첫 문장은 스토리당 하나뿐이라 전부 깊이 1)"""
        return [
            db_conn.execute(
                ADD_SENTENCE,
                {
                    "story": story,
                    "parent": root,
                    "author": author,
                    "content": f"{number + 1}번째로 이어 쓴 문장이다.",
                    "depth": 1,
                },
            ).scalar_one()
            for number in range(count)
        ]

    def cheer(sentences: list[int], count: int) -> None:
        """추천 count표 — 한 사람이 한 문장에 한 표뿐이라 표 수만큼 독자를 만들어 나눠 누름"""
        for number in range(count):
            reader = person(f"독자{len(made)}")
            db_conn.execute(ADD_UP, {"user": reader, "s": sentences[number % len(sentences)]})

    write(many, 5)  # 첫 문장까지 합쳐 6개
    cheer(write(person("추천많은이"), 2), 20)
    cheer(write(person("중간이"), 3)[:1], 2)
    return {"story": story, "person": person, "write": write}


WRITERS = {"글많은이", "추천많은이", "중간이"}


def ranking(client) -> dict:
    return client.get("/api/stats/top-authors").json()


def names(body: dict, column: str) -> list[str]:
    return [author["nickname"] for author in body[column]]


def test_each_column_is_ordered_by_its_own_measure(client, board):
    """세 칸이 같은 순서로 나오면, 그 칸들은 자기 기준으로 세고 있지 않은 것이다"""
    body = ranking(client)

    assert names(body, "by_level") == ["글많은이", "추천많은이", "중간이"]
    assert names(body, "by_ups") == ["추천많은이", "중간이", "글많은이"]
    assert names(body, "by_sentences") == ["글많은이", "중간이", "추천많은이"]


def test_each_row_carries_both_numbers_and_the_score(client, board):
    """어느 칸에 있든 한 사람의 숫자는 같다 (칸마다 보여 주는 숫자만 다름)"""
    found = {author["nickname"]: author for author in ranking(client)["by_level"]}

    assert (found["추천많은이"]["sentence_count"], found["추천많은이"]["received_up_count"]) == (
        2,
        20,
    )
    # 점수 = 문장 2 × 10 + 추천 20 × 1
    assert found["추천많은이"]["score"] == 40
    assert found["글많은이"]["score"] == 60
    assert found["중간이"]["score"] == 32


SAME_AS_AUTHOR_PAGE = (
    "score",
    "level",
    "level_name",
    "level_label",
    "sentence_count",
    "received_up_count",
)


def test_every_number_here_matches_the_author_page(client, board):
    """랭킹의 숫자와 작가 화면의 숫자가 다르면, 둘 중 하나는 거짓말이 된다 (PM 결정 2026-11-23)"""
    shown = ranking(client)["by_level"]
    assert len(shown) == 3

    for author in shown:
        page = client.get(f"/api/users/{quote(author['nickname'])}").json()
        assert [author[key] for key in SAME_AS_AUTHOR_PAGE] == [
            page[key] for key in SAME_AS_AUTHOR_PAGE
        ]


def test_deleting_a_sentence_lowers_the_count_but_not_the_level(client, db_conn, board):
    """두 범위를 함께 세는 이유가 여기 다 들어 있다

    - 적히는 문장 수는 줄어든다 → 작가 화면이 말하는 수와 같아야 하므로
    - 점수·단계는 그대로다 → 지웠다고 단계가 내려가면 안 되므로 (D-100)
    """
    who = board["person"]("지운이")
    board["write"](who, 4)
    before = {row["nickname"]: row for row in ranking(client)["by_level"]}["지운이"]

    first_sentence = db_conn.execute(
        text("SELECT id FROM sentences WHERE author_id = :who ORDER BY id LIMIT 1"),
        {"who": who},
    ).scalar_one()
    db_conn.execute(
        text("UPDATE sentences SET status = 'deleted' WHERE id = :id"), {"id": first_sentence}
    )

    after = {row["nickname"]: row for row in ranking(client)["by_level"]}["지운이"]
    page = client.get(f"/api/users/{quote('지운이')}").json()

    assert after["sentence_count"] == before["sentence_count"] - 1
    assert (after["score"], after["level"]) == (before["score"], before["level"])
    assert [after[key] for key in SAME_AS_AUTHOR_PAGE] == [page[key] for key in SAME_AS_AUTHOR_PAGE]


def test_writers_without_a_level_or_a_name_are_left_out(client, db_conn, board):
    """0단계·탈퇴·닉네임 없음은 어느 칸에도 없어야 한다

    셋 다 9문장씩 쥐어 준다 → 하나라도 새면 세 칸 모두 맨 앞에 보인다
    (탈퇴는 닉네임을 비우고 시각을 남기므로, 두 조건이 따로따로 막는지 한쪽씩 나눠서도 확인)
    """
    gone = board["person"]("탈퇴한이")
    board["write"](gone, 9)
    db_conn.execute(WITHDRAW, {"id": gone})

    left = board["person"]("이름남은이")
    board["write"](left, 9)
    db_conn.execute(LEAVE, {"id": left})

    nameless = board["person"]("이름지운이")
    board["write"](nameless, 9)
    db_conn.execute(DROP_NICKNAME, {"id": nameless})

    body = ranking(client)

    # 표만 누른 독자들(문장 0개 = 0단계)도 여기서 함께 걸러진다
    assert all(set(names(body, column)) == WRITERS for column in body)
    assert "이름남은이" not in names(body, "by_sentences")


def test_a_tie_comes_out_in_the_same_order_every_time(client, board):
    """같은 수인 사람이 Top 5의 경계에 걸려도 순서가 흔들리면 안 된다"""
    for number in range(7):
        board["write"](board["person"](f"동점{number}"), 1)

    first = ranking(client)
    again = ranking(client)

    assert first == again
    # 문장 수가 같으면 사람 번호가 작은(= 먼저 만들어진) 쪽부터 — 일곱 중 앞의 둘만 올라옴
    assert names(first, "by_sentences") == ["글많은이", "중간이", "추천많은이", "동점0", "동점1"]
    # 추천이 0표로 같은 사람끼리는 점수로 갈림 (60점인 글많은이가 10점인 동점들보다 앞)
    assert names(first, "by_ups") == ["추천많은이", "중간이", "글많은이", "동점0", "동점1"]


def test_a_guest_can_see_the_ranking(client, board):
    from app.deps import get_current_user, get_optional_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    app.dependency_overrides.pop(get_optional_user)
    client.cookies.clear()

    response = client.get("/api/stats/top-authors")

    assert response.status_code == 200
    assert names(response.json(), "by_level")[0] == "글많은이"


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


def test_more_writers_do_not_mean_more_queries(client, db_conn, board):
    """작가가 늘어도 질의 수가 그대로여야 한다

    한 사람씩 레벨을 물으면 작가 수만큼 질의가 늘어난다. 그 실수가 다시 들어와도 여기서 걸리도록
    작가 3명일 때와 11명일 때를 **견주어** 센다 (외울 숫자가 없어도 늘어난 것은 보인다)
    """
    with counting(db_conn) as few:
        assert len(ranking(client)["by_level"]) == 3

    for number in range(8):
        board["write"](board["person"](f"늘어난이{number}"), number + 1)

    with counting(db_conn) as more:
        assert len(ranking(client)["by_level"]) == 5

    assert len(more) == len(few)

"""알림함 (D-104)

- 내가 한 일은 내게 알리지 않는다 (알림함이 내 발소리로 가득 차지 않도록)
- 끈 종류는 쌓이지 않는다 / 기본이 꺼진 두 종류는 켤 때까지 조용하다
- 답글은 **불린 사람에게만** — 글쓴이에게도 보내면 한 번의 답글이 두 줄이 된다
- 지워지거나 접힌 대상은 알림함에서도 가려진다 (그 대상의 화면과 같은 규칙, D-69)
- 줄이 몇 개든 쿼리 수는 그대로여야 한다 (한 줄씩 대상을 물으면 목록 길이만큼 늘어남)
"""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, text

from app.schemas.notification import NotificationKind
from app.services.notifications import GROUPS, KINDS

ADD_USER = text(
    "INSERT INTO users (provider, provider_user_id, nickname) "
    "VALUES ('google', :sub, :nickname) RETURNING id"
)
ADD_SENTENCE = text(
    "INSERT INTO sentences (story_id, parent_id, author_id, content, depth, created_at) "
    "VALUES (:story, :parent, :author, :content, 1, :at) RETURNING id"
)
ADD_NOTIFICATION = text(
    "INSERT INTO notifications (user_id, kind, actor_id, story_id, sentence_id, created_at, read_at)"
    " VALUES (:user, :kind, :actor, :story, :sentence, :at, :read) RETURNING id"
)
ADD_VOTE = text(
    "INSERT INTO sentence_votes (user_id, sentence_id, value) VALUES (:user, :sentence, 1)"
)
ADD_REPORT = text(
    "INSERT INTO reports (reporter_id, sentence_id, reason) VALUES (:user, :target, 'abuse')"
)
WITHDRAW = text(
    "UPDATE users SET nickname = NULL, deleted_at = now(), "
    "provider_user_id = 'deleted-' || id WHERE id = :id"
)
SET_SENTENCE_STATUS = text("UPDATE sentences SET status = :status WHERE id = :id")
SET_COMMENT_STATUS = text("UPDATE forum_comments SET status = :status WHERE id = :id")
ABUSE = {"reason": "abuse", "detail": "욕을 했어요"}


def days_ago(count: int) -> datetime:
    return datetime.now(UTC) - timedelta(days=count)


@pytest.fixture
def acting(client, db_session, seed):
    """로그인한 사람을 테스트 중간에 바꿈

    알림은 "남이 내 글에 무언가 했을 때" 생기므로, 한 테스트 안에서 두 사람이 번갈아 움직여야 한다
    """
    from app.deps import get_current_user
    from app.main import app
    from app.models import User

    def act_as(user_id: int) -> None:
        app.dependency_overrides[get_current_user] = lambda: db_session.get(User, user_id)

    yield act_as
    act_as(seed["author"])


@pytest.fixture
def make(client, db_conn, db_session, seed, acting):
    """이 파일에서 쓰는 손놀림 모음

    로그인한 사람(seed의 author)이 스토리를 하나 열어 둔 상태에서 시작
    """
    story = client.post("/api/stories", json={"title": "제목", "content": "첫 문장이다."}).json()
    story_id = story["story"]["id"]
    root = story["sentence"]["id"]

    def person(name: str) -> int:
        return db_conn.execute(ADD_USER, {"sub": f"sub-{name}", "nickname": name}).scalar_one()

    def sentence(author: int, content: str, at: datetime | None = None) -> int:
        """API를 거치지 않고 문장을 보탬 (점수를 미리 쌓아 둘 때 — 하루 제한을 피해 어제 날짜로)"""
        return db_conn.execute(
            ADD_SENTENCE,
            {
                "story": story_id,
                "parent": root,
                "author": author,
                "content": content,
                "at": at or days_ago(1),
            },
        ).scalar_one()

    def continue_with(author: int, content: str, parent: int | None = None) -> dict:
        """그 사람이 되어 이어 쓰기 (알림이 생기는 길을 그대로 지나감)"""
        acting(author)
        return client.post(
            f"/api/sentences/{parent or root}/children", json={"content": content}
        ).json()

    def post(author: int, title: str = "글 제목") -> dict:
        acting(author)
        return client.post(
            f"/api/stories/{story_id}/forum/posts",
            json={"title": title, "body": "글 본문이다."},
        ).json()

    def comment(author: int, post_id: int, body: str, parent_id: int | None = None) -> dict:
        acting(author)
        return client.post(
            f"/api/forum/posts/{post_id}/comments", json={"body": body, "parent_id": parent_id}
        ).json()

    return {
        "story": story_id,
        "root": root,
        "person": person,
        "sentence": sentence,
        "continue_with": continue_with,
        "post": post,
        "comment": comment,
    }


def inbox(client, query: str = "") -> dict:
    return client.get(f"/api/me/notifications{query}").json()


def kinds(client, query: str = "") -> list[str]:
    return [item["kind"] for item in inbox(client, query)["items"]]


def only(client, kind: str, query: str = "") -> list[dict]:
    return [item for item in inbox(client, query)["items"] if item["kind"] == kind]


def switch(client, kind: str, enabled: bool):
    return client.put(f"/api/me/notification-settings/{kind}", json={"enabled": enabled})


# ── 종류 표 ──


def test_the_schema_knows_exactly_the_fifteen_kinds():
    """스키마의 종류 목록과 규칙 표가 어긋나면, 쌓긴 쌓이는데 화면이 받지 못하는 알림이 생긴다"""
    assert set(NotificationKind.__args__) == set(KINDS)
    # 아홉 → 열하나(펴내기 둘, D-107) → 열셋(끼워넣기 둘, D-108)
    # → 열넷(이용 제한, D-19) → 열다섯(책 가림, D-19 2026-12-13)
    assert len(KINDS) == 15


def test_the_filter_groups_hold_every_kind():
    """거르개로 고를 수 없는 종류가 있으면 그 알림은 "전체"에서만 보인다"""
    assert set(GROUPS) == {"sentence", "up", "forum", "report", "level"}
    assert sorted(kind for group in GROUPS.values() for kind in group) == sorted(KINDS)


def test_defaults_are_on_except_post_up_and_manager_appointed(client):
    """기본값은 코드에 있고(저장된 줄 없음), 화면은 열다섯 줄을 모두 받는다"""
    items = client.get("/api/me/notification-settings").json()["items"]

    assert {item["kind"]: item["enabled"] for item in items} == {
        "sentence_continued": True,
        # 가지가 끝났다 — 기본으로 켜짐 (D-105)
        "branch_ended": True,
        # 펴내기 투표 둘 — 투표 권리를 알리는 알림이라 기본으로 켜짐 (D-107)
        "book_vote_opened": True,
        "book_published": True,
        # 끼워넣기 둘 — 내가 지운 자리가 남의 글로 채워지면 점수가 내려가므로 기본으로 켜짐 (D-108)
        "fill_opened": True,
        "fill_decided": True,
        "sentence_up": True,
        "post_up": False,
        "post_comment": True,
        "comment_reply": True,
        "manager_appointed": False,
        "content_folded": True,
        # 책 가림 — 늘 사람이 한 일이고 사유가 함께 오므로 기본으로 켜짐 (D-19)
        "book_hidden": True,
        # 이용 제한 — 사유를 알려야 하는 알림이라 기본으로 켜짐 (D-19, 약관 제26조 ⑦)
        "account_suspended": True,
        "level_up": True,
    }
    assert [item["group"] for item in items if item["kind"] == "post_up"] == ["up"]


# ── 1. 이어 쓰면 윗 문장을 쓴 사람에게 ──


def test_continuing_someones_sentence_notifies_that_author(client, make, acting, seed):
    """작가가 알 길이 없던 그 일 — 누가 내 문장을 이어 썼다 (D-104의 출발점)"""
    reader = make["person"]("이어쓴이")
    written = make["continue_with"](reader, "그리고 비가 내렸다.")

    acting(seed["author"])
    found = only(client, "sentence_continued")[0]

    assert found["sentence_id"] == written["id"]
    assert found["preview"] == "그리고 비가 내렸다."
    assert found["actor_nickname"] == "이어쓴이"
    assert found["actor_withdrawn"] is False
    assert (found["story_id"], found["story_title"]) == (make["story"], "제목")
    assert (found["group"], found["unread"], found["read_at"]) == ("sentence", True, None)


# ── 2. 내가 한 일은 내게 알리지 않음 ──


def test_my_own_doing_never_reaches_me(client, make, seed, acting):
    """내 발소리로 알림함이 차면 남이 한 일이 묻힌다"""
    mine = make["continue_with"](seed["author"], "내가 내 뒤에 이어 썼다.")
    refused = client.put(f"/api/sentences/{mine['id']}/vote", json={"value": 1})
    my_post = make["post"](seed["author"])
    make["comment"](seed["author"], my_post["id"], "내 글에 내가 쓴 댓글이다.")

    acting(seed["author"])
    said = kinds(client)

    # 자기 문장에는 투표 자체가 막혀 있고(D-52), 그래서 추천 알림도 생길 길이 없다
    assert refused.status_code == 403
    assert "sentence_continued" not in said
    assert "sentence_up" not in said
    assert "post_comment" not in said
    # 거르개로 봐도 비어 있어야 함 (전체에서만 안 보이는 것이 아니라 애초에 쌓이지 않음)
    assert inbox(client, "?group=sentence")["total"] == 0
    assert inbox(client, "?group=forum")["total"] == 0


def test_the_door_refuses_when_the_actor_is_the_receiver(db_session, seed):
    """문(notify)에서 막는지 직접 확인 — 부르는 곳이 늘어나도 이 규칙은 한 곳에만 있어야 한다"""
    from app.models import Notification
    from app.services.notifications import notify

    notify(db_session, seed["author"], "sentence_up", actor_id=seed["author"])
    db_session.flush()

    assert db_session.query(Notification).count() == 0


def test_a_withdrawn_account_gets_nothing(client, db_conn, make, seed, acting):
    """탈퇴한 사람은 알림함을 열 화면이 없음 → 쌓아 둘 이유도 없다 (D-95)"""
    leaver = make["person"]("떠난이")
    theirs = make["sentence"](leaver, "떠난 사람이 쓴 문장이다.")
    db_conn.execute(WITHDRAW, {"id": leaver})

    acting(seed["author"])
    client.post(f"/api/sentences/{theirs}/children", json={"content": "그 뒤를 이어 쓴다."})

    left = db_conn.execute(
        text("SELECT count(*) FROM notifications WHERE user_id = :id"), {"id": leaver}
    ).scalar_one()
    assert left == 0


def test_a_withdrawn_actor_shows_as_the_withdrawn_writer(client, db_conn, make, seed, acting):
    """탈퇴했다고 그동안 한 일이 없던 일이 되지는 않음 → 이름만 "탈퇴한 작가"로 (D-95)"""
    leaver = make["person"]("곧떠날이")
    make["continue_with"](leaver, "떠나기 전에 이어 쓴 문장이다.")
    db_conn.execute(WITHDRAW, {"id": leaver})

    acting(seed["author"])
    found = only(client, "sentence_continued")[0]

    assert found["actor_nickname"] == "탈퇴한 작가"
    assert found["actor_withdrawn"] is True
    assert found["preview"] == "떠나기 전에 이어 쓴 문장이다."


# ── 3. 끈 종류는 쌓이지 않음 ──


def test_a_switched_off_kind_produces_nothing_until_it_is_switched_on(client, make, seed, acting):
    reader = make["person"]("둘러보는이")
    switch(client, "sentence_continued", False)
    make["continue_with"](reader, "껐을 때 쓴 문장이다.")

    acting(seed["author"])
    while_off = only(client, "sentence_continued")
    switch(client, "sentence_continued", True)
    make["continue_with"](reader, "켠 뒤에 쓴 문장이다.")

    acting(seed["author"])
    after_on = only(client, "sentence_continued")

    assert while_off == []
    assert [item["preview"] for item in after_on] == ["켠 뒤에 쓴 문장이다."]


def test_the_two_default_off_kinds_stay_quiet_until_asked_for(client, make, seed, acting):
    """글 추천과 관리자 임명은 기본이 꺼짐 → 켜지 않은 사람에게는 줄조차 생기지 않는다"""
    fan = make["person"]("추천하는이")
    make["sentence"](fan, "관리자가 될 사람의 문장이다.")  # 임명 대상 자격 (그 스토리에 쓴 작가)
    my_post = make["post"](seed["author"])

    acting(fan)
    client.put(f"/api/forum/posts/{my_post['id']}/vote", json={"value": 1})
    acting(seed["author"])
    client.put(f"/api/stories/{make['story']}/managers/{fan}")

    acting(seed["author"])
    quiet_post_up = only(client, "post_up")
    acting(fan)
    quiet_appointed = only(client, "manager_appointed")

    assert (quiet_post_up, quiet_appointed) == ([], [])

    # 이제 둘 다 켜고 같은 일을 다시 하면 쌓인다
    switch(client, "manager_appointed", True)
    acting(seed["author"])
    switch(client, "post_up", True)
    second_post = make["post"](seed["author"], "두 번째 글")
    acting(fan)
    client.put(f"/api/forum/posts/{second_post['id']}/vote", json={"value": 1})
    acting(seed["author"])
    client.delete(f"/api/stories/{make['story']}/managers/{fan}")
    client.put(f"/api/stories/{make['story']}/managers/{fan}")

    acting(seed["author"])
    loud_post_up = only(client, "post_up")
    acting(fan)
    loud_appointed = only(client, "manager_appointed")

    assert [item["post_id"] for item in loud_post_up] == [second_post["id"]]
    assert [item["story_id"] for item in loud_appointed] == [make["story"]]
    # 관리자 임명은 가리키는 대상이 스토리뿐 → 붙일 글자가 없다
    assert loud_appointed[0]["preview"] is None


# ── 4. 답글은 불린 사람에게만 ──


def test_a_reply_notifies_the_person_it_names_and_nobody_else(client, make, seed, acting):
    """답글까지 글쓴이에게 보내면, 댓글 열 줄이 달린 글의 주인은 알림함을 못 쓴다"""
    talker = make["person"]("댓쓴이")
    replier = make["person"]("답한이")
    my_post = make["post"](seed["author"])
    said = make["comment"](talker, my_post["id"], "첫 댓글이다.")
    answer = make["comment"](replier, my_post["id"], "그 말에 답한다.", parent_id=said["id"])

    acting(seed["author"])
    mine = kinds(client)
    acting(talker)
    talkers = only(client, "comment_reply")

    # 글쓴이에게는 맨 위 댓글 하나만 (답글은 글쓴이에게 한 말이 아니므로)
    assert mine.count("post_comment") == 1
    assert "comment_reply" not in mine
    # 불린 사람에게는 답글 알림이 가고, 글 알림(post_comment)은 가지 않음
    assert [item["comment_id"] for item in talkers] == [answer["id"]]
    assert talkers[0]["preview"] == "그 말에 답한다."
    assert talkers[0]["post_id"] == my_post["id"]
    assert "post_comment" not in kinds(client)


# ── 5. 읽음 표시 ──


@pytest.fixture
def three(client, make, seed, acting):
    """내 알림 셋 (남이 내 문장을 세 번 이어 씀)"""
    reader = make["person"]("세번쓴이")
    for number in range(3):
        make["continue_with"](reader, f"{number + 1}번째로 이어 쓴 문장이다.")
    acting(seed["author"])
    return [item["id"] for item in only(client, "sentence_continued")]


def test_reading_one_marks_only_that_one_then_read_all_marks_the_rest(client, three):
    before = inbox(client)["unread_count"]

    first = client.post(f"/api/me/notifications/{three[0]}/read").json()
    read_once = {item["id"]: item["unread"] for item in inbox(client)["items"]}
    rest = client.post("/api/me/notifications/read-all").json()
    after = inbox(client)

    assert read_once[three[0]] is False
    # 나머지는 건드리지 않음
    assert [read_once[found] for found in three[1:]] == [True, True]
    # 종 옆 숫자를 바로 고칠 수 있게 남은 수를 함께 돌려줌
    assert first == {"status": "read", "unread_count": before - 1}
    assert rest["count"] == before - 1
    assert after["unread_count"] == 0
    assert client.get("/api/me/notifications/unread-count").json() == {"count": 0}


def test_reading_an_already_read_notification_is_fine(client, three):
    before = inbox(client)["unread_count"]
    client.post(f"/api/me/notifications/{three[0]}/read")

    again = client.post(f"/api/me/notifications/{three[0]}/read")

    assert again.status_code == 200
    # 두 번 읽어도 숫자가 더 줄지 않음 (오류도 아님)
    assert again.json()["unread_count"] == before - 1


def test_someone_elses_notification_is_a_404(client, db_conn, make, seed):
    """남의 알림 번호로 "있다/없다"조차 알 수 없어야 함 → 없는 번호와 똑같은 404"""
    stranger = make["person"]("남")
    theirs = db_conn.execute(
        ADD_NOTIFICATION,
        {
            "user": stranger,
            "kind": "level_up",
            "actor": None,
            "story": None,
            "sentence": None,
            "at": days_ago(0),
            "read": None,
        },
    ).scalar_one()

    response = client.post(f"/api/me/notifications/{theirs}/read")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "NOTIFICATION_NOT_FOUND"

    # 모두 읽음도 내 줄만 건드림 → 남의 알림은 그대로 안 읽은 상태
    client.post("/api/me/notifications/read-all")
    still_unread = db_conn.execute(
        text("SELECT read_at FROM notifications WHERE id = :id"), {"id": theirs}
    ).scalar_one()
    assert still_unread is None


# ── 6. 거르개 ──


def test_the_group_filter_narrows_the_list_but_not_the_bell(client, make, seed, acting):
    """종 옆 숫자가 거르개에 따라 달라지면, 거르개를 눌렀다고 숫자가 줄어든 것처럼 보인다"""
    reader = make["person"]("섞는이")
    make["continue_with"](reader, "이어 쓴 문장이다.")
    my_post = make["post"](seed["author"])
    make["comment"](reader, my_post["id"], "댓글이다.")

    acting(seed["author"])
    whole = inbox(client)
    sentences = inbox(client, "?group=sentence")
    forum = inbox(client, "?group=forum")
    levels_only = inbox(client, "?group=level")

    assert [item["kind"] for item in sentences["items"]] == ["sentence_continued"]
    assert [item["kind"] for item in forum["items"]] == ["post_comment"]
    assert {item["kind"] for item in levels_only["items"]} == {"level_up"}
    # 묶음마다 total은 달라지지만 unread_count는 내 전체 수 그대로
    assert sentences["total"] == 1
    assert forum["total"] == 1
    assert {sentences["unread_count"], forum["unread_count"], levels_only["unread_count"]} == {
        whole["unread_count"]
    }
    assert whole["unread_count"] == whole["total"]


def test_newest_comes_first(client, three):
    shown = [item["id"] for item in inbox(client)["items"] if item["id"] in three]

    assert shown == sorted(three, reverse=True)


# ── 7. 가려진 대상 ──


def test_a_folded_or_deleted_target_sends_no_preview(client, db_conn, make, seed, acting):
    """알림함에만 접힌 문장의 본문이 남아 있으면, 가린 것이 가려지지 않은 셈이 된다 (D-69)"""
    reader = make["person"]("가려질이")
    written = make["continue_with"](reader, "접히게 될 문장이다.")
    my_post = make["post"](seed["author"])
    said = make["comment"](reader, my_post["id"], "지워질 댓글이다.")
    db_conn.execute(SET_SENTENCE_STATUS, {"status": "folded", "id": written["id"]})
    db_conn.execute(SET_COMMENT_STATUS, {"status": "removed", "id": said["id"]})

    acting(seed["author"])
    folded = only(client, "sentence_continued")[0]
    gone = only(client, "post_comment")[0]

    assert folded["preview"] is None
    # 가린 줄에 이름만 남으면 누가 썼는지 좁혀짐 → 그 일을 한 사람도 함께 가림
    assert folded["actor_nickname"] is None
    assert gone["preview"] is None
    # 알림 자체는 사라지지 않음 (가리키는 번호는 그대로 — 화면이 "가려진 내용"으로 보여 줌)
    assert folded["sentence_id"] == written["id"]
    assert gone["comment_id"] == said["id"]


def test_the_author_hears_that_their_sentence_was_folded(client, db_conn, make, seed, acting):
    """신고로 접히면 쓴 사람에게 알림 — 누가 신고했는지는 넣지 않는다 (D-93)"""
    mine = make["continue_with"](seed["author"], "신고를 받을 내 문장이다.")
    for number in range(4):
        other = make["person"](f"신고자{number}")
        db_conn.execute(ADD_REPORT, {"user": other, "target": mine["id"]})
    last = make["person"]("마지막신고자")
    acting(last)
    client.post(f"/api/sentences/{mine['id']}/reports", json=ABUSE)

    acting(seed["author"])
    found = only(client, "content_folded")[0]

    assert found["sentence_id"] == mine["id"]
    assert (found["group"], found["actor_nickname"], found["actor_withdrawn"]) == (
        "report",
        None,
        False,
    )
    # 접힌 문장이므로 본문도 보내지 않음 (내 문장이어도, 약관 26조)
    assert found["preview"] is None
    assert inbox(client, "?group=report")["total"] == 1


# ── 8. 레벨 ──


def test_crossing_a_level_boundary_by_writing_produces_one_level_up(client, make, acting):
    """문장 하나면 10점 = 1단계 「가」 → 처음 이어 쓴 사람은 그 한 줄을 받는다"""
    rookie = make["person"]("신입")
    make["continue_with"](rookie, "처음 쓴 문장이다.")

    acting(rookie)
    risen = only(client, "level_up")

    assert len(risen) == 1
    assert (risen[0]["group"], risen[0]["actor_nickname"]) == ("level", None)
    # 사람이 없는 알림이라 가리키는 대상도, 붙일 글자도 없다
    assert risen[0]["preview"] is None
    assert risen[0]["sentence_id"] is None
    assert client.get("/api/users/신입").json()["level"] == 1


def test_a_sentence_that_does_not_cross_produces_no_level_up(client, make, seed, acting):
    """「가」 줄을 다 오르면 한 단계에 20점이 든다 → 문장 하나로는 올라가지 못한다 (D-100)"""
    # 첫 문장 1개 + 20개 = 21문장 = 210점 = 21단계 (「기」, 첫 줄 끝)
    for number in range(20):
        make["sentence"](seed["author"], f"미리 써 둔 {number + 1}번째 문장이다.")

    acting(seed["author"])
    before = len(only(client, "level_up"))
    make["continue_with"](seed["author"], "스물두 번째 문장이다.")
    acting(seed["author"])
    not_yet = len(only(client, "level_up"))
    make["continue_with"](seed["author"], "스물세 번째 문장이다.")
    acting(seed["author"])
    risen = len(only(client, "level_up"))

    assert not_yet == before  # 220점 → 아직 21단계
    assert risen == before + 1  # 230점 → 22단계
    assert client.get("/api/me/summary").json()["level"] == 22


def test_an_up_vote_notifies_the_author_without_moving_the_level(client, make, seed, acting):
    fan = make["person"]("추천하는이")
    mine = make["continue_with"](seed["author"], "추천을 받을 내 문장이다.")

    acting(seed["author"])
    before = len(only(client, "level_up"))
    acting(fan)
    client.put(f"/api/sentences/{mine['id']}/vote", json={"value": 1})

    acting(seed["author"])
    after = only(client, "level_up")
    ups = only(client, "sentence_up")

    # 첫 문장 + 이어 쓴 문장 = 20점(2단계)에서 추천 1점 → 21점은 아직 2단계
    assert len(after) == before
    assert [item["sentence_id"] for item in ups] == [mine["id"]]
    assert ups[0]["preview"] == "추천을 받을 내 문장이다."
    assert ups[0]["group"] == "up"
    assert ups[0]["actor_nickname"] == "추천하는이"


def test_an_up_vote_that_crosses_a_boundary_also_says_the_level_rose(
    client, db_conn, make, seed, acting
):
    """점수가 움직이는 두 곳 중 하나는 추천을 받는 자리 → 거기서도 단계를 봐야 한다 (D-104)

    문장 1개(10점) + 추천 9개 = 19점 → 열 번째 추천이 20점을 만들어 2단계가 된다
    """
    writer = make["person"]("한문장작가")
    written = make["continue_with"](writer, "추천이 쌓일 문장이다.")
    for number in range(9):
        fan = db_conn.execute(
            ADD_USER, {"sub": f"fan-{number}", "nickname": f"팬{number}"}
        ).scalar_one()
        db_conn.execute(ADD_VOTE, {"user": fan, "sentence": written["id"]})

    acting(writer)
    before = len(only(client, "level_up"))
    acting(seed["author"])
    client.put(f"/api/sentences/{written['id']}/vote", json={"value": 1})

    acting(writer)
    risen = only(client, "level_up")

    assert len(risen) == before + 1
    assert client.get("/api/users/한문장작가").json()["level"] == 2


def test_pressing_up_twice_notifies_once(client, make, seed, acting):
    """같은 표를 다시 눌러도 바뀐 것이 없으니 알림도 한 번뿐"""
    fan = make["person"]("두번누르는이")
    mine = make["continue_with"](seed["author"], "두 번 눌릴 문장이다.")
    acting(fan)
    client.put(f"/api/sentences/{mine['id']}/vote", json={"value": 1})
    client.put(f"/api/sentences/{mine['id']}/vote", json={"value": 1})

    acting(seed["author"])

    assert len(only(client, "sentence_up")) == 1


# ── 9. 오래된 알림 치우기 ──


def test_opening_the_inbox_clears_what_is_past_the_keep_windows(client, db_conn, seed):
    """따로 돌리는 청소 작업이 없으니, 내가 열 때 내 줄만 치운다 (D-104)"""

    def stored(kind: str, age: int, read: bool, read_age: int | None = None) -> int:
        return db_conn.execute(
            ADD_NOTIFICATION,
            {
                "user": seed["author"],
                "kind": kind,
                "actor": None,
                "story": None,
                "sentence": None,
                "at": days_ago(age),
                "read": days_ago(read_age if read_age is not None else age) if read else None,
            },
        ).scalar_one()

    old_unread = stored("level_up", 100, read=False)
    old_read = stored("level_up", 40, read=True)
    fresh_unread = stored("level_up", 40, read=False)
    fresh_read = stored("level_up", 10, read=True)
    # 오래전에 온 소식이지만 **어제 읽은** 것 — 두 기준을 가르는 줄
    # 읽은 지로 재면 남고, 만든 지로 재면 사라진다. D-104는 "읽은 지 30일"
    read_yesterday = stored("level_up", 40, read=True, read_age=1)

    left = [item["id"] for item in inbox(client)["items"]]

    assert old_unread not in left  # 90일이 지나면 읽었든 안 읽었든 치움
    assert old_read not in left  # 읽은 지 40일 → 치움
    assert fresh_unread in left  # 안 읽었으면 40일이어도 남김 (아직 못 본 소식이므로)
    assert fresh_read in left
    assert read_yesterday in left


def test_housekeeping_touches_only_my_own_rows(client, db_conn, make, seed):
    """내가 열 때 남의 오래된 줄까지 치우면, 남의 알림함이 내 방문에 따라 달라진다"""
    stranger = make["person"]("남")
    theirs = db_conn.execute(
        ADD_NOTIFICATION,
        {
            "user": stranger,
            "kind": "level_up",
            "actor": None,
            "story": None,
            "sentence": None,
            "at": days_ago(100),
            "read": None,
        },
    ).scalar_one()

    inbox(client)

    still_there = db_conn.execute(
        text("SELECT count(*) FROM notifications WHERE id = :id"), {"id": theirs}
    ).scalar_one()
    assert still_there == 1


# ── 10. 줄이 늘어도 쿼리 수는 그대로 ──


@contextmanager
def counting(db_conn):
    """이 블록 안에서 DB로 나간 질의를 모두 센다"""
    sent: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        sent.append(statement)

    event.listen(db_conn.engine, "before_cursor_execute", record)
    try:
        yield sent
    finally:
        event.remove(db_conn.engine, "before_cursor_execute", record)


def test_more_rows_do_not_mean_more_queries(client, db_conn, make, seed):
    """줄마다 대상을 물으면 알림 20개짜리 목록에서 질의가 20번 늘어난다

    그 실수가 다시 들어와도 걸리도록, 1줄일 때와 5줄일 때를 **견주어** 센다
    (목록 자체가 쓰는 질의 수는 양쪽에서 똑같이 빠지므로 숫자를 외울 필요가 없다)
    """
    reader = make["person"]("여럿쓴이")

    def stored(sentence_id: int) -> None:
        db_conn.execute(
            ADD_NOTIFICATION,
            {
                "user": seed["author"],
                "kind": "sentence_continued",
                "actor": reader,
                "story": make["story"],
                "sentence": sentence_id,
                "at": days_ago(0),
                "read": None,
            },
        )

    stored(make["sentence"](reader, "첫 줄이 가리키는 문장이다."))
    with counting(db_conn) as one_row:
        assert len(inbox(client, "?group=sentence")["items"]) == 1

    for number in range(4):
        stored(make["sentence"](reader, f"{number + 2}번째 줄이 가리키는 문장이다."))
    with counting(db_conn) as five_rows:
        assert len(inbox(client, "?group=sentence")["items"]) == 5

    assert len(five_rows) == len(one_row)


def test_the_unread_count_is_one_cheap_query(client, db_conn, three):
    """모든 화면이 부르는 자리 → 세기 한 번보다 많아지면 화면 수만큼 부담이 늘어난다"""
    with counting(db_conn) as sent:
        client.get("/api/me/notifications/unread-count")

    counted = [line for line in sent if "count" in line.lower()]
    assert len(counted) == 1


# ── 설정 저장 ──


def test_an_unknown_kind_is_a_404(client):
    response = switch(client, "sentence_hugged", True)

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "NOTIFICATION_KIND_NOT_FOUND"


def test_a_choice_is_remembered_and_can_be_changed_back(client):
    switch(client, "post_up", True)
    turned_on = client.get("/api/me/notification-settings").json()["items"]
    switch(client, "post_up", False)
    turned_off = client.get("/api/me/notification-settings").json()["items"]

    def enabled(items: list[dict]) -> bool:
        return next(item["enabled"] for item in items if item["kind"] == "post_up")

    assert enabled(turned_on) is True
    assert enabled(turned_off) is False
    # 줄 수는 늘 종류 수만큼 (고른 적 없는 종류도 기본값으로 함께 보냄)
    assert len(turned_off) == len(KINDS)


def test_the_inbox_needs_login(client):
    from app.deps import get_current_user
    from app.main import app

    app.dependency_overrides.pop(get_current_user)
    client.cookies.clear()

    assert client.get("/api/me/notifications").status_code == 401
    assert client.get("/api/me/notifications/unread-count").status_code == 401
    assert client.get("/api/me/notification-settings").status_code == 401

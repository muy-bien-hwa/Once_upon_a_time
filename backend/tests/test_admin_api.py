"""운영자 화면 — 신고 처리 (#62~#65, D-19)

여기서만 나가는 것: 신고 수 · 사유 · 설명 · 신고한 사람의 닉네임 (약관 제25조 ⑥).
운영자가 아닌 사람에게는 **로그인 여부와 상관없이 404** — 그런 화면이 있다는 것조차 알리지 않음
"""

from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from sqlalchemy import text

from app.config import settings

ADD_USER = text(
    "INSERT INTO users (provider, provider_user_id, nickname) "
    "VALUES ('google', :sub, :nickname) RETURNING id"
)
ADD_REPORT = text(
    "INSERT INTO reports (reporter_id, sentence_id, reason, detail, resolved_at) "
    "VALUES (:user, :target, :reason, :detail, :resolved) RETURNING id"
)

numbering = count()


@pytest.fixture
def operator(monkeypatch, seed):
    """seed의 작가(= client가 로그인해 있는 사람)를 운영자로 둠

    설정 한 줄로 정해지므로 DB를 건드릴 일이 없다 (D-19 — 표가 아니라 설정)
    """
    monkeypatch.setattr(settings, "operator_user_ids", str(seed["author"]))
    return seed["author"]


@pytest.fixture
def story(client):
    return client.post("/api/stories", json={"title": "제목", "content": "첫 문장이다."}).json()


@pytest.fixture
def reported(client, db_conn, seed, story):
    """남이 쓴 문장 하나에 신고 둘이 쌓인 상태"""
    sentence_id = db_conn.execute(
        text(
            "INSERT INTO sentences (story_id, parent_id, author_id, content, depth) "
            "VALUES (:story, :parent, :author, '문제가 된 문장이다.', 1) RETURNING id"
        ),
        {
            "story": story["story"]["id"],
            "parent": story["sentence"]["id"],
            "author": seed["voter"],
        },
    ).scalar_one()
    pile_up(db_conn, sentence_id, 2)
    return sentence_id


def pile_up(db_conn, target_id, how_many, reason="abuse", detail="욕을 했어요", resolved=None):
    for _ in range(how_many):
        number = next(numbering)
        reporter = db_conn.execute(
            ADD_USER, {"sub": f"admin-reporter-{number}", "nickname": f"신고자{number}"}
        ).scalar_one()
        db_conn.execute(
            ADD_REPORT,
            {
                "user": reporter,
                "target": target_id,
                "reason": reason,
                "detail": detail,
                "resolved": resolved,
            },
        )


def status_of(db_conn, sentence_id):
    return db_conn.execute(
        text("SELECT status FROM sentences WHERE id = :id"), {"id": sentence_id}
    ).scalar_one()


# ── 1. 문 ──


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/api/admin/reports", None),
        ("get", "/api/admin/reports/sentence/1", None),
        ("post", "/api/admin/moderate", {"kind": "sentence", "id": 1, "action": "fold"}),
        ("post", "/api/admin/reports/purge", None),
    ],
    ids=["list", "detail", "moderate", "purge"],
)
def test_a_member_who_is_not_the_operator_gets_nothing(client, method, path, body):
    """403이 아니라 **404**다 — 403은 "여기에 관리자 화면이 있다"를 알려 주는 셈이므로"""
    answer = client.request(method, path, json=body)

    assert answer.status_code == 404
    assert answer.json()["detail"]["code"] == "NOT_FOUND"


def test_a_visitor_who_is_not_logged_in_gets_the_same_answer(client, operator):
    """로그인하지 않은 사람에게도 401이 아니라 404 — 로그인 여부조차 알려 주지 않음"""
    from app.deps import get_optional_user

    client.app.dependency_overrides[get_optional_user] = lambda: None

    assert client.get("/api/admin/reports").status_code == 404


def test_an_empty_setting_means_nobody_is_the_operator(client, monkeypatch):
    """설정을 빠뜨리면 **잠기는 방향으로** 실패한다 ("첫 회원이 관리자" 같은 기본값 없음)"""
    monkeypatch.setattr(settings, "operator_user_ids", "")

    assert client.get("/api/admin/reports").status_code == 404


def test_me_tells_the_screen_whether_to_show_the_link(client, operator):
    """화면이 마이페이지에 관리자 링크를 보일지 정하는 값 (가림막일 뿐 — 자물쇠는 위 검사)"""
    assert client.get("/api/me").json()["is_operator"] is True


# ── 2. 목록 ──


def test_the_pile_is_sorted_by_how_many_reports(client, db_conn, operator, story, reported):
    """신고가 많이 쌓인 것부터 — 가장 급한 것이 맨 위에 오도록"""
    post_id = client.post(
        f"/api/stories/{story['story']['id']}/forum/posts",
        json={"title": "문제가 된 글", "body": "본문이다."},
    ).json()["id"]
    db_conn.execute(
        text("INSERT INTO reports (reporter_id, post_id, reason) VALUES (:u, :p, 'spam')"),
        {
            "u": db_conn.execute(ADD_USER, {"sub": "p-1", "nickname": "글신고자"}).scalar_one(),
            "p": post_id,
        },
    )

    items = client.get("/api/admin/reports").json()["items"]

    assert [(item["kind"], item["report_count"]) for item in items] == [
        ("sentence", 2),
        ("post", 1),
    ]
    # 어디에 있는 글인지 이야기 제목까지 (운영자가 맥락을 보고 판단하도록)
    assert "제목" in items[0]["where"]
    assert items[0]["url"] == f"/s/{reported}"
    assert items[0]["body"] == "문제가 된 문장이다."


def test_the_pile_can_be_filtered_by_kind(client, operator, reported):
    assert client.get("/api/admin/reports?kind=post").json()["items"] == []
    assert len(client.get("/api/admin/reports?kind=sentence").json()["items"]) == 1


def test_handled_reports_leave_the_pile(client, db_conn, operator, reported):
    """조치한 뒤에는 목록에서 빠진다 (옛 신고 때문에 다시 접히지도 않음, D-95)"""
    client.post("/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": "done"})

    assert client.get("/api/admin/reports").json()["items"] == []


# ── 3. 펼치기 ──


def test_the_detail_shows_what_only_the_operator_may_see(client, operator, reported):
    """사유·500자 설명·신고한 사람 — 다른 어떤 응답에도 넣지 않는 값들 (D-93)"""
    found = client.get(f"/api/admin/reports/sentence/{reported}").json()

    assert found["report_count"] == 2
    assert found["total_count"] == 2
    assert [report["reason_label"] for report in found["reports"]] == ["욕설·비방", "욕설·비방"]
    assert found["reports"][0]["detail"] == "욕을 했어요"
    assert found["reports"][0]["reporter_nickname"].startswith("신고자")
    # 가려진 뒤에도 운영자에게는 본문이 그대로 보여야 판단할 수 있다
    assert found["body"] == "문제가 된 문장이다."
    assert found["warning"] is None


def test_hiding_a_first_sentence_carries_a_warning(client, db_conn, operator, story):
    """첫 문장을 숨기면 이야기가 통째로 사라진다 → 조치 전에 알려 줌"""
    first = story["sentence"]["id"]
    pile_up(db_conn, first, 1)

    assert "통째로 사라져요" in client.get(f"/api/admin/reports/sentence/{first}").json()["warning"]


def test_an_unknown_target_is_not_found(client, operator):
    assert client.get("/api/admin/reports/sentence/99999").status_code == 404


# ── 4. 조치 ──


@pytest.mark.parametrize(
    ("action", "status"),
    [("fold", "folded"), ("hide", "removed"), ("done", "active")],
    ids=["fold", "hide", "leave-it"],
)
def test_the_operator_changes_the_state_and_closes_the_reports(
    client, db_conn, operator, reported, action, status
):
    """어느 조치든 그 대상에 쌓인 신고를 모두 "처리됨"으로 표시한다"""
    answer = client.post(
        "/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": action}
    )

    assert answer.status_code == 200
    assert status_of(db_conn, reported) == status
    # 바뀐 모습을 그대로 돌려줌 → 화면이 그 자리에서 다시 그려진다
    assert answer.json()["status"] == status
    assert answer.json()["report_count"] == 0
    assert answer.json()["total_count"] == 2


def test_an_over_reported_sentence_can_be_brought_back(client, db_conn, operator, reported):
    """오신고 되돌리기 — 가장 자주 쓸 조치 (접힌 것도 지워진 것도 되살림)"""
    client.post("/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": "fold"})

    client.post(
        "/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": "unfold"}
    )

    assert status_of(db_conn, reported) == "active"


def test_folding_twice_is_refused(client, operator, reported):
    """이미 접힌 것을 또 접으라는 요청은 거부 (터미널 도구가 "이미 접힘"이라고 알려 주던 자리)"""
    client.post("/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": "fold"})

    answer = client.post(
        "/api/admin/moderate", json={"kind": "sentence", "id": reported, "action": "fold"}
    )

    assert answer.status_code == 409
    assert answer.json()["detail"]["code"] == "ALREADY_IN_STATE"


# ── 5. 비우기 ──


def test_only_long_handled_reports_are_purged(client, db_conn, operator, reported, story):
    """처리한 지 90일이 지난 것만 지운다 (아직 처리 안 한 신고는 그대로)"""
    old = datetime.now(UTC) - timedelta(days=91)
    pile_up(db_conn, story["sentence"]["id"], 3, resolved=old)

    assert client.get("/api/admin/reports").json()["purgeable"] == 3

    assert client.post("/api/admin/reports/purge").json()["removed"] == 3
    # 아직 처리 안 한 신고 둘은 남아 있다
    assert client.get(f"/api/admin/reports/sentence/{reported}").json()["report_count"] == 2

"""공유 그림 (F-05) — 문장마다 다른 미리보기 그림

- `/share/s/{문장번호}.png`가 그 문장이 그려진 1200×630 그림을 보냄
- 가려진 문장의 내용은 그림에도 쓰지 않음 (D-63·D-69)
"""

from io import BytesIO

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import text

from app.services import sharecard
from app.web import HIDDEN_TEXT, card_source

SAMPLE = "옛날 옛적에, 나무꾼이 산에서 주운 것은 도끼도 금도 아니었다."


@pytest.fixture
def story(client):
    return client.post(
        "/api/stories", json={"title": "말하는 고양이", "content": "옛날 옛적에 고양이가 살았다."}
    ).json()


# ── 글꼴 조각 고르기 ──────────────────────────────────────────────
# 화면용 글꼴은 조각 124개로 쪼개져 있다. CSS를 잘못 읽으면 모든 글자가 빈 네모로 그려지는데,
# 그림은 눈으로 보기 전에는 티가 안 난다 → 조각을 제대로 찾는지 여기서 지킨다


def test_font_pieces_were_read():
    assert len(sharecard._SPANS) > 100


def ink(char: str, font) -> bytes:
    """글자 하나를 그려 본 그림 (빈 네모인지 진짜 글자인지 견주려고)"""
    square = Image.new("L", (80, 80), 255)
    ImageDraw.Draw(square).text((8, 8), char, font=font, fill=0)
    return square.tobytes()


@pytest.mark.parametrize("char", ["가", "힣", "술", "A", "1", ".", "漢"])
def test_every_common_character_is_really_drawn(char):
    """조각을 잘못 고르면 글자가 아니라 빈 네모가 그려진다 — 눈으로 보기 전엔 티가 안 남"""
    font = sharecard._font(sharecard._subset_of(char), 48, 400)
    blank = Image.new("L", (80, 80), 255).tobytes()

    assert ink(char, font) != ink("\ue000", font)  # 어느 글꼴에도 없는 자리 = 빈 네모
    assert ink(char, font) != blank  # 아무것도 안 그려지지도 않음


def test_the_pieces_put_the_sentence_back_together():
    runs = sharecard._runs(SAMPLE)

    assert "".join(part for _, part in runs) == SAMPLE
    # 조각은 글자마다 번갈아 나오지만 **파일 수**는 적다 → 글꼴을 몇 개만 읽으면 된다
    assert len({subset for subset, _ in runs}) <= 10


# ── 칸 안에 담기 ─────────────────────────────────────────────────


def test_wrapping_keeps_every_character():
    lines = sharecard._wrap(SAMPLE, 56, 500)

    assert "".join(lines).replace(" ", "") == SAMPLE.replace(" ", "")


def test_a_line_break_does_not_start_with_a_full_stop():
    for size in sharecard.SENTENCE_SIZES:
        for line in sharecard._wrap("가" * 90 + ". 끝났다.", size, 500)[1:]:
            assert line[0] not in sharecard.CLOSERS


@pytest.mark.parametrize("length", [1, 35, 99, 100])
def test_any_allowed_sentence_fits_the_band(length):
    """문장은 100자까지 쓸 수 있다 (models/sentence.py) → 그 안에서는 칸을 넘지 않아야 함"""
    lines, size = sharecard._fit("가나다라마바사아자차"[: min(length, 10)] * (length // 10 + 1))

    assert len(lines) * size * sharecard.LINE_HEIGHT <= sharecard.BAND_BOTTOM - sharecard.BAND_TOP


def test_the_drawing_is_the_size_kakao_expects():
    image = Image.open(BytesIO(sharecard.render("말하는 고양이", SAMPLE, 139)))

    assert image.size == (sharecard.WIDTH, sharecard.HEIGHT)
    assert image.format == "PNG"


def test_the_sentence_is_actually_drawn():
    """글자가 하나도 안 그려져도 그림은 나온다 → 먹색 점이 실제로 찍혔는지 본다"""
    blank = Image.open(BytesIO(sharecard.render("말하는 고양이", " ", 1))).convert("L")
    written = Image.open(BytesIO(sharecard.render("말하는 고양이", SAMPLE, 139))).convert("L")

    assert sum(written.histogram()[:64]) > sum(blank.histogram()[:64]) + 5000


# ── 주소 ─────────────────────────────────────────────────────────


def test_the_card_address_sends_a_picture(client, story):
    response = client.get(f"/share/s/{story['sentence']['id']}.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert "max-age" in response.headers["cache-control"]
    assert Image.open(BytesIO(response.content)).size == (1200, 630)


@pytest.mark.parametrize("sentence_id", [999999, 0])
def test_a_missing_sentence_has_no_picture(client, sentence_id):
    assert client.get(f"/share/s/{sentence_id}.png").status_code == 404


def test_a_removed_sentence_has_no_picture(client, db_conn, story):
    sentence_id = story["sentence"]["id"]
    db_conn.execute(
        text("UPDATE sentences SET status = 'removed' WHERE id = :id"), {"id": sentence_id}
    )

    assert client.get(f"/share/s/{sentence_id}.png").status_code == 404


# ── 어떤 글을 그릴지 (태그와 같은 규칙) ──────────────────────────


def test_the_source_says_the_title_the_text_and_the_place(db_session, story):
    assert card_source(db_session, story["sentence"]["id"]) == (
        "말하는 고양이",
        "옛날 옛적에 고양이가 살았다.",
        1,  # 첫 문장이라 1번째
    )


@pytest.mark.parametrize("status", ["folded", "deleted"])
def test_a_hidden_sentence_is_not_drawn(client, db_conn, db_session, story, status):
    # 첫 문장은 "삭제" 상태가 될 수 없어서(D-66) 이어 쓴 문장으로 확인
    sentence_id = client.post(
        f"/api/sentences/{story['sentence']['id']}/children", json={"content": "고양이가 말했다."}
    ).json()["id"]
    db_conn.execute(
        text("UPDATE sentences SET status = :status WHERE id = :id"),
        {"status": status, "id": sentence_id},
    )

    assert card_source(db_session, sentence_id) == ("말하는 고양이", HIDDEN_TEXT, 2)

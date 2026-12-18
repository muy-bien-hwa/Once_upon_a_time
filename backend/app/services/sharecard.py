"""공유 그림 (F-05) — 문장 주소를 보내면 그 문장이 그려진 그림이 미리보기로 뜬다

카톡·트위터는 링크를 받으면 og:image 주소의 그림을 그대로 붙여 준다. 그림이 늘 같으면
백 번을 보내도 같은 장면이라 받는 쪽에 읽을 거리가 없다 → 문장마다 그림을 그려서 보낸다.

글꼴은 화면이 쓰는 것과 같은 것(Noto Serif KR)을 쓴다. 다만 그 글꼴은 브라우저용이라
`frontend/src/fonts/`에 조각 124개로 쪼개져 있다 — 조각마다 맡은 글자 범위가 다르고,
그 범위는 글자 순서가 아니라 쓰임새 순서라 이웃한 글자도 조각이 자주 바뀐다.
그래서 글자마다 맡은 조각을 찾아 이어 그린다 (한 문장이 읽는 파일은 보통 열 개 아래).
"""

import re
from bisect import bisect_right
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path(__file__).resolve().parents[3] / "frontend" / "src" / "fonts"
FONT_CSS = FONT_DIR / "noto-serif-kr.css"

WIDTH, HEIGHT = 1200, 630  # 카톡·트위터가 기대하는 크기 (1.91:1)

PAPER = "#f4f4f4"  # 화면과 같은 종이 색 — 흰 카드가 떠 보이게
CARD = "#ffffff"
EDGE = "#e7e5e4"
INK = "#1c1917"  # 문장 글자색
FADED = "#6d6560"  # 흐린 글자색 (D-106)
BRAND = "#1f6b3a"

MARGIN = 44  # 종이 여백 → 흰 카드가 시작하는 자리
PAD = 56  # 흰 카드 안쪽 여백
TEXT_WIDTH = WIDTH - 2 * MARGIN - 2 * PAD

RULE_Y = MARGIN + PAD  # 머리의 초록 짧은 선
TITLE_Y = RULE_Y + 24  # 이야기 제목
FOOT_Y = HEIGHT - MARGIN - PAD - 34  # 꼬리 (몇 번째 문장 · 주소)
BAND_TOP, BAND_BOTTOM = RULE_Y + 90, FOOT_Y - 16  # 문장이 들어갈 칸

# 문장이 길면 글자를 줄여 담는다 — 가장 작은 크기면 100자가 칸 안에 들어온다
SENTENCE_SIZES = (56, 50, 44, 40, 36)
LINE_HEIGHT = 1.55

# 줄 첫머리에 혼자 올 수 없는 글자 → 앞 글자와 함께 다음 줄로 내린다
CLOSERS = "，、。．,.!?)]}」』”’"


def _read_spans() -> list[tuple[int, int, int]]:
    """글꼴 CSS에서 "이 조각이 맡은 글자 범위"를 읽는다 → (시작, 끝, 조각번호) 목록"""
    css = FONT_CSS.read_text(encoding="utf-8")
    blocks = re.findall(r"noto-serif-kr-(\d+)\.woff2.*?unicode-range: ([^;]+);", css, re.S)
    spans = []
    for index, ranges in blocks:
        for part in ranges.split(","):
            bounds = part.strip().removeprefix("U+").split("-")
            spans.append((int(bounds[0], 16), int(bounds[-1], 16), int(index)))
    return sorted(spans)


_SPANS = _read_spans()
_STARTS = [start for start, _, _ in _SPANS]


def _subset_of(char: str) -> int:
    """글자 하나를 맡은 조각 번호 (맡은 조각이 없으면 첫 조각 — 빈 네모라도 크기는 맞는다)"""
    code = ord(char)
    spot = bisect_right(_STARTS, code) - 1
    if spot >= 0:
        _, end, index = _SPANS[spot]
        if code <= end:
            return index
    return _SPANS[0][2]


@lru_cache(maxsize=96)
def _font(subset: int, size: int, weight: int) -> ImageFont.FreeTypeFont:
    """조각 하나를 글꼴로 읽어 둔다 (같은 조각·크기·굵기는 한 번만 읽음)"""
    font = ImageFont.truetype(FONT_DIR / "noto-serif-kr" / f"noto-serif-kr-{subset}.woff2", size)
    font.set_variation_by_axes([weight])  # 가변 글꼴이라 굵기를 숫자로 고른다
    return font


def _runs(text: str) -> list[tuple[int, str]]:
    """글자들을 "같은 조각끼리" 묶는다 → 묶음 단위로 이어 그리면 된다"""
    runs: list[tuple[int, str]] = []
    for char in text:
        subset = _subset_of(char)
        if runs and runs[-1][0] == subset:
            runs[-1] = (subset, runs[-1][1] + char)
        else:
            runs.append((subset, char))
    return runs


def _width(text: str, size: int, weight: int) -> float:
    """그 글자들이 차지할 가로 길이"""
    return sum(_font(subset, size, weight).getlength(part) for subset, part in _runs(text))


def _line(
    pen: ImageDraw.ImageDraw, xy: tuple[float, float], text: str, font: tuple[int, int], fill: str
) -> None:
    """한 줄을 왼쪽부터 묶음 단위로 이어 그린다 (font = 크기·굵기)"""
    x, y = xy
    size, weight = font
    for subset, part in _runs(text):
        chunk = _font(subset, size, weight)
        pen.text((x, y), part, font=chunk, fill=fill, anchor="la")
        x += chunk.getlength(part)


def _wrap(text: str, size: int, weight: int) -> list[str]:
    """한글은 아무 데서나 줄이 바뀐다 → 폭이 넘치는 글자부터 다음 줄로"""
    lines: list[str] = []
    line = ""
    for char in text:
        if line and _width(line + char, size, weight) > TEXT_WIDTH:
            carry = ""
            if char in CLOSERS and len(line) > 1:
                line, carry = line[:-1], line[-1]
            lines.append(line)
            line = (carry + char).lstrip()
        else:
            line += char
    if line:
        lines.append(line)
    return lines


def _fit(text: str) -> tuple[list[str], int]:
    """칸 높이 안에 들어가는 가장 큰 글자 크기를 고른다 (줄 수가 아니라 높이로 따져야 안 넘친다)"""
    for size in SENTENCE_SIZES:
        lines = _wrap(text, size, 500)
        if len(lines) * size * LINE_HEIGHT <= BAND_BOTTOM - BAND_TOP:
            return lines, size
    # 여기까지 왔다면 100자보다 긴 문장 → 칸에 담기는 데까지만 그리고 말줄임
    smallest = SENTENCE_SIZES[-1]
    room = int((BAND_BOTTOM - BAND_TOP) / (smallest * LINE_HEIGHT))
    lines = _wrap(text, smallest, 500)[:room]
    return lines[:-1] + [lines[-1][:-1] + "…"], smallest


def render(story_title: str, sentence: str, number: int) -> bytes:
    """문장 한 개짜리 공유 그림 (PNG 바이트)"""
    canvas = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    pen = ImageDraw.Draw(canvas)
    pen.rounded_rectangle(
        (MARGIN, MARGIN, WIDTH - MARGIN, HEIGHT - MARGIN), radius=20, fill=CARD, outline=EDGE
    )

    left = MARGIN + PAD

    # 머리: 초록 짧은 선 + 이야기 제목 (share.png와 같은 차림새)
    pen.rectangle((left, RULE_Y, left + 56, RULE_Y + 4), fill=BRAND)
    title = story_title
    while len(title) > 1 and _width(title, 30, 400) > TEXT_WIDTH:  # len 확인: 끝나지 않는 일 막기
        title = title[:-2] + "…"
    _line(pen, (left, TITLE_Y), title, (30, 400), FADED)

    # 가운데: 문장 — 머리와 꼬리 사이 칸에 세로로 가운데 맞춤
    lines, size = _fit(sentence)
    step = size * LINE_HEIGHT
    y = BAND_TOP + (BAND_BOTTOM - BAND_TOP - len(lines) * step) / 2
    for line in lines:
        _line(pen, (left, y), line, (size, 500), INK)
        y += step

    # 꼬리: 몇 번째 문장인지 + 주소
    _line(pen, (left, FOOT_Y), f"{number}번째 문장", (26, 400), FADED)
    address = "relaystory.kr"
    _line(pen, (WIDTH - MARGIN - PAD - _width(address, 26, 600), FOOT_Y), address, (26, 600), BRAND)

    out = BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue()

"""신고 처리 도구 (F-10, D-19·D-93)

**앱의 관리자 화면과 같은 일을 한다.** 규칙은 한곳(`app/services/moderation.py`)에만 두고
이 파일은 터미널에 보여 주고 물어보는 일만 한다 → 두 길의 동작이 갈라지지 않는다 (D-19 결정 4).

이 도구를 남겨 둔 까닭: 화면이 깨지거나 로그인이 막혔을 때도 조치할 수 있는 뒷문이 필요해서다.
가장 급한 조치를 해야 하는 순간이 하필 앱이 고장 난 때일 수 있다.
"""

import argparse
import unicodedata
from datetime import datetime, timedelta

from fastapi import HTTPException

from app.db import SessionLocal
from app.services import moderation
from app.services.moderation import TARGETS
from app.timeutil import KST

# 터미널에서는 우리말로 치는 쪽이 편하다 (영어 이름도 받음)
NAMES = {"문장": "sentence", "글": "post", "댓글": "comment"}


def kind_of(name: str) -> str:
    """'문장'도 'sentence'도 받아서 서비스가 쓰는 이름으로"""
    kind = NAMES.get(name, name.lower())
    if kind not in TARGETS:
        raise SystemExit(f"종류는 문장·글·댓글 중 하나여야 해요 (받은 값: {name})")
    return kind


def pad(text: str, width: int) -> str:
    """표가 삐뚤어지지 않게 자리 맞추기 (한글은 터미널에서 두 칸을 차지함)"""
    used = sum(2 if unicodedata.east_asian_width(letter) in "WF" else 1 for letter in text)
    return text + " " * max(width - used, 0)


def shorten(text: str, width: int = 40) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= width else flat[: width - 1] + "…"


def when(moment: datetime) -> str:
    """한국 시간으로 (DB에는 UTC로 저장, docs 05)"""
    return moment.astimezone(KST).strftime("%Y-%m-%d %H:%M")


def confirm(question: str) -> bool:
    answer = input(f"{question} (y/N) ").strip().lower()
    return answer in ("y", "yes")


def show_list(db, kinds: list[str], limit: int) -> None:
    piled = moderation.pile(db, kinds, limit)
    if not piled.items:
        print("처리할 신고가 없어요.")
    else:
        print(
            f"{pad('종류', 6)}{'번호':>6}{'신고':>6}  {pad('상태', 6)}{pad('쓴 사람', 14)}"
            f"{pad('마지막 신고', 18)}내용"
        )
        for item in piled.items:
            print(
                f"{pad(item.kind_label, 6)}{item.id:>6}{item.report_count:>6}  "
                f"{pad(item.status_label, 6)}{pad(item.author_nickname, 14)}"
                f"{pad(when(item.last_reported_at), 18)}{shorten(item.title or item.body)}"
            )
        if piled.total > len(piled.items):
            print(
                f"... 그 밖에 {piled.total - len(piled.items)}개 더 (--limit 으로 늘릴 수 있어요)"
            )
    if piled.purgeable:
        print(f"\n※ 처리한 지 오래된 신고 {piled.purgeable}건 — `purge`로 지울 때가 됐어요.")


def describe(found) -> None:
    """대상 한 건의 정보 (바꾸기 전에도 이걸 먼저 보여줌)"""
    print(
        f"[{found.kind_label} {found.id}번] 상태: {found.status_label} · "
        f"신고 {found.total_count}건 (처리 안 한 것 {found.report_count}건)"
    )
    print(
        f"쓴 사람: {found.author_nickname} (유저 {found.author_id}번) · 쓴 때: {when(found.created_at)}"
    )
    print(f"어디: {found.where} · 주소 {found.url}")
    print("-" * 60)
    if found.title:
        print(found.title)
    print(found.body)
    print("-" * 60)


def show_one(db, kind: str, target_id: int) -> None:
    found = moderation.detail(db, kind, target_id)
    describe(found)
    if not found.reports:
        print("신고 내역이 없어요.")
        return

    print(f"신고 {len(found.reports)}건:")
    for report in found.reports:
        mark = f" [처리됨 {when(report.resolved_at)}]" if report.resolved_at else ""
        print(
            f"  · {when(report.created_at)} {report.reporter_nickname} — {report.reason_label}{mark}"
        )
        if report.detail:
            print(f"    “{report.detail}”")


QUESTIONS = {
    "unfold": ("되돌릴까요? (다시 보이게 됩니다)", "다시 보이게 했어요."),
    "fold": ("가릴까요? (내용이 '신고 처리된 …'으로 바뀝니다)", "가렸어요."),
    "hide": ("완전히 숨길까요? (목록에서 사라집니다)", "숨겼어요."),
    "done": ("신고만 처리됨으로 둘까요? (상태는 그대로)", "그대로 두었어요."),
}


def ask_reason() -> str | None:
    """접거나 숨길 때 쓴 사람에게 보낼 사유 (비울 수 없음, 약관 제26조 ⑩)

    화면과 같은 규칙이다 — 뒷문으로 들어오면 통지를 건너뛸 수 있게 두면 규칙이 갈라진다.
    그만두려면 빈 줄을 넣으면 된다
    """
    reason = input("쓴 사람에게 보낼 사유 (그대로 전해집니다 / 빈 줄이면 그만두기): ").strip()
    if not reason:
        return None
    return reason[:500]


def change(db, kind: str, target_id: int, action: str) -> None:
    """보여주고 → 묻고 → 바꿈. 판단은 신고 내용이 아니라 **글 자체를 보고** 한다"""
    found = moderation.detail(db, kind, target_id)
    describe(found)
    if found.warning:
        print(f"※ {found.warning}")

    reason = ""
    if action in moderation.NOTIFIED:
        asked = ask_reason()
        if asked is None:
            print("그만뒀어요.")
            return
        reason = asked

    question, done = QUESTIONS[action]
    if not confirm(question):
        print("그만뒀어요.")
        return

    try:
        after = moderation.act(db, kind, target_id, action, reason)
    except HTTPException as refused:
        print(refused.detail["message"])
        return
    closed = found.report_count - after.report_count
    print(f"{done} (신고 {closed}건을 처리됨으로 표시)")


def purge(db, days: int) -> None:
    """처리한 지 오래된 신고 지우기 (운영정책 7조 — 사본은 남기지 않음)"""
    keep = timedelta(days=days)
    old = moderation.purgeable(db, keep)
    if not old:
        print(f"{days}일이 지난 신고 기록이 없어요.")
        return
    if not confirm(f"처리한 지 {days}일이 지난 신고 {old}건을 지울까요? (되돌릴 수 없음)"):
        print("그만뒀어요.")
        return
    print(f"신고 {moderation.purge(db, keep)}건을 지웠어요.")


def main() -> None:
    parser = argparse.ArgumentParser(description="신고 처리 도구 (PM용)")
    commands = parser.add_subparsers(dest="command", required=True)

    listing = commands.add_parser("list", help="신고가 쌓인 순서로 보기")
    listing.add_argument("--kind", help="문장·글·댓글 중 하나만 보기")
    listing.add_argument("--limit", type=int, default=20, help="몇 개까지 보여줄지 (기본 20)")

    for name, help_text in (
        ("show", "내용과 신고 내역 보기"),
        ("unfold", "되돌리기 (다시 보이게)"),
        ("fold", "바로 가리기"),
        ("hide", "완전히 숨기기"),
        ("done", "그대로 두고 신고만 처리됨으로"),
    ):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("kind", help="문장·글·댓글")
        sub.add_argument("id", type=int, help="번호")

    purging = commands.add_parser("purge", help="처리한 지 오래된 신고 지우기")
    purging.add_argument("--days", type=int, default=90, help="며칠 지난 것부터 (기본 90)")

    args = parser.parse_args()

    with SessionLocal() as db:
        if args.command == "list":
            kinds = [kind_of(args.kind)] if args.kind else list(TARGETS)
            show_list(db, kinds, args.limit)
        elif args.command == "show":
            show_one(db, kind_of(args.kind), args.id)
        elif args.command == "purge":
            purge(db, args.days)
        else:
            change(db, kind_of(args.kind), args.id, args.command)


if __name__ == "__main__":
    main()

"""알림 (D-104)

작가는 누가 자기 문장을 이어 썼는지 알 길이 없었다 → 알림함을 만든다.

- **문 하나**(notify)로만 쌓는다. 보내면 안 되는 경우를 한 곳에서만 막으면 되므로:
  자기가 한 일 · 그 종류를 끈 사람 · 탈퇴한 계정
- 저장(commit)은 부르는 쪽에서 한다 → 그 일과 알림이 한 묶음으로 들어가거나 함께 되돌려진다
- 내용(문장 본문·글 제목·댓글)은 복사해 두지 않고 **읽을 때** 대상에서 가져온다
  → 대상이 지워지거나 접히면 알림함에서도 함께 가려진다 (D-69, 약관 26조)
- 레벨은 저장하는 값이 아니라 늘 계산한다 (levels.py) → 점수가 움직이는 두 곳에서만
  "올랐는지"를 견주어 보고 알린다
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Row, and_, delete, func, or_, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.errors import api_error
from app.models import (
    ForumComment,
    ForumPost,
    Notification,
    NotificationSetting,
    Sentence,
    SentenceVote,
    Story,
    User,
)
from app.schemas.notification import (
    NotificationFilter,
    NotificationListOut,
    NotificationOut,
    NotificationSettingOut,
    NotificationSettingsOut,
)
from app.services import branches, levels, users
from app.services.profiles import score_where


@dataclass(frozen=True)
class Kind:
    """알림 한 종류의 규칙 — 어느 거르개 묶음에 들어가는지, 켜고 끈 적이 없을 때 켜져 있는지"""

    group: str
    default: bool


# 열다섯 종류와 기본값 (D-104, D-105, D-107, D-108, D-19)
# 기본값이 **코드에** 있으므로, 나중에 기본을 바꿀 때 저장된 설정 줄을 건드리지 않아도 된다
# (직접 고른 사람은 고른 대로, 안 고른 사람은 새 기본값으로 — notification_settings 설명 참고)
KINDS: dict[str, Kind] = {
    # 내 문장을 누가 이어 썼다 → 가리키는 것은 **새로 쓰인** 문장
    "sentence_continued": Kind("sentence", True),
    # 내가 문장을 쓴 가지가 끝났다 → 가리키는 것은 **끝으로 표시된** 문장 (D-105)
    "branch_ended": Kind("sentence", True),
    # ── 펴내기 (D-107) ──
    # 묶음을 "문장"으로 둔 까닭: 둘 다 **내가 문장을 쓴 가지**에 일어난 일이고,
    # 그 가지의 소식(branch_ended)이 이미 이 묶음에 있다 → 가지 소식을 찾는 사람이 보는 자리가 하나다.
    # 묶음을 새로 만들면 알림함 거르개에 버튼이 하나 더 생겨 화면까지 바뀌는데,
    # 늘어나는 것은 두 종류뿐이라 바꿈값이 맞지 않는다.
    # 둘 다 기본으로 켬: 내가 쓴 글이 책이 되는 일에 대한 **투표 권리**를 알리는 알림이라,
    # 못 보고 지나가면 그 사람의 표가 사라진다 (기본으로 꺼 둘 수 있는 종류가 아니다)
    #
    # 펴낼지 묻는 투표가 열렸다 → 가리키는 것은 가지의 **끝 문장** (그 번호로 가지 전체를 읽는다)
    "book_vote_opened": Kind("sentence", True),
    # 그 가지가 책이 되어 도서관에 들어갔다
    "book_published": Kind("sentence", True),
    # ── 끼워넣기 (D-108) ──
    # 묶음을 "문장"으로 둔 까닭은 펴내기와 같다 — 내 문장에 맞닿은 일이고, 묶음을 새로 만들면
    # 알림함 거르개에 버튼이 하나 더 생겨 화면까지 바뀐다.
    # 둘 다 기본으로 켬: 받는 사람이 **그 자리를 지운 작가**와 **바로 아래 문장을 쓴 작가**라,
    # 못 보고 지나가면 내가 지운 자리가 남의 글로 채워지고 내 점수가 내려간 것을 모르게 된다
    # (D-108 6-다 — 끼워넣기가 성립하면 옛 줄이 removed가 되어 점수·작가 수에서 빠진다)
    #
    # 그 빈자리에 후보가 들어와 모집이 열렸다 → 가리키는 것은 **빈자리 그 줄**
    "fill_opened": Kind("sentence", True),
    # 모집이 끝났다 (채워졌거나 빈자리로 남았다) → 가리키는 것은 **관리자 봇의 결과 글**
    "fill_decided": Kind("sentence", True),
    "sentence_up": Kind("up", True),
    # 소통 공간의 글 추천은 조용히 — 원하는 사람만 켠다 (D-104)
    "post_up": Kind("up", False),
    "post_comment": Kind("forum", True),
    "comment_reply": Kind("forum", True),
    "manager_appointed": Kind("forum", False),
    "content_folded": Kind("report", True),
    # 내 문장이 담긴 **책**이 운영자에게 가려졌다 (D-19, 2026-12-13 PM 결정)
    # 책은 자동으로 가려지지 않으므로 이 알림은 늘 사람이 한 일이고, 늘 사유가 함께 온다.
    # 가지에 문장을 쓴 작가 **모두**에게 가는 첫 알림이다 (책 한 권은 여럿의 것이므로)
    "book_hidden": Kind("report", True),
    # 이용이 제한되었다 (D-19, 약관 제26조 ⑦) — 가리키는 곳이 없다(마이페이지에서 사유를 봄).
    # 끌 수는 있지만 끄더라도 **마이페이지의 띠**는 그대로 뜬다 (사유 통지는 약관이 요구하는 일)
    "account_suspended": Kind("report", True),
    "level_up": Kind("level", True),
}

# 거르개 묶음 → 그 묶음에 든 종류들 (KINDS에서 만들어 둘이 어긋날 수 없게)
GROUPS: dict[str, tuple[str, ...]] = {
    group: tuple(kind for kind, rule in KINDS.items() if rule.group == group)
    for group in dict.fromkeys(rule.group for rule in KINDS.values())
}

# 알림을 남겨 두는 기간 (D-104). 둘 다 "알림이 생긴 때"를 기준으로 셈 → 설명이 하나로 끝남
KEEP = timedelta(days=90)
KEEP_READ = timedelta(days=30)

_actor = aliased(User)


def notify(db: Session, user_id: int | None, kind: str, actor_id: int | None = None, **targets):
    """알림 한 줄 쌓기. 보낼 이유가 없으면 **조용히** 아무것도 하지 않는다

    조용히 넘어가는 까닭: 부르는 쪽(문장 쓰기·투표·댓글)은 알림 때문에 실패해서는 안 된다.
    targets = story_id · sentence_id · post_id · comment_id 중 그 종류가 가리키는 칸만
    (운영자 조치 알림은 reason도 함께 보낸다 — models/notification.py)
    """
    if user_id is None:
        # 받을 사람이 없는 일 (예: 첫 문장에는 이어 쓸 윗 문장이 없음)
        return
    if user_id == actor_id:
        # 자기가 한 일은 자기에게 알리지 않음
        return
    if not _wanted(db, user_id, kind):
        return

    db.add(Notification(user_id=user_id, kind=kind, actor_id=actor_id, **targets))


def _wanted(db: Session, user_id: int, kind: str) -> bool:
    """그 사람이 이 종류를 받기로 했는지 (탈퇴한 계정에는 쌓지 않음)

    설정 줄이 없으면 기본값 → 계정 상태와 설정을 **한 번에** 물어 쿼리를 하나로 둔다
    """
    found = db.execute(
        select(User.deleted_at, NotificationSetting.enabled)
        .outerjoin(
            NotificationSetting,
            and_(NotificationSetting.user_id == User.id, NotificationSetting.kind == kind),
        )
        .where(User.id == user_id)
    ).first()
    if found is None:
        return False
    deleted_at, enabled = found
    if deleted_at is not None:
        # 탈퇴한 사람은 알림함을 열 화면이 없음
        return False
    return KINDS[kind].default if enabled is None else enabled


def check_level_up(db: Session, user_id: int, earned: int) -> None:
    """방금 점수를 받은 사람의 레벨이 올랐으면 알려 줌 (D-104)

    점수가 움직이는 곳은 두 군데뿐이다 — 문장을 쓸 때(+10)와 추천을 받을 때(+1).
    그 두 곳에서 지금 점수를 한 번 세고, "방금 받은 점수를 빼기 전"과 단계를 견준다.
    세는 범위는 profiles.score_where() → 알림이 말하는 레벨이 마이페이지·작가 화면과 늘 같다
    """
    now = _score_of(db, user_id)
    if levels.level_of(now) > levels.level_of(now - earned):
        notify(db, user_id, "level_up")


def _score_of(db: Session, user_id: int) -> int:
    """그 사람의 지금 점수 — 쿼리 한 번 (문장 수와 받은 추천 수를 함께 셈)"""
    sentences, ups = db.execute(
        select(func.count(func.distinct(Sentence.id)), func.count(SentenceVote.user_id))
        .select_from(Sentence)
        .join(Story, Sentence.story_id == Story.id)
        .outerjoin(
            SentenceVote,
            and_(SentenceVote.sentence_id == Sentence.id, SentenceVote.value == 1),
        )
        .where(*score_where(user_id))
    ).one()
    return levels.score(sentences, ups)


def inbox(
    db: Session, user: User, page: int, size: int, group: NotificationFilter = "all"
) -> NotificationListOut:
    """내 알림함 (D-104)

    줄이 몇 개든 쿼리 수는 그대로다 — 묶어서 세기 한 번, 목록 한 번 (대상은 바깥 조인으로 함께)
    """
    purge(db, user.id)

    wanted = _group_filter(group)
    total, unread = db.execute(
        select(
            func.count().filter(wanted),
            # 안 읽은 수는 묶음과 상관없이 내 전체 → 종 옆 숫자와 어긋나지 않음
            func.count().filter(Notification.read_at.is_(None)),
        )
        .select_from(Notification)
        .where(Notification.user_id == user.id)
    ).one()

    rows = db.execute(
        select(
            Notification,
            _actor.nickname.label("actor_nickname"),
            Story.title.label("story_title"),
            Sentence.content.label("sentence_content"),
            Sentence.status.label("sentence_status"),
            ForumPost.title.label("post_title"),
            ForumPost.status.label("post_status"),
            ForumComment.body.label("comment_body"),
            ForumComment.status.label("comment_status"),
        )
        .outerjoin(_actor, _actor.id == Notification.actor_id)
        .outerjoin(Story, Story.id == Notification.story_id)
        .outerjoin(Sentence, Sentence.id == Notification.sentence_id)
        .outerjoin(ForumPost, ForumPost.id == Notification.post_id)
        .outerjoin(ForumComment, ForumComment.id == Notification.comment_id)
        .where(Notification.user_id == user.id, wanted)
        # 같은 시각에 쌓인 알림끼리도 순서가 흔들리지 않게 id까지 (쪽을 넘겨도 빠지거나 겹치지 않음)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()

    holes = _holes(db, rows)

    return NotificationListOut(
        items=[_to_out(row, holes) for row in rows],
        page=page,
        size=size,
        total=total,
        unread_count=unread,
    )


def _group_filter(group: NotificationFilter):
    """고른 묶음에 든 종류만 (all이면 가리지 않음)"""
    return true() if group == "all" else Notification.kind.in_(GROUPS[group])


def unread_count(db: Session, user_id: int) -> int:
    """종 옆 숫자 — 모든 화면이 부르므로 세기 한 번만 (안 읽은 줄만 모아 둔 인덱스를 씀)"""
    return db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id, Notification.read_at.is_(None))
    )


def mark_read(db: Session, user: User, notification_id: int) -> int:
    """알림 하나 읽음 표시. 이미 읽은 것도 그냥 성공 / 남의 알림은 없는 것과 같음(404)

    돌려주는 값: 지금 안 읽은 알림 수 (종 옆 숫자를 바로 고칠 수 있게)
    """
    found = db.get(Notification, notification_id)
    # 남의 알림 번호로 "있다/없다"를 알아낼 수 없게, 없는 번호와 똑같이 404
    if found is None or found.user_id != user.id:
        raise api_error(404, "NOTIFICATION_NOT_FOUND", "없는 알림이에요")
    if found.read_at is None:
        found.read_at = datetime.now(UTC)
        db.commit()
    return unread_count(db, user.id)


def mark_all_read(db: Session, user: User) -> int:
    """안 읽은 알림을 모두 읽음으로. 돌려주는 값: 그렇게 바꾼 수"""
    marked = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=func.now())
    ).rowcount
    db.commit()
    return marked


def purge(db: Session, user_id: int) -> int:
    """오래된 내 알림 지우기 (D-104)

    따로 돌리는 청소 작업이 없으므로 **내가 알림함을 열 때** 내 줄만 치운다 →
    남의 줄을 건드리지 않고, 한 문장으로 끝나며, 아무도 안 열면 할 일도 없다
    """
    now = datetime.now(UTC)
    gone = db.execute(
        delete(Notification).where(
            Notification.user_id == user_id,
            or_(
                Notification.created_at < now - KEEP,
                # 읽은 지 오래된 것 — 만든 지가 아니라 **읽은 지** 기준 (D-104)
                # 오래전에 온 소식이라도 어제 읽었다면 어제 본 것이므로 바로 치우지 않는다
                Notification.read_at < now - KEEP_READ,
            ),
        )
    ).rowcount
    db.commit()
    return gone


def settings_of(db: Session, user: User) -> NotificationSettingsOut:
    """알림 설정 화면 — 종류 전부, 고른 적 없는 것은 기본값으로"""
    chosen = dict(
        db.execute(
            select(NotificationSetting.kind, NotificationSetting.enabled).where(
                NotificationSetting.user_id == user.id
            )
        ).all()
    )
    return NotificationSettingsOut(
        items=[
            NotificationSettingOut(
                kind=kind, group=rule.group, enabled=chosen.get(kind, rule.default)
            )
            for kind, rule in KINDS.items()
        ]
    )


def set_setting(db: Session, user: User, kind: str, enabled: bool) -> NotificationSettingOut:
    """한 종류 켜고 끄기 — 직접 고른 것만 한 줄로 남김"""
    if kind not in KINDS:
        raise api_error(404, "NOTIFICATION_KIND_NOT_FOUND", "없는 알림 종류예요")

    # 거의 동시에 두 번 눌려도 중복으로 터지지 않게 DB가 한 번에 처리 (투표와 같은 방식)
    db.execute(
        insert(NotificationSetting)
        .values(user_id=user.id, kind=kind, enabled=enabled)
        .on_conflict_do_update(
            index_elements=[NotificationSetting.user_id, NotificationSetting.kind],
            set_={"enabled": enabled},
        )
    )
    db.commit()
    return NotificationSettingOut(kind=kind, group=KINDS[kind].group, enabled=enabled)


def _holes(db: Session, rows: list[Row]) -> dict[int, int]:
    """이 쪽에 실린 펴내기 투표 알림마다 "그 가지에 있는 삭제된 문장 수" (D-107)

    PM 결정: 투표가 열렸다는 알림은 **구멍이 몇 개인 책인지**를 함께 알려야 한다
    (찬성을 누르기 전에 알아야 하는 수이므로).

    알림 표에는 숫자를 담을 칸이 없고, 일부러 없다 — 본문·제목을 복사해 두지 않고 읽을 때
    대상에서 가져오는 표다 (D-104). 숫자도 그 규칙을 따라 **읽을 때 센다**:
    칸을 새로 만들어 적어 두면 그 뒤 문장이 더 지워졌을 때 알림만 옛 수를 말하게 된다.

    줄마다 세면 알림 수만큼 질의가 늘어나므로, 이 쪽에 실린 가지를 **한 번에** 센다
    (펴내기 알림이 한 줄도 없으면 질의도 나가지 않는다 → 보통 알림함은 예전과 같은 질의 수)
    """
    endings = [
        row[0].sentence_id
        for row in rows
        if row[0].kind == "book_vote_opened" and row[0].sentence_id
    ]
    return {ending: stats.deleted for ending, stats in branches.stats(db, endings).items()}


def _to_out(row: Row, holes: dict[int, int]) -> NotificationOut:
    found: Notification = row[0]
    preview, hidden = _preview(row)
    return NotificationOut(
        id=found.id,
        kind=found.kind,
        group=KINDS[found.kind].group,
        created_at=found.created_at,
        read_at=found.read_at,
        unread=found.read_at is None,
        # 대상을 가린 줄은 그 일을 한 사람도 가림 (이름만 남으면 누가 썼는지 좁혀짐, D-69)
        actor_nickname=(
            None if found.actor_id is None or hidden else users.name_of(row.actor_nickname)
        ),
        actor_withdrawn=found.actor_id is not None and row.actor_nickname is None,
        story_id=found.story_id,
        story_title=row.story_title,
        sentence_id=found.sentence_id,
        post_id=found.post_id,
        comment_id=found.comment_id,
        preview=preview,
        # 운영자가 적어 보낸 사유 — 가려진 뒤에도 읽혀야 하므로 알림 줄에 그대로 담겨 있다 (D-19)
        reason=found.reason,
        # 펴내기 투표 알림에만 붙는 수 (그 가지의 "삭제된 문장" 자리 수, D-107)
        deleted_count=holes.get(found.sentence_id) if found.kind == "book_vote_opened" else None,
    )


def _preview(row: Row) -> tuple[str | None, bool]:
    """한 줄에 붙일 글자와 "가려졌는지"

    가리키는 대상이 둘 이상 채워진 알림(댓글 알림은 글 번호도 함께 가짐)에서는
    **더 안쪽**을 고른다: 댓글 → 글 → 문장. 그 종류가 실제로 가리키는 것이 안쪽이므로
    """
    targets = (
        (row.comment_status, row.comment_body),
        (row.post_status, row.post_title),
        (row.sentence_status, row.sentence_content),
    )
    for status, text in targets:
        if status is None:
            continue
        # 지워졌거나 접힌 대상은 본문을 보내지 않음 (그 대상의 화면과 같은 규칙)
        return (text, False) if status == "active" else (None, True)
    # 가리키는 대상이 없는 알림 (레벨이 올랐다 · 관리자가 되었다)
    return None, False

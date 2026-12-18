"""공유 그림 주소 (F-05) — 카톡·트위터가 og:image로 받아 가는 그림

주소가 문장마다 다르므로(`/share/s/139.png`) 링크를 받은 사람은 보낸 사람이 읽던
그 문장을 미리보기에서 바로 읽는다. 그림을 그리는 일은 services/sharecard.py가 한다.
"""

from fastapi import APIRouter, Response

from app.deps import DbSession
from app.errors import api_error
from app.services import sharecard
from app.web import card_source

router = APIRouter(prefix="/share", tags=["share"])

# 문장 글자는 고쳐 쓸 수 없지만 **상태**는 바뀐다(신고로 가려짐) → 하루가 아니라 한 시간만
CACHE_SECONDS = 3600


@router.get("/s/{sentence_id}.png", include_in_schema=False)
def sentence_card(sentence_id: int, db: DbSession) -> Response:
    """그 문장 한 개가 그려진 1200×630 그림"""
    source = card_source(db, sentence_id)
    if source is None:
        raise api_error(404, "SENTENCE_NOT_FOUND", "없는 문장이에요")

    story_title, text, number = source
    return Response(
        sharecard.render(story_title, text, number),
        media_type="image/png",
        headers={"Cache-Control": f"public, max-age={CACHE_SECONDS}"},
    )

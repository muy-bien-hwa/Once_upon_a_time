import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import type { FillSummary } from '../api/fills.ts'
import type { Sentence } from '../api/sentences.ts'
import { formatTimeLeft } from '../lib/time.ts'

// 한 줄 높이(px) × 한 쪽 줄 수 = 쪽 높이. 줄 높이의 배수라 글줄이 반쯤 잘리지 않음
const LINE = 32
const LINES = 10
const PAGE_HEIGHT = LINE * LINES
// 쪽과 쪽 사이 간격
const GAP = 40

import { ChevronLeft, ChevronRight } from './icons.tsx'

// 지금까지의 이야기를 책처럼 보여줌: 한 쪽이 차면 옆 쪽으로 이어지고, ◀▶로 좌우로 넘김 (D-80)
// "삭제된 문장" 줄은 채울 수 있으면 누를 수 있는 줄이 됨 (끼워넣기, F-18·D-108)
export default function StoryPages({
  items,
  fills,
  onOpenFill,
}: {
  items: Sentence[]
  // 이 가지의 빈자리들 — 빈자리가 없으면 빈 목록
  fills: FillSummary[]
  onOpenFill: (sentenceId: number) => void
}) {
  const content = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const [pageCount, setPageCount] = useState(1)
  const [page, setPage] = useState(0)

  // 한 쪽 너비 = 글이 놓이는 칸의 너비 (여백 제외, 창 크기가 바뀌면 다시 잼)
  useEffect(() => {
    const element = content.current
    if (!element) return

    const update = () => setWidth(element.clientWidth)
    update()
    const observer = new ResizeObserver(update)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  // 글이 늘거나 폭이 바뀌면 쪽수를 다시 세고, 마지막 쪽(지금 읽는 문장)을 펼침
  useEffect(() => {
    const element = content.current
    if (!element || !width) return
    const count = Math.max(1, Math.round((element.scrollWidth + GAP) / (width + GAP)))
    setPageCount(count)
    setPage(count - 1)
  }, [items, width])

  return (
    <div>
      <div
        className="overflow-hidden rounded-lg bg-white px-6 shadow-paper ring-1 ring-stone-200/60"
        style={{ paddingTop: 20, paddingBottom: 20 }}
      >
        {/* 바깥 칸을 옆으로 밀어서 그 쪽만 보이게 함 (단으로 나뉜 칸 자체는 밀리지 않음) */}
        <div
          className="transition-transform duration-300"
          style={{ transform: `translateX(-${page * (width + GAP)}px)` }}
        >
          {/* 글을 쪽 너비의 단으로 흘려보냄 → 한 쪽이 차면 옆 쪽으로 이어짐 */}
          <div
            ref={content}
            className="font-serif text-[17px] text-stone-700"
            style={{
              height: PAGE_HEIGHT,
              lineHeight: `${LINE}px`,
              columnWidth: width || undefined,
              columnGap: GAP,
              columnFill: 'auto',
            }}
          >
            {items.map((sentence, index) => (
              <p
                key={sentence.id}
                className="break-inside-avoid sm:flex sm:items-baseline sm:gap-3"
              >
                <span className="sm:min-w-0 sm:flex-1">
                  <Piece
                    sentence={sentence}
                    current={index === items.length - 1}
                    hole={fills.find((item) => item.sentence_id === sentence.id)}
                    onOpenFill={onOpenFill}
                  />
                </span>
                {/* 문장 옆 여백에 작게 적는 작가 이름 (D-103) — 좁은 화면에서는 문장 끝에 붙음 */}
                {sentence.status === 'active' && (
                  <span className="ml-2 font-sans text-xs text-stone-400 sm:ml-0 sm:shrink-0">
                    {sentence.author_nickname ?? '탈퇴한 작가'}
                  </span>
                )}
                {/* 여기서 갈래가 끝났으면 여백에 작게 '끝' (D-105) — 책의 마지막 쪽처럼 */}
                {sentence.ended && (
                  <span className="ml-1.5 rounded bg-brand-50 px-1 font-sans text-[11px] font-medium text-brand-700 sm:shrink-0">
                    끝
                  </span>
                )}
              </p>
            ))}
          </div>
        </div>
      </div>

      <div className="mt-2 flex items-center justify-center gap-4 text-sm text-stone-500">
        <button
          type="button"
          aria-label="이전 쪽"
          disabled={page === 0}
          onClick={() => setPage((current) => current - 1)}
          className="rounded-lg px-3 py-1 hover:bg-stone-200/60 disabled:opacity-30 disabled:hover:bg-transparent"
        >
          <ChevronLeft className="h-4 w-4" />
        </button>
        <span className="tabular-nums">
          {page + 1} / {pageCount}
        </span>
        <button
          type="button"
          aria-label="다음 쪽"
          disabled={page >= pageCount - 1}
          onClick={() => setPage((current) => current + 1)}
          className="rounded-lg px-3 py-1 hover:bg-stone-200/60 disabled:opacity-30 disabled:hover:bg-transparent"
        >
          <ChevronRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}

// 문장 하나. 지금 읽는 문장은 강조, 앞 문장은 누르면 그 문장으로 돌아감 (D-59)
function Piece({
  sentence,
  current,
  hole,
  onOpenFill,
}: {
  sentence: Sentence
  current: boolean
  // 이 줄이 채울 수 있는 빈자리면 그 상태 (아니면 undefined)
  hole?: FillSummary
  onOpenFill: (sentenceId: number) => void
}) {
  if (sentence.status === 'folded') {
    return <span className="text-stone-400">(신고 처리된 문장)</span>
  }
  if (sentence.status === 'deleted') {
    // 펴낸 책에 담긴 빈자리는 영영 빈자리 → 누를 것이 없으므로 글자만 (D-107)
    if (hole === undefined || !hole.fillable) {
      return <span className="text-stone-400">(삭제된 문장)</span>
    }
    return <Hole hole={hole} onOpen={() => onOpenFill(hole.sentence_id)} />
  }

  if (current) {
    // 지금 읽는 문장 표시는 애니메이션 없이 항상 보이게 (움직임은 선택지 쪽에서만)
    return (
      <span className="rounded bg-brand-50 px-1 font-medium text-stone-900">
        {sentence.content}
      </span>
    )
  }

  return (
    <Link to={`/s/${sentence.id}`} className="rounded hover:bg-stone-100 hover:text-stone-900">
      {sentence.content}
    </Link>
  )
}

// 채울 수 있는 빈자리 한 줄 (F-18·D-108) — 누르면 그 자리의 모집 창이 뜸
// 모집 중이면 후보 수와 남은 기간을 그 자리에 적음: 창을 열지 않고도 "지금 뭔가 열려 있다"가 보이게
function Hole({ hole, onOpen }: { hole: FillSummary; onOpen: () => void }) {
  const running = hole.closes_at !== null

  return (
    <button
      type="button"
      onClick={onOpen}
      title="이 빈자리에 끼워넣기"
      className="rounded text-left text-stone-400 underline decoration-dotted underline-offset-4 transition hover:text-stone-600"
    >
      (삭제된 문장)
      <span
        className={`ml-1.5 whitespace-nowrap rounded-sm px-1.5 py-0.5 font-sans text-[11px] font-medium ${
          running ? 'bg-brand-50 text-brand-700' : 'bg-stone-100 text-stone-500'
        }`}
      >
        {running
          ? `후보 ${hole.candidate_count}개 · ${formatTimeLeft(hole.closes_at!)}`
          : '끼워넣기'}
      </span>
    </button>
  )
}

type Props = {
  page: number
  totalPages: number
  onChange: (page: number) => void
  // 어두운 나무색 화면(도서관의 책꽂이) 위에 놓일 때 — 종이 색 글자로는 읽히지 않음
  onDark?: boolean
}

import { ChevronLeft, ChevronRight } from './icons.tsx'

// 페이지 번호 버튼 (D-57): ‹ 1 2 3 4 5 ›
export default function Pagination({ page, totalPages, onChange, onDark = false }: Props) {
  if (totalPages <= 1) return null

  // 손가락으로 누르기 좋은 크기 (최소 44px)
  const base = 'min-h-11 min-w-11 rounded-lg px-3 text-sm'
  const quiet = onDark ? 'text-library-dim hover:bg-white/10' : 'text-stone-600 hover:bg-stone-200'
  const arrow = `${base} ${quiet} disabled:opacity-30 disabled:hover:bg-transparent`

  return (
    <nav aria-label="페이지" className="mt-8 flex justify-center gap-1">
      <button
        type="button"
        className={arrow}
        disabled={page === 1}
        onClick={() => onChange(page - 1)}
        aria-label="이전 페이지"
      >
        <ChevronLeft className="h-4 w-4" />
      </button>
      {pageWindow(page, totalPages).map((number) => (
        <button
          key={number}
          type="button"
          onClick={() => onChange(number)}
          aria-current={number === page ? 'page' : undefined}
          className={
            number === page ? `${base} bg-brand-600 font-semibold text-white` : `${base} ${quiet}`
          }
        >
          {number}
        </button>
      ))}
      <button
        type="button"
        className={arrow}
        disabled={page === totalPages}
        onClick={() => onChange(page + 1)}
        aria-label="다음 페이지"
      >
        <ChevronRight className="h-4 w-4" />
      </button>
    </nav>
  )
}

// 번호는 최대 5개, 지금 페이지가 가운데 오도록
function pageWindow(page: number, totalPages: number, count = 5): number[] {
  const start = Math.max(1, Math.min(page - Math.floor(count / 2), totalPages - count + 1))
  const end = Math.min(totalPages, start + count - 1)
  return Array.from({ length: end - start + 1 }, (_, i) => start + i)
}

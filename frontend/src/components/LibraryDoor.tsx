import { ChevronRight } from './icons.tsx'

// 화면 오른쪽 여백에 붙은 "도서관으로" 문 (PM 지시 2026-12-07)
// 새 이야기 옆의 꼬리표 버튼을 없애고 이 길만 둠 — 목록과 도서관이 **다른 방**이라는 느낌을 주려고.
// 누르면 보던 화면이 왼쪽으로 밀려 나가고 도서관이 오른쪽에서 들어온다 (lib/useSlideAway.ts)
//
// 자리: 화면 오른쪽 끝의 책장 단면(index.css의 body::after) 바로 안쪽에 세로로 섬
// → 좁은 화면에서는 이 문 밑에 글이 깔리지 않도록 홈 화면이 오른쪽 여백을 넓혀 둔다
export default function LibraryDoor({
  onEnter,
  leaving,
}: {
  onEnter: () => void
  // 이미 밀려 나가는 중이면 두 번 눌리지 않게
  leaving: boolean
}) {
  return (
    <button
      type="button"
      onClick={onEnter}
      disabled={leaving}
      className="group fixed top-1/2 right-[5px] z-50 flex -translate-y-1/2 flex-col items-center gap-2 rounded-l-xl bg-library-wall py-5 pr-2.5 pl-3 text-library-ink shadow-paper-lift ring-1 ring-shelf/70 transition hover:bg-library hover:pr-4 sm:right-[10px] sm:gap-3 sm:py-7"
    >
      <span className="font-serif text-[13px] font-semibold tracking-[0.18em] [writing-mode:vertical-rl] sm:text-[15px]">
        도서관으로
      </span>
      <ChevronRight className="h-7 w-7 transition group-hover:translate-x-1 sm:h-9 sm:w-9" />
    </button>
  )
}

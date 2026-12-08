import { Link } from 'react-router'
import type { Book } from '../api/books.ts'

// 도서관의 책꽂이 (PM 지시 2026-12-07) — 책은 표지 카드가 아니라 **책등**으로 꽂혀 있음
// 책등에 적는 것: 제목 + 저자(이야기를 시작한 작가 외 n명). 나머지(문장 수·빈자리·펴낸 날)는
// 눌러서 여는 책 화면에 있고, 여기서는 생쥐를 올리면 뜨는 설명으로만 알려 준다

// 한 칸 높이(책 + 널빤지). 널빤지는 이 높이마다 바탕 그림으로 한 줄씩 깔림
// → 책이 몇 권이든, 마지막 줄이 덜 찼어도 널빤지가 칸 끝까지 이어진다 (줄마다 세지 않아도 됨)
const ROW = 15
// 널빤지 두께
const PLANK = 0.85

// 책등 천 색 — 번호로 골라 늘 같은 색이 나옴 (화면을 다시 그려도 책이 색을 바꾸지 않게)
// 천 6색 — 어떤 천 위에서도 제목(ink 90%)과 작가줄(ink 75%)이 4.5:1을 넘도록 고른 값 (D-106)
const CLOTHS = ['#6b3f3a', '#3f5345', '#474368', '#634925', '#5a3a46', '#3f4d57']

export default function Bookcase({ books, dim }: { books: Book[]; dim: boolean }) {
  return (
    // 바깥 = 나무 틀 / 안 = 어두운 뒤판 (책 사이로 보이는 책꽂이 속)
    <div
      className={`rounded-sm bg-shelf p-2 shadow-paper-lift transition-opacity sm:p-3 ${
        dim ? 'opacity-60' : ''
      }`}
    >
      <div
        className="rounded-sm bg-library ring-1 ring-shelf-dark"
        style={{ boxShadow: 'inset 0 10px 18px -10px rgba(0, 0, 0, 0.65)' }}
      >
        {/* 위아래 여백을 주면 바탕의 널빤지 줄이 책과 어긋남 → 좌우만 띄움 */}
        <ul
          className="flex flex-wrap items-end px-3"
          // 책이 없어도 한 칸은 보이게 → 빈 널빤지가 "아직 아무 책도 없다"를 말해 줌
          style={{ ...shelfPlanks, minHeight: `${ROW}rem` }}
        >
          {books.map((book) => (
            <li
              key={book.id}
              className="flex items-end px-[1px]"
              style={{ height: `${ROW}rem`, paddingBottom: `${PLANK}rem` }}
            >
              <Spine book={book} />
            </li>
          ))}
        </ul>
      </div>
    </div>
  )
}

// 칸 밑마다 깔리는 널빤지. 위에 밝은 선·아래로 어두워지는 면 = 살짝 위에서 내려다본 나무
// (바탕 그림의 100%는 한 칸(ROW) 높이를 뜻함 → 칸마다 같은 자리에 그려진다)
const shelfPlanks = {
  backgroundImage: `linear-gradient(
    to bottom,
    transparent 0,
    transparent calc(100% - ${PLANK}rem),
    var(--color-shelf-light) calc(100% - ${PLANK}rem),
    var(--color-shelf) calc(100% - ${PLANK}rem + 2px),
    var(--color-shelf-dark) 100%
  )`,
  backgroundSize: `100% ${ROW}rem`,
  backgroundRepeat: 'repeat-y',
}

function Spine({ book }: { book: Book }) {
  const others = book.author_count - 1
  const author = others > 0 ? `${book.creator_nickname} 외 ${others}명` : book.creator_nickname
  // 문장이 많은 책은 두껍게 — 책꽂이에서 두께가 그대로 분량이 됨
  const width = Math.min(4.6, 2.6 + book.sentence_count * 0.07)
  // 책마다 키가 조금씩 다른 것이 실제 책꽂이와 닮음 (번호로 정해 늘 같은 키)
  const height = 11.5 + (book.id % 5) * 0.5

  return (
    <Link
      to={`/library/books/${book.id}`}
      // 생쥐를 올리면 책이 조금 뽑혀 나옴
      className="flex shrink-0 flex-col items-center justify-between rounded-t-[3px] py-3 text-library-ink/90 shadow-[2px_0_4px_-1px_rgba(0,0,0,0.45)] transition duration-150 hover:-translate-y-2 hover:text-library-ink hover:shadow-[3px_0_10px_-2px_rgba(0,0,0,0.6)]"
      style={{
        width: `${width}rem`,
        height: `${height}rem`,
        backgroundColor: CLOTHS[book.id % CLOTHS.length],
        // 왼쪽은 밝고 오른쪽으로 어두워짐 = 책등의 둥근 면
        backgroundImage:
          'linear-gradient(to right, rgba(255,255,255,0.2), rgba(255,255,255,0.03) 22%, rgba(0,0,0,0.1) 78%, rgba(0,0,0,0.3))',
      }}
      title={`${book.story.title} — 작가 ${book.author_count}명 · ${book.sentence_count}문장${
        book.deleted_count > 0 ? ` · 빈 자리 ${book.deleted_count}개` : ''
      }`}
    >
      {/* 책등 위쪽의 금박 두 줄 */}
      <span aria-hidden className="h-px w-3/5 shrink-0 bg-white/30" />
      <span
        aria-hidden
        className="-mt-2 h-px w-3/5 shrink-0 bg-white/30"
      />
      <span className="my-1 min-h-0 flex-1 truncate font-serif text-[13.5px] font-medium [writing-mode:vertical-rl]">
        {book.story.title}
      </span>
      <span aria-hidden className="h-px w-3/5 shrink-0 bg-white/20" />
      <span className="mt-1 max-h-[6rem] truncate text-[11px] text-library-ink/75 [writing-mode:vertical-rl]">
        {author}
      </span>
    </Link>
  )
}

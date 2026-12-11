import { Link } from 'react-router'
import type { Book } from '../api/books.ts'
import { bookSkin } from '../lib/bookSkin.ts'

// 도서관의 책꽂이 (PM 지시 2026-12-07) — 책은 표지 카드가 아니라 **책등**으로 꽂혀 있음
// 책등에 적는 것: 제목 + 저자(이야기를 시작한 작가 외 n명). 나머지(문장 수·빈자리·펴낸 날)는
// 눌러서 여는 책 화면에 있고, 여기서는 생쥐를 올리면 뜨는 설명으로만 알려 준다
//
// 두께 (PM 지시 2026-12-10): 돌려 세우지 않고 **정면을 본 채로** 입체가 되게 한다.
// 그래서 원근(transform)은 한 군데도 쓰지 않고, 깊이는 전부 **빛과 그림자**가 만든다 —
// 빛은 화면 조명과 같은 방향(위 → 아래)이므로 윗면은 밝고, 그림자는 아래로 떨어진다
//
// 책 자체는 **평면 그림체** (PM 레퍼런스 2026-12-11): 꽉 찬 색 한 장 + 그 색을 어둡게 한 색
// 한 장으로만 그리고, 결·둥근 면·번지는 그림자를 쓰지 않는다. 책꽂이(틀·널빤지·뒤판)는
// 그대로 빛을 받는다 — 레퍼런스가 말하는 것은 **책**이지 가구가 아니기 때문

// 한 칸 높이(책 + 널빤지). 널빤지는 이 높이마다 바탕 그림으로 한 줄씩 깔림
// → 책이 몇 권이든, 마지막 줄이 덜 찼어도 널빤지가 칸 끝까지 이어진다 (줄마다 세지 않아도 됨)
// 16 → 17: 띠와 라벨이 들어가면서 제목이 일찍 잘려 책을 한 단계 키웠다 (PM 지적 2026-12-11)
const ROW = 17
// 널빤지 두께
const PLANK = 0.85

export default function Bookcase({ books, dim }: { books: Book[]; dim: boolean }) {
  return (
    // 바깥 = 나무 틀 / 안 = 어두운 뒤판 (책 사이로 보이는 책꽂이 속)
    <div
      className={`rounded-sm p-2 transition-opacity sm:p-3 ${dim ? 'opacity-60' : ''}`}
      style={caseFrame}
    >
      <div className="rounded-[2px] ring-1 ring-black/40" style={caseInside}>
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

// 바깥 나무 틀. 윗면은 조명을 받아 밝고, 아랫면은 그늘 — 돌리지 않고도 두께가 보이게 하는 장치
const caseFrame = {
  backgroundColor: 'var(--color-shelf)',
  backgroundImage: `linear-gradient(
      to right,
      rgba(255, 236, 203, 0.16),
      rgba(255, 255, 255, 0) 16px,
      rgba(0, 0, 0, 0) calc(100% - 16px),
      rgba(0, 0, 0, 0.28)
    ),
    linear-gradient(
      to bottom,
      var(--color-shelf-top),
      var(--color-shelf-light) 5px,
      var(--color-shelf) 12px,
      var(--color-shelf) calc(100% - 14px),
      var(--color-shelf-dark)
    )`,
  // 틀이 벽 앞에 서 있다 → 그림자는 아래로만
  boxShadow: '0 14px 26px -12px rgba(0, 0, 0, 0.8)',
}

// 뒤판 — 벽보다 어둡고, 틀 안쪽으로 그림자가 떨어져 속이 패여 보인다.
// 위에서 내려온 빛이 윗칸에 더 많이 닿으므로 위가 조금 밝다
const caseInside = {
  backgroundColor: 'var(--color-library-back)',
  backgroundImage:
    'linear-gradient(to bottom, rgba(255, 214, 154, 0.13), rgba(255, 214, 154, 0) 48%)',
  boxShadow:
    'inset 0 14px 22px -12px rgba(0, 0, 0, 0.85), inset 15px 0 20px -15px rgba(0, 0, 0, 0.7), inset -15px 0 20px -15px rgba(0, 0, 0, 0.7)',
}

// 칸마다 되풀이되는 한 줄: 위에서부터 [윗 널빤지가 드리운 그림자] → [빈 칸] →
// [책 밑동이 닿는 어두운 자리] → [널빤지 윗면·앞면·아래]
// (바탕 그림의 100%는 한 칸(ROW) 높이를 뜻함 → 칸마다 같은 자리에 그려진다)
const shelfPlanks = {
  backgroundImage: `linear-gradient(
    to bottom,
    rgba(0, 0, 0, 0.5) 0,
    rgba(0, 0, 0, 0) 1.2rem,
    rgba(0, 0, 0, 0) calc(100% - ${PLANK}rem - 0.7rem),
    rgba(0, 0, 0, 0.32) calc(100% - ${PLANK}rem),
    var(--color-shelf-top) calc(100% - ${PLANK}rem),
    var(--color-shelf-light) calc(100% - ${PLANK}rem + 3px),
    var(--color-shelf) calc(100% - ${PLANK}rem + 6px),
    var(--color-shelf-dark) 100%
  )`,
  backgroundSize: `100% ${ROW}rem`,
  backgroundRepeat: 'repeat-y',
}

// 책등 위아래의 띠 두 줄 (레퍼런스의 금박 줄 자리). 색은 표지를 어둡게 한 색 하나뿐 —
// 2px 줄 · 2px 빈칸 · 2px 줄
const bands = (deep: string) => ({
  backgroundImage: `repeating-linear-gradient(to bottom, ${deep} 0 2px, transparent 2px 4px)`,
})

function Spine({ book }: { book: Book }) {
  const others = book.author_count - 1
  // "외 n명"은 붙임표( )로 묶어 둔다 — 줄이 넘어갈 때 "외"와 "3명"이 따로 떨어지지 않게
  const author = others > 0 ? `${book.creator_nickname} 외 ${others}명` : book.creator_nickname
  // 문장이 많은 책은 두껍게 — 책꽂이에서 두께가 그대로 분량이 됨
  const width = Math.min(4.6, 2.6 + book.sentence_count * 0.07)
  // 책마다 키가 조금씩 다른 것이 실제 책꽂이와 닮음 (번호로 정해 늘 같은 키)
  const height = 13.6 + (book.id % 5) * 0.55
  const { cover, deep } = bookSkin(book.id)

  return (
    <Link
      to={`/library/books/${book.id}`}
      // 생쥐를 올리면 책이 조금 뽑혀 나옴
      // 글자는 밝은 표지 위 — 어두운 방이지만 **밝은 바탕**이라 종이 먹을 쓴다 (4.9~8.2:1)
      className="flex shrink-0 flex-col items-stretch gap-[6px] overflow-hidden rounded-t-[4px] px-[3px] py-[7px] text-stone-900 transition-transform duration-150 hover:-translate-y-2"
      style={{
        width: `${width}rem`,
        height: `${height}rem`,
        backgroundColor: cover,
        // 옆 책과 맞닿는 자리를 가르는 선 한 줄 (번지지 않는 평면 선)
        boxShadow: `1px 0 0 0 ${deep}`,
      }}
      title={`${book.story.title} — 작가 ${book.author_count}명 · ${book.sentence_count}문장${
        book.deleted_count > 0 ? ` · 빈 자리 ${book.deleted_count}개` : ''
      }`}
    >
      <span aria-hidden className="h-[6px] shrink-0" style={bands(deep)} />
      {/* 제목이 한 줄에 안 들어가면 **왼쪽으로 한 줄 더** 흘러간다 (PM 지적 2026-12-11).
          세로쓰기는 오른쪽에서 왼쪽으로 쌓이므로, 넘치는 쪽은 늘 뒷부분이다 →
          max-w-full로 책 너비에 가둬 두면 짧은 제목은 가운데, 긴 제목은 두 줄로 읽힌다 */}
      <span className="flex min-h-0 flex-1 items-center justify-center">
        {/* 세로쓰기에서 숫자·영문만 눕지 않도록 모든 글자를 세움 (PM 지시 2026-12-10) */}
        <span className="max-h-full max-w-full overflow-hidden font-serif text-[13px] font-semibold [text-orientation:upright] [writing-mode:vertical-rl]">
          {book.story.title}
        </span>
      </span>
      {/* 작가는 제목보다 작게 — 색이 아니라 크기로 낮춘다 (The Dim-By-Size Rule) */}
      <span className="flex max-h-[5rem] shrink items-center justify-center">
        <span className="max-h-full max-w-full overflow-hidden text-[10.5px] [text-orientation:upright] [writing-mode:vertical-rl]">
          {author}
        </span>
      </span>
      <span aria-hidden className="h-[6px] shrink-0" style={bands(deep)} />
    </Link>
  )
}

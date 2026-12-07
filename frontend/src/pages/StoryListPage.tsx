import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { fetchStories, type StoryListQuery, type StorySort } from '../api/stories.ts'
import AccountBar from '../components/AccountBar.tsx'
import HomeCounts from '../components/HomeCounts.tsx'
import HotBoard from '../components/HotBoard.tsx'
import LibraryDoor from '../components/LibraryDoor.tsx'
import Notice from '../components/Notice.tsx'
import Pagination from '../components/Pagination.tsx'
import StoryCard from '../components/StoryCard.tsx'
import { useSlideAway, useSlideIn } from '../lib/useSlideAway.ts'

const SORTS: { value: StorySort; label: string }[] = [
  { value: 'latest', label: '최신순' },
  { value: 'oldest', label: '오래된순' },
  { value: 'recommended', label: '추천순' },
  { value: 'deepest', label: '깊은순' },
  { value: 'shallowest', label: '얕은순' },
]
const SIZES = [20, 50]
const DEFAULT_QUERY: StoryListQuery = { sort: 'latest', page: 1, size: 20 }

// ① 이야기(스토리) 목록 (첫 화면) — 정렬·페이지·개수는 주소(?sort=&page=&size=)에 담음
// → 새로고침·뒤로 가기·주소 공유 때도 같은 목록이 보임
export default function StoryListPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const query = readQuery(searchParams)
  // 1열·2열 선택은 주소가 아니라 이 브라우저에 기억해 둠 (공유 주소는 그대로)
  const [columns, setColumns] = useState<1 | 2>(readColumns)
  // 도서관으로 걸어 들어가기 — 이 화면이 왼쪽으로 밀려 나간 뒤에 주소가 바뀜 (PM 지시 2026-12-07)
  const { slideTo, awayClass, leaving } = useSlideAway()
  // 도서관에서 돌아온 길이면 왼쪽에서 미끄러져 들어옴 (처음 들어온 사람에게는 아무 움직임도 없음)
  const slideIn = useSlideIn()

  // 서버에서 목록 받아오기 (TanStack Query가 로딩·에러·저장(캐시)을 관리)
  const { data, isPending, isError, error, refetch, isPlaceholderData } = useQuery({
    queryKey: ['stories', query],
    queryFn: ({ signal }) => fetchStories(query, signal),
    // 페이지를 넘기는 동안 이전 목록을 그대로 보여줌 (화면 깜빡임 방지)
    placeholderData: keepPreviousData,
  })

  function changeQuery(changes: Partial<StoryListQuery>) {
    const next = { ...query, ...changes }
    // 기본값은 주소에서 뺌 → 첫 화면 주소가 그냥 "/"
    const params = new URLSearchParams()
    for (const key of ['sort', 'page', 'size'] as const) {
      if (next[key] !== DEFAULT_QUERY[key]) params.set(key, String(next[key]))
    }
    setSearchParams(params)
    window.scrollTo({ top: 0 })
  }

  function changeColumns(value: 1 | 2) {
    setColumns(value)
    try {
      localStorage.setItem(COLUMNS_KEY, String(value))
    } catch {
      // 저장이 막혀 있어도(시크릿 창 등) 화면은 그대로 동작
    }
  }

  return (
    // 밀려 나가는 것은 **안쪽 칸**이다: 바탕(종이 색)과 오른쪽 문은 제자리에 두고 글만 걸어 나감
    // (문을 밀려 나가는 칸 안에 두면 transform 때문에 화면 가운데가 아니라 긴 목록의 가운데에 붙는다)
    <main className="min-h-screen bg-paper px-4 py-8 sm:px-6">
      {/* 화면이 아주 넓을 때만 글 옆에 여백이 남음 → 그보다 좁으면 문 너비만큼 오른쪽을 비워 둠
          (xl = 1280px. 글 칸이 1152px이라 그보다 좁으면 문이 글 위에 올라탄다) */}
      <div className={`mx-auto max-w-6xl pe-14 xl:pe-0 ${slideIn} ${awayClass}`}>
        <div className="flex justify-end pt-2">
          <AccountBar />
        </div>

        <header className="pt-6 pb-12 text-center sm:pt-10 sm:pb-[4.5rem]">
          <h1 className="font-serif text-4xl font-semibold tracking-tight text-stone-900 sm:text-5xl">
            옛날 옛적에
          </h1>
          <HomeCounts />
        </header>

        <HotBoard />

        {/* 여기는 **쓰는 길** 하나만 — 도서관으로 가는 길은 화면 오른쪽의 문으로 옮김 (PM 지시 2026-12-07) */}
        {/* 위아래 얇은 선으로 랭킹 칸과 이야기 목록 사이를 끊어 줌 (랭킹 칸과 같은 폭) */}
        <div className="mt-6 flex justify-center border-y border-stone-300/80 py-4">
          <Link to="/stories/new" className="btn btn-fold btn-lg btn-primary">
            새 이야기
          </Link>
        </div>

        {/* 좁은 화면에서 넘치지 않게 줄바꿈 허용 (1열·2열 선택은 휴대폰에선 항상 1열이라 숨김) */}
        <div className="mt-8 flex flex-wrap items-center gap-2">
          <p className="mr-auto text-sm text-stone-500">{data ? `이야기 ${data.total}개` : ''}</p>
          <select
            aria-label="정렬"
            value={query.sort}
            onChange={(event) => changeQuery({ sort: event.target.value as StorySort, page: 1 })}
            className="rounded-lg border border-stone-300 bg-white px-2 py-1.5 text-sm text-stone-700"
          >
            {SORTS.map((sort) => (
              <option key={sort.value} value={sort.value}>
                {sort.label}
              </option>
            ))}
          </select>
          <div
            role="group"
            aria-label="보기 방식"
            className="hidden rounded-lg bg-stone-200 p-0.5 sm:flex"
          >
            {([1, 2] as const).map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={columns === value}
                onClick={() => changeColumns(value)}
                className={`rounded-md px-2.5 py-1 text-sm ${
                  columns === value
                    ? 'bg-white font-medium text-stone-800 shadow-sm'
                    : 'text-stone-500'
                }`}
              >
                {value === 1 ? '1열' : '여러 열'}
              </button>
            ))}
          </div>
          <div
            role="group"
            aria-label="한 페이지에 볼 개수"
            className="flex rounded-lg bg-stone-200 p-0.5"
          >
            {SIZES.map((size) => (
              <button
                key={size}
                type="button"
                aria-pressed={query.size === size}
                onClick={() => changeQuery({ size, page: 1 })}
                className={`rounded-md px-2.5 py-1.5 text-sm ${
                  query.size === size
                    ? 'bg-white font-medium text-stone-800 shadow-sm'
                    : 'text-stone-500'
                }`}
              >
                {size}개
              </button>
            ))}
          </div>
        </div>

        <section className="mt-4">
          {isPending ? (
            <Skeleton />
          ) : isError && !data ? (
            <Notice message={error.message}>
              <button type="button" onClick={() => refetch()} className="underline">
                다시 시도
              </button>
            </Notice>
          ) : data.total === 0 ? (
            <Notice message="아직 이야기가 없어요.">
              <Link to="/stories/new" className="underline">
                첫 이야기 열기
              </Link>
            </Notice>
          ) : data.items.length === 0 ? (
            <Notice message="이 페이지에는 이야기가 없어요.">
              <button type="button" onClick={() => changeQuery({ page: 1 })} className="underline">
                첫 페이지로
              </button>
            </Notice>
          ) : (
            <>
              {/* 카드 배치: 1열 · 여러 열(화면 폭에 따라 2~3열) 선택 (좁은 화면에서는 항상 1열) */}
              <ul
                className={`grid gap-3.5 ${columns === 2 ? 'sm:grid-cols-2 lg:grid-cols-3' : ''} ${
                  isPlaceholderData ? 'opacity-60' : ''
                } transition-opacity`}
              >
                {data.items.map((story) => (
                  <li key={story.id}>
                    <StoryCard story={story} />
                  </li>
                ))}
              </ul>
              <Pagination
                page={query.page}
                totalPages={Math.ceil(data.total / query.size)}
                onChange={(page) => changeQuery({ page })}
              />
            </>
          )}
        </section>
      </div>

      <LibraryDoor onEnter={() => slideTo('/library', 'left')} leaving={leaving} />
    </main>
  )
}

const COLUMNS_KEY = 'story-list-columns'

// 브라우저에 저장해 둔 보기 방식 (없거나 읽지 못하면 2열)
function readColumns(): 1 | 2 {
  try {
    return localStorage.getItem(COLUMNS_KEY) === '1' ? 1 : 2
  } catch {
    return 2
  }
}

// 주소의 값이 이상하면(없는 정렬, 음수 페이지 등) 기본값으로
function readQuery(params: URLSearchParams): StoryListQuery {
  const sortParam = params.get('sort')
  const sort = SORTS.find((item) => item.value === sortParam)?.value ?? DEFAULT_QUERY.sort
  const page = Math.max(1, Math.floor(Number(params.get('page'))) || 1)
  const sizeParam = Number(params.get('size'))
  const size = SIZES.includes(sizeParam) ? sizeParam : DEFAULT_QUERY.size
  return { sort, page, size }
}

function Skeleton() {
  return (
    <ul className="space-y-3" aria-label="불러오는 중">
      {[0, 1, 2].map((i) => (
        <li key={i} className="h-56 animate-pulse rounded-lg bg-stone-200/70" />
      ))}
    </ul>
  )
}

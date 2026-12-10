import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { fetchBooks, fetchProposals } from '../api/books.ts'
import AccountBar from '../components/AccountBar.tsx'
import Bookcase from '../components/Bookcase.tsx'
import { PillButton } from '../components/ListControls.tsx'
import Notice from '../components/Notice.tsx'
import Pagination from '../components/Pagination.tsx'
import ProposalRow from '../components/ProposalRow.tsx'
import { useSlideAway, useSlideIn } from '../lib/useSlideAway.ts'

// 도서관 (D-107) — 책꽂이(펴낸 책)와 펴내기 투표, 두 칸
// 고른 칸은 주소에 남김(?tab=votes) → 새로고침·뒤로 가기·주소 공유 때 같은 칸이 열림
// (다른 목록 화면이 정렬을 주소에 담는 것과 같은 방식)
//
// 이 화면만 어두운 나무색이다 (PM 지시 2026-12-07): 목록에서 오른쪽 문으로 **걸어 들어오는** 곳이라
// 종이 색 화면과 한눈에 달라야 한다 → 글자색은 library-ink 한 가지 (index.css)
//
// 조명 (PM 지시 2026-12-10): 천장에서 빛이 한 줄기 내려온다 (index.css의 main.bg-library).
// 빛줄기는 main의 ::before라 **글 밑에 깔리려면** 안쪽 칸이 위층(relative z-10)에 있어야 한다.
// 빛이 닿은 벽은 밝아지므로 흐린 먹(옛 library-dim)은 거기서 3.4:1까지 떨어졌다 → 글자색을
// 한 가지로 모으고 덜 중요한 줄은 **크기로** 낮췄다 (DESIGN.md의 The Dim-By-Size Rule)
type LibraryTab = 'books' | 'votes'

const TABS: { value: LibraryTab; label: string }[] = [
  { value: 'books', label: '책꽂이' },
  { value: 'votes', label: '현재 진행중인 펴내기 투표' },
]
const SIZE = 20

export default function LibraryPage() {
  const [params, setParams] = useSearchParams()
  const tab: LibraryTab = params.get('tab') === 'votes' ? 'votes' : 'books'
  const page = Math.max(1, Math.floor(Number(params.get('page'))) || 1)
  // 들어온 길의 반대로 나감 — 목록은 왼쪽에 있으므로 이 화면이 오른쪽으로 밀려 나간다
  const { slideTo, awayClass, leaving } = useSlideAway()
  const slideIn = useSlideIn()

  const booksQuery = useQuery({
    queryKey: ['books', page, SIZE],
    queryFn: ({ signal }) => fetchBooks(page, SIZE, signal),
    enabled: tab === 'books',
    // 페이지를 넘기는 동안 이전 목록을 그대로 (깜빡임 방지)
    placeholderData: keepPreviousData,
  })

  const proposalsQuery = useQuery({
    queryKey: ['book-proposals', page, SIZE],
    queryFn: ({ signal }) => fetchProposals(page, SIZE, signal),
    enabled: tab === 'votes',
    placeholderData: keepPreviousData,
  })

  // 칸을 옮기면 페이지는 처음부터 (다른 칸에도 3쪽이 있으리란 보장이 없음)
  function change(next: { tab?: LibraryTab; page?: number }) {
    const chosen = next.tab ?? tab
    const moved = next.tab !== undefined && next.tab !== tab ? 1 : (next.page ?? page)
    const updated = new URLSearchParams()
    // 기본값은 주소에 남기지 않음 → 도서관 주소가 그냥 "/library"
    if (chosen !== 'books') updated.set('tab', chosen)
    if (moved !== 1) updated.set('page', String(moved))
    setParams(updated)
    window.scrollTo({ top: 0 })
  }

  const query = tab === 'books' ? booksQuery : proposalsQuery
  const total = query.data?.total ?? 0
  const totalPages = Math.ceil(total / SIZE)

  return (
    <main
      className={`min-h-screen bg-library px-4 pt-4 pb-20 sm:px-6 ${slideIn} ${awayClass}`}
    >
      <div className="relative z-10 mx-auto max-w-6xl">
        <div className="flex items-center justify-between gap-3">
          <button
            type="button"
            disabled={leaving}
            onClick={() => slideTo('/', 'right')}
            className="btn btn-nav"
          >
            목록
          </button>
          <AccountBar onDark />
        </div>

        <header className="pt-6 pb-8 text-center">
          <h1 className="font-serif text-3xl font-semibold tracking-tight text-library-ink sm:text-4xl">
            도서관
          </h1>
          <p className="mx-auto mt-2 max-w-md text-sm text-library-ink">완결된 이야기들.</p>
        </header>

        <div className="flex flex-wrap justify-center gap-1.5">
          {TABS.map((option) => (
            <PillButton
              key={option.value}
              active={tab === option.value}
              onClick={() => change({ tab: option.value })}
            >
              {option.label}
            </PillButton>
          ))}
        </div>

        <section className="mt-6">
          <p className="mb-3 text-[13px] text-library-ink tabular-nums">
            {query.data ? (tab === 'books' ? `책 ${total}권` : `열린 투표 ${total}건`) : ''}
          </p>

          {query.isPending ? (
            <Skeleton />
          ) : query.isError ? (
            <Notice message={query.error.message}>
              <button type="button" onClick={() => query.refetch()} className="underline">
                다시 시도
              </button>
            </Notice>
          ) : tab === 'books' ? (
            // 비어 있어도 책꽂이는 그린다 — 빈 널빤지가 "아직 아무 책도 없다"를 그대로 보여 줌
            <>
              <Bookcase
                books={booksQuery.data?.items ?? []}
                dim={booksQuery.isPlaceholderData}
              />
              {(booksQuery.data === undefined || booksQuery.data.items.length === 0) && (
                <p className="mt-4 text-center text-sm text-library-ink">
                  {total === 0 ? (
                    '아직 책꽂이에 꽂힌 책이 없어요.'
                  ) : (
                    <button
                      type="button"
                      onClick={() => change({ page: 1 })}
                      className="underline"
                    >
                      이 페이지에는 책이 없어요 — 첫 페이지로
                    </button>
                  )}
                </p>
              )}
              <Pagination
                page={page}
                totalPages={totalPages}
                onChange={(next) => change({ page: next })}
                onDark
              />
            </>
          ) : (
            // 투표 칸은 종이 색 판 위에 둠 — 줄마다 셈과 찬반 버튼이 있어 어두운 나무 위에서는 읽기 어렵다
            <div className="rounded-lg bg-paper p-4 shadow-paper-lift sm:p-6">
              {proposalsQuery.data === undefined || proposalsQuery.data.items.length === 0 ? (
                <Notice
                  message={
                    total === 0
                      ? '지금 열려 있는 펴내기 투표가 없어요.'
                      : '이 페이지에는 투표가 없어요.'
                  }
                >
                  {total === 0 ? (
                    <span>끝맺은 갈래는 이야기를 시작한 작가와 관리자가 도서관에 올릴 수 있어요.</span>
                  ) : (
                    <button type="button" onClick={() => change({ page: 1 })} className="underline">
                      첫 페이지로
                    </button>
                  )}
                </Notice>
              ) : (
                <>
                  <ul
                    className={`space-y-3 ${
                      proposalsQuery.isPlaceholderData ? 'opacity-60' : ''
                    } transition-opacity`}
                  >
                    {proposalsQuery.data.items.map((proposal) => (
                      <ProposalRow key={proposal.id} proposal={proposal} />
                    ))}
                  </ul>
                  <Pagination
                    page={page}
                    totalPages={totalPages}
                    onChange={(next) => change({ page: next })}
                  />
                </>
              )}
            </div>
          )}
        </section>
      </div>
    </main>
  )
}

function Skeleton() {
  return (
    <div className="h-64 animate-pulse rounded-sm bg-library-back/70" aria-label="불러오는 중" />
  )
}

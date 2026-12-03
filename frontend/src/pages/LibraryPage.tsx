import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { fetchBooks, fetchProposals } from '../api/books.ts'
import AccountBar from '../components/AccountBar.tsx'
import BookCard from '../components/BookCard.tsx'
import { PillButton } from '../components/ListControls.tsx'
import Notice from '../components/Notice.tsx'
import Pagination from '../components/Pagination.tsx'
import ProposalRow from '../components/ProposalRow.tsx'

// 도서관 (D-107) — 책꽂이(펴낸 책)와 펴내기 투표, 두 칸
// 고른 칸은 주소에 남김(?tab=votes) → 새로고침·뒤로 가기·주소 공유 때 같은 칸이 열림
// (다른 목록 화면이 정렬을 주소에 담는 것과 같은 방식)
type LibraryTab = 'books' | 'votes'

const TABS: { value: LibraryTab; label: string }[] = [
  { value: 'books', label: '책꽂이' },
  { value: 'votes', label: '펴내기 투표' },
]
const SIZE = 20

export default function LibraryPage() {
  const [params, setParams] = useSearchParams()
  const tab: LibraryTab = params.get('tab') === 'votes' ? 'votes' : 'books'
  const page = Math.max(1, Math.floor(Number(params.get('page'))) || 1)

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
    <main className="min-h-screen bg-paper px-4 pt-4 pb-20 sm:px-6">
      <div className="mx-auto max-w-6xl">
        <div className="flex items-center justify-between gap-3">
          <Link to="/" className="btn btn-nav">
            목록
          </Link>
          <AccountBar />
        </div>

        <header className="pt-6 pb-8 text-center">
          <h1 className="font-serif text-3xl font-semibold tracking-tight text-stone-900 sm:text-4xl">
            도서관
          </h1>
          {/* 이 화면이 무엇인지 한 줄 (낱말 주의: 종이책을 내는 일이 아니라 앱 안에 들여놓는 일) */}
          <p className="mx-auto mt-2 max-w-md text-sm text-stone-500">
            끝맺은 갈래를 작가들이 투표로 들여놓는 곳이에요. 책이 된 갈래는 글자가 바뀌지 않게
            그대로 잠겨요.
          </p>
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
          <p className="mb-3 text-sm text-stone-500 tabular-nums">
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
            booksQuery.data === undefined || booksQuery.data.items.length === 0 ? (
              <Notice
                message={
                  total === 0
                    ? '아직 책꽂이에 꽂힌 책이 없어요.'
                    : '이 페이지에는 책이 없어요.'
                }
              >
                {total === 0 ? (
                  <Link to="/" className="underline">
                    이야기 둘러보기
                  </Link>
                ) : (
                  <button type="button" onClick={() => change({ page: 1 })} className="underline">
                    첫 페이지로
                  </button>
                )}
              </Notice>
            ) : (
              <>
                {/* 표지 카드 — 이야기 목록과 같은 배치 (좁은 화면에서는 1열) */}
                <ul
                  className={`grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3 ${
                    booksQuery.isPlaceholderData ? 'opacity-60' : ''
                  } transition-opacity`}
                >
                  {booksQuery.data.items.map((book) => (
                    <li key={book.id}>
                      <BookCard book={book} />
                    </li>
                  ))}
                </ul>
                <Pagination
                  page={page}
                  totalPages={totalPages}
                  onChange={(next) => change({ page: next })}
                />
              </>
            )
          ) : proposalsQuery.data === undefined || proposalsQuery.data.items.length === 0 ? (
            <Notice
              message={
                total === 0
                  ? '지금 열려 있는 펴내기 투표가 없어요.'
                  : '이 페이지에는 투표가 없어요.'
              }
            >
              {total === 0 ? (
                <span>
                  끝맺은 갈래는 이야기를 시작한 작가와 관리자가 도서관에 올릴 수 있어요.
                </span>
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
        </section>
      </div>
    </main>
  )
}

function Skeleton() {
  return (
    <ul className="space-y-3" aria-label="불러오는 중">
      {[0, 1, 2].map((key) => (
        <li key={key} className="h-40 animate-pulse rounded-lg bg-stone-200/70" />
      ))}
    </ul>
  )
}

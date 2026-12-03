import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { fetchBook, type BookDetail } from '../api/books.ts'
import type { Sentence } from '../api/sentences.ts'
import AccountBar from '../components/AccountBar.tsx'
import Notice from '../components/Notice.tsx'
import { formatDate } from '../lib/time.ts'

// 책 한 권 읽기 (D-107) — /library/books/{id}
// 읽기 화면의 책(StoryPages)과 같은 결로 그리되, 여기서는 읽는 것이 전부이므로
// 쪽 넘김·선택지·버튼을 두지 않고 한 단으로 길게 흘려보냄 (가구는 가볍게)
export default function BookPage() {
  const { bookId } = useParams()
  const id = Number(bookId)
  const validId = Number.isInteger(id) && id > 0

  const bookQuery = useQuery({
    queryKey: ['book', id],
    queryFn: ({ signal }) => fetchBook(id, signal),
    enabled: validId,
  })
  const book = bookQuery.data

  return (
    <main className="min-h-screen bg-paper px-4 pt-4 pb-20 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <div className="flex items-center justify-between gap-3">
          <Link to="/library" className="btn btn-nav">
            도서관
          </Link>
          <AccountBar />
        </div>

        {!validId ? (
          <div className="mt-6">
            <Notice message="없는 책이에요">
              <Link to="/library" className="underline">
                도서관으로
              </Link>
            </Notice>
          </div>
        ) : bookQuery.isError ? (
          <div className="mt-6">
            <Notice message={bookQuery.error.message}>
              <Link to="/library" className="underline">
                도서관으로
              </Link>
            </Notice>
          </div>
        ) : book === undefined ? (
          <div
            className="mt-6 h-96 animate-pulse rounded-lg bg-stone-200/70"
            aria-label="불러오는 중"
          />
        ) : (
          <Opened book={book} />
        )}
      </div>
    </main>
  )
}

function Opened({ book }: { book: BookDetail }) {
  return (
    <>
      {/* 표지 — 제목과 이 책이 어떻게 만들어졌는지 한 줄 */}
      <header className="pt-8 pb-6 text-center">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-stone-900 sm:text-4xl">
          {book.story.title}
        </h1>
        <span aria-hidden className="mx-auto my-4 block h-px w-10 bg-stone-400" />
        <p className="text-sm text-stone-500 tabular-nums">
          작가 {book.author_count}명
          <span aria-hidden className="mx-1.5 text-stone-300">
            ·
          </span>
          {book.sentence_count}문장
          <span aria-hidden className="mx-1.5 text-stone-300">
            ·
          </span>
          <time dateTime={book.published_at}>{formatDate(book.published_at)} 펴냄</time>
        </p>
        {book.deleted_count > 0 && (
          <p className="mt-1.5 text-[13px] text-stone-500 tabular-nums">
            지워져 빈 자리로 남은 문장이 {book.deleted_count}개 있어요.
          </p>
        )}
      </header>

      {/* 본문 — 한 문장이 한 줄, 작가 이름은 여백에 작게 (읽기 화면의 책과 같은 규칙) */}
      <article className="rounded-lg bg-white px-6 py-8 shadow-paper ring-1 ring-stone-200/60 sm:px-10 sm:py-12">
        <ol className="space-y-5">
          {book.items.map((sentence) => (
            <li key={sentence.id} className="sm:flex sm:items-baseline sm:gap-4">
              <span className="sm:min-w-0 sm:flex-1">
                <Line sentence={sentence} />
              </span>
              {sentence.status === 'active' && (
                <span className="ml-2 font-sans text-xs text-stone-400 sm:ml-0 sm:shrink-0">
                  {sentence.author_nickname ?? '탈퇴한 작가'}
                </span>
              )}
            </li>
          ))}
        </ol>
        <p className="mt-10 text-center font-serif text-sm text-stone-400">끝</p>
      </article>

      <div className="mt-4 flex flex-wrap justify-center gap-2">
        {/* 책은 잠겼지만 이야기는 계속 자람 → 같은 갈래를 이야기 안에서도 볼 수 있게 */}
        <Link to={`/s/${book.ending_sentence_id}`} className="btn btn-tag">
          이야기에서 보기
        </Link>
        <Link to="/library" className="btn btn-tag">
          다른 책 보기
        </Link>
      </div>
    </>
  )
}

// 문장 한 줄. 펴내기 전에 지워진 자리는 PM이 정한 문구 그대로 적음 (D-107)
function Line({ sentence }: { sentence: Sentence }) {
  if (sentence.status === 'deleted') {
    return <span className="font-serif text-sentence text-stone-400">(삭제된 문장입니다)</span>
  }
  if (sentence.status !== 'active') {
    // 신고 처리된 문장은 앱의 다른 화면과 같은 말로 (D-69)
    return <span className="font-serif text-sentence text-stone-400">(신고 처리된 문장)</span>
  }

  return <span className="font-serif text-sentence text-stone-800">{sentence.content}</span>
}

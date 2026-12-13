import type { CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { fetchBook, type BookDetail } from '../api/books.ts'
import type { Sentence } from '../api/sentences.ts'
import AccountBar from '../components/AccountBar.tsx'
import BookOperatorPanel from '../components/BookOperatorPanel.tsx'
import Notice from '../components/Notice.tsx'
import ReportButton from '../components/ReportButton.tsx'
import { bookSkin } from '../lib/bookSkin.ts'
import { formatDate } from '../lib/time.ts'

// 책 한 권 읽기 (D-107) — /library/books/{id}
// 읽기 화면의 책(StoryPages)과 같은 결로 그리되, 여기서는 읽는 것이 전부이므로
// 쪽 넘김·선택지·버튼을 두지 않고 한 단으로 길게 흘려보냄 (가구는 가볍게)
//
// 이 화면도 도서관 안이다 (PM 지시 2026-12-10): 책꽂이에서 책을 뽑아 든 자리이므로 바탕이
// 종이 색에서 **어두운 방**으로 바뀌었고, 조명도 책꽂이 화면과 같은 것이 내려온다.
// 이야기가 적힌 칸은 흰 종이 한 장이 아니라 **펴 든 책**으로 그린다 (index.css의 .book-cover +
// .book-leaf): 표지가 쪽을 둘러싸고, 그 표지는 이 책이 책꽂이에서 입고 있던 색 그대로다
// (PM 레퍼런스 2026-12-11). 글자가 앉는 바탕은 그대로 흰 쪽이라 여기서 새로 잴 것은 없다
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
    <main className="min-h-screen bg-library px-4 pt-4 pb-20 sm:px-6">
      <div className="relative z-10 mx-auto max-w-3xl">
        <div className="flex items-center justify-between gap-3">
          <Link to="/library" className="btn btn-nav">
            도서관
          </Link>
          <AccountBar onDark />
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
            className="mt-6 h-96 animate-pulse rounded-lg bg-library-back/70"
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
  // 책꽂이에서 입고 있던 색 그대로 표지를 입힌다
  const { cover, deep } = bookSkin(book.id)
  return (
    <>
      {/* 표지 — 제목과 이 책이 어떻게 만들어졌는지 한 줄 */}
      <header className="pt-8 pb-6 text-center">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-library-ink sm:text-4xl">
          {book.story.title}
        </h1>
        <span aria-hidden className="mx-auto my-4 block h-px w-10 bg-shelf-light" />
        <p className="text-[13px] text-library-ink tabular-nums">
          작가 {book.author_count}명
          <span aria-hidden className="mx-1.5">
            ·
          </span>
          {book.sentence_count}문장
          <span aria-hidden className="mx-1.5">
            ·
          </span>
          <time dateTime={book.published_at}>{formatDate(book.published_at)} 펴냄</time>
        </p>
        {book.deleted_count > 0 && (
          <p className="mt-1.5 text-[13px] text-library-ink tabular-nums">
            지워져 빈 자리로 남은 문장이 {book.deleted_count}개 있어요.
          </p>
        )}
      </header>

      {/* 본문 — 한 문장이 한 줄, 작가 이름은 여백에 작게 (읽기 화면의 책과 같은 규칙) */}
      <div
        className="book-cover"
        style={{ '--book-cover': cover, '--book-deep': deep } as CSSProperties}
      >
        <article className="book-leaf min-h-[22rem] px-7 py-8 sm:px-14 sm:py-12">
          <ol className="space-y-5">
            {book.items.map((sentence) => (
              <li key={sentence.id} className="sm:flex sm:items-baseline sm:gap-4">
                <span className="sm:min-w-0 sm:flex-1">
                  <Line sentence={sentence} />
                </span>
                {/* 이름은 서버가 보낼 때만 — 가려진 문장은 작가도 보내지 않는다 (D-69) */}
                {sentence.author_nickname !== null && (
                  <span className="ml-2 font-sans text-xs text-stone-400 sm:ml-0 sm:shrink-0">
                    {sentence.author_nickname}
                  </span>
                )}
              </li>
            ))}
          </ol>
          <p className="mt-10 text-center font-serif text-sm text-stone-400">끝</p>
        </article>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
        {/* 책은 잠겼지만 이야기는 계속 자람 → 같은 갈래를 이야기 안에서도 볼 수 있게 */}
        <Link to={`/s/${book.ending_sentence_id}`} className="btn btn-tag">
          이야기에서 보기
        </Link>
        <Link to="/library" className="btn btn-tag">
          다른 책 보기
        </Link>
        {/* 책 신고 (D-19) — 쌓이기만 하고 **저절로 가려지지는 않는다** */}
        <ReportButton kind="book" id={book.id} reported={false} />
      </div>

      <BookOperatorPanel book={book} />
    </>
  )
}

// 문장 한 줄. 펴내기 전에 지워진 자리는 PM이 정한 문구 그대로 적음 (D-107)
//
// 책에서는 **내용이 왔는지**로 가른다 (D-19): 신고로 접힌 문장도 책에서는 그대로 보이고
// (문장과 책은 별개), 운영자가 직접 가린 문장만 내용 없이 온다 → 서버가 이미 가린 것만 가림
function Line({ sentence }: { sentence: Sentence }) {
  if (sentence.content === null) {
    return (
      <span className="font-serif text-sentence text-stone-400">
        {sentence.status === 'deleted' ? '(삭제된 문장입니다)' : '(신고 처리된 문장)'}
      </span>
    )
  }

  return <span className="font-serif text-sentence text-stone-800">{sentence.content}</span>
}

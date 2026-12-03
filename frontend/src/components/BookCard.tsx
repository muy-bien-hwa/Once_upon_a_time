import { Link } from 'react-router'
import type { Book } from '../api/books.ts'
import { formatDate, formatTimeAgo } from '../lib/time.ts'

// 도서관 책꽂이의 책 한 권 (D-107) — 이야기 목록 카드(StoryCard)와 같은 표지 모양
// 다른 점은 적는 내용뿐이다: 이야기 목록은 **첫** 문장을, 책꽂이는 가지의 **끝** 문장을 보여 줌
export default function BookCard({ book }: { book: Book }) {
  return (
    <article className="group relative h-full rounded-lg bg-white p-2 shadow-paper ring-1 ring-stone-200/60 transition duration-150 hover:-translate-y-0.5 hover:shadow-paper-lift has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-brand-600">
      <div className="flex h-full flex-col items-center rounded border border-stone-200 px-5 pt-6 pb-4 text-center">
        <h2 className="max-w-full font-serif text-[18.5px] font-semibold tracking-tight text-stone-900">
          {/* 카드 전체를 누르면 책이 열림 (after:inset-0) */}
          <Link
            to={`/library/books/${book.id}`}
            className="line-clamp-1 after:absolute after:inset-0 after:rounded-lg focus-visible:outline-none"
          >
            {book.story.title}
          </Link>
        </h2>
        <span aria-hidden className="my-3 block h-px w-7 shrink-0 bg-stone-400" />

        {/* 이 책이 어느 갈래인지는 끝 문장이 말해 줌 (D-105) */}
        {book.ending === null ? (
          <p className="min-h-[3.7em] text-[15px] leading-[1.85] text-stone-500 sm:min-h-[5.55em]">
            {book.ending_status === 'folded' ? '신고 처리된 문장입니다.' : '삭제된 문장입니다.'}
          </p>
        ) : (
          <p className="line-clamp-2 min-h-[3.7em] font-serif text-[15.5px] leading-[1.85] text-stone-600 sm:line-clamp-3 sm:min-h-[5.55em]">
            {book.ending}
          </p>
        )}
        <p className="mt-1 text-[12px] text-stone-400">마지막 문장</p>

        <p className="mt-3 text-[13px] text-stone-500 tabular-nums">
          <span className="font-semibold text-stone-700">작가 {book.author_count}명</span>
          <span aria-hidden className="mx-1.5 text-stone-300">
            ·
          </span>
          {book.sentence_count}문장
          <span aria-hidden className="mx-1.5 text-stone-300">
            ·
          </span>
          <time dateTime={book.published_at} title={formatDate(book.published_at)}>
            {formatTimeAgo(book.published_at)}
          </time>
        </p>
        {/* 빈 자리가 있을 때만 한 줄 더 — 없으면 아무 말도 하지 않음 */}
        {book.deleted_count > 0 && (
          <p className="mt-1.5 text-[13px] font-medium text-down-600 tabular-nums">
            빈 자리 {book.deleted_count}개
          </p>
        )}
      </div>
    </article>
  )
}

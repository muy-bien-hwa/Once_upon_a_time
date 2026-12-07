import { Link } from 'react-router'
import type { PostSummary } from '../api/forum.ts'
import { formatDate, formatTimeAgo } from '../lib/time.ts'
import AuthorLink from './AuthorLink.tsx'
import { CaretDown, CaretUp } from './icons.tsx'
import LevelBadge from './LevelBadge.tsx'
import PostVote from './PostVote.tsx'
import SystemBadge from './SystemBadge.tsx'

// 커뮤니티 글 목록의 한 줄 (D-42·D-91)
// 왼쪽 표 칸 · 가운데 제목과 인용 · 아래 작성자와 댓글 수
// from = 이 목록을 띄운 문장 번호. 글을 열었다 돌아올 때 읽던 자리로 보내려고 링크에 실어 둠
// (글 화면은 이야기(스토리) 번호만 알아서, 없으면 이야기 첫 문장으로 돌아가 버림)
export default function PostCard({ post, from }: { post: PostSummary; from?: number }) {
  return (
    <article className="relative flex gap-4 rounded-lg bg-white p-4 shadow-paper ring-1 ring-stone-200/60 transition hover:shadow-paper-lift has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-brand-600 sm:p-5">
      {/* 접힌 글에는 투표할 수 없음 (D-82) → 점수만 흐리게 */}
      {post.status === 'active' ? (
        <PostVote post={post} />
      ) : (
        <div className="flex w-9 shrink-0 flex-col items-center text-[13px] text-stone-300">
          <CaretUp />
          <span className="tabular-nums">{post.up_count - post.down_count}</span>
          <CaretDown />
        </div>
      )}

      <div className="min-w-0 flex-1">
        <h3 className="font-semibold tracking-tight text-stone-900">
          {post.pin_slot && (
            <span className="mr-1.5 rounded-sm bg-brand-50 px-1.5 py-0.5 align-middle text-[11px] font-bold text-brand-700">
              고정
            </span>
          )}
          {/* 줄 전체를 누를 수 있게 링크 영역을 넓힘 */}
          <Link
            to={`/forum/posts/${post.id}${from ? `?from=${from}` : ''}`}
            className="after:absolute after:inset-0 after:rounded-lg focus-visible:outline-none"
          >
            {post.title ?? '신고 처리된 글입니다.'}
          </Link>
        </h3>

        {post.quoted_sentence && (
          <p className="mt-2 line-clamp-2 border-l-2 border-brand-600 pl-3 font-serif text-[15px] text-stone-500">
            “{post.quoted_sentence.content}”
          </p>
        )}

        <p className="mt-2 flex flex-wrap items-center gap-1.5 text-[13px] text-stone-500">
          {post.author_nickname && (
            <>
              <AuthorLink
                nickname={post.author_nickname}
                withdrawn={post.author_withdrawn}
                system={post.author_system}
                className="font-medium text-stone-600"
              />
              {/* 단계 배지는 커뮤니티에만 — 이야기 문장 옆에는 붙이지 않음 (6-8) */}
              {/* 관리자 봇에게는 단계가 없으므로 그 자리에 "운영" 딱지 (D-108) */}
              {post.author_system ? (
                <SystemBadge />
              ) : (
                <LevelBadge name={post.author_level_name} label={post.author_level_label} />
              )}
              <span aria-hidden className="text-stone-300">
                ·
              </span>
            </>
          )}
          <time dateTime={post.created_at} title={formatDate(post.created_at)}>
            {formatTimeAgo(post.created_at)}
          </time>
          <span aria-hidden className="text-stone-300">
            ·
          </span>
          <span className="tabular-nums">댓글 {post.comment_count}</span>
        </p>
      </div>
    </article>
  )
}

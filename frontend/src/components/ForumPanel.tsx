import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { fetchPosts, type PostSort } from '../api/forum.ts'
import AuthorListDialog from './AuthorListDialog.tsx'
import Notice from './Notice.tsx'
import Pagination from './Pagination.tsx'
import PostCard from './PostCard.tsx'

const SORTS: { value: PostSort; label: string }[] = [
  { value: 'new', label: '최신' },
  { value: 'hot', label: '뜨거운' },
]
const SIZE = 20

// 이야기(스토리)별 소통 공간의 글 목록 (F-17·D-91)
// 읽기 화면의 오른쪽 칸으로 들어감 (2026-11-26) → 맨 위 제목·탭은 여기서 그리지 않음
// 주소에 정렬·페이지를 담아 공유·뒤로 가기가 그대로 되게 함
export default function ForumPanel({ storyId, from }: { storyId: number; from?: number }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const [authorsOpen, setAuthorsOpen] = useState(false)
  const sort: PostSort = searchParams.get('sort') === 'hot' ? 'hot' : 'new'
  const page = Math.max(Number(searchParams.get('page')) || 1, 1)

  const postsQuery = useQuery({
    queryKey: ['posts', storyId, sort, page],
    queryFn: ({ signal }) => fetchPosts(storyId, sort, page, signal),
    // 정렬·페이지를 바꾸는 동안 이전 목록을 그대로 (깜빡임 방지)
    placeholderData: keepPreviousData,
  })

  function change(changes: { sort?: PostSort; page?: number }) {
    const next = { sort, page, ...changes }
    // 지금 주소에서 시작해야 같이 붙어 있는 tab·wide 값이 떨어져 나가지 않음
    const params = new URLSearchParams(searchParams)
    if (next.sort === 'new') params.delete('sort')
    else params.set('sort', next.sort)
    if (next.page === 1) params.delete('page')
    else params.set('page', String(next.page))
    setSearchParams(params)
    window.scrollTo({ top: 0 })
  }

  return (
    <>
      {/* 칸이 좁아졌으므로 줄바꿈을 허용 — 가로로 밀려 나가지 않게 (2026-11-26) */}
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex gap-1">
          {SORTS.map((option) => (
            <button
              key={option.value}
              type="button"
              onClick={() => change({ sort: option.value, page: 1 })}
              aria-current={sort === option.value}
              className={`btn btn-tag btn-sm ${sort === option.value ? 'btn-on' : ''}`}
            >
              {option.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => setAuthorsOpen(true)}
          className="btn btn-tag btn-sm ml-auto"
        >
          이야기 작가 목록
        </button>
        <Link to={`/stories/${storyId}/forum/new`} className="btn btn-fold btn-primary btn-sm">
          글쓰기
        </Link>
      </div>

      <div className="mt-4">
        {postsQuery.isPending ? (
          <div className="space-y-3">
            {[0, 1, 2].map((key) => (
              <div key={key} className="h-24 animate-pulse rounded-lg bg-stone-200/70" />
            ))}
          </div>
        ) : postsQuery.isError ? (
          <Notice message={postsQuery.error.message}>
            <button type="button" onClick={() => postsQuery.refetch()} className="underline">
              다시 시도
            </button>
          </Notice>
        ) : postsQuery.data.items.length === 0 ? (
          <Notice message="아직 글이 없어요. 이 이야기의 첫 글을 남겨 보세요.">
            <Link to={`/stories/${storyId}/forum/new`} className="underline">
              글쓰기
            </Link>
          </Notice>
        ) : (
          <>
            <ul className={`space-y-3 ${postsQuery.isPlaceholderData ? 'opacity-70' : ''}`}>
              {postsQuery.data.items.map((post) => (
                <li key={post.id}>
                  <PostCard post={post} from={from} />
                </li>
              ))}
            </ul>
            <Pagination
              page={page}
              totalPages={Math.ceil(postsQuery.data.total / SIZE)}
              onChange={(next) => change({ page: next })}
            />
          </>
        )}
      </div>

      <AuthorListDialog storyId={storyId} open={authorsOpen} onClose={() => setAuthorsOpen(false)} />
    </>
  )
}

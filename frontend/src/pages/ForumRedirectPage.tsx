import { useQuery } from '@tanstack/react-query'
import { Link, Navigate, useParams, useSearchParams } from 'react-router'
import { fetchStory } from '../api/stories.ts'
import Notice from '../components/Notice.tsx'

// 옛 소통 공간 주소(/stories/{이야기}/forum)를 읽기 화면의 소통 공간 탭으로 보냄 (2026-11-26)
// 소통 공간이 읽기 화면의 한 칸이 되었지만, 이미 나간 주소·알림 링크가 살아 있어야 함
// 어느 문장으로? 이야기(스토리)의 첫 문장 — 옛 주소에는 문장 번호가 없음
// 주소를 갈아끼우므로(replace) 뒤로 가기가 두 주소 사이를 튕기지 않음
export default function ForumRedirectPage() {
  const { storyId } = useParams()
  const id = Number(storyId)
  const validId = Number.isInteger(id) && id > 0
  const [searchParams] = useSearchParams()

  const storyQuery = useQuery({
    queryKey: ['story', id],
    queryFn: ({ signal }) => fetchStory(id, signal),
    enabled: validId,
  })

  if (storyQuery.data) {
    // 옛 주소에 붙어 있던 정렬·페이지는 그대로 들고 감
    const params = new URLSearchParams({ tab: 'forum' })
    const sort = searchParams.get('sort')
    const page = searchParams.get('page')
    if (sort) params.set('sort', sort)
    if (page) params.set('page', page)
    return <Navigate to={`/s/${storyQuery.data.first_sentence_id}?${params}`} replace />
  }

  return (
    <main className="min-h-screen bg-paper px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-4xl">
        {!validId || storyQuery.isError ? (
          <Notice message={storyQuery.error?.message ?? '없는 이야기예요'}>
            <Link to="/" className="underline">
              이야기 목록으로
            </Link>
          </Notice>
        ) : (
          // 첫 문장 번호를 받아 오는 짧은 사이
          <div className="h-64 animate-pulse rounded-lg bg-stone-200/70" aria-label="불러오는 중" />
        )}
      </div>
    </main>
  )
}

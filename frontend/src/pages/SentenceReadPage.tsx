import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { fetchChildren, fetchPath, type SentenceSort } from '../api/sentences.ts'
import { fetchStory } from '../api/stories.ts'
import DeleteSentenceButton from '../components/DeleteSentenceButton.tsx'
import FillDialog from '../components/FillDialog.tsx'
import ForumPanel from '../components/ForumPanel.tsx'
import { NarrowIcon, WideIcon } from '../components/icons.tsx'
import Notice from '../components/Notice.tsx'
import ReportButton from '../components/ReportButton.tsx'
import SentenceChoices from '../components/SentenceChoices.tsx'
import StoryPages from '../components/StoryPages.tsx'
import StoryHeader, { type StoryTab } from '../components/StoryHeader.tsx'
import { useBranchProposal } from '../lib/useBookProposal.ts'

// 작은지도(미니맵)는 가지를 그리는 라이브러리(React Flow)를 쓰므로 무거움 (F-16, PM 결정 2026-11-26)
// → 작은지도 탭을 열지 않은 사람은 내려받지 않도록 따로 떼어 둠 (lazy + Suspense)
//   원래 묶음이 이미 500kB를 넘겨 경고가 나므로, 모두에게 더 무거워지게 하면 안 됨
const StoryMap = lazy(() => import('../components/StoryMap.tsx'))

// 작은지도 칸 높이: 넓은 화면에서는 화면의 3분의 2쯤, 폰에서는 조금 낮게
// (폰은 위쪽 제목·탭·정보 칸이 차지하는 몫이 커서, 더 높이면 왼쪽 아래 확대 단추가 화면 밖으로 밀림)
// 가로로는 절대 넘치지 않게(w-full + overflow-hidden) → 페이지가 옆으로 밀리지 않음
const MAP_PANE =
  'h-[clamp(20rem,60vh,46rem)] w-full overflow-hidden rounded-lg bg-white shadow-paper ring-1 ring-stone-200/60 md:h-[clamp(20rem,68vh,46rem)]'

// ④ 골라 읽기 = 공유 주소 (/s/문장번호)
// 한 틀 · 두 칸 · 세 탭 (2026-11-26)
// - 왼쪽은 언제나 이야기 책(#6), 오른쪽만 탭에 따라 바뀜
//   이야기 = 다음에 고를 문장들(#7) / 소통 공간 = 글 목록 / 작은지도 = 가지 지도(F-16)
// - 탭은 문장 주소의 ?tab= → 탭을 옮겨도 읽던 문장을 잃지 않고, 주소 하나로 공유됨
// 문장을 고를 때마다 주소가 바뀜 → 뒤로 가기 = 한 문장 전, 지금 주소 = 공유 주소 (D-59·D-62)
export default function SentenceReadPage() {
  const { sentenceId } = useParams()
  const id = Number(sentenceId)
  const validId = Number.isInteger(id) && id > 0
  // 정렬은 주소에 넣지 않음 → 공유 주소는 깔끔하게, 문장을 옮겨 다니는 동안에는 유지
  const [sort, setSort] = useState<SentenceSort>('score')
  const [searchParams, setSearchParams] = useSearchParams()
  const navigate = useNavigate()

  // 모르는 값(/s/3?tab=xxx)은 이야기 탭으로 — 주소를 잘못 받아도 화면은 멀쩡하게
  const tabParam = searchParams.get('tab')
  const tab: StoryTab = tabParam === 'forum' || tabParam === 'map' ? tabParam : 'story'
  // 넓게 보기(&wide=1) = 왼쪽 이야기 책을 접고 오른쪽 칸만 (2026-11-26)
  // 이야기 탭에는 없음 — 접을 왼쪽이 그 탭의 반쪽이기 때문
  const wide = tab !== 'story' && searchParams.get('wide') === '1'

  function toggleWide() {
    // 다른 값(tab·sort·page)은 그대로 두고 wide만 켜고 끔
    const params = new URLSearchParams(searchParams)
    if (wide) params.delete('wide')
    else params.set('wide', '1')
    // 다시 들어와도 그대로 보이도록 주소에 남기되, 보기 방식일 뿐이라 뒤로 가기에는 쌓지 않음
    setSearchParams(params, { replace: true })
  }

  // 빈자리 창(?fill=빈자리번호) — 주소에 두는 까닭은 알림에서 바로 그 모집으로 올 수 있어서 (D-108)
  // 넓게 보기와 같이 뒤로 가기에는 쌓지 않음 (창을 여는 것은 읽던 자리를 옮기는 일이 아니므로)
  function showFill(sentenceId: number | null) {
    const params = new URLSearchParams(searchParams)
    if (sentenceId === null) params.delete('fill')
    else params.set('fill', String(sentenceId))
    setSearchParams(params, { replace: true })
  }

  const pathQuery = useQuery({
    queryKey: ['path', id],
    queryFn: ({ signal }) => fetchPath(id, signal),
    enabled: validId,
    // 다음 문장으로 넘어가는 동안 이전 이야기를 그대로 두어 화면이 깜빡이지 않게
    placeholderData: keepPreviousData,
  })
  // 제목 아래 정보 칸에 쓸 이야기(스토리) 정보 (시작한 작가·작가 수·최장 문장 수·추천 수)
  const storyId = pathQuery.data?.story.id
  const storyQuery = useQuery({
    queryKey: ['story', storyId],
    queryFn: ({ signal }) => fetchStory(storyId!, signal),
    enabled: storyId !== undefined,
  })
  // 지금 읽고 있는 문장 = 경로의 마지막 문장 (삭제 버튼·이어 쓰기가 이 문장을 기준으로 함)
  const current = pathQuery.data?.items.at(-1)
  const childrenQuery = useQuery({
    queryKey: ['children', id, sort],
    queryFn: ({ signal }) => fetchChildren(id, sort, signal),
    enabled: validId && pathQuery.isSuccess,
    // 정렬을 바꾸는 동안 이전 목록을 그대로 보여줌
    placeholderData: keepPreviousData,
  })
  // 끝맺은 문장이면 이 갈래의 펴내기 투표도 함께 봄 (D-107)
  // 책이 된 갈래는 잠김 → 되돌리기·삭제 버튼을 내보이지 않고, 작은지도에도 표시함
  // (같은 열쇠를 도서관 칸(BranchBookPanel)도 쓰므로 서버에는 한 번만 묻는다)
  const branchBook = useBranchProposal(current)
  const published = branchBook.data?.book_id != null
  // 주소가 가리키는 빈자리가 **이 가지에 실제로 있을 때만** 창을 띄움 (잘못된 번호는 조용히 무시)
  const asked = Number(searchParams.get('fill'))
  const openFill = pathQuery.data?.fills.some((hole) => hole.sentence_id === asked) ? asked : null

  return (
    <main className="min-h-screen bg-paper px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-6xl">
        <StoryHeader
          title={pathQuery.data?.story.title ?? ''}
          story={storyQuery.data}
          tab={tab}
          sentenceId={validId ? id : undefined}
        />

        <div className="mt-6">
          {!validId ? (
            <Notice message="없거나 사라진 문장이에요">
              <Link to="/" className="underline">
                이야기 목록으로
              </Link>
            </Notice>
          ) : pathQuery.isPending ? (
            <Skeleton />
          ) : pathQuery.isError ? (
            <Notice message={pathQuery.error.message}>
              <Link to="/" className="underline">
                이야기 목록으로
              </Link>
            </Notice>
          ) : (
            // 두 칸 사이 간격을 넓혀 책의 접힌 자국(.book-gutter)이 놓일 자리를 만듦
            <div
              className={`grid gap-6 md:gap-10 ${
                wide ? '' : 'md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]'
              }`}
            >
              {/* 왼쪽 = 이야기 책. 폰에서는 고른 칸만 보여 줌 → 이야기 탭에서만 나옴 (2026-11-26) */}
              {/* 넓게 보기를 켜면 넓은 화면에서도 접힘 */}
              <section
                className={`book-gutter transition-opacity ${
                  pathQuery.isPlaceholderData ? 'opacity-70' : ''
                } ${wide ? 'hidden' : tab === 'story' ? '' : 'hidden md:block'}`}
              >
                <div className="mb-3 flex items-center gap-2">
                  <h2 className="text-sm font-medium text-stone-500">
                    지금까지 이야기 ({pathQuery.data.items.length}문장)
                  </h2>
                  {/* 지금 읽고 있는 문장: 내 것이면 삭제, 남의 것이면 신고 (D-92·D-93) */}
                  <span className="ml-auto flex items-center gap-1.5">
                    {current!.status === 'active' && (
                      <ReportButton
                        kind="sentence"
                        id={current!.id}
                        reported={current!.reported_by_me}
                        authorNickname={current!.author_nickname}
                        small
                      />
                    )}
                    <DeleteSentenceButton
                      sentence={current!}
                      locked={published}
                      onDeleted={() => {
                        // 지운 문장 자리에 머무르지 않도록 앞 문장(없으면 목록)으로
                        const parentId = current!.parent_id
                        navigate(parentId ? `/s/${parentId}` : '/', { replace: true })
                      }}
                    />
                  </span>
                </div>
                <StoryPages
                  items={pathQuery.data.items}
                  fills={pathQuery.data.fills}
                  onOpenFill={showFill}
                />
              </section>

              {/* 오른쪽 = 고른 탭의 칸 (2026-11-26) */}
              <section className="min-w-0">
                {tab === 'story' ? (
                  childrenQuery.isPending ? (
                    <Skeleton />
                  ) : childrenQuery.isError ? (
                    <Notice message={childrenQuery.error.message}>
                      <button
                        type="button"
                        onClick={() => childrenQuery.refetch()}
                        className="underline"
                      >
                        다시 시도
                      </button>
                    </Notice>
                  ) : (
                    <SentenceChoices
                      parent={current!}
                      items={childrenQuery.data.items}
                      sort={sort}
                      onSortChange={setSort}
                      dim={childrenQuery.isPlaceholderData}
                      // 끝맺기·되돌리기는 문장을 쓴 작가와 이야기를 시작한 작가에게만 (D-105)
                      storyCreator={storyQuery.data?.creator_nickname}
                      // 책이 된 갈래는 되돌릴 수 없음 (D-107)
                      locked={published}
                    />
                  )
                ) : (
                  <>
                    {/* 왼쪽 칸의 '지금까지 이야기'와 짝이 되는 칸 이름 + 넓게 보기 */}
                    <div className="mb-3 flex items-center gap-2">
                      <h2 className="text-sm font-medium text-stone-500">
                        {tab === 'forum' ? '소통 공간' : '작은지도'}
                      </h2>
                      {/* 폰에서는 왼쪽 칸이 애초에 안 보이므로 숨김 (브라우저 전체 화면과는 다름) */}
                      <button
                        type="button"
                        onClick={toggleWide}
                        aria-pressed={wide}
                        title={wide ? '두 칸으로 보기' : '넓게 보기'}
                        className="btn btn-tag btn-sm ml-auto hidden md:inline-flex"
                      >
                        {wide ? <NarrowIcon /> : <WideIcon />}
                        <span className="sr-only">{wide ? '두 칸으로 보기' : '넓게 보기'}</span>
                      </button>
                    </div>
                    {tab === 'forum' ? (
                      <ForumPanel storyId={pathQuery.data.story.id} from={validId ? id : undefined} />
                    ) : (
                      // 작은지도 — 칸 높이는 여기서 정하고, 지도는 그 칸을 가득 채움 (F-16)
                      <div className={MAP_PANE}>
                        <Suspense
                          fallback={
                            <div
                              className="h-full w-full animate-pulse bg-stone-200/70"
                              aria-label="불러오는 중"
                            />
                          }
                        >
                          <StoryMap
                            storyId={pathQuery.data.story.id}
                            currentId={validId ? id : undefined}
                            // 지금 읽는 갈래가 책이면 지도에도 그렇게 적음 (D-107)
                            publishedEndingId={published && validId ? id : undefined}
                          />
                        </Suspense>
                      </div>
                    )}
                  </>
                )}
              </section>
            </div>
          )}
        </div>

        {/* 빈자리 창은 열었을 때만 만들어짐 — 열기 전에는 서버에 묻지 않음 (작가 정보 창과 같은 방식) */}
        {openFill !== null && (
          <FillDialog sentenceId={openFill} onClose={() => showFill(null)} />
        )}
      </div>
    </main>
  )
}

function Skeleton() {
  return (
    <div className="space-y-3" aria-label="불러오는 중">
      {[0, 1, 2].map((i) => (
        <div key={i} className="h-20 animate-pulse rounded-lg bg-stone-200/70" />
      ))}
    </div>
  )
}

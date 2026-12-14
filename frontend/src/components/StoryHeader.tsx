import { Link } from 'react-router'
import type { Story } from '../api/stories.ts'
import AccountBar from './AccountBar.tsx'
import ShareButton from './ShareButton.tsx'

// 읽기 화면의 세 칸 (2026-11-26) — 한 틀 안에서 오른쪽 칸만 바뀜
export type StoryTab = 'story' | 'forum' | 'map'

type Props = {
  title: string
  story?: Story
  // 지금 보고 있는 탭 (D-75·D-91·2026-11-26)
  tab?: StoryTab
  // 탭 주소에 넣을 문장 번호 — 탭을 옮겨도 읽던 자리를 잃지 않게 (2026-11-26)
  // 없으면 이야기(스토리)의 첫 문장으로
  sentenceId?: number
}

// 읽기 화면 맨 위: 이야기 제목 + 탭 + 이야기 정보 칸
export default function StoryHeader({ title, story, tab = 'story', sentenceId }: Props) {
  // 탭은 문장 주소에 붙는 질문표(?tab=)로 정함 → 어느 탭에서든 같은 문장을 보고 있음
  const base = sentenceId ?? story?.first_sentence_id
  const link = (query: string) => (base === undefined ? undefined : `/s/${base}${query}`)

  return (
    <header>
      <div className="flex items-center justify-between gap-3">
        <Link to="/" className="btn btn-nav">
          목록
        </Link>
        <AccountBar />
      </div>
      <div className="mt-2 flex items-start justify-between gap-3">
        <h1 className="font-serif text-2xl font-semibold text-stone-900 sm:text-3xl">{title}</h1>
        <ShareButton title={title} />
      </div>

      <nav className="mt-4 flex gap-1 border-b border-stone-200">
        <Tab to={link('')} active={tab === 'story'}>
          이야기
        </Tab>
        <Tab to={link('?tab=forum')} active={tab === 'forum'}>
          소통 공간{story && story.post_count > 0 && <> {story.post_count}</>}
        </Tab>
        <Tab to={link('?tab=map')} active={tab === 'map'}>
          작은지도
        </Tab>
      </nav>

      <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-2 rounded-lg bg-white px-4 py-3 text-sm shadow-paper ring-1 ring-stone-200/60">
        <Item label="시작한 작가" value={story?.creator_nickname} />
        <Item label="작가" value={story && `${story.author_count}명`} />
        <Item label="최장" value={story && `${story.max_depth + 1}문장`} />
        <Item label="추천" value={story && `${story.recommend_count}`} />
        {/* 끝맺은 갈래가 있을 때만 (0이면 칸을 두지 않음, D-105) */}
        {story !== undefined && story.ending_count > 0 && (
          <Item label="완결된 갈래" value={`${story.ending_count}개`} />
        )}
      </dl>
    </header>
  )
}

function Tab({
  to,
  active,
  children,
}: {
  to?: string
  active: boolean
  children: React.ReactNode
}) {
  const style = 'px-3 py-2 text-sm tabular-nums'
  if (active) {
    return (
      <span className={`${style} -mb-px border-b-2 border-brand-600 font-medium text-brand-700`}>
        {children}
      </span>
    )
  }
  // 이야기 정보를 아직 못 받았으면 누를 수 없음 (어디로 갈지 모름)
  if (!to) return <span className={`${style} text-stone-400`}>{children}</span>
  return (
    <Link to={to} className={`${style} text-stone-500 hover:text-stone-800`}>
      {children}
    </Link>
  )
}

function Item({ label, value }: { label: string; value?: string }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <dt className="text-stone-500">{label}</dt>
      <dd className="font-medium text-stone-800">{value ?? '…'}</dd>
    </div>
  )
}

import { useQuery } from '@tanstack/react-query'
import { fetchTopAuthors, type TopAuthor, type TopAuthors } from '../api/stats.ts'
import { MEDALS } from '../lib/medals.ts'
import AuthorLink from './AuthorLink.tsx'
import { Rank } from './HotTop.tsx'
import LevelBadge from './LevelBadge.tsx'

// 4번 창: 작가 랭킹 (F-15, PM 결정 2026-11-23)
// 이야기(스토리)·문장 창과 달리 기간으로 나누지 않음 — 세 열이 곧 "무엇으로 줄 세웠는지"다
const COLUMNS: {
  key: keyof TopAuthors
  label: string
  // 그 열이 줄 세운 수를 그대로 적음 (무엇으로 1등인지 숫자로 보이게)
  count: (author: TopAuthor) => string
}[] = [
  // 레벨 열이 줄 세우는 수는 점수(문장 × 10 + 추천 × 1) → 등수의 근거가 보이게 점수를 적음
  { key: 'by_level', label: '레벨', count: (author) => `${author.score}점` },
  { key: 'by_ups', label: '받은 추천', count: (author) => `추천 ${author.received_up_count}` },
  { key: 'by_sentences', label: '쓴 문장', count: (author) => `문장 ${author.sentence_count}` },
]

export default function HotTopAuthors() {
  const { data, isPending } = useQuery({
    queryKey: ['stats', 'top-authors'],
    queryFn: ({ signal }) => fetchTopAuthors(signal),
  })

  return (
    // 세 열 배치는 다른 창(HotTop)과 같게 — 창이 바뀌어도 열 제목이 같은 자리에 온다
    // 좁은 화면에서는 똑같이 가로로 밀어 봄
    <div className="flex gap-5 overflow-x-auto sm:grid sm:grid-cols-3 sm:overflow-visible">
      {COLUMNS.map((column) => (
        <div key={column.key} className="min-w-[80%] sm:min-w-0">
          <h3 className="mb-2 border-b border-stone-200 pb-1 text-sm font-semibold text-stone-600">
            {column.label}
          </h3>
          {isPending ? (
            <div className="h-40 animate-pulse rounded-lg bg-stone-100" />
          ) : data && data[column.key].length > 0 ? (
            <ol className="space-y-1.5">
              {data[column.key].map((author, index) => (
                <Row key={author.nickname} author={author} rank={index + 1} count={column.count} />
              ))}
            </ol>
          ) : (
            <p className="py-6 text-center text-[15px] text-stone-500">
              아직 문장을 쓴 작가가 없어요
            </p>
          )}
        </div>
      ))}
    </div>
  )
}

// 한 줄: 등수 · 이름(누르면 작가 창) · 단계 배지 · 그 열의 숫자
function Row({
  author,
  rank,
  count,
}: {
  author: TopAuthor
  rank: number
  count: (author: TopAuthor) => string
}) {
  // 1·2·3등만 조금 크게 (다른 창과 같은 규칙)
  const top = rank <= MEDALS.length
  return (
    <li className={`flex items-baseline gap-2 ${top ? 'py-1' : 'py-0.5'}`}>
      <Rank rank={rank} />
      <span className="min-w-0 flex-1 truncate">
        {/* 랭킹에 오른 사람은 탈퇴하지 않은 작가뿐이라 이름은 늘 누를 수 있다 (서버가 걸러서 보냄) */}
        <AuthorLink
          nickname={author.nickname}
          withdrawn={false}
          className={top ? 'font-semibold text-stone-800' : 'text-[13px] text-stone-600'}
        />
        <LevelBadge name={author.level_name} label={author.level_label} className="ml-1" />
      </span>
      <span
        className={`shrink-0 tabular-nums ${
          top ? 'text-[13px] font-semibold text-brand-700' : 'text-xs text-stone-500'
        }`}
      >
        {count(author)}
      </span>
    </li>
  )
}

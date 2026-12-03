import { motion } from 'motion/react'
import type { Sentence, SentenceSort } from '../api/sentences.ts'
import BranchBookPanel from './BranchBookPanel.tsx'
import EndBranchButton from './EndBranchButton.tsx'
import SentenceBox from './SentenceBox.tsx'
import SentenceInput from './SentenceInput.tsx'

const SORTS: { value: SentenceSort; label: string }[] = [
  { value: 'score', label: '기본' },
  { value: 'votes', label: '추천순' },
  { value: 'latest', label: '날짜순' },
]

type Props = {
  // 지금 읽는 문장 = 새 문장을 붙일 부모
  parent: Sentence
  items: Sentence[]
  sort: SentenceSort
  onSortChange: (sort: SentenceSort) => void
  dim: boolean
  // 이야기(스토리)를 시작한 작가 — 끝맺기·되돌리기를 누가 볼지 가릴 때 씀 (D-105)
  storyCreator?: string
  // 이 갈래가 도서관의 책이 되어 잠겼는지 (D-107) → 되돌리기를 내보이지 않음
  locked?: boolean
}

// 가운데: 지금 문장 뒤에 이어진 문장들 + 이어 쓰기 (D-59·D-64)
// 끝맺은 문장(D-105) 뒤에는 이어 쓰기 칸을 아예 두지 않음 — 서버도 PARENT_ENDED로 막음
export default function SentenceChoices({
  parent,
  items,
  sort,
  onSortChange,
  dim,
  storyCreator,
  locked = false,
}: Props) {
  return (
    <>
      <div className="mb-3 flex items-center gap-2">
        <h2 className="text-sm font-medium text-stone-500">다음 문장 고르기</h2>
        <select
          aria-label="문장 정렬"
          value={sort}
          onChange={(event) => onSortChange(event.target.value as SentenceSort)}
          className="ml-auto rounded-lg border border-stone-300 bg-white px-2 py-1 text-sm text-stone-700"
        >
          {SORTS.map((item) => (
            <option key={item.value} value={item.value}>
              {item.label}
            </option>
          ))}
        </select>
      </div>

      {parent.ended ? (
        // 끝맺은 문장: "멈춰 있어요" 자리에 끝났다는 한 줄 (D-105)
        // 누가 표시했는지는 API가 알려 주지 않으므로 이름은 적지 않음
        <div className="rounded-lg border border-dashed border-brand-600/40 bg-brand-50/60 p-8 text-center text-stone-600">
          <p>이 문장에서 이야기 한 갈래가 끝났어요.</p>
          <p className="mt-1 text-sm text-stone-500">
            뒤로는 이어 쓸 수 없어요. 앞 문장으로 돌아가면 새 갈래를 틀 수 있습니다.
          </p>
          <div className="mt-3 flex justify-center">
            <EndBranchButton sentence={parent} storyCreator={storyCreator} locked={locked} />
          </div>
          {/* 끝맺은 갈래에만 따라붙는 칸 — 도서관에 올리기·투표·책 (D-107) */}
          <BranchBookPanel sentence={parent} storyCreator={storyCreator} />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-stone-500">
          <p>이야기가 여기서 멈춰 있어요.</p>
          <p className="mt-1 text-sm">다음 문장을 쓰는 첫 작가가 되어 보세요.</p>
          {/* 여기서 갈래를 끝맺을 수 있는 사람에게만 보임 (문장을 쓴 작가·이야기를 시작한 작가) */}
          <div className="mt-3 flex justify-center">
            <EndBranchButton sentence={parent} storyCreator={storyCreator} />
          </div>
        </div>
      ) : null}

      {items.length > 0 && (
        <ul className={`space-y-3 transition-opacity ${dim ? 'opacity-60' : ''}`}>
          {items.map((sentence, index) => (
            // 문장을 고르면 다음 선택지들이 차례로 나타남 (D-43 Motion)
            <motion.li
              key={sentence.id}
              // 시작값을 완전 투명으로 두지 않음 → 어떤 이유로 애니메이션이 멈춰도 글은 읽힘
              initial={{ opacity: 0.55, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: index * 0.04, ease: 'easeOut' }}
            >
              <SentenceBox sentence={sentence} />
            </motion.li>
          ))}
        </ul>
      )}

      {/* 끝맺은 문장 뒤에는 [여기에 이어 쓰기]를 내보이지 않음 (D-105) */}
      {!parent.ended && <SentenceInput parent={parent} />}
    </>
  )
}

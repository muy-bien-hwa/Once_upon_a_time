import { useMutation, useQueryClient } from '@tanstack/react-query'
import { castBallot, type BookProposal } from '../api/books.ts'
import { branchProposalKey } from '../lib/useBookProposal.ts'
import { useMe } from '../lib/useMe.ts'

// 펴내기 투표에서 도서관 칸과 읽기 화면이 함께 쓰는 조각들 (D-107)
// - 셈 한 줄 (찬성·반대·아직 안 누른 사람)
// - 삭제된 문장 자리 수 한 줄 — 찬성을 누르기 전에 **구멍이 몇 개인 책인지** 알아야 하므로
// - 찬성·반대 버튼 (누르면 그 자리에서 셈이 바뀜)

export function VoteTally({ proposal }: { proposal: BookProposal }) {
  // 명단에 있으면서 아직 아무 쪽도 안 누른 사람 = 기권 (반대가 아니라 셈에서 빠짐, D-107)
  const waiting = Math.max(0, proposal.roster_size - proposal.yes_count - proposal.no_count)

  return (
    <p className="text-[13px] text-stone-600 tabular-nums">
      <span className="font-semibold text-brand-700">찬성 {proposal.yes_count}</span>
      <span aria-hidden className="mx-1.5 text-stone-300">
        ·
      </span>
      <span className="font-semibold text-down-600">반대 {proposal.no_count}</span>
      <span aria-hidden className="mx-1.5 text-stone-300">
        ·
      </span>
      <span className="text-stone-500">아직 안 누름 {waiting}</span>
      <span className="text-stone-400"> (투표할 수 있는 작가 {proposal.roster_size}명)</span>
    </p>
  )
}

// 이 가지에 남은 빈 자리 — 투표하는 사람이 가장 먼저 알아야 하는 수라 또렷하게 적음 (D-107)
export function HolesLine({ count }: { count: number }) {
  if (count === 0) {
    return <p className="text-[13px] text-stone-500">빠진 문장 없이 처음부터 끝까지 이어져요.</p>
  }

  return (
    <p className="text-[13px] font-medium text-down-600 tabular-nums">
      지워져서 빈 자리로 남는 문장이 {count}개 있어요. 책이 되면 그 자리는 그대로 비어 있어요.
    </p>
  )
}

// 찬성·반대 누르기. 창이 닫히기 전에는 몇 번이고 바꿀 수 있음 → 확인창 없이 바로 (D-107)
export function BallotButtons({ proposal }: { proposal: BookProposal }) {
  const { data: me } = useMe()
  const queryClient = useQueryClient()

  const cast = useMutation({
    mutationFn: (approve: boolean) => castBallot(proposal.ending_sentence_id, approve),
    onSuccess: (updated) => {
      // 돌려받은 투표를 그대로 써서 누른 표가 곧바로 보이게 (다시 묻지 않음)
      queryClient.setQueryData(branchProposalKey(updated.ending_sentence_id), updated)
      // 도서관의 투표 목록도 셈이 달라짐 → 그 줄만 새 값으로 다시 그려짐
      queryClient.invalidateQueries({ queryKey: ['book-proposals'] })
    },
  })

  // 누를 수 없는 사람에게는 눌리지 않는 버튼 대신 까닭 한 줄 (로그인하라고 떠밀지 않음)
  if (!proposal.can_vote) {
    return (
      <p className="text-xs text-stone-500">
        {me
          ? '이 가지에 문장을 쓴 작가와 이야기를 시작한 작가·관리자만 투표할 수 있어요.'
          : '이 가지를 함께 쓴 작가들이 투표하고 있어요.'}
      </p>
    )
  }

  return (
    <div>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          aria-pressed={proposal.my_vote === true}
          disabled={cast.isPending}
          onClick={() => cast.mutate(true)}
          className={`btn btn-tag btn-sm ${proposal.my_vote === true ? 'btn-on' : ''}`}
        >
          찬성
        </button>
        <button
          type="button"
          aria-pressed={proposal.my_vote === false}
          disabled={cast.isPending}
          onClick={() => cast.mutate(false)}
          className={`btn btn-tag btn-sm ${proposal.my_vote === false ? 'btn-down' : ''}`}
        >
          반대
        </button>
        {proposal.my_vote === null && (
          <span className="text-xs text-stone-500">아직 누르지 않았어요</span>
        )}
      </div>
      {cast.isError && <p className="mt-1 text-xs text-red-500">{cast.error.message}</p>}
    </div>
  )
}

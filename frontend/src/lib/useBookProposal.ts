import { useQuery } from '@tanstack/react-query'
import { fetchBranchProposal } from '../api/books.ts'
import { ApiError } from '../api/client.ts'
import type { Sentence } from '../api/sentences.ts'

// 가지 하나의 펴내기 투표 (D-107)
// 읽기 화면의 여러 부품(펴내기 칸·끝맺기·삭제)이 **같은 답**을 봐야 하므로 열쇠를 여기 한곳에 둠
// → 같은 문장을 여러 부품이 물어도 서버에는 한 번만 간다

export function branchProposalKey(sentenceId: number) {
  return ['book-proposal', sentenceId]
}

// 아직 문장을 못 받았을 수 있어 undefined도 받음 (고리(hook)는 조건부로 부를 수 없으므로)
export function useBranchProposal(sentence?: Pick<Sentence, 'id' | 'ended'>) {
  const id = sentence?.id ?? 0

  return useQuery({
    queryKey: branchProposalKey(id),
    queryFn: ({ signal }) => fetchBranchProposal(id, signal),
    // 끝맺지 않은 가지에는 투표가 있을 수 없음 (D-105) → 아예 묻지 않음
    enabled: sentence?.ended === true,
    // 404 "아직 투표 없음"은 정상 답이라 다시 물어도 똑같음 → 되묻지 않음
    retry: false,
  })
}

// 404 = 이 가지에는 아직 펴내기 투표가 없음 (화면이 오류로 보이면 안 되는 답)
export function isNoProposal(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404
}

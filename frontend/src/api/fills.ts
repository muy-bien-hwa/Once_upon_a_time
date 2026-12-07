import { apiDelete, apiGet, apiPost, apiPut } from './client.ts'

// 백엔드 app/schemas/fill.py와 같은 모양 (끼워넣기, D-108)
// 끼워넣기 = 지워져서 "삭제된 문장" 표시만 남은 자리를 다른 작가의 문장으로 채우는 일
//
// **후보를 낸 사람 이름은 서버가 아예 보내지 않는다** (schemas/fill.py 맨 위):
// 투표가 이름으로 흐르지 않게 하려고 모집 중에도 가린다. 내 후보인지는 mine으로만 온다

// 모집의 끝 (open = 모집 중 / filled = 1등이 자리에 들어감 / empty = 아무것도 안 들어감)
export type FillOutcome = 'open' | 'filled' | 'empty'

export type FillCandidate = {
  id: number
  content: string
  vote_count: number
  // 내가 낸 후보인지 → [거두기] 버튼, 그리고 자기 후보에는 표를 못 준다는 안내
  mine: boolean
}

export type FillRound = {
  id: number
  // 모집이 열린 때 = 첫 후보가 들어온 때 (여는 버튼이 따로 없음)
  opened_at: string
  closes_at: string
  outcome: FillOutcome
  decided_at: string | null
  // 표가 많은 순 → 같으면 먼저 낸 순
  candidates: FillCandidate[]
  // 지금까지 눌린 표 전체 (후보별 수를 다 더한 값)
  vote_count: number
  my_candidate_id: number | null
  my_vote_candidate_id: number | null
  // 로그인했고 모집이 열려 있는지 — 자기 후보를 거르는 일은 화면이 mine으로 함
  can_vote: boolean
}

export type Fill = {
  sentence_id: number
  story_id: number
  depth: number
  // 펴낸 책에 담긴 빈자리는 false → 영영 빈자리다 (D-107)
  fillable: boolean
  locked: boolean
  // 모집이 없으면 null → 화면은 "첫 후보를 내 보세요"를 그림
  round: FillRound | null
}

// 읽기 화면(#6)이 가지와 함께 받는 빈자리 한 줄 (자세한 것은 겹침창이 #57로 따로 받음)
export type FillSummary = {
  sentence_id: number
  fillable: boolean
  candidate_count: number
  // 열린 모집이 없으면 null
  closes_at: string | null
}

// 이 빈자리의 상태 (#57). 기간이 지난 모집은 **이 요청 안에서** 결정되고,
// 그때 자리가 채워지면 옛 줄이 사라져 404가 온다 → 화면은 가지를 다시 받아야 한다
export function fetchFill(sentenceId: number, signal?: AbortSignal) {
  return apiGet<Fill>(`/api/sentences/${sentenceId}/fill`, signal)
}

// 후보 내기 (#58) — 첫 후보면 7일 모집이 열림. 아래 넷은 모두 바뀐 상태를 그대로 돌려줌
export function offerCandidate(sentenceId: number, content: string) {
  return apiPost<Fill>(`/api/sentences/${sentenceId}/fill/candidates`, { content })
}

export function withdrawCandidate(sentenceId: number, candidateId: number) {
  return apiDelete<Fill>(`/api/sentences/${sentenceId}/fill/candidates/${candidateId}`)
}

export function voteCandidate(sentenceId: number, candidateId: number) {
  return apiPut<Fill>(`/api/sentences/${sentenceId}/fill/vote`, { candidate_id: candidateId })
}

export function cancelFillVote(sentenceId: number) {
  return apiDelete<Fill>(`/api/sentences/${sentenceId}/fill/vote`)
}

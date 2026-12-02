import { apiDelete, apiGet, apiPost, apiPut } from './client.ts'

// 백엔드 app/schemas/sentence.py와 같은 모양
export type SentenceStatus = 'active' | 'folded' | 'deleted'

export type Sentence = {
  id: number
  story_id: number
  parent_id: number | null
  depth: number
  // 접힌 문장·삭제된 문장은 서버가 내용과 작성자를 보내지 않음 (D-63·D-69)
  content: string | null
  status: SentenceStatus
  author_nickname: string | null
  // 작성자가 탈퇴했는지 → 이름을 작가 화면 링크로 만들지 말지 (D-95)
  author_withdrawn: boolean
  created_at: string
  up_count: number
  down_count: number
  // 내가 누른 표: 1 추천 · -1 비추천 · null 안 누름 (F-07)
  my_vote: number | null
  // 이 문장 뒤에 이어진 문장 수 → 오른쪽 회색 박스 개수 (D-59)
  child_count: number
  // 내가 이 문장을 신고했는지 → 버튼이 "신고했어요"로 바뀜 (신고 수는 안 옴, D-93)
  reported_by_me: boolean
}

export type SentencePath = {
  story: { id: number; title: string }
  // 첫 문장 → 지금 문장 순서
  items: Sentence[]
}

// 기본(투표 + 최신성) · 추천순 · 날짜순 (D-60)
export type SentenceSort = 'score' | 'votes' | 'latest'

export function fetchPath(sentenceId: number, signal?: AbortSignal) {
  return apiGet<SentencePath>(`/api/sentences/${sentenceId}/path`, signal)
}

export function fetchChildren(sentenceId: number, sort: SentenceSort, signal?: AbortSignal) {
  return apiGet<{ items: Sentence[] }>(`/api/sentences/${sentenceId}/children?sort=${sort}`, signal)
}

// 이어 쓰기 (#8). 이야기(스토리) 번호와 깊이는 서버가 부모 문장에서 계산
export function createChild(sentenceId: number, content: string) {
  return apiPost<Sentence>(`/api/sentences/${sentenceId}/children`, { content })
}

// 추천(1)·비추천(-1) 누르기 / 같은 버튼을 다시 누르면 취소 (F-07)
export function voteSentence(sentenceId: number, value: 1 | -1) {
  return apiPut<Sentence>(`/api/sentences/${sentenceId}/vote`, { value })
}

export function cancelVote(sentenceId: number) {
  return apiDelete<Sentence>(`/api/sentences/${sentenceId}/vote`)
}

// 내 문장 지우기 (F-09). "removed"(사라짐) 또는 "deleted"(자리만 남음)을 알려 줌
export function deleteSentence(sentenceId: number) {
  return apiDelete<{ status: string }>(`/api/sentences/${sentenceId}`)
}

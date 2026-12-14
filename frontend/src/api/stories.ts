import { apiDelete, apiGet, apiPost, apiPut } from './client.ts'
import type { Sentence, SentenceStatus } from './sentences.ts'

// 백엔드 app/schemas/story.py와 같은 모양
export type StorySort = 'latest' | 'oldest' | 'recommended' | 'deepest' | 'shallowest'

export type Story = {
  id: number
  title: string
  first_sentence_id: number
  // 신고로 접히면 null (D-69)
  first_sentence: string | null
  first_sentence_status: 'active' | 'folded'
  // 이야기(스토리)를 시작한 작가 (첫 문장을 쓴 사람)
  creator_nickname: string
  recommend_count: number
  // 내가 이 이야기를 추천했는지 (로그인 안 했으면 항상 false, F-13)
  my_recommendation: boolean
  author_count: number
  max_depth: number
  // 소통 공간 탭에 적는 글 개수 (F-17)
  post_count: number
  // 끝맺은 갈래 수 = 이 이야기가 가진 결말 수 (D-105)
  // 갈래마다 끝이 있을 수 있어 여러 개 — 0이어도 이야기는 계속 자람
  ending_count: number
  created_at: string
}

export type StoryList = {
  items: Story[]
  page: number
  size: number
  total: number
}

export type StoryListQuery = {
  sort: StorySort
  page: number
  size: number
}

// 새 이야기 = 제목 + 첫 문장 (한 번에 저장, D-65)
export function createStory(data: { title: string; content: string }) {
  return apiPost<{ story: Story; sentence: Sentence }>('/api/stories', data)
}

export function fetchStory(storyId: number, signal?: AbortSignal) {
  return apiGet<Story>(`/api/stories/${storyId}`, signal)
}

export function fetchStories(query: StoryListQuery, signal?: AbortSignal) {
  const params = new URLSearchParams({
    sort: query.sort,
    page: String(query.page),
    size: String(query.size),
  })
  return apiGet<StoryList>(`/api/stories?${params}`, signal)
}

// 소통 공간의 글쓰기에서 인용할 문장 찾기 (#38, D-102) — 그 이야기의 보이는 문장만, 최신순 10개씩
export type QuoteCandidate = {
  id: number
  content: string
  // 탈퇴한 작가의 문장이면 null
  author_nickname: string | null
}

export type QuoteCandidateList = {
  items: QuoteCandidate[]
  page: number
  size: number
  total: number
}

export function searchSentences(storyId: number, q: string, page: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ q, page: String(page) })
  return apiGet<QuoteCandidateList>(`/api/stories/${storyId}/sentences?${params}`, signal)
}

// 작은지도(미니맵)가 쓰는 이야기 전체 가지 모양 (F-16) — 로그인 없이 볼 수 있음
// 이야기를 열 때 한 번만 받고, 그 뒤 확대·끌기는 받아 둔 것으로 처리함
export type StoryMapNode = {
  id: number
  // 첫 문장만 null (지도의 뿌리)
  parent_id: number | null
  depth: number
  status: SentenceStatus
  // 앞 20자 / 접힘·삭제된 문장은 null (본문을 내보내지 않음, D-63·D-69)
  preview: string | null
  // 추천만 센 수 (비추천은 빼지 않음) → 많이 추천받은 가지를 조금 굵게 그릴 때 씀
  up_count: number
  // 여기서 가지가 끝났는지 (D-105) → 지도는 끝난 가지의 점을 다르게 그림
  ended: boolean
  // 끝맺은 때 / 끝이 아니면 null
  ended_at: string | null
}

// 깊이 오름차순 → 같은 깊이는 번호 오름차순 = 부모가 항상 자식보다 먼저 옴
// → 한 번만 훑으면 가지 모양을 세울 수 있음 (정렬·재귀가 필요 없음)
export type StoryMap = {
  items: StoryMapNode[]
  total: number
}

export function fetchStoryMap(storyId: number, signal?: AbortSignal) {
  return apiGet<StoryMap>(`/api/stories/${storyId}/map`, signal)
}

// 추천 누르기 / 다시 누르면 취소 (F-13). 둘 다 바뀐 이야기를 돌려줌
export function recommendStory(storyId: number) {
  return apiPut<Story>(`/api/stories/${storyId}/recommendation`)
}

export function cancelRecommendation(storyId: number) {
  return apiDelete<Story>(`/api/stories/${storyId}/recommendation`)
}

import type { Sentence } from './sentences.ts'
import { apiGet } from './client.ts'
import type { Story } from './stories.ts'

export type Record = {
  // 참여 작가가 가장 많은 이야기(스토리) / 이야기가 없으면 null
  most_authors_story: Story | null
  // 홈 제목 아래 한 줄 "n명의 작가가 n개의 문장을 만들었어요" (F-14)
  total_authors: number
  total_sentences: number
}

export type HotPeriod = 'day' | 'week' | 'month'

export type HotStory = {
  story: Story
  // 그 기간에 받은 추천 수
  recommend_count: number
}

export type HotSentence = {
  sentence: Sentence
  story: { id: number; title: string }
  vote_count: number
}

// 일간·주간·월간을 한 번에 받음
export type ByPeriod<T> = { day: T[]; week: T[]; month: T[] }

export type TopAuthor = {
  nickname: string
  // 점수 = 쓴 문장 × 10 + 받은 추천 × 1 (레벨 칸이 줄 세우는 수)
  score: number
  level: number
  // 0단계인 사람은 랭킹에 올라오지 않으므로 이름이 비어 오지 않음
  level_name: string
  level_label: string
  sentence_count: number
  received_up_count: number
}

// 작가 랭킹 세 칸 — 누적만 셈 (일간·주간으로 나누지 않음, F-15)
export type TopAuthors = {
  by_level: TopAuthor[]
  by_ups: TopAuthor[]
  by_sentences: TopAuthor[]
}

export function fetchRecord(signal?: AbortSignal) {
  return apiGet<Record>('/api/stats/record', signal)
}

export function fetchTopStories(signal?: AbortSignal) {
  return apiGet<ByPeriod<HotStory>>('/api/stats/top-stories', signal)
}

export function fetchTopSentences(signal?: AbortSignal) {
  return apiGet<ByPeriod<HotSentence>>('/api/stats/top-sentences', signal)
}

export function fetchTopAuthors(signal?: AbortSignal) {
  return apiGet<TopAuthors>('/api/stats/top-authors', signal)
}

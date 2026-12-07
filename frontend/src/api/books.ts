// 도서관과 펴내기 투표 (D-107) — 백엔드 app/schemas/book.py와 같은 모양
//
// 낱말 주의: 이 일의 이름은 **펴내기**이고 들어가는 곳은 **도서관**이다.
// 약관 제20·21조의 "출판"(운영자가 내는 종이책, 30일 사전 고지·수익 배분)과는 전혀 다른 일이라,
// 화면 문구·칸 이름 어디에도 출판이라는 낱말을 쓰지 않는다 (회원이 종이책 계약으로 오해하면 안 됨)
import { apiGet, apiPost, apiPut } from './client.ts'
import type { Sentence } from './sentences.ts'

// 투표의 끝 (open = 아직 투표 중)
export type BookOutcome = 'open' | 'approved' | 'rejected'

// 책·투표가 어느 이야기의 것인지 (목록에서 제목만 보여 주면 되므로 두 칸뿐)
export type BookStory = { id: number; title: string }

export type Book = {
  id: number
  story: BookStory
  // 이야기를 시작한 작가 (탈퇴했으면 "탈퇴한 작가") — 책등에 "○○ 외 n명"으로 적힘
  creator_nickname: string
  // 그 가지의 끝 문장 — 이 번호로 /s/{id}를 열면 이야기 안에서 같은 갈래를 읽을 수 있음
  ending_sentence_id: number
  // 끝 문장 본문 / 신고로 가려졌거나 지워졌으면 null (D-69)
  ending: string | null
  ending_status: 'active' | 'folded' | 'deleted'
  sentence_count: number
  author_count: number
  // 펴내기 전에 지워져 빈 자리로 남은 문장 수 (D-107)
  deleted_count: number
  published_at: string
}

export type BookList = {
  items: Book[]
  page: number
  size: number
  total: number
}

// 책 한 권 전체 — 목록 카드와 같은 칸 + 첫 문장부터 끝 문장까지
export type BookDetail = Book & { items: Sentence[] }

export type BookProposal = {
  id: number
  story: BookStory
  ending_sentence_id: number
  proposer_nickname: string
  opened_at: string
  closes_at: string
  outcome: BookOutcome
  decided_at: string | null
  // 투표할 수 있는 사람 수 (투표를 열 때 정해지고 그 뒤로 바뀌지 않음)
  roster_size: number
  yes_count: number
  no_count: number
  // 내가 지금 표를 누를 수 있는지 (명단에 있고 투표가 열려 있을 때만)
  can_vote: boolean
  // true 찬성 · false 반대 · null 아직 안 누름(또는 명단에 없음)
  my_vote: boolean | null
  // 이 가지에 남은 "삭제된 문장" 자리 수 — 찬반을 누르기 전에 알아야 하는 수 (D-107)
  deleted_count: number
  // 통과해서 책이 되었으면 그 책 번호 (아니면 null)
  book_id: number | null
}

export type BookProposalList = {
  items: BookProposal[]
  page: number
  size: number
  total: number
}

// 책꽂이 — 펴낸 책을 최근 순으로 (로그인 없이 누구나)
export function fetchBooks(page: number, size: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ page: String(page), size: String(size) })
  return apiGet<BookList>(`/api/books?${params}`, signal)
}

export function fetchBook(bookId: number, signal?: AbortSignal) {
  return apiGet<BookDetail>(`/api/books/${bookId}`, signal)
}

// 열려 있는 투표 — 곧 닫히는 것부터. 읽는 김에 기한이 지난 투표를 닫아 주므로 목록은 늘 최신
export function fetchProposals(page: number, size: number, signal?: AbortSignal) {
  const params = new URLSearchParams({ page: String(page), size: String(size) })
  return apiGet<BookProposalList>(`/api/books/proposals?${params}`, signal)
}

// 가지 하나는 그 끝 문장이 정함 (D-105) → 투표 주소도 문장 밑에 있음
// 투표가 없으면 404 PROPOSAL_NOT_FOUND — 화면은 그것을 "아직 아무도 올리지 않았다"로 읽음
export function fetchBranchProposal(sentenceId: number, signal?: AbortSignal) {
  return apiGet<BookProposal>(`/api/sentences/${sentenceId}/book-proposal`, signal)
}

export function proposeBook(sentenceId: number) {
  // 보낼 내용이 없는 POST는 빈 묶음으로 (끝맺기와 같은 모양)
  return apiPost<BookProposal>(`/api/sentences/${sentenceId}/book-proposal`, {})
}

// 찬성·반대 누르기 — 창이 닫히기 전에는 몇 번이고 바꿀 수 있음 (D-107)
export function castBallot(sentenceId: number, approve: boolean) {
  return apiPut<BookProposal>(`/api/sentences/${sentenceId}/book-proposal/ballot`, { approve })
}

import { apiDelete, apiGet, apiPost, apiPut } from './client.ts'

// 운영자 화면 (D-19) — 백엔드 app/schemas/admin.py와 같은 모양
//
// **여기에만 있는 값들**: 신고 수 · 사유 · 500자 설명 · 신고한 사람의 닉네임 (약관 제25조 ⑥).
// 다른 화면에서는 이 값을 받지도 보여 주지도 않는다 (D-93) → 이 파일을 다른 곳에서 쓰지 말 것.
//
// 운영자가 아니면 모든 주소가 **404**다 (로그인 여부도 알려 주지 않음). 화면에서 링크를 숨기는
// 것은 가림막일 뿐이고, 자물쇠는 서버의 그 검사다

export type ModerationKind = 'sentence' | 'post' | 'comment'
export type ModerationAction = 'unfold' | 'fold' | 'hide' | 'done'

export type ReportPile = {
  kind: ModerationKind
  kind_label: string
  id: number
  status: string
  status_label: string
  // 글만 제목이 따로 있음
  title: string | null
  body: string
  author_nickname: string
  // 어디에 있는 글인지 (이야기 제목까지)
  where: string
  // 앱에서 그 자리로 가는 주소
  url: string
  // 아직 처리하지 않은 신고 수
  report_count: number
  last_reported_at: string
}

export type ReportRow = {
  created_at: string
  reporter_nickname: string
  reason: string
  reason_label: string
  detail: string
  resolved_at: string | null
}

export type ReportDetail = ReportPile & {
  author_id: number
  created_at: string
  // 처리한 것까지 포함한 전체 신고 수
  total_count: number
  reports: ReportRow[]
  // 조치하기 전에 알아야 할 것 (첫 문장을 숨기면 이야기가 통째로 사라짐 등)
  warning: string | null
}

export type BookPile = {
  id: number
  story_title: string
  // "시작한 작가 외 n명" — 책 한 권이 여러 사람의 것이라는 사실이 판단에 들어가야 함
  authors: string
  hidden: boolean
  report_count: number
  last_reported_at: string
  url: string
}

export type BookOperatorDetail = BookPile & {
  published_at: string
  sentence_count: number
  author_count: number
  removed_at: string | null
  reports: ReportRow[]
}

export type ReportPileList = {
  items: ReportPile[]
  // 신고가 쌓인 책 — 자동으로 가려지지 않으므로 운영자가 직접 봐야 함
  books: BookPile[]
  total: number
  // 비우기로 지울 수 있는 신고 수 (석 달에 한 번 반드시 해야 하는 일, 처리방침 13조)
  purgeable: number
}

export type Suspension = {
  user_id: number
  nickname: string
  suspended_at: string | null
  suspended_until: string | null
  reason: string | null
}

export function fetchReports(kind: ModerationKind | 'all', signal?: AbortSignal) {
  const query = kind === 'all' ? '' : `?kind=${kind}`
  return apiGet<ReportPileList>(`/api/admin/reports${query}`, signal)
}

export function fetchReport(kind: ModerationKind, id: number, signal?: AbortSignal) {
  return apiGet<ReportDetail>(`/api/admin/reports/${kind}/${id}`, signal)
}

// 되돌리기·가리기·숨기기·그대로 두기 — 바뀐 모습을 그대로 돌려줌
//
// 가리기·숨기기에는 사유를 반드시 보내야 한다 (약관 제26조 ⑩ — 쓴 사람에게 그대로 통지됨).
// 되돌리기·그대로 두기에서는 보내도 쓰이지 않는다 (알릴 일이 없으므로)
export function moderate(
  kind: ModerationKind,
  id: number,
  action: ModerationAction,
  reason = '',
) {
  return apiPost<ReportDetail>('/api/admin/moderate', { kind, id, action, reason })
}

// 사유를 적어야 하는 조치 (백엔드 schemas/admin.py의 NOTIFIED와 같아야 함)
export const NOTIFIED: ModerationAction[] = ['fold', 'hide']

// 처리한 지 90일이 지난 신고 기록 지우기 (되돌릴 수 없음)
export function purgeReports() {
  return apiPost<{ removed: number }>('/api/admin/reports/purge', {})
}

export function fetchOperatorBook(bookId: number, signal?: AbortSignal) {
  return apiGet<BookOperatorDetail>(`/api/admin/books/${bookId}`, signal)
}

// 책 가리기 — 사유는 비울 수 없다. 그 갈래에 문장을 쓴 **작가 모두에게** 그대로 간다
// (책은 자동으로 가려지지 않으므로 이 일은 늘 사람이 한 일이다, 약관 제20조의2 ⑩)
export function hideBook(bookId: number, reason: string) {
  return apiPut<BookOperatorDetail>(`/api/admin/books/${bookId}/hidden`, { reason })
}

export function unhideBook(bookId: number) {
  return apiDelete<BookOperatorDetail>(`/api/admin/books/${bookId}/hidden`)
}

// 책 거두기 — 줄은 남고, 그 갈래의 잠금이 풀린다
export function takeBackBook(bookId: number) {
  return apiDelete<BookOperatorDetail>(`/api/admin/books/${bookId}`)
}

// 이용 제한 (약관 제26조 ⑦) — 사유는 비울 수 없고, until을 비우면 무기한
export function suspendMember(userId: number, reason: string, until: string | null) {
  return apiPut<Suspension>(`/api/admin/users/${userId}/suspension`, { reason, until })
}

export function liftSuspension(userId: number) {
  return apiDelete<Suspension>(`/api/admin/users/${userId}/suspension`)
}

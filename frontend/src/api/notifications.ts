// 알림 (6-10) — 모두 로그인한 사람의 것만 (/api/me)
import { apiGet, apiPost, apiPut } from './client.ts'

// 알림 종류 열다섯 가지 (백엔드와 같은 이름)
export type NotificationKind =
  | 'sentence_continued'
  // 내 문장이 담긴 갈래를 누가 끝맺음 (D-105)
  | 'branch_ended'
  // 내가 함께 쓴 갈래를 도서관에 올리자는 투표가 열림 (D-107) — 7일 안에 찬반을 누를 수 있음
  | 'book_vote_opened'
  // 그 갈래가 책이 되어 도서관에 들어감 (D-107)
  | 'book_published'
  // 내가 지운 자리(또는 내 문장 바로 앞 빈자리)에 끼워넣기 모집이 열림 (D-108)
  // **누가 열었는지는 오지 않는다** — 여는 버튼이 없어 "열었다 = 후보를 냈다"이므로
  | 'fill_opened'
  // 그 모집이 끝나 결과가 나옴 (D-108) — 관리자 봇의 결과 글을 가리킴
  | 'fill_decided'
  | 'sentence_up'
  | 'post_up'
  | 'post_comment'
  | 'comment_reply'
  | 'manager_appointed'
  | 'content_folded'
  // 내 문장이 담긴 **책**이 운영자에게 가려짐 (D-19) — 늘 사유가 함께 오고, 가지 끝 문장을 가리킴
  | 'book_hidden'
  // 이용이 제한됨 (D-19, 약관 제26조 ⑦) — 사유는 마이페이지에서 봄
  | 'account_suspended'
  | 'level_up'

// 종류를 묶은 갈래 — 거르개 버튼과 설정 창의 작은 제목이 이 갈래임
export type NotificationGroup = 'sentence' | 'up' | 'forum' | 'report' | 'level'

// 목록 거르개: 전체(기본) + 갈래 다섯
export type NotificationFilter = 'all' | NotificationGroup

export type Notification = {
  id: number
  kind: NotificationKind
  group: NotificationGroup
  created_at: string
  // 읽은 시각 — 아직 안 읽었으면 null (unread와 같은 뜻이지만 서버가 둘 다 보냄)
  read_at: string | null
  unread: boolean
  // 단계 오름·신고 처리에는 누가 없음 (null)
  actor_nickname: string | null
  actor_withdrawn: boolean
  story_id: number | null
  story_title: string | null
  sentence_id: number | null
  post_id: number | null
  comment_id: number | null
  // 지워졌거나 가려진 글·문장이면 null (서버가 본문을 보내지 않음)
  preview: string | null
  // 운영자가 조치와 함께 적어 보낸 사유 (D-19, 약관 제26조 ⑩) — 다른 알림에서는 null.
  // 신고가 쌓여 저절로 접힌 경우에도 null (사람이 고른 말이 없으므로)
  reason: string | null
  // 펴내기 투표가 열렸다는 알림에만 채워지는 수 — 그 갈래의 "삭제된 문장" 자리 수 (D-107)
  // 찬성을 누르기 전에 구멍이 몇 개인 책인지 알 수 있어야 하므로 알림에도 함께 옴 (다른 종류는 null)
  deleted_count: number | null
}

export type NotificationList = {
  // 최근 것부터
  items: Notification[]
  page: number
  size: number
  // 지금 고른 거르개에 해당하는 수 (전체 수가 아님)
  total: number
  // 거르개와 상관없는 내 전체 안 읽은 수 → 종에 적힌 수와 늘 같음
  unread_count: number
}

export type UnreadCount = { count: number }

// 한 줄 읽음 처리 → 새 안 읽은 수를 함께 돌려줌 (수를 다시 묻지 않게)
export type ReadResult = { status: string; unread_count: number }

export type NotificationSetting = {
  kind: NotificationKind
  group: NotificationGroup
  enabled: boolean
}

export type NotificationSettings = { items: NotificationSetting[] }

export type NotificationListOptions = {
  page?: number
  size?: number
  group?: NotificationFilter
}

export function fetchNotifications(options: NotificationListOptions, signal?: AbortSignal) {
  return apiGet<NotificationList>(withOptions('/api/me/notifications', options), signal)
}

export function fetchUnreadCount(signal?: AbortSignal) {
  return apiGet<UnreadCount>('/api/me/notifications/unread-count', signal)
}

export function markRead(id: number) {
  // 보낼 내용이 없는 POST는 빈 묶음으로 (로그아웃과 같은 모양)
  return apiPost<ReadResult>(`/api/me/notifications/${id}/read`, {})
}

export function markAllRead() {
  return apiPost<{ count: number }>('/api/me/notifications/read-all', {})
}

export function fetchNotificationSettings(signal?: AbortSignal) {
  return apiGet<NotificationSettings>('/api/me/notification-settings', signal)
}

export function saveNotificationSetting(kind: NotificationKind, enabled: boolean) {
  return apiPut<NotificationSetting>(`/api/me/notification-settings/${kind}`, { enabled })
}

// 기본값과 같은 것은 주소에 붙이지 않음 (내 문장 목록과 같은 방식)
function withOptions(path: string, { page = 1, size, group = 'all' }: NotificationListOptions) {
  const params = new URLSearchParams()
  if (page > 1) params.set('page', String(page))
  if (size) params.set('size', String(size))
  if (group !== 'all') params.set('group', group)
  const query = params.toString()
  return query ? `${path}?${query}` : path
}

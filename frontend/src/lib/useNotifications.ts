import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  fetchUnreadCount,
  markRead,
  type NotificationFilter,
  type UnreadCount,
} from '../api/notifications.ts'

// 종에 적는 안 읽은 알림 수 (6-10)
// 열쇠를 알림 목록과 겹치지 않게 둠 — 목록만 새로 받을 때 이 수까지 다시 묻지 않게
export const UNREAD_KEY = ['me', 'notification-unread']

// 알림 목록 열쇠 — 거르개마다 따로 쌓임
export function notificationListKey(group: NotificationFilter) {
  return ['me', 'notifications', { group }]
}

// 종은 모든 화면에 있음 → 타이머로 되묻지 않는다 (무료 DB가 버티지 못함)
// 화면을 열 때 한 번 묻고, 그 뒤로는 다른 탭에 다녀오면 TanStack Query가 알아서 다시 물음
// 로그인한 사람에게만 종이 보이므로(AccountBar) 손님에게는 아예 불리지 않음 → 401 걱정 없음
export function useUnreadCount() {
  return useQuery({
    queryKey: UNREAD_KEY,
    queryFn: ({ signal }) => fetchUnreadCount(signal),
    staleTime: 30 * 1000,
  })
}

// 읽음 처리가 돌려준 새 수를 종에 바로 반영 (수를 다시 묻지 않음)
export function useWriteUnreadCount() {
  const queryClient = useQueryClient()
  return (count: number) => {
    queryClient.setQueryData<UnreadCount>(UNREAD_KEY, { count })
  }
}

// 알림 한 줄 읽음 처리
// 줄을 누르면 곧바로 가리키는 글로 떠나므로 useMutation의 onSuccess에 기대지 않는다
// (화면이 사라지면 그 콜백은 불리지 않아, 종의 수가 줄지 않은 채 남는다)
// → 응답에 담겨 온 새 수를 여기서 바로 캐시에 적음 (수를 다시 묻는 요청 없음)
export function useMarkRead() {
  const queryClient = useQueryClient()
  return async (id: number) => {
    try {
      const result = await markRead(id)
      queryClient.setQueryData<UnreadCount>(UNREAD_KEY, { count: result.unread_count })
      // 목록의 그 줄도 읽은 모습이 되게 (안 읽은 수 열쇠는 여기에 걸리지 않음)
      queryClient.invalidateQueries({ queryKey: ['me', 'notifications'] })
    } catch {
      // 읽음 처리가 실패해도 가던 길은 막지 않음 — 목록을 다시 열면 안 읽은 채로 보임
    }
  }
}

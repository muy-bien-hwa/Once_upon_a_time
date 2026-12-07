import { Link } from 'react-router'
import { useUnreadCount } from '../lib/useNotifications.ts'
import { useMe } from '../lib/useMe.ts'
import { BellIcon } from './icons.tsx'
import LoginButton from './LoginButton.tsx'
import LogoutButton from './LogoutButton.tsx'

// 화면 오른쪽 위 로그인 상태 (F-06) — 닉네임을 누르면 마이페이지 (D-95)
// onDark = 어두운 나무색 화면(도서관) 위에 놓일 때. 종이 색 글자 그대로 두면 읽히지 않음
export default function AccountBar({ onDark = false }: { onDark?: boolean }) {
  const { data: me, isPending } = useMe()

  // 확인하는 동안에는 자리만 (버튼이 깜빡이지 않게)
  if (isPending) return <span className="h-11" />
  if (!me) return <LoginButton />

  return (
    <div className="flex min-w-0 items-center gap-1">
      <NotificationBell onDark={onDark} />
      <Link
        to={me.nickname ? '/me' : '/nickname'}
        className={`inline-flex min-h-11 min-w-0 items-center truncate rounded-lg px-2 font-medium transition ${
          onDark ? 'hover:text-white' : 'hover:text-brand-700'
        } ${
          me.nickname
            ? onDark
              ? 'text-library-ink'
              : 'text-stone-700'
            : 'text-brand-700 underline'
        }`}
      >
        {me.nickname ?? '닉네임 정하기'}
      </Link>
      <LogoutButton />
    </div>
  )
}

// 알림 종 (6-10) — 안 읽은 수를 달고 알림 목록으로 감
// 좁은 화면(375px)에서도 줄이 넘치지 않게 아이콘만 두고, 수는 종 위에 작게 얹음
function NotificationBell({ onDark }: { onDark: boolean }) {
  const { data } = useUnreadCount()
  const count = data?.count ?? 0

  return (
    <Link
      to="/notifications"
      // 수를 아직 못 받았으면 수를 말하지 않음 (0개라고 잘못 읽어 주지 않게)
      aria-label={data ? (count > 0 ? `알림 — 안 읽음 ${count}개` : '알림 — 안 읽은 알림 없음') : '알림'}
      className={`relative inline-flex min-h-11 w-10 shrink-0 items-center justify-center rounded-lg transition ${
        onDark ? 'text-library-ink hover:text-white' : 'text-stone-600 hover:text-brand-700'
      }`}
    >
      <BellIcon className="h-5 w-5" />
      {count > 0 && (
        // 10개가 넘으면 "9+" — 좁은 화면에서도 종을 덮지 않을 만큼만 적음
        // 정확한 수는 위의 aria-label이 전하므로 이 글자는 읽지 않게 둠
        <span
          aria-hidden
          className="absolute top-1.5 right-1 min-w-4 rounded-full bg-brand-600 px-1 text-center text-[10px] leading-4 font-semibold text-white tabular-nums"
        >
          {count > 9 ? '9+' : count}
        </span>
      )}
    </Link>
  )
}

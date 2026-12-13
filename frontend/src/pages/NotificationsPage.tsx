import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  fetchNotifications,
  markAllRead,
  type Notification,
  type NotificationFilter,
} from '../api/notifications.ts'
import AuthorLink from '../components/AuthorLink.tsx'
import { PillButton } from '../components/ListControls.tsx'
import LoginButton from '../components/LoginButton.tsx'
import LogoutButton from '../components/LogoutButton.tsx'
import Notice from '../components/Notice.tsx'
import NotificationSettingsDialog from '../components/NotificationSettingsDialog.tsx'
import ProfileFrame, { Panel } from '../components/ProfileLayout.tsx'
import { GROUP_LABELS, GROUP_ORDER, LINES } from '../lib/notifications.ts'
import { formatDate, formatTimeAgo } from '../lib/time.ts'
import { useMe } from '../lib/useMe.ts'
import {
  notificationListKey,
  useMarkRead,
  useWriteUnreadCount,
} from '../lib/useNotifications.ts'

// 거르개 — 전체 + 갈래 다섯 (전체는 주소에 남기지 않음)
const FILTERS: { value: NotificationFilter; label: string }[] = [
  { value: 'all', label: '전체' },
  ...GROUP_ORDER.map((group) => ({ value: group, label: GROUP_LABELS[group] })),
]

// 알림 목록 (6-10) — 틀·더 보기·빈 화면은 "내 문장"(MySentencesPage)과 같은 모양
export default function NotificationsPage() {
  const { data: me, isPending } = useMe()
  const [params, setParams] = useSearchParams()
  const group = (FILTERS.find((item) => item.value === params.get('group'))?.value ??
    'all') as NotificationFilter

  const [settingsOpen, setSettingsOpen] = useState(false)
  const queryClient = useQueryClient()
  const writeUnreadCount = useWriteUnreadCount()
  const markRead = useMarkRead()

  const list = useInfiniteQuery({
    queryKey: notificationListKey(group),
    queryFn: ({ pageParam, signal }) => fetchNotifications({ page: pageParam, group }, signal),
    initialPageParam: 1,
    // 받은 만큼이 전체보다 적으면 다음 쪽이 있음
    getNextPageParam: (last) => (last.page * last.size < last.total ? last.page + 1 : undefined),
    enabled: Boolean(me),
  })

  // 모두 읽음은 이 화면에 머문 채로 끝나므로 useMutation으로 둠 (실패 문구도 여기 보여 줌)
  const readAll = useMutation({
    mutationFn: markAllRead,
    onSuccess: () => {
      writeUnreadCount(0)
      queryClient.invalidateQueries({ queryKey: ['me', 'notifications'] })
    },
  })

  const change = (next: NotificationFilter) => {
    const updated = new URLSearchParams(params)
    // 기본값(전체)은 주소에 남기지 않음
    if (next === 'all') updated.delete('group')
    else updated.set('group', next)
    setParams(updated)
    window.scrollTo({ top: 0 })
  }

  const top = (
    <>
      <Link
        to="/me"
        className="btn btn-nav"
      >
        마이페이지
      </Link>
      {me && <LogoutButton />}
    </>
  )

  if (isPending) {
    return (
      <ProfileFrame top={top}>
        <div className="h-64 animate-pulse rounded-lg bg-stone-200/70" />
      </ProfileFrame>
    )
  }

  if (!me) {
    return (
      <ProfileFrame top={top}>
        <Notice message="알림은 로그인한 뒤에 볼 수 있어요.">
          <LoginButton small />
        </Notice>
      </ProfileFrame>
    )
  }

  const items = list.data?.pages.flatMap((page) => page.items) ?? []
  const total = list.data?.pages[0].total ?? 0
  // 거르개와 상관없는 내 전체 안 읽은 수 (종에 적힌 수와 같음)
  const unread = list.data?.pages[0].unread_count ?? 0
  const chosen = FILTERS.find((item) => item.value === group)

  return (
    <ProfileFrame top={top}>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-serif text-2xl font-semibold text-stone-900">알림</h1>
        <div className="flex items-center gap-1.5">
          {/* 안 읽은 것이 하나도 없으면 누를 일이 없으므로 숨김 */}
          {unread > 0 && (
            <button
              type="button"
              onClick={() => readAll.mutate()}
              disabled={readAll.isPending}
              className="btn btn-tag btn-sm"
            >
              {readAll.isPending ? '처리 중…' : '모두 읽음'}
            </button>
          )}
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            className="btn btn-tag btn-sm"
          >
            설정
          </button>
        </div>
      </header>
      {unread > 0 && <p className="mt-1 text-sm text-stone-500">안 읽은 알림 {unread}개</p>}
      {readAll.isError && <p className="mt-1 text-sm text-down-600">{readAll.error.message}</p>}

      <div className="mt-4 flex flex-wrap gap-1.5">
        {FILTERS.map((option) => (
          <PillButton
            key={option.value}
            active={group === option.value}
            onClick={() => change(option.value)}
          >
            {option.label}
          </PillButton>
        ))}
      </div>

      <div className="mt-4">
        {list.isPending ? (
          <div className="h-64 animate-pulse rounded-lg bg-stone-200/70" />
        ) : list.isError ? (
          <Notice message={list.error.message} />
        ) : items.length === 0 ? (
          <Notice
            message={
              group === 'all'
                ? '아직 받은 알림이 없어요.'
                : `"${chosen?.label}" 알림은 아직 없어요.`
            }
          >
            {group === 'all' ? (
              <Link
                to="/"
                className="btn btn-tag btn-primary"
              >
                이야기 둘러보기
              </Link>
            ) : (
              <button
                type="button"
                onClick={() => change('all')}
                className="btn btn-tag"
              >
                전체 보기
              </button>
            )}
          </Notice>
        ) : (
          <>
            <Panel>
              <ul className="-mx-2 divide-y divide-stone-100">
                {items.map((item) => (
                  <NotificationRow
                    key={item.id}
                    item={item}
                    onRead={() => {
                      // 이미 읽은 줄을 다시 읽음 처리할 필요는 없음
                      if (item.unread) void markRead(item.id)
                    }}
                  />
                ))}
              </ul>
            </Panel>
            {list.hasNextPage && (
              <button
                type="button"
                onClick={() => list.fetchNextPage()}
                disabled={list.isFetchingNextPage}
                className="mt-3 flex min-h-11 w-full items-center justify-center rounded-lg bg-brand-50 text-sm font-medium text-brand-700 ring-1 ring-brand-600/15 transition hover:bg-brand-100 disabled:opacity-60"
              >
                {list.isFetchingNextPage ? '불러오는 중…' : `더 보기 (${items.length} / ${total})`}
              </button>
            )}
          </>
        )}
      </div>

      {/* 설정 창은 열었을 때만 만들어짐 — 열기 전에는 서버에 묻지 않음 */}
      {settingsOpen && (
        <NotificationSettingsDialog onClose={() => setSettingsOpen(false)} />
      )}
    </ProfileFrame>
  )
}

function NotificationRow({ item, onRead }: { item: Notification; onRead: () => void }) {
  // 서버에 없던 종류가 생겨도 화면이 멈추지 않게 기본 문구를 둠
  const line = LINES[item.kind] ?? { actor: false, text: '새 알림이 있어요' }
  const to = targetOf(item)
  // 가리키는 글·문장이 있는데 본문이 없으면 지워졌거나 가려진 것
  // (단계 오름·관리자 지정처럼 애초에 글을 가리키지 않는 알림에는 이 줄을 붙이지 않음)
  // 끼워넣기 모집은 **빈자리**를 가리키므로 본문이 없는 게 정상 → 이 줄을 붙이지 않음 (D-108)
  const pointsAtText =
    item.kind !== 'fill_opened' &&
    (item.sentence_id !== null || item.post_id !== null || item.comment_id !== null)

  return (
    <li
      className={`relative px-2 py-3 ${item.unread ? 'bg-brand-50/70' : ''} ${
        to || item.unread ? 'transition hover:bg-stone-100/70' : ''
      }`}
    >
      <div className="flex items-start gap-2">
        {/* 안 읽은 줄 앞의 채운 점 (읽은 줄은 글이 밀리지 않게 같은 크기의 빈 자리) */}
        {item.unread ? (
          <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand-600">
            <span className="sr-only">안 읽음</span>
          </span>
        ) : (
          <span className="mt-1.5 h-2 w-2 shrink-0" aria-hidden />
        )}

        <div className="min-w-0 flex-1">
          <p className="text-sm text-stone-800">
            {line.actor &&
              (item.actor_nickname === null ? (
                // 이름이 비어 오면 줄이 "님이 …"로 시작하지 않게 함
                <span className="font-medium text-stone-900">누군가</span>
              ) : (
                // 탈퇴한 작가는 글자만 (AuthorLink가 알아서 가림)
                <AuthorLink
                  nickname={item.actor_nickname}
                  withdrawn={item.actor_withdrawn}
                  className="font-medium text-stone-900"
                />
              ))}
            <RowAction
              to={to}
              // 갈 곳도 없고 이미 읽은 줄은 누를 일이 없음
              onClick={to || item.unread ? onRead : null}
            >
              {line.text}
            </RowAction>
          </p>

          {item.preview !== null ? (
            <p className="mt-0.5 line-clamp-2 font-serif text-[15px] leading-relaxed text-stone-700">
              {item.preview}
            </p>
          ) : (
            pointsAtText && <p className="mt-0.5 text-sm text-stone-400">지워졌거나 신고 처리된 글</p>
          )}

          {/* 운영자가 적어 보낸 사유 (D-19, 약관 제26조 ⑩)
              가려진 글의 까닭은 글이 아니라 **이 줄에만** 남아 있다 → 본문처럼 접지 않고 그대로 보임 */}
          {item.reason !== null && (
            <p className="mt-1.5 rounded-lg bg-down-600/10 px-2.5 py-1.5 text-[13px] whitespace-pre-wrap text-stone-700 ring-1 ring-down-600/20">
              사유: {item.reason}
            </p>
          )}

          {/* 투표가 열렸다는 알림에만 — 찬반을 누르기 전에 알아야 하는 수 (D-107) */}
          {item.deleted_count !== null && item.deleted_count > 0 && (
            <p className="mt-0.5 text-xs text-down-600 tabular-nums">
              지워져 빈 자리로 남는 문장 {item.deleted_count}개
            </p>
          )}

          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-stone-500">
            <time dateTime={item.created_at} title={formatDate(item.created_at)}>
              {formatTimeAgo(item.created_at)}
            </time>
            {item.story_title !== null && (
              <>
                <span aria-hidden>·</span>
                <span className="max-w-[12rem] truncate">{item.story_title}</span>
              </>
            )}
          </div>
        </div>
      </div>
    </li>
  )
}

// 줄 전체를 누를 수 있게 하되 링크 안에 링크를 넣지 않음 (SentenceBox와 같은 방법)
// → 문구에 걸린 링크를 가상 요소로 줄 전체까지 넓히고(after:inset-0), 작가 이름은 그 위로 올려 둠
function RowAction({
  to,
  onClick,
  children,
}: {
  to: string | null
  onClick: (() => void) | null
  children: ReactNode
}) {
  if (to) {
    return (
      <Link
        to={to}
        onClick={onClick ?? undefined}
        className="after:absolute after:inset-0"
      >
        {children}
      </Link>
    )
  }
  // 갈 곳이 없는 알림(가리키던 글이 사라진 신고 처리 등)은 누르면 읽음 처리만 됨
  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="cursor-pointer text-left after:absolute after:inset-0"
      >
        {children}
      </button>
    )
  }
  return <span>{children}</span>
}

// 줄을 누르면 가는 곳 (없으면 null → 움직이지 않음)
function targetOf(item: Notification): string | null {
  switch (item.kind) {
    case 'sentence_continued':
    case 'sentence_up':
    // 끝맺은 문장으로 (D-105) — 그 문장이 갈래의 끝이라 거기서 완결된 이야기를 읽게 됨
    case 'branch_ended':
    // 펴내기 투표·책도 끝 문장이 가리키는 곳이 같음 (D-107)
    // → 그 화면에서 갈래를 읽고 찬반을 누르거나 책으로 건너갈 수 있음
    case 'book_vote_opened':
    case 'book_published':
      return item.sentence_id === null ? null : `/s/${item.sentence_id}`
    // 모집은 **빈자리 그 줄**을 가리킴 (D-108) → 그 번호로 가지를 열고 모집 창까지 펼친다
    // (그 사이 자리가 채워졌으면 옛 줄이 사라져 "없거나 사라진 문장" 화면이 나온다 — 알려진 한계)
    case 'fill_opened':
      return item.sentence_id === null ? null : `/s/${item.sentence_id}?fill=${item.sentence_id}`
    // 결과는 관리자 봇의 글 하나에 다 적혀 있음 (당선 문장·낙선 후보·표 수)
    case 'fill_decided':
      return item.post_id === null ? null : `/forum/posts/${item.post_id}`
    case 'post_up':
    case 'post_comment':
    case 'comment_reply':
      return item.post_id === null ? null : `/forum/posts/${item.post_id}`
    case 'manager_appointed':
      return item.story_id === null ? null : `/stories/${item.story_id}/forum`
    // 신고 처리는 가리키는 것이 문장일 수도 글·댓글일 수도 있음
    case 'content_folded':
      if (item.sentence_id !== null) return `/s/${item.sentence_id}`
      if (item.post_id !== null) return `/forum/posts/${item.post_id}`
      return null
    // 가려진 책은 열 수 없으므로 **그 갈래**로 보낸다 (가리는 건 책뿐, 갈래는 그대로 읽힘)
    case 'book_hidden':
      return item.sentence_id === null ? null : `/s/${item.sentence_id}`
    // 제재는 마이페이지로 — 기한과 사유가 적힌 띠가 거기 있음 (D-19)
    case 'account_suspended':
      return '/me'
    case 'level_up':
      return '/levels'
    default:
      return null
  }
}

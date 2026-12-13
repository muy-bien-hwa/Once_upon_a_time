import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import {
  fetchNotificationSettings,
  saveNotificationSetting,
  type NotificationKind,
  type NotificationSettings,
} from '../api/notifications.ts'
import { GROUP_LABELS, SETTING_LABELS } from '../lib/notifications.ts'

const SETTINGS_KEY = ['me', 'notification-settings']

// 어떤 알림을 받을지 고르는 창 (6-10)
// 열렸을 때만 그려짐 — 열기 전에는 서버에 묻지 않음 (AuthorDialog와 같은 방식)
// 스위치를 누르면 그 자리에서 바로 저장됨 (따로 저장 버튼 없음)
export default function NotificationSettingsDialog({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const queryClient = useQueryClient()

  const settings = useQuery({
    queryKey: SETTINGS_KEY,
    queryFn: ({ signal }) => fetchNotificationSettings(signal),
  })

  const save = useMutation({
    mutationFn: ({ kind, enabled }: { kind: NotificationKind; enabled: boolean }) =>
      saveNotificationSetting(kind, enabled),
    // 누른 즉시 스위치가 움직이게 먼저 바꿔 둠 (서버를 기다리는 동안 멈춰 보이지 않게)
    onMutate: ({ kind, enabled }) => {
      const previous = queryClient.getQueryData<NotificationSettings>(SETTINGS_KEY)
      queryClient.setQueryData<NotificationSettings>(SETTINGS_KEY, (old) =>
        old
          ? {
              items: old.items.map((item) => (item.kind === kind ? { ...item, enabled } : item)),
            }
          : old,
      )
      return { previous }
    },
    // 저장이 실패하면 스위치를 되돌리고 아래에 이유를 적음
    onError: (_error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(SETTINGS_KEY, context.previous)
    },
    // 서버가 돌려준 값으로 맞춤 (내가 눌러 둔 것과 다르면 서버 쪽이 맞음)
    onSuccess: (updated) => {
      queryClient.setQueryData<NotificationSettings>(SETTINGS_KEY, (old) =>
        old
          ? { items: old.items.map((item) => (item.kind === updated.kind ? updated : item)) }
          : old,
      )
    },
  })

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    element.showModal()
    // 닫을 때 React가 이 <dialog>를 지움 — 지우기 전에 닫아야 뒤 화면이 잠긴 채로 남지 않음
    return () => element.close()
  }, [])

  return (
    <dialog
      ref={dialog}
      // Esc 키 = 닫기
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className="m-auto w-[min(28rem,92vw)] rounded-lg bg-white p-6 shadow-xl backdrop:bg-stone-900/40"
    >
      <div className="flex items-center gap-2">
        <h2 className="text-lg font-semibold text-stone-800">알림 설정</h2>
        <button
          type="button"
          onClick={onClose}
          className="btn btn-tag btn-sm ml-auto"
        >
          닫기
        </button>
      </div>
      <p className="mt-1 text-[13px] text-stone-500">끈 알림은 새로 쌓이지 않아요.</p>

      <div className="mt-4 max-h-[60vh] overflow-y-auto">
        {settings.isPending ? (
          <div className="h-48 animate-pulse rounded-lg bg-stone-100" />
        ) : settings.isError ? (
          <p className="py-6 text-center text-sm text-down-600">{settings.error.message}</p>
        ) : (
          <ul>
            {settings.data.items.map((item, index) => (
              <li key={item.kind}>
                {/* 서버가 갈래 순서로 보내 줌 → 갈래가 바뀌는 자리에만 작은 제목을 끼움 */}
                {settings.data.items[index - 1]?.group !== item.group && (
                  <h3
                    className={`border-b border-stone-200 pb-1 text-xs font-semibold text-stone-500 ${
                      index === 0 ? '' : 'mt-3'
                    }`}
                  >
                    {GROUP_LABELS[item.group]}
                  </h3>
                )}
                <Switch
                  label={SETTING_LABELS[item.kind] ?? item.kind}
                  on={item.enabled}
                  busy={save.isPending && save.variables?.kind === item.kind}
                  onToggle={() => save.mutate({ kind: item.kind, enabled: !item.enabled })}
                />
              </li>
            ))}
          </ul>
        )}
        {save.isError && <p className="mt-3 text-sm text-down-600">{save.error.message}</p>}
      </div>
    </dialog>
  )
}

// 켜고 끄는 스위치 — 줄 전체가 누르는 자리 (손가락으로 눌러야 하므로 세로 44px)
function Switch({
  label,
  on,
  busy,
  onToggle,
}: {
  label: string
  on: boolean
  busy: boolean
  onToggle: () => void
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      disabled={busy}
      onClick={onToggle}
      className="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 px-1 text-left text-sm text-stone-700 transition hover:text-stone-900 disabled:opacity-60"
    >
      <span className="min-w-0">{label}</span>
      <span
        aria-hidden
        className={`relative h-5 w-9 shrink-0 rounded-full transition ${
          on ? 'bg-brand-600' : 'bg-stone-300'
        }`}
      >
        <span
          className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-all ${
            on ? 'left-[1.125rem]' : 'left-0.5'
          }`}
        />
      </span>
    </button>
  )
}

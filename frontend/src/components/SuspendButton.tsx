import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { suspendMember } from '../api/admin.ts'
import ConfirmDialog from './ConfirmDialog.tsx'

// 회원 이용 제한 (D-19, 약관 제26조 ⑦) — 운영 화면의 신고 상세에서만 누를 수 있음
//
// 여기에 둔 까닭: 제재는 **문제가 된 글을 보면서** 결정하는 일이다. 회원 목록을 따로 두면
// 글을 보지 않고 사람을 고르게 되고, 그건 "판단은 글 자체를 보고"와 어긋난다
const SPANS = [
  { days: 3, label: '3일' },
  { days: 7, label: '7일' },
  { days: 30, label: '30일' },
  { days: null, label: '무기한' },
]

export default function SuspendButton({
  userId,
  nickname,
}: {
  userId: number
  nickname: string
}) {
  const [open, setOpen] = useState(false)
  const [days, setDays] = useState<number | null>(7)
  const [reason, setReason] = useState('')
  const queryClient = useQueryClient()

  const suspend = useMutation({
    mutationFn: () =>
      suspendMember(
        userId,
        reason.trim(),
        days === null ? null : new Date(Date.now() + days * 86_400_000).toISOString(),
      ),
    onSuccess: () => {
      setOpen(false)
      setReason('')
      queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="btn btn-tag btn-sm btn-danger"
      >
        이 회원 이용 제한
      </button>

      <ConfirmDialog
        open={open}
        title={`${nickname}님의 이용을 제한할까요?`}
        confirmLabel="제한하기"
        busyLabel="처리 중…"
        busy={suspend.isPending}
        confirmDisabled={reason.trim().length === 0}
        danger
        onConfirm={() => suspend.mutate()}
        onCancel={() => setOpen(false)}
      >
        <div className="flex flex-wrap gap-1.5">
          {SPANS.map((span) => (
            <button
              key={span.label}
              type="button"
              aria-pressed={days === span.days}
              onClick={() => setDays(span.days)}
              className={`btn btn-tag btn-sm ${days === span.days ? 'btn-on' : ''}`}
            >
              {span.label}
            </button>
          ))}
        </div>

        {/* 사유는 비울 수 없음 — 본인에게 그대로 전해지고, 약관이 사유 통지를 요구한다 */}
        <label className="mt-3 block">
          <span className="text-[13px] text-stone-600">
            사유 (본인에게 그대로 보입니다 · 비울 수 없음)
          </span>
          <textarea
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            maxLength={500}
            rows={3}
            placeholder="예) 같은 광고 글을 반복해서 올렸어요"
            className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm text-stone-800 outline-none focus:border-brand-600"
          />
        </label>

        <p className="mt-1 text-xs text-stone-500">
          막히는 것은 <b>새로 쓰거나 누르는 일</b>입니다. 읽기·내 글 지우기·탈퇴는 그대로예요.
        </p>
        {suspend.isError && <p className="mt-2 text-sm text-down-600">{suspend.error.message}</p>}
      </ConfirmDialog>
    </>
  )
}

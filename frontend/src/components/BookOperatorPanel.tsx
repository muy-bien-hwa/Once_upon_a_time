import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { hideBook, takeBackBook } from '../api/admin.ts'
import type { BookDetail } from '../api/books.ts'
import { useMe } from '../lib/useMe.ts'
import ConfirmDialog from './ConfirmDialog.tsx'
import ReasonBox from './ReasonBox.tsx'

// 책 한 권 화면 아래의 운영자 칸 (D-19) — 운영자에게만 보임
//
// 운영 화면(/admin)의 책 칸은 **신고가 쌓인 책**만 보여 준다. 신고가 없는 책을 거두려면
// 그 책을 펼쳐 놓고 거둘 수 있어야 해서 여기에도 길을 둔다 (회원에게는 없는 기능, PM만)
//
// 책 화면이 어두운 방으로 바뀌면서(PM 지시 2026-12-10) 이 칸만 **종이 색 판 위에** 올렸다 —
// 안내 글·오류 글이 종이 화면 기준으로 잡힌 색이라 어두운 나무 위에서는 2.4:1까지 떨어진다
// (도서관의 투표 칸을 종이 판 위에 둔 것과 같은 까닭)
export default function BookOperatorPanel({ book }: { book: BookDetail }) {
  const { data: me } = useMe()
  const [asking, setAsking] = useState<'hide' | 'take_back' | null>(null)
  // 가리기에만 쓰는 사유 — 그 갈래에 문장을 쓴 작가 모두에게 그대로 간다
  const [reason, setReason] = useState('')
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const act = useMutation({
    mutationFn: (what: 'hide' | 'take_back') =>
      what === 'hide' ? hideBook(book.id, reason.trim()) : takeBackBook(book.id),
    onSuccess: () => {
      setAsking(null)
      setReason('')
      queryClient.invalidateQueries({ queryKey: ['books'] })
      queryClient.invalidateQueries({ queryKey: ['book', book.id] })
      queryClient.invalidateQueries({ queryKey: ['admin'] })
      // 둘 다 이 책을 못 보게 만드는 일이라, 머물러 있으면 안내만 뜬다 → 도서관으로 보냄
      navigate('/library')
    },
    onError: () => setAsking(null),
  })

  if (!me?.is_operator) return null

  return (
    <div className="mt-8 rounded-lg border border-dashed border-stone-300 bg-paper p-4 text-center">
      <p className="text-xs text-stone-500">운영자에게만 보이는 칸</p>
      <div className="mt-2 flex flex-wrap justify-center gap-1.5">
        <button
          type="button"
          onClick={() => setAsking('hide')}
          className="btn btn-tag btn-sm btn-down"
        >
          책 가리기
        </button>
        <button
          type="button"
          onClick={() => setAsking('take_back')}
          className="btn btn-tag btn-sm btn-danger"
        >
          거두기
        </button>
      </div>
      {act.isError && <p className="mt-2 text-sm text-down-600">{act.error.message}</p>}

      <ConfirmDialog
        open={asking !== null}
        title={asking === 'hide' ? '이 책을 가릴까요?' : '이 책을 거둘까요?'}
        confirmLabel={asking === 'hide' ? '가리기' : '거두기'}
        busyLabel="처리 중…"
        busy={act.isPending}
        danger
        confirmDisabled={asking === 'hide' && reason.trim().length === 0}
        onConfirm={() => asking && act.mutate(asking)}
        onCancel={() => {
          setAsking(null)
          setReason('')
        }}
      >
        <p className="rounded-lg bg-stone-100 p-3 font-serif text-[15px] text-stone-800">
          {book.story.title}
        </p>
        {asking === 'hide' ? (
          <>
            <p className="mt-2 text-stone-500">
              책꽂이에서 빠지고, 주소를 아는 사람에게는 "신고 처리된 책이에요"라고 알려 줍니다.
              <b> 그 갈래를 이야기 쪽에서 읽는 것은 그대로예요</b> — 가리는 건 책뿐입니다.
            </p>
            {/* 책은 여럿의 것이라, 그 갈래에 문장을 쓴 작가 **모두에게** 이 글이 간다 */}
            <ReasonBox
              value={reason}
              onChange={setReason}
              who="이 책에 문장을 쓴 작가들"
              placeholder="예) 광고가 섞여 있어요"
            />
          </>
        ) : (
          <p className="mt-2 text-stone-500">
            책꽂이에서 사라지고 <b>그 갈래의 잠금도 풀립니다</b> — 작가들이 다시 지울 수 있게
            돼요. 기록은 남고, 그 갈래를 다시 펴낼 수도 있습니다.
          </p>
        )}
      </ConfirmDialog>
    </div>
  )
}

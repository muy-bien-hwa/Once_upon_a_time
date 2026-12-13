import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { endBranch, reopenBranch, type Sentence } from '../api/sentences.ts'
import { useMe } from '../lib/useMe.ts'
import ConfirmDialog from './ConfirmDialog.tsx'

type Props = {
  sentence: Sentence
  // 이야기(스토리)를 시작한 작가 — 그 사람도 끝맺고 되돌릴 수 있음 (D-105)
  // 아직 이야기 정보를 못 받았으면 undefined → 문장을 쓴 작가에게만 보임
  storyCreator?: string
  // 이 갈래가 도서관의 책이 되어 잠겼는지 (D-107)
  // 잠긴 갈래의 끝 표시는 누구도 거둘 수 없으므로(서버 ENDING_LOCKED) 버튼을 내보이지 않음
  // → 왜 사라졌는지는 바로 아래 도서관 칸(BranchBookPanel)이 말해 줌
  locked?: boolean
}

// 갈래 끝맺기 / 되돌리기 (F-22, D-105)
// 이야기는 갈라지므로 끝도 여럿 — 끝맺는 것은 **가지 하나**이고, 다른 가지는 그대로 자람
// 서버가 막는 일은 애초에 내보이지 않음: 잎(이어진 문장 0개)인 보이는 문장만 끝맺을 수 있음
export default function EndBranchButton({ sentence, storyCreator, locked = false }: Props) {
  const { data: me } = useMe()
  const [open, setOpen] = useState(false)
  const queryClient = useQueryClient()

  const toggle = useMutation({
    mutationFn: () => (sentence.ended ? reopenBranch(sentence.id) : endBranch(sentence.id)),
    onSuccess: () => {
      setOpen(false)
      // 끝 표시 하나로 화면 여러 곳이 같이 움직임 → 움직인 것만 다시 받아옴
      // 읽는 문장(책·안내 줄) · 이어진 문장 목록 · 이야기의 완결된 갈래 수 · 목록 카드 · 작은지도
      queryClient.invalidateQueries({ queryKey: ['path'] })
      queryClient.invalidateQueries({ queryKey: ['children'] })
      queryClient.invalidateQueries({ queryKey: ['story'] })
      queryClient.invalidateQueries({ queryKey: ['stories'] })
      queryClient.invalidateQueries({ queryKey: ['story-map'] })
    },
    // 실패하면 창을 닫아야 아래 안내 문구가 보임
    onError: () => setOpen(false),
  })

  // 닉네임은 중복이 없으므로(D-84) 이름이 같으면 내가 쓴 문장
  const mine = me?.nickname != null && me.nickname === sentence.author_nickname
  const starter = me?.nickname != null && storyCreator != null && me.nickname === storyCreator
  // 로그인하지 않은 사람에게는 아무것도 내보이지 않음 (me가 없으면 닉네임도 없음)
  // 끝맺기는 문장을 쓴 사람과 시작한 작가 / 되돌리기는 **끝맺은 사람**과 시작한 작가 (D-105)
  // → 서버가 보내 주는 ended_by_me로 가름. 안 그러면 남이 끝맺은 내 문장에 버튼이 떠서 눌러야 거절을 받음
  const allowed = sentence.ended ? sentence.ended_by_me || starter : mine || starter
  if (!allowed) return null
  // 책이 된 갈래의 끝 표시는 아무도 거둘 수 없음 (D-107) → 누르면 거절당할 버튼을 두지 않음
  if (locked) return null

  if (sentence.ended) {
    return (
      <>
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="btn btn-tag btn-sm"
        >
          되돌리기
        </button>

        <ConfirmDialog
          open={open}
          title="끝 표시를 거둘까요?"
          confirmLabel="되돌리기"
          cancelLabel="아니요"
          busyLabel="되돌리는 중…"
          busy={toggle.isPending}
          onConfirm={() => toggle.mutate()}
          onCancel={() => setOpen(false)}
        >
          <p className="rounded-lg bg-stone-100 p-3 font-serif text-[17px] leading-relaxed text-stone-800">
            {sentence.content}
          </p>
          <p className="mt-2 text-stone-500">
            이 문장 뒤로 다시 이어 쓸 수 있게 됩니다. 끝맺은 작가와 이야기를 시작한 작가만
            되돌릴 수 있어요.
          </p>
        </ConfirmDialog>

        {toggle.isError && <p className="mt-2 text-xs text-down-600">{toggle.error.message}</p>}
      </>
    )
  }

  // 끝 표시는 가지의 **잎**에만, 그리고 읽을 수 있는 문장에만 붙음 (D-105)
  if (sentence.status !== 'active' || sentence.child_count > 0) return null

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="btn btn-tag btn-sm"
      >
        끝맺기
      </button>

      <ConfirmDialog
        open={open}
        title="이 문장으로 갈래를 끝맺을까요?"
        confirmLabel="끝맺기"
        cancelLabel="아니요"
        busyLabel="끝맺는 중…"
        busy={toggle.isPending}
        onConfirm={() => toggle.mutate()}
        onCancel={() => setOpen(false)}
      >
        <p className="rounded-lg bg-stone-100 p-3 font-serif text-[17px] leading-relaxed text-stone-800">
          {sentence.content}
        </p>
        {/* 되돌릴 수 있는 일이라 겁주지 않고 무슨 일이 생기는지만 적음 (삭제 확인창과 다른 결) */}
        <p className="mt-2 text-stone-500">
          이 문장 뒤로는 이어 쓸 수 없고, 첫 문장부터 여기까지가 완결된 이야기 한 편이 됩니다.
          바로 앞 문장에서 새 갈래를 트는 것은 그대로 되고, 언제든 되돌릴 수 있어요.
        </p>
      </ConfirmDialog>

      {toggle.isError && <p className="mt-2 text-xs text-down-600">{toggle.error.message}</p>}
    </>
  )
}

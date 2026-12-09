import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { createStory } from '../api/stories.ts'
import ConfirmDialog from '../components/ConfirmDialog.tsx'
import LoginNotice from '../components/LoginNotice.tsx'
import { useMe } from '../lib/useMe.ts'

const TITLE_MAX = 50
const CONTENT_MAX = 100

// ② 새 이야기(스토리): 제목 + 첫 문장을 함께 만듦 (D-65)
export default function NewStoryPage() {
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [confirming, setConfirming] = useState(false)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { data: me } = useMe()

  const create = useMutation({
    mutationFn: () => createStory({ title: title.trim(), content: content.trim() }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['stories'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
      setConfirming(false)
      // 방문 기록을 교체 → 새 이야기 화면에서 뒤로 가면 목록으로 (입력 화면으로 되돌아가지 않음)
      navigate(`/s/${created.sentence.id}`, { replace: true })
    },
    // 실패하면 확인창을 닫아야 입력칸 아래의 안내 문구가 보임
    onError: () => setConfirming(false),
  })

  const titleLength = [...title.trim()].length
  const contentLength = [...content.trim()].length
  const canSubmit =
    titleLength > 0 &&
    titleLength <= TITLE_MAX &&
    contentLength > 0 &&
    contentLength <= CONTENT_MAX &&
    !create.isPending

  return (
    <main className="min-h-screen bg-paper px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-2xl">
        <Link
          to="/"
          className="btn btn-nav"
        >
          목록
        </Link>
        <h1 className="mt-3 font-serif text-2xl font-semibold text-stone-900">새 이야기 열기</h1>
        <p className="mt-1 text-sm text-stone-500">
          제목과 첫 문장을 쓰면 다른 작가들이 뒤를 이어 씁니다.
        </p>

        {!me || !me.nickname ? (
          <LoginNotice me={me} what="이야기를 열려면" />
        ) : (
        <form
          className="mt-6 rounded-lg bg-white p-5 shadow-paper ring-1 ring-stone-200/60"
          onSubmit={(event) => {
            event.preventDefault()
            if (canSubmit) setConfirming(true)
          }}
        >
          <Field label="제목" length={[...title].length} max={TITLE_MAX}>
            <input
              type="text"
              autoFocus
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="예) 말하는 고양이"
              className="w-full text-lg text-stone-800 outline-none placeholder:text-stone-500"
            />
          </Field>

          <div className="mt-5">
            <Field label="첫 문장" length={[...content].length} max={CONTENT_MAX}>
              <input
                type="text"
                value={content}
                onChange={(event) => setContent(event.target.value)}
                placeholder="예) 옛날 옛적에 산골 마을에 말하는 고양이가 살았다."
                className="w-full font-serif text-sentence text-stone-800 outline-none placeholder:text-stone-500"
              />
            </Field>
          </div>

          {create.isError && <p className="mt-4 text-sm text-down-600">{create.error.message}</p>}

          <div className="mt-6 flex justify-end gap-2">
            <Link to="/" className="btn btn-tag">
              취소
            </Link>
            <button
              type="submit"
              disabled={!canSubmit}
              className="btn btn-tag btn-primary"
            >
              이야기 열기
            </button>
          </div>
        </form>
        )}

        <ConfirmDialog
          open={confirming}
          title="이 이야기를 열까요?"
          confirmLabel="열기"
          busyLabel="만드는 중…"
          busy={create.isPending}
          onConfirm={() => create.mutate()}
          onCancel={() => setConfirming(false)}
        >
          <p className="font-medium text-stone-800">{title.trim()}</p>
          <p className="mt-1 rounded-lg bg-stone-100 p-3 font-serif text-[17px] leading-relaxed text-stone-800">{content.trim()}</p>
          <p className="mt-2 text-stone-500">
            제목과 첫 문장은 나중에 고칠 수 없어요. 아무도 이어 쓰지 않았을 때만 지울 수
            있습니다.
          </p>
        </ConfirmDialog>
      </div>
    </main>
  )
}

function Field({
  label,
  length,
  max,
  children,
}: {
  label: string
  length: number
  max: number
  children: ReactNode
}) {
  return (
    <label className="block">
      <span className="flex items-center gap-2 text-sm text-stone-500">
        {label}
        <span className={`ml-auto ${length > max ? 'text-down-600' : 'text-stone-400'}`}>
          {length}/{max}
        </span>
      </span>
      <div className="mt-1 border-b border-stone-200 pb-2 focus-within:border-brand-600">
        {children}
      </div>
    </label>
  )
}

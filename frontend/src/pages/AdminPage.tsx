import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import {
  fetchReport,
  fetchReports,
  hideBook,
  moderate,
  NOTIFIED,
  purgeReports,
  takeBackBook,
  unhideBook,
  type BookPile,
  type ModerationAction,
  type ModerationKind,
  type ReportPile,
} from '../api/admin.ts'
import AccountBar from '../components/AccountBar.tsx'
import ConfirmDialog from '../components/ConfirmDialog.tsx'
import { PillButton } from '../components/ListControls.tsx'
import Notice from '../components/Notice.tsx'
import ReasonBox from '../components/ReasonBox.tsx'
import SuspendButton from '../components/SuspendButton.tsx'
import { formatDate, formatTimeAgo } from '../lib/time.ts'

// 운영자 화면 (D-19) — /admin
//
// 운영자가 아니면 서버가 **404**로 답한다 (로그인 여부도 알려 주지 않음) → 이 화면은
// "못 받았다"만 알면 되고, 권한을 스스로 판단하지 않는다. 링크를 숨기는 것은 가림막일 뿐이다.
//
// 여기에만 나오는 것: 신고 수 · 사유 · 500자 설명 · 신고한 사람의 닉네임 (약관 제25조 ⑥)

type Filter = ModerationKind | 'all'

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: '전체' },
  { value: 'sentence', label: '문장' },
  { value: 'post', label: '글' },
  { value: 'comment', label: '댓글' },
]

// 조치 버튼 — 물음과 뒤에 할 말까지 한 벌 (터미널 도구와 같은 문구를 씀)
const ACTIONS: Record<ModerationAction, { label: string; question: string; danger?: boolean }> = {
  unfold: { label: '되돌리기', question: '다시 보이게 할까요?' },
  fold: { label: '가리기', question: "가릴까요? 내용이 '신고 처리된 …'으로 바뀝니다", danger: true },
  hide: { label: '숨기기', question: '완전히 숨길까요? 목록에서 사라집니다', danger: true },
  done: { label: '그대로 두기', question: '상태는 그대로 두고 신고만 처리됨으로 둘까요?' },
}

export default function AdminPage() {
  const [filter, setFilter] = useState<Filter>('all')
  const [opened, setOpened] = useState<string | null>(null)
  const [purging, setPurging] = useState(false)
  const [understood, setUnderstood] = useState(false)
  const queryClient = useQueryClient()

  const reports = useQuery({
    queryKey: ['admin', 'reports', filter],
    queryFn: ({ signal }) => fetchReports(filter, signal),
    // 운영자가 아니면 404 — 다시 물어도 똑같다
    retry: false,
  })

  const purge = useMutation({
    mutationFn: purgeReports,
    onSuccess: () => {
      setPurging(false)
      setUnderstood(false)
      queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
  })

  const purgeable = reports.data?.purgeable ?? 0

  return (
    <main className="min-h-screen bg-paper px-4 pt-4 pb-20 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <div className="flex items-center justify-between gap-3">
          <Link to="/me" className="btn btn-nav">
            마이페이지
          </Link>
          <AccountBar />
        </div>

        <header className="pt-6 pb-4">
          <h1 className="font-serif text-2xl font-semibold text-stone-900">운영</h1>
          <p className="mt-1 text-sm text-stone-500">
            <b>판단은 신고 내용이 아니라 글 자체를 보고</b> 합니다 — 여럿이 짜고 신고할 수 있어요.
          </p>
        </header>

        {reports.isError ? (
          <Notice message={reports.error.message}>
            <Link to="/" className="underline">
              홈으로
            </Link>
          </Notice>
        ) : (
          <>
            {purgeable > 0 && (
              <div className="mb-4 flex flex-wrap items-center gap-2 rounded-lg bg-white p-4 shadow-paper ring-1 ring-stone-200/60">
                <p className="text-sm text-stone-600">
                  처리한 지 90일이 지난 신고 기록{' '}
                  <b className="tabular-nums">{purgeable}건</b>이 있어요. 처리방침에 3개월 보관이라고
                  적어 두었으니 지워야 그 약속이 참이 됩니다.
                </p>
                <button
                  type="button"
                  onClick={() => setPurging(true)}
                  className="btn btn-tag btn-sm btn-danger ml-auto"
                >
                  비우기
                </button>
              </div>
            )}

            <div className="flex flex-wrap gap-1.5">
              {FILTERS.map((option) => (
                <PillButton
                  key={option.value}
                  active={filter === option.value}
                  onClick={() => {
                    setFilter(option.value)
                    setOpened(null)
                  }}
                >
                  {option.label}
                </PillButton>
              ))}
            </div>

            {/* 책은 자동으로 가려지지 않으므로 **따로** 보여 줌 — 보지 않으면 아무 일도 안 일어남 */}
            {reports.data && reports.data.books.length > 0 && (
              <section className="mt-5">
                <h2 className="text-sm font-semibold text-stone-600">
                  신고가 쌓인 책 <span className="tabular-nums">{reports.data.books.length}</span>
                  <span className="ml-1.5 font-normal text-stone-400">
                    — 책은 저절로 가려지지 않아요
                  </span>
                </h2>
                <ul className="mt-2 space-y-2">
                  {reports.data.books.map((book) => (
                    <BookRow key={book.id} book={book} />
                  ))}
                </ul>
              </section>
            )}

            <section className="mt-5">
              {reports.isPending ? (
                <div className="h-48 animate-pulse rounded-lg bg-stone-200/70" />
              ) : reports.data.items.length === 0 ? (
                <Notice message="처리할 신고가 없어요." />
              ) : (
                <ul className="space-y-2">
                  {reports.data.items.map((pile) => (
                    <li key={`${pile.kind}-${pile.id}`}>
                      <PileRow
                        pile={pile}
                        open={opened === `${pile.kind}-${pile.id}`}
                        onToggle={() =>
                          setOpened((now) =>
                            now === `${pile.kind}-${pile.id}` ? null : `${pile.kind}-${pile.id}`,
                          )
                        }
                      />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </>
        )}

        <ConfirmDialog
          open={purging}
          title={`신고 기록 ${purgeable}건을 지울까요?`}
          confirmLabel="지우기"
          busyLabel="지우는 중…"
          busy={purge.isPending}
          confirmDisabled={!understood}
          danger
          onConfirm={() => purge.mutate()}
          onCancel={() => {
            setPurging(false)
            setUnderstood(false)
          }}
        >
          <p>
            처리한 지 90일이 지난 신고만 지웁니다. 아직 처리하지 않은 신고는 그대로 남아요.
          </p>
          {/* 되돌릴 수 없는 일이라 한 번 더 — 누르는 손이 두 번 움직여야 한다 */}
          <label className="mt-3 flex items-start gap-2 text-stone-700">
            <input
              type="checkbox"
              checked={understood}
              onChange={(event) => setUnderstood(event.target.checked)}
              className="mt-1"
            />
            <span>되돌릴 수 없고 사본도 남지 않는다는 걸 알고 있어요.</span>
          </label>
          {purge.isError && <p className="mt-2 text-down-600">{purge.error.message}</p>}
        </ConfirmDialog>
      </div>
    </main>
  )
}

// ── 신고 한 줄 (누르면 그 자리에서 펼쳐짐) ──

function PileRow({
  pile,
  open,
  onToggle,
}: {
  pile: ReportPile
  open: boolean
  onToggle: () => void
}) {
  return (
    <article className="rounded-lg bg-white shadow-paper ring-1 ring-stone-200/60">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-x-2 gap-y-1 p-4 text-left"
      >
        <span className="rounded-sm bg-stone-100 px-1.5 py-0.5 text-[11px] font-medium text-stone-600">
          {pile.kind_label}
        </span>
        <span className="font-semibold text-down-600 tabular-nums">신고 {pile.report_count}</span>
        <span className="text-xs text-stone-500">{pile.status_label}</span>
        <span className="ml-auto text-xs text-stone-400">
          {formatTimeAgo(pile.last_reported_at)}
        </span>
        <p className="w-full truncate font-serif text-[15px] text-stone-800">
          {pile.title ?? pile.body}
        </p>
        <p className="w-full truncate text-xs text-stone-500">
          {pile.author_nickname} · {pile.where}
        </p>
      </button>
      {open && <PileDetail pile={pile} />}
    </article>
  )
}

function PileDetail({ pile }: { pile: ReportPile }) {
  const [asking, setAsking] = useState<ModerationAction | null>(null)
  // 가리기·숨기기에 적어 보내는 사유 (쓴 사람에게 그대로 전해짐, 약관 제26조 ⑩)
  const [reason, setReason] = useState('')
  const queryClient = useQueryClient()

  const detail = useQuery({
    queryKey: ['admin', 'report', pile.kind, pile.id],
    queryFn: ({ signal }) => fetchReport(pile.kind, pile.id, signal),
    retry: false,
  })

  const act = useMutation({
    mutationFn: (action: ModerationAction) => moderate(pile.kind, pile.id, action, reason.trim()),
    onSuccess: () => {
      close()
      queryClient.invalidateQueries({ queryKey: ['admin'] })
    },
    onError: () => setAsking(null),
  })

  function close() {
    setAsking(null)
    setReason('')
  }

  // 사유를 적어야 하는 조치인지 (백엔드가 빈 사유를 거부한다 — 두 곳의 규칙이 같아야 함)
  const needsReason = asking !== null && NOTIFIED.includes(asking)

  if (detail.isPending) {
    return <div className="mx-4 mb-4 h-24 animate-pulse rounded-lg bg-stone-100" />
  }
  if (detail.isError) {
    return <p className="px-4 pb-4 text-sm text-down-600">{detail.error.message}</p>
  }

  const found = detail.data

  return (
    <div className="border-t border-stone-200 px-4 py-4">
      {/* 가려진 뒤에도 운영자에게는 본문이 그대로 보인다 — 판단하려면 글을 봐야 하므로 */}
      {found.title && <p className="font-semibold text-stone-900">{found.title}</p>}
      <p className="font-serif text-sentence whitespace-pre-wrap text-stone-800">{found.body}</p>
      <p className="mt-2 text-xs text-stone-500">
        {found.author_nickname} (회원 {found.author_id}번) · {formatDate(found.created_at)} ·{' '}
        <Link to={found.url} className="underline">
          그 자리로 가기
        </Link>
      </p>

      <ul className="mt-3 space-y-1.5 border-t border-stone-100 pt-3">
        {found.reports.map((report, index) => (
          <li key={index} className="text-[13px] text-stone-600">
            <span className="font-medium">{report.reason_label}</span>
            <span aria-hidden className="mx-1.5 text-hairline">
              ·
            </span>
            {report.reporter_nickname}
            <span aria-hidden className="mx-1.5 text-hairline">
              ·
            </span>
            <span className="text-stone-400">{formatDate(report.created_at)}</span>
            {report.resolved_at && <span className="ml-1.5 text-stone-400">[처리됨]</span>}
            {report.detail && <p className="text-stone-500">“{report.detail}”</p>}
          </li>
        ))}
      </ul>

      {found.warning && <p className="mt-3 text-[13px] text-down-600">※ {found.warning}</p>}

      <div className="mt-3 flex flex-wrap gap-1.5">
        {(Object.keys(ACTIONS) as ModerationAction[]).map((action) => (
          <button
            key={action}
            type="button"
            disabled={act.isPending}
            onClick={() => setAsking(action)}
            className={`btn btn-tag btn-sm ${ACTIONS[action].danger ? 'btn-down' : ''}`}
          >
            {ACTIONS[action].label}
          </button>
        ))}
        {/* 제재는 **문제가 된 글을 보면서** 결정하는 일이라 여기에 둔다 (회원 목록을 따로 두지 않음) */}
        <span className="ml-auto">
          <SuspendButton userId={found.author_id} nickname={found.author_nickname} />
        </span>
      </div>
      {act.isError && <p className="mt-2 text-sm text-down-600">{act.error.message}</p>}

      <ConfirmDialog
        open={asking !== null}
        title={asking ? ACTIONS[asking].question : ''}
        confirmLabel={asking ? ACTIONS[asking].label : ''}
        busyLabel="처리 중…"
        busy={act.isPending}
        danger={asking ? Boolean(ACTIONS[asking].danger) : false}
        confirmDisabled={needsReason && reason.trim().length === 0}
        onConfirm={() => asking && act.mutate(asking)}
        onCancel={close}
      >
        <p className="rounded-lg bg-stone-100 p-3 font-serif text-[15px] text-stone-800">
          {found.title ?? found.body}
        </p>
        {found.warning && <p className="mt-2 text-down-600">※ {found.warning}</p>}

        {/* 접거나 숨기면 쓴 사람에게 사유를 통지한다 (약관 제26조 ⑩) → 비워 둘 수 없음.
            되돌리기·그대로 두기에는 알릴 일이 없어 칸을 두지 않는다 */}
        {needsReason && (
          <ReasonBox
            value={reason}
            onChange={setReason}
            who={`${found.author_nickname}님`}
            placeholder="예) 다른 작가를 향한 욕설이 담겨 있어요"
          />
        )}

        <p className="mt-2 text-stone-500">
          이 글에 쌓인 신고 {found.report_count}건이 모두 "처리됨"으로 표시됩니다.
        </p>
      </ConfirmDialog>
    </div>
  )
}

// ── 신고가 쌓인 책 한 줄 ──

function BookRow({ book }: { book: BookPile }) {
  const [asking, setAsking] = useState<'hide' | 'unhide' | 'take_back' | null>(null)
  // 가리기에만 쓰는 사유 — 그 갈래에 문장을 쓴 작가 모두에게 그대로 간다
  const [reason, setReason] = useState('')
  const queryClient = useQueryClient()

  const act = useMutation({
    mutationFn: (what: 'hide' | 'unhide' | 'take_back') =>
      what === 'hide'
        ? hideBook(book.id, reason.trim())
        : what === 'unhide'
          ? unhideBook(book.id)
          : takeBackBook(book.id),
    onSuccess: () => {
      close()
      queryClient.invalidateQueries({ queryKey: ['admin'] })
      queryClient.invalidateQueries({ queryKey: ['books'] })
    },
    onError: () => setAsking(null),
  })

  function close() {
    setAsking(null)
    setReason('')
  }

  return (
    <li className="rounded-lg bg-white p-4 shadow-paper ring-1 ring-stone-200/60">
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-semibold text-down-600 tabular-nums">신고 {book.report_count}</span>
        {book.hidden && (
          <span className="rounded-sm bg-stone-100 px-1.5 py-0.5 text-[11px] text-stone-600">
            가림
          </span>
        )}
        <Link to={book.url} className="font-serif font-semibold text-stone-900 underline">
          {book.story_title}
        </Link>
        <span className="text-xs text-stone-500">{book.authors}</span>
        <span className="ml-auto text-xs text-stone-400">
          {formatTimeAgo(book.last_reported_at)}
        </span>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {book.hidden ? (
          <button
            type="button"
            onClick={() => setAsking('unhide')}
            className="btn btn-tag btn-sm"
          >
            다시 보이게
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setAsking('hide')}
            className="btn btn-tag btn-sm btn-down"
          >
            책 가리기
          </button>
        )}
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
        title={
          asking === 'hide'
            ? '이 책을 가릴까요?'
            : asking === 'unhide'
              ? '다시 보이게 할까요?'
              : '이 책을 거둘까요?'
        }
        confirmLabel={asking === 'take_back' ? '거두기' : asking === 'hide' ? '가리기' : '보이게'}
        busyLabel="처리 중…"
        busy={act.isPending}
        danger={asking !== 'unhide'}
        confirmDisabled={asking === 'hide' && reason.trim().length === 0}
        onConfirm={() => asking && act.mutate(asking)}
        onCancel={close}
      >
        {asking === 'hide' && (
          <>
            <p className="text-stone-500">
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
        )}
        {asking === 'take_back' && (
          <p className="text-stone-500">
            책꽂이에서 사라지고 <b>그 갈래의 잠금도 풀립니다</b> — 작가들이 다시 지우거나 고칠 수
            있게 돼요. 기록은 남고, 그 갈래를 다시 펴낼 수도 있습니다.
          </p>
        )}
      </ConfirmDialog>
    </li>
  )
}

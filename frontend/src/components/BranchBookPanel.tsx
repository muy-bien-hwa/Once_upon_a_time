import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { proposeBook } from '../api/books.ts'
import { fetchAuthors } from '../api/managers.ts'
import type { Sentence } from '../api/sentences.ts'
import { branchProposalKey, isNoProposal, useBranchProposal } from '../lib/useBookProposal.ts'
import { useMe } from '../lib/useMe.ts'
import { formatDate, formatTimeLeft } from '../lib/time.ts'
import { BallotButtons, HolesLine, VoteTally } from './BookBallot.tsx'
import ConfirmDialog from './ConfirmDialog.tsx'

type Props = {
  // 끝맺은 문장 = 이 가지 (D-105). 끝맺지 않았으면 이 칸은 아예 나오지 않음
  sentence: Sentence
  // 이야기(스토리)를 시작한 작가 — 제안할 수 있는 사람인지 가릴 때 씀
  storyCreator?: string
}

// 읽기 화면에서 이 갈래가 도서관과 어떤 사이인지 알려 주는 칸 (D-107)
// 끝맺기(EndBranchButton) 바로 아래, 같은 상자 안에 들어감 — 갈래 하나의 일을 한자리에 모음
//
// 네 모습:
//  ① 책이 됨      → 그렇다고 말하고 책으로 보내 줌 (여기서 **잠금**이 드러남)
//  ② 투표 중      → 셈·닫히는 때·빈 자리 수, 누를 수 있으면 그 자리에서 찬반
//  ③ 부결된 적 있음 → 그 사실만 적고, 올릴 수 있는 사람에게는 다시 올리는 길
//  ④ 아직 없음    → 올릴 수 있는 사람에게만 [도서관에 올리기]
export default function BranchBookPanel({ sentence, storyCreator }: Props) {
  const { data: me } = useMe()
  const [open, setOpen] = useState(false)
  const queryClient = useQueryClient()
  const proposalQuery = useBranchProposal(sentence)
  const proposal = proposalQuery.data

  // 아직 투표가 없거나 지난 투표가 부결된 가지에서만 "올릴 수 있는 사람인지"를 물음
  // (책이 되었거나 투표 중이면 물어볼 까닭이 없고, 손님에게는 애초에 묻지 않음)
  const couldPropose =
    Boolean(me) &&
    (isNoProposal(proposalQuery.error) ||
      (proposal !== undefined && proposal.outcome === 'rejected' && proposal.book_id === null))
  // 관리자인지는 서버만 알고 있음 — 작가 목록이 can_pin(= 창시자 + 관리자)으로 알려 줌 (D-91)
  // 펴내기를 제안할 수 있는 사람과 같은 묶음이라 그대로 씀
  const authorsQuery = useQuery({
    queryKey: ['authors', sentence.story_id],
    queryFn: ({ signal }) => fetchAuthors(sentence.story_id, signal),
    enabled: couldPropose,
  })
  const starter = me?.nickname != null && storyCreator != null && me.nickname === storyCreator
  const mayPropose = couldPropose && (starter || authorsQuery.data?.can_pin === true)

  const propose = useMutation({
    mutationFn: () => proposeBook(sentence.id),
    onSuccess: (created) => {
      setOpen(false)
      // 돌려받은 투표를 그대로 써서 칸이 바로 "투표 중"으로 바뀜 (새로고침 없이)
      queryClient.setQueryData(branchProposalKey(sentence.id), created)
      // 도서관의 투표 칸에도 한 줄이 늘어남
      queryClient.invalidateQueries({ queryKey: ['book-proposals'] })
    },
    // 실패하면 창을 닫아야 아래 안내 문구가 보임
    onError: () => setOpen(false),
  })

  // 끝맺지 않은 가지에는 도서관과 얽힌 일이 없음 (서버도 BRANCH_NOT_ENDED로 막음)
  if (!sentence.ended) return null
  // 아직 묻는 중 — 자리를 비워 두고 기다림 (칸이 깜빡이며 나타났다 사라지지 않게)
  if (proposalQuery.isPending) return null
  // 404(아직 투표 없음)가 아닌 진짜 오류는 조용히 알림 — 읽기를 막지 않음
  if (proposalQuery.isError && !isNoProposal(proposalQuery.error)) {
    return <p className="mt-3 text-xs text-stone-400">{proposalQuery.error.message}</p>
  }

  // ① 책이 된 갈래
  if (proposal && proposal.book_id !== null) {
    return (
      <div className="mt-4 border-t border-brand-600/20 pt-3 text-left">
        <p className="text-sm font-medium text-brand-700">도서관에 있는 책이에요</p>
        <p className="mt-1 text-[13px] text-stone-500">
          작가들의 투표로 들어왔어요. 책과 이야기가 달라지지 않도록 이 갈래는 잠겨 있어요 — 끝
          표시를 거둘 수 없고, 담긴 문장도 지울 수 없습니다.
        </p>
        <div className="mt-2 flex flex-wrap gap-2">
          <Link to={`/library/books/${proposal.book_id}`} className="btn btn-tag btn-sm btn-primary">
            책 보기
          </Link>
        </div>
      </div>
    )
  }

  // ② 투표 중
  if (proposal && proposal.outcome === 'open') {
    return (
      <div className="mt-4 border-t border-brand-600/20 pt-3 text-left">
        <p className="text-sm font-medium text-brand-700">
          펴내기 투표가 열려 있어요
          <span className="ml-1.5 font-normal text-stone-500 tabular-nums">
            {formatTimeLeft(proposal.closes_at)}
          </span>
        </p>
        <p className="mt-1 text-[13px] text-stone-500">
          <span className="font-medium text-stone-700">{proposal.proposer_nickname}</span>
          님이 올렸어요
          <span aria-hidden className="mx-1.5 text-stone-300">
            ·
          </span>
          <time dateTime={proposal.closes_at}>{formatDate(proposal.closes_at)}에 닫힘</time>
        </p>
        <div className="mt-2 space-y-1">
          <VoteTally proposal={proposal} />
          <HolesLine count={proposal.deleted_count} />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <BallotButtons proposal={proposal} />
          <Link to="/library?tab=votes" className="btn btn-tag btn-sm ml-auto">
            도서관의 투표
          </Link>
        </div>
      </div>
    )
  }

  // ③·④ 아직 책이 아님 — 올릴 수 있는 사람에게만 길을 냄
  const rejected = proposal !== undefined && proposal.outcome === 'rejected'
  if (!rejected && !mayPropose) return null

  return (
    <div className="mt-4 border-t border-brand-600/20 pt-3 text-left">
      {rejected && proposal && (
        <p className="text-[13px] text-stone-500 tabular-nums">
          지난 펴내기 투표는 통과하지 못했어요 (찬성 {proposal.yes_count} · 반대{' '}
          {proposal.no_count}
          {proposal.decided_at !== null && (
            <>
              <span aria-hidden className="mx-1.5 text-stone-300">
                ·
              </span>
              <time dateTime={proposal.decided_at}>{formatDate(proposal.decided_at)}</time>
            </>
          )}
          ).
        </p>
      )}

      {mayPropose && (
        <>
          <div className={rejected ? 'mt-2' : ''}>
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="btn btn-fold btn-sm btn-primary"
            >
              {rejected ? '다시 도서관에 올리기' : '도서관에 올리기'}
            </button>
          </div>

          <ConfirmDialog
            open={open}
            title="이 갈래를 도서관에 올릴까요?"
            confirmLabel="올리기"
            cancelLabel="아니요"
            busyLabel="여는 중…"
            busy={propose.isPending}
            onConfirm={() => propose.mutate()}
            onCancel={() => setOpen(false)}
          >
            {sentence.content !== null && (
              <p className="rounded-lg bg-stone-100 p-3 font-serif text-[17px] leading-relaxed text-stone-800">
                {sentence.content}
              </p>
            )}
            {/* 무슨 일이 벌어지는지 순서대로 — 되돌릴 수 없는 대목(잠금)을 끝에 둠 */}
            <p className="mt-2 text-stone-500">
              이 갈래에 문장을 쓴 작가와 이야기를 시작한 작가·관리자에게 7일 동안 찬반을 묻습니다.
              찬성이 반대보다 많으면 책이 되어 도서관에 들어가요.
            </p>
            <p className="mt-2 text-stone-500">
              책이 되면 그 갈래는 영영 잠깁니다 — 끝 표시를 거둘 수 없고, 담긴 문장도 지울 수
              없어요. 지워진 자리가 있으면 그 자리는 빈 채로 남습니다.
            </p>
          </ConfirmDialog>
        </>
      )}

      {propose.isError && <p className="mt-2 text-xs text-red-500">{propose.error.message}</p>}
    </div>
  )
}

import { Link } from 'react-router'
import type { BookProposal } from '../api/books.ts'
import { formatDate, formatTimeLeft } from '../lib/time.ts'
import { BallotButtons, HolesLine, VoteTally } from './BookBallot.tsx'

// 도서관 "펴내기 투표" 칸의 한 줄 (D-107)
// 한 줄에 담는 것: 어느 이야기의 어느 갈래인지 · 누가 올렸는지 · 언제 닫히는지 ·
// 지금 셈 · **빈 자리 수** · (누를 수 있으면) 찬성·반대
// 좁은 화면에서 옆으로 밀려 나가지 않게 모두 줄바꿈을 허용함
export default function ProposalRow({ proposal }: { proposal: BookProposal }) {
  return (
    <li className="rounded-lg bg-white p-4 shadow-paper ring-1 ring-stone-200/60">
      <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
        <h3 className="min-w-0 font-serif text-[17px] font-semibold text-stone-900">
          <Link to={`/s/${proposal.ending_sentence_id}`} className="hover:text-brand-700">
            {proposal.story.title}
          </Link>
        </h3>
        <span className="text-[13px] text-stone-500">끝맺은 갈래 한 편</span>
        <span className="ml-auto shrink-0 text-[13px] font-medium text-brand-700 tabular-nums">
          {formatTimeLeft(proposal.closes_at)}
        </span>
      </div>

      <p className="mt-1 text-[13px] text-stone-500">
        {/* 탈퇴한 작가는 서버가 "탈퇴한 작가"로 보내 줌 → 이름을 링크로 만들지 않음 */}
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
        {/* 읽어 보고 누르라는 뜻 — 찬반 버튼 옆에 늘 둠 */}
        <Link to={`/s/${proposal.ending_sentence_id}`} className="btn btn-tag btn-sm ml-auto">
          갈래 읽기
        </Link>
      </div>
    </li>
  )
}

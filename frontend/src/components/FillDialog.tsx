import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../api/client.ts'
import {
  cancelFillVote,
  fetchFill,
  offerCandidate,
  voteCandidate,
  withdrawCandidate,
  type Fill,
} from '../api/fills.ts'
import { formatDate, formatTimeLeft } from '../lib/time.ts'
import { useMe } from '../lib/useMe.ts'
import LoginNotice from './LoginNotice.tsx'

// 후보도 뽑히면 그대로 문장이 되므로 문장과 같은 길이 제한 (서버도 같은 규칙)
const MAX_LENGTH = 100

type Props = { sentenceId: number; onClose: () => void }

// 이 창 말고는 쓰는 곳이 없어 바깥으로 내보내지 않음 (내보내면 빠른 새로고침이 멈춘다)
function fillKey(sentenceId: number) {
  return ['fill', sentenceId]
}

// 빈자리 하나의 끼워넣기 창 (F-18, D-108)
// 읽기 화면의 "삭제된 문장" 줄을 누르면 읽던 자리 위에 뜸 (작가 정보 창과 같은 방식)
//
// 여기서 할 수 있는 일 넷: 후보 보기 · 후보 내기 · 내 후보 거두기 · 표 주기/거두기
// 열고 닫는 일은 없다 — **첫 후보가 모집을 열고**, 기간(7일)이 끝나면 누군가 읽을 때 결정된다
// → 창을 여는 것만으로도 기간이 지난 모집이 결정될 수 있고, 그때 자리가 채워지면
//   옛 줄이 사라져 404가 온다 (아래 vanished)
export default function FillDialog({ sentenceId, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const queryClient = useQueryClient()
  const { data: me } = useMe()
  const [text, setText] = useState('')

  const fill = useQuery({
    queryKey: fillKey(sentenceId),
    queryFn: ({ signal }) => fetchFill(sentenceId, signal),
    // "빈자리가 아님"(404)은 정상 답이라 다시 물어도 똑같음 → 되묻지 않음
    retry: false,
  })

  useEffect(() => {
    const element = dialog.current
    if (!element) return
    element.showModal()
    // 닫을 때 React가 이 <dialog>를 지움 — 지우기 전에 닫아야 뒤 화면이 잠긴 채로 남지 않음
    return () => element.close()
  }, [])

  // 돌려받은 상태를 그대로 써서 누른 것이 곧바로 보이게 함 (다시 묻지 않음)
  const settle = (updated: Fill) => queryClient.setQueryData(fillKey(sentenceId), updated)
  // 후보 수·닫히는 때는 읽기 화면의 빈자리 줄에도 적혀 있음 → 그 줄도 다시 받아오게 함
  const refreshBranch = () => queryClient.invalidateQueries({ queryKey: ['path'] })

  const offer = useMutation({
    mutationFn: (content: string) => offerCandidate(sentenceId, content),
    onSuccess: (updated) => {
      settle(updated)
      setText('')
      refreshBranch()
    },
  })
  const withdraw = useMutation({
    mutationFn: (candidateId: number) => withdrawCandidate(sentenceId, candidateId),
    onSuccess: (updated) => {
      settle(updated)
      refreshBranch()
    },
  })
  // 표는 창이 닫히기 전에는 몇 번이고 바꿀 수 있음 → 확인창 없이 바로 (펴내기 투표와 같은 결)
  const putVote = useMutation({
    mutationFn: (candidateId: number) => voteCandidate(sentenceId, candidateId),
    onSuccess: settle,
  })
  const dropVote = useMutation({
    mutationFn: () => cancelFillVote(sentenceId),
    onSuccess: settle,
  })

  const busy =
    offer.isPending || withdraw.isPending || putVote.isPending || dropVote.isPending
  const failed = [offer.error, withdraw.error, putVote.error, dropVote.error].find(Boolean)
  // 이 창을 여는(또는 누르는) 동안 기간이 지난 모집이 결정되어 자리가 채워졌다
  // → 옛 줄은 사라졌으므로 이 창에서 할 일이 없음. 가지를 다시 받아야 새 문장이 보인다
  const vanished = isGone(fill.error) || isGone(failed)

  const data = fill.data
  const round = data?.round ?? null
  const open = round !== null && round.outcome === 'open'
  // 후보를 낼 수 있는 자리인지 — 이미 낸 사람에게는 칸을 다시 내보이지 않음 (거두고 다시 낼 수 있음)
  const canOffer = data?.fillable === true && !(open && round.my_candidate_id !== null)
  const trimmed = text.trim()
  // 글자 수는 [...text].length로 셈 (JS 기본 length는 이모지를 2로 셈)
  const length = [...trimmed].length

  return (
    <dialog
      ref={dialog}
      // 이 창은 문장 박스처럼 바깥이 통째로 링크인 곳 안에서 열릴 수 있어, 클릭이 새지 않게 막음
      onClick={(event) => {
        event.preventDefault()
        event.stopPropagation()
      }}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
      className="m-auto w-[min(30rem,92vw)] rounded-lg bg-white p-6 shadow-xl backdrop:bg-stone-900/40"
    >
      <div className="flex items-center gap-2">
        <h2 className="min-w-0 flex-1 text-lg font-semibold text-stone-800">빈자리 끼워넣기</h2>
        <button type="button" onClick={onClose} disabled={busy} className="btn btn-tag btn-sm">
          닫기
        </button>
      </div>

      {fill.isPending ? (
        <div className="mt-4 h-32 animate-pulse rounded-lg bg-stone-100" />
      ) : vanished ? (
        <div className="mt-4">
          <p className="text-sm text-stone-600">
            이 빈자리는 이제 없어요. 기간이 끝난 모집이 결정되어 자리가 채워졌거나, 그 줄이
            가려졌어요.
          </p>
          <button
            type="button"
            onClick={() => {
              refreshBranch()
              onClose()
            }}
            className="btn btn-tag btn-sm btn-primary mt-3"
          >
            이야기 다시 불러오기
          </button>
        </div>
      ) : fill.isError ? (
        <p className="mt-4 text-sm text-red-500">{fill.error.message}</p>
      ) : (
        <div className="mt-4 space-y-4">
          <p className="text-sm text-stone-600">
            이야기의 <span className="font-medium text-stone-800">{data!.depth + 1}번째 문장</span>
            이 지워져서 빈자리로 남았어요. 뒤에 이어진 문장은 그대로 있어요.
          </p>

          {!data!.fillable ? (
            // 펴낸 책에 담긴 빈자리 — 채우면 도서관의 책이 바뀜 (D-107)
            <p className="text-[13px] text-stone-500">
              이 자리는 도서관에 펴낸 책에 담겨 있어서 채울 수 없어요. 책과 이야기가 달라지지
              않도록 영영 빈자리로 남습니다.
            </p>
          ) : (
            <>
              {round === null ? (
                <p className="text-[13px] text-stone-500">
                  아직 후보가 없어요. 첫 후보를 내면 그때부터 <b>7일</b> 동안 모집이 열려요.
                </p>
              ) : open ? (
                <div>
                  <p className="text-sm font-medium text-brand-700">
                    후보를 모으고 있어요
                    <span className="ml-1.5 font-normal text-stone-500 tabular-nums">
                      {formatTimeLeft(round.closes_at)}
                    </span>
                  </p>
                  <p className="mt-1 text-[13px] text-stone-500 tabular-nums">
                    후보 {round.candidates.length}개 · 표 {round.vote_count}개
                    <span aria-hidden className="mx-1.5 text-stone-300">
                      ·
                    </span>
                    <time dateTime={round.closes_at}>{formatDate(round.closes_at)}에 닫힘</time>
                  </p>
                </div>
              ) : (
                // 끝났지만 아무것도 들어가지 않은 모집 (0표 또는 1등이 여럿)
                <p className="text-[13px] text-stone-500">
                  지난 모집은 성립하지 않아 자리가 비어 있어요
                  {round.decided_at !== null && (
                    <>
                      {' ('}
                      <time dateTime={round.decided_at}>{formatDate(round.decided_at)}</time>
                      {')'}
                    </>
                  )}
                  . 후보를 내면 다시 모집이 열려요.
                </p>
              )}

              {round !== null && round.candidates.length > 0 && (
                <ul className="divide-y divide-stone-200 border-y border-stone-200">
                  {round.candidates.map((candidate) => (
                    <li key={candidate.id} className="py-3">
                      {/* 후보를 낸 사람 이름은 서버가 보내지 않음 — 투표가 이름으로 흐르지 않게 (D-108) */}
                      <p className="font-serif text-[15px] leading-relaxed text-stone-800">
                        {candidate.content}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-stone-500">
                        <span className="tabular-nums">표 {candidate.vote_count}</span>
                        {candidate.mine && (
                          <span className="rounded-full px-2 py-0.5 ring-1 ring-stone-300">
                            내 후보
                          </span>
                        )}
                        <span className="ml-auto flex items-center gap-1.5">
                          {open && candidate.mine && (
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => withdraw.mutate(candidate.id)}
                              className="btn btn-tag btn-sm"
                            >
                              거두기
                            </button>
                          )}
                          {open && !candidate.mine && round.can_vote && (
                            <button
                              type="button"
                              aria-pressed={round.my_vote_candidate_id === candidate.id}
                              disabled={busy}
                              onClick={() =>
                                round.my_vote_candidate_id === candidate.id
                                  ? dropVote.mutate()
                                  : putVote.mutate(candidate.id)
                              }
                              className={`btn btn-tag btn-sm ${
                                round.my_vote_candidate_id === candidate.id ? 'btn-on' : ''
                              }`}
                            >
                              {round.my_vote_candidate_id === candidate.id ? '내 표' : '표 주기'}
                            </button>
                          )}
                        </span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              {/* 표를 누를 수 없는 사람에게는 눌리지 않는 버튼 대신 까닭 한 줄 (펴내기와 같은 방식) */}
              {open && !round.can_vote && (
                <p className="text-xs text-stone-500">
                  로그인하면 마음에 드는 후보에 표를 줄 수 있어요 (한 사람 한 표).
                </p>
              )}
              {open && round.can_vote && round.my_candidate_id !== null && (
                <p className="text-xs text-stone-500">
                  자기 후보에는 표를 줄 수 없어요. 다른 후보에는 줄 수 있습니다.
                </p>
              )}

              {canOffer &&
                (me && me.nickname ? (
                  <div className="rounded-lg border border-stone-300 p-4">
                    <input
                      type="text"
                      value={text}
                      onChange={(event) => setText(event.target.value)}
                      // 줄바꿈 금지 → Enter는 바로 내기 (문장 쓰기와 같은 규칙, D-61)
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' && length > 0 && length <= MAX_LENGTH && !busy) {
                          offer.mutate(trimmed)
                        }
                      }}
                      placeholder="이 자리에 들어갈 문장을 한 줄로 써 주세요"
                      className="w-full font-serif text-sentence text-stone-800 outline-none placeholder:text-stone-400"
                    />
                    <div className="mt-3 flex items-center gap-2 text-sm">
                      <span className={length > MAX_LENGTH ? 'text-red-500' : 'text-stone-400'}>
                        {[...text].length}/{MAX_LENGTH}
                      </span>
                      <button
                        type="button"
                        disabled={length === 0 || length > MAX_LENGTH || busy}
                        onClick={() => offer.mutate(trimmed)}
                        className="btn btn-tag btn-primary ml-auto"
                      >
                        {offer.isPending ? '내는 중…' : '후보 내기'}
                      </button>
                    </div>
                  </div>
                ) : (
                  <LoginNotice me={me} what="후보를 내려면" />
                ))}
            </>
          )}

          {failed && !vanished && <p className="text-sm text-red-500">{failed.message}</p>}

          {/* 무슨 일이 벌어지는지 — 되돌릴 수 없는 대목(결과 글에 남음)을 끝에 둠 */}
          {data!.fillable && (
            <div className="border-t border-stone-200 pt-3 text-xs text-stone-500">
              <p>
                기간이 끝날 때 <b>표를 가장 많이 받은 후보가 하나뿐이면</b> 그 문장이 이 자리에
                들어가요. 아무도 표를 못 받았거나 1등이 여럿이면 빈자리로 남고, 곧바로 다시 모집할
                수 있어요.
              </p>
              <p className="mt-1.5">
                뽑힌 문장은 그대로 그 작가의 문장이 됩니다. 결과는 성립하든 아니든 커뮤니티에 글로
                남고, 뽑히지 않은 후보도 내용이 그 글에 적힙니다 — 후보를 낸 사람의 이름은 적지
                않아요. 모집 중에는 내 후보를 거둘 수 있어요.
              </p>
            </div>
          )}
        </div>
      )}
    </dialog>
  )
}

// 빈자리가 사라졌다 = 자리가 채워졌거나 그 줄이 가려졌다 (둘 다 404 FILL_NOT_FOUND)
function isGone(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'FILL_NOT_FOUND'
}

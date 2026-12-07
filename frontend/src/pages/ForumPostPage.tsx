import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router'
import { deletePost, fetchComments, fetchPost } from '../api/forum.ts'
import AccountBar from '../components/AccountBar.tsx'
import AuthorLink from '../components/AuthorLink.tsx'
import CommentInput from '../components/CommentInput.tsx'
import CommentList from '../components/CommentList.tsx'
import ConfirmDialog from '../components/ConfirmDialog.tsx'
import { CaretDown, CaretUp } from '../components/icons.tsx'
import LevelBadge from '../components/LevelBadge.tsx'
import Notice from '../components/Notice.tsx'
import PinButton from '../components/PinButton.tsx'
import PostVote from '../components/PostVote.tsx'
import ReportButton from '../components/ReportButton.tsx'
import SystemBadge from '../components/SystemBadge.tsx'
import { useMe } from '../lib/useMe.ts'
import { formatDate, formatTimeAgo } from '../lib/time.ts'

// 뒤로 갈 곳 — 목록에서 온 사람은 읽던 문장으로, 아니면 이야기(스토리) 커뮤니티로 (2026-11-26)
// 글 화면은 이야기 번호만 알아서, from이 없으면 첫 문장으로 돌아가 자리를 잃는다
function backTo(post: { story_id: number } | undefined, from: string | null) {
  const sentenceId = Number(from)
  if (sentenceId > 0) return `/s/${sentenceId}?tab=forum`
  return post ? `/stories/${post.story_id}/forum` : '/'
}

// 커뮤니티 글 하나 + 댓글 (F-17·D-91)
export default function ForumPostPage() {
  const { postId } = useParams()
  const id = Number(postId)
  const validId = Number.isInteger(id) && id > 0
  const [confirming, setConfirming] = useState(false)
  const { data: me } = useMe()
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const postQuery = useQuery({
    queryKey: ['post', id],
    queryFn: ({ signal }) => fetchPost(id, signal),
    enabled: validId,
    // 삭제된 글은 다시 불러도 그대로라 재시도하지 않음
    retry: false,
  })
  const commentsQuery = useQuery({
    queryKey: ['comments', id],
    queryFn: ({ signal }) => fetchComments(id, signal),
    enabled: validId && postQuery.isSuccess,
  })
  const post = postQuery.data

  const remove = useMutation({
    mutationFn: () => deletePost(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['posts'] })
      queryClient.invalidateQueries({ queryKey: ['story', post?.story_id] })
      navigate(`/stories/${post?.story_id}/forum`, { replace: true })
    },
    onError: () => setConfirming(false),
  })

  // 닉네임은 중복이 없으므로(D-84) 이름이 같으면 내가 쓴 글
  const mine = me?.nickname != null && me.nickname === post?.author_nickname

  return (
    <main className="min-h-screen bg-paper px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-3xl">
        <div className="flex items-center justify-between gap-3">
          <Link
            to={backTo(post, searchParams.get('from'))}
            className="btn btn-nav"
          >
            커뮤니티
          </Link>
          <AccountBar />
        </div>

        {!validId || postQuery.isError ? (
          // 지워진 글이면 "삭제된 글입니다" (D-91)
          <div className="mt-6">
            <Notice message={postQuery.error?.message ?? '없는 글이에요'}>
              <Link to="/" className="underline">
                이야기 목록으로
              </Link>
            </Notice>
          </div>
        ) : postQuery.isPending ? (
          <div className="mt-6 h-64 animate-pulse rounded-lg bg-stone-200/70" />
        ) : (
          <>
            <article className="mt-4 rounded-lg bg-white p-5 shadow-paper ring-1 ring-stone-200/60 sm:p-7">
              <div className="flex gap-4">
                {post!.status === 'active' ? (
                  <PostVote post={post!} />
                ) : (
                  // 접힌 글에는 투표할 수 없음 (D-82)
                  <div className="flex w-9 shrink-0 flex-col items-center text-[13px] text-stone-300">
                    <CaretUp />
                    <span className="tabular-nums">{post!.up_count - post!.down_count}</span>
                    <CaretDown />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  <h1 className="font-serif text-xl font-semibold tracking-tight text-stone-900 sm:text-2xl">
                    {post!.pin_slot && (
                      <span className="mr-2 rounded-sm bg-brand-50 px-1.5 py-0.5 align-middle text-xs font-bold text-brand-700">
                        고정
                      </span>
                    )}
                    {post!.title ?? '신고 처리된 글입니다.'}
                  </h1>
                  <p className="mt-2 flex flex-wrap items-center gap-1.5 text-[13px] text-stone-500">
                    {post!.author_nickname && (
                      <>
                        <AuthorLink
                          nickname={post!.author_nickname}
                          withdrawn={post!.author_withdrawn}
                          system={post!.author_system}
                          className="font-medium text-stone-600"
                        />
                        {/* 단계 배지는 커뮤니티에만 — 이야기 문장 옆에는 붙이지 않음 (6-8) */}
                        {/* 관리자 봇에게는 단계가 없으므로 그 자리에 "운영" 딱지 (D-108) */}
                        {post!.author_system ? (
                          <SystemBadge />
                        ) : (
                          <LevelBadge
                            name={post!.author_level_name}
                            label={post!.author_level_label}
                          />
                        )}
                        <span aria-hidden className="text-stone-300">
                          ·
                        </span>
                      </>
                    )}
                    <time dateTime={post!.created_at} title={formatDate(post!.created_at)}>
                      {formatTimeAgo(post!.created_at)}
                    </time>
                  </p>
                </div>
              </div>

              {post!.quoted_sentence && (
                // 인용한 문장을 누르면 그 문장으로 이동 (D-42)
                <Link
                  to={`/s/${post!.quoted_sentence.id}`}
                  className="mt-5 block border-l-2 border-brand-600 bg-brand-50/60 py-2 pl-4 font-serif text-sentence text-stone-700 hover:bg-brand-50"
                >
                  “{post!.quoted_sentence.content}”
                </Link>
              )}

              {/* 접힌 글은 제목 줄에 "신고 처리된 글입니다."가 이미 있어 본문은 비움 (D-69) */}
              {post!.body && (
                <p className="mt-5 font-serif text-sentence whitespace-pre-wrap text-stone-800">
                  {post!.body}
                </p>
              )}

              <div className="mt-6 flex flex-wrap items-center gap-2 border-t border-stone-200 pt-4">
                <PinButton post={post!} />
                {/* 신고 — 내 글에는 버튼이 보이지 않음 (D-93) */}
                {post!.status === 'active' && (
                  <ReportButton
                    kind="post"
                    id={post!.id}
                    reported={post!.reported_by_me}
                    authorNickname={post!.author_nickname}
                  />
                )}
                {mine && (
                  <button
                    type="button"
                    onClick={() => setConfirming(true)}
                    className="btn btn-tag text-down-600 hover:text-down-600"
                  >
                    글 삭제
                  </button>
                )}
                {remove.isError && (
                  <span className="text-sm text-red-500">{remove.error.message}</span>
                )}
              </div>
            </article>

            <section className="mt-6 rounded-lg bg-white p-5 shadow-paper ring-1 ring-stone-200/60 sm:p-7">
              <h2 className="text-sm font-semibold text-stone-600">
                댓글 <span className="tabular-nums">{post!.comment_count}</span>
              </h2>

              {/* 접힌 글에는 댓글·답글을 쓸 수 없음 (서버도 막음) */}
              {post!.status === 'active' ? (
                <CommentInput postId={id} />
              ) : (
                <p className="mt-3 rounded-lg bg-stone-100 p-3 text-[15px] text-stone-500">
                  신고 처리된 글에는 댓글을 쓸 수 없어요.
                </p>
              )}

              <div className="mt-2">
                {commentsQuery.isPending ? (
                  <div className="h-24 animate-pulse rounded-lg bg-stone-100" />
                ) : commentsQuery.isError ? (
                  <Notice message={commentsQuery.error.message} />
                ) : (
                  <CommentList
                    postId={id}
                    items={commentsQuery.data.items}
                    canReply={post!.status === 'active'}
                  />
                )}
              </div>
            </section>

            <ConfirmDialog
              open={confirming}
              title="이 글을 지울까요?"
              confirmLabel="네"
              cancelLabel="아니요"
              busyLabel="지우는 중…"
              busy={remove.isPending}
              onConfirm={() => remove.mutate()}
              onCancel={() => setConfirming(false)}
            >
              <p className="text-stone-600">
                글과 댓글이 함께 사라지고 되돌릴 수 없어요.
              </p>
            </ConfirmDialog>
          </>
        )}
      </div>
    </main>
  )
}

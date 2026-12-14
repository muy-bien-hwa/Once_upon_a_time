import type { NotificationGroup, NotificationKind } from '../api/notifications.ts'

// 알림 문구 한 벌 (6-10) — 목록과 설정 창이 같은 말을 쓰도록 여기 모아 둠

// 갈래 이름 — 목록의 거르개 버튼과 설정 창의 작은 제목에 같이 씀
// sentence 갈래에는 '이어쓰기'와 '갈래 끝맺기'(D-105)가 함께 들어감 → 둘을 다 덮는 이름으로 바꿈
// '이야기'는 쓰지 않음: D-106에서 작품 전체를 가리키는 말이 되었고 읽기 화면의 탭 이름이기도 해서,
// 여기서 또 쓰면 같은 말이 세 가지를 뜻하게 됨. 두 알림 모두 '내 문장'에 생긴 일이라 '문장'으로
export const GROUP_LABELS: Record<NotificationGroup, string> = {
  sentence: '문장',
  up: '추천',
  forum: '소통 공간',
  report: '신고',
  level: '단계',
}

// 거르개 버튼에 늘어놓는 순서 (서버가 설정을 보내는 순서와 같음)
export const GROUP_ORDER: NotificationGroup[] = ['sentence', 'up', 'forum', 'report', 'level']

// 목록의 한 줄 문구. actor가 true면 앞에 작가 이름이 붙고 text가 그 뒤에 이어짐
// (단계 오름·신고 처리에는 누가 없으므로 text 한 줄이 문장 전체)
export const LINES: Record<NotificationKind, { actor: boolean; text: string }> = {
  sentence_continued: { actor: true, text: '님이 내 문장에 이어 썼어요' },
  branch_ended: { actor: true, text: '님이 내 문장이 담긴 갈래를 끝맺었어요' },
  book_vote_opened: { actor: true, text: '님이 내 문장이 담긴 갈래를 도서관에 올리자고 했어요' },
  book_published: { actor: false, text: '내 문장이 담긴 갈래가 도서관의 책이 되었어요' },
  // 끼워넣기 둘은 사람 이름을 붙이지 않음 (D-108)
  // - 열림: 여는 버튼이 없어 "열었다 = 첫 후보를 냈다" → 이름을 적으면 후보가 드러남
  // - 결과: 아무도 누르지 않았음, 기간이 끝나서 결정된 것 (book_published와 같은 결)
  fill_opened: { actor: false, text: '빈자리에 끼워넣을 문장을 모으고 있어요' },
  fill_decided: { actor: false, text: '빈자리 끼워넣기 결과가 나왔어요' },
  sentence_up: { actor: true, text: '님이 내 문장을 추천했어요' },
  post_up: { actor: true, text: '님이 내 글을 추천했어요' },
  post_comment: { actor: true, text: '님이 내 글에 댓글을 달았어요' },
  comment_reply: { actor: true, text: '님이 내 댓글에 답글을 달았어요' },
  manager_appointed: { actor: true, text: '님이 나를 이야기 관리자로 지정했어요' },
  content_folded: { actor: false, text: '신고 처리로 내 글이 가려졌어요' },
  // 책은 여럿의 것이라 그 가지에 문장을 쓴 작가 모두에게 감 (누가 가렸는지는 안 담음)
  book_hidden: { actor: false, text: '내 문장이 담긴 책이 가려졌어요' },
  // 누가 걸었는지는 담지 않음 (신고 처리와 같음) / 까닭은 마이페이지 띠에 있음
  account_suspended: { actor: false, text: '이용이 제한되었어요 — 까닭을 확인해 주세요' },
  level_up: { actor: false, text: '단계가 올랐어요' },
}

// 설정 창의 스위치 이름 — "언제 알려 줄까" 하는 말로 적음 (kind 글자를 그대로 보여 주지 않음)
export const SETTING_LABELS: Record<NotificationKind, string> = {
  sentence_continued: '내 문장에 누가 이어 썼을 때',
  branch_ended: '내 문장이 담긴 갈래를 누가 끝맺었을 때',
  book_vote_opened: '내 문장이 담긴 갈래를 도서관에 올리자는 투표가 열렸을 때',
  book_published: '내 문장이 담긴 갈래가 도서관의 책이 되었을 때',
  fill_opened: '내가 지운 자리나 내 문장 앞 빈자리에 끼워넣기 모집이 열렸을 때',
  fill_decided: '끼워넣기 모집이 끝나 결과가 나왔을 때',
  sentence_up: '내 문장이 추천받았을 때',
  post_up: '내 글이 추천받았을 때',
  post_comment: '내 글에 댓글이 달렸을 때',
  comment_reply: '내 댓글에 답글이 달렸을 때',
  manager_appointed: '이야기 관리자로 지정됐을 때',
  content_folded: '신고 처리로 내 글이 가려졌을 때',
  book_hidden: '내 문장이 담긴 책이 가려졌을 때',
  account_suspended: '이용이 제한되었을 때',
  level_up: '단계가 올랐을 때',
}

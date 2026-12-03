const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

// 한국 시간 기준 "2026.09.21"
const dateFormat = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

// 서버 시간(UTC) → 7일 안이면 "3일 전", 그 뒤로는 날짜 (D-71)
// export = 다른 파일에서 가져다 쓸 수 있게 함
// function ... : string = string 으로 return
export function formatTimeAgo(iso: string, now: Date = new Date()): string {
  const diff = now.getTime() - new Date(iso).getTime()

  if (diff < MINUTE) return '방금 전'
  if (diff < HOUR) return `${Math.floor(diff / MINUTE)}분 전`
  if (diff < DAY) return `${Math.floor(diff / HOUR)}시간 전`
  if (diff < 7 * DAY) return `${Math.floor(diff / DAY)}일 전`
  return formatDate(iso)
}

// 앞으로 남은 시간 — 펴내기 투표가 닫히기까지 (D-107)
// 지난 시각을 받아도 "곧 닫혀요"라고만 함: 창이 지난 투표는 누군가 읽는 순간 결정되므로
// 아직 목록에 남아 있는 것이고, 음수 시간을 보여 주면 거짓말이 됨
export function formatTimeLeft(iso: string, now: Date = new Date()): string {
  const diff = new Date(iso).getTime() - now.getTime()

  if (diff <= 0) return '곧 닫혀요'
  if (diff < HOUR) return `${Math.max(1, Math.floor(diff / MINUTE))}분 남음`
  if (diff < DAY) return `${Math.floor(diff / HOUR)}시간 남음`
  return `${Math.floor(diff / DAY)}일 남음`
}

// 가입한 날이 1일째 (마이페이지 "238일째")
export function daysSince(iso: string, now: Date = new Date()): number {
  return Math.floor((now.getTime() - new Date(iso).getTime()) / DAY) + 1
}

export function formatDate(iso: string): string {
  const parts = dateFormat.formatToParts(new Date(iso))
  const get = (type: string) => parts.find((part) => part.type === type)?.value
  return `${get('year')}.${get('month')}.${get('day')}`
}

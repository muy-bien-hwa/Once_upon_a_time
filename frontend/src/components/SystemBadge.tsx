// 관리자 봇이 쓴 글이라는 딱지 (D-108)
// - 단계 배지가 들어갈 자리에 그 대신 붙음: 봇은 0점이라 단계 배지가 아예 안 나오고,
//   그 자리가 비면 사람이 쓴 글과 구분되지 않는다
// - 닉네임 글자로는 가릴 수 없음 — "관리자봇"이라는 이름은 사람도 쓸 수 있으므로
//   서버가 보내는 author_system으로만 판단한다
export default function SystemBadge({ className = '' }: { className?: string }) {
  const full = '서비스가 기록으로 남긴 글이에요 (사람이 쓴 글이 아닙니다)'

  return (
    <span
      title={full}
      aria-label={full}
      className={`inline-block rounded-sm bg-brand-50 px-1.5 py-0.5 align-middle text-[11px] font-bold text-brand-700 ${className}`}
    >
      운영
    </span>
  )
}

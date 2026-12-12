// 운영자가 조치와 함께 적는 사유 칸 (D-19)
//
// 네 군데가 같은 칸을 쓴다 — 글 가리기·숨기기 · 책 가리기(운영 화면과 책 화면) · 이용 제한.
// 한곳에 모아 둔 까닭: 적은 글이 **그대로 통지되는** 칸이라, 길이 제한과 "비울 수 없음"이
// 한 군데에서만 어긋나도 약관(제20조의2 ⑩ · 제26조 ⑩)과 틀어진다
//
// 비울 수 없다는 것은 여기서 막지 않는다 — 누르는 버튼 쪽에서 `confirmDisabled`로 막고,
// 서버도 빈 사유를 거부한다 (띄어쓰기만 적은 것도 안 됨)

// 사유는 500자까지 (신고 설명과 같은 길이)
export const REASON_MAX = 500

export default function ReasonBox({
  value,
  onChange,
  who,
  placeholder,
}: {
  value: string
  onChange: (value: string) => void
  // 누구에게 보이는 글인지 — "본인" · "○○님" · "이 책에 문장을 쓴 작가들"
  who: string
  placeholder: string
}) {
  return (
    <label className="mt-3 block text-left">
      <span className="text-[13px] text-stone-600">
        사유 ({who}에게 그대로 보입니다 · 비울 수 없음)
      </span>
      <textarea
        value={value}
        onChange={(event) => onChange(event.target.value)}
        maxLength={REASON_MAX}
        rows={3}
        placeholder={placeholder}
        className="mt-1 w-full rounded-lg border border-stone-300 p-2 text-sm text-stone-800 outline-none focus:border-brand-600"
      />
    </label>
  )
}

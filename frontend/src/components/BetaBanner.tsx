import { CONTACT } from '../content/legal.ts'

// 모든 화면 맨 위 띠 — 베타 동안만 (2026-12-17 PM 지시)
//
// 흐르는 띠(sticky)로 두지 않는다: 휴대폰에서 세로 공간을 내내 잡아먹고,
// 도서관 문(LibraryDoor)처럼 화면에 붙어 있는 것과 겹칠 자리를 만든다.
// 맨 위에 한 번 보이고 스크롤과 함께 올라가면 된다.
//
// 주소는 Footer와 **같은 곳**(legal.ts의 CONTACT)에서 가져온다 → 바뀌면 한 군데만 고치면 됨
export default function BetaBanner() {
  return (
    <div className="bg-brand-700 px-4 py-2 text-center text-sm text-white">
      {/* 흰 글자 / brand-700(#185530) = 8.8:1 — WCAG AAA(7:1)를 넘김 */}
      <p className="mx-auto max-w-4xl leading-relaxed">
        베타 테스트 중입니다. 버그 및 건의사항은{' '}
        {/* 주소는 통째로 한 줄에 — 휴대폰에서 "relaystory.help@ / gmail.com"으로 잘리면
            눈으로 옮겨 적기 어렵고, 메일 주소가 두 개처럼 보인다 */}
        <a
          href={`mailto:${CONTACT}`}
          className="font-medium whitespace-nowrap underline underline-offset-2"
        >
          {CONTACT}
        </a>
        {/* 줄 앞뒤 공백은 JSX가 지우므로 "…com으로"처럼 조사가 주소에 바로 붙는다
            (위의 {' '}는 그래서 일부러 넣은 것 — 여기서는 붙여야 맞다) */}
        으로 보내주세요. 감사합니다!
      </p>
    </div>
  )
}

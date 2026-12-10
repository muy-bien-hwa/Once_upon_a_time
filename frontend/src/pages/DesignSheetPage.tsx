import type { ReactNode } from 'react'
import { Link } from 'react-router'

// 디자인 체계 한 장 보기 (/design) — DESIGN.md에 적은 것을 **실제로 그려 보는** 화면
//
// 왜 그림이 아니라 진짜 화면인가: 여기서 쓰는 색·글꼴·버튼은 모두 앱이 쓰는 그 토큰과 그 클래스다.
// 그림으로 그려 두면 코드가 바뀌어도 그림은 그대로라 금방 거짓말이 된다.
// 색 대비는 **그릴 때 계산**한다 → 색을 한 번 고치면 이 표의 합격/불합격도 저절로 따라간다.

// ── 색 대비 재기 (WCAG 2.1 상대 휘도) ──
function luminance(hex: string): number {
  const value = hex.replace('#', '')
  const channels = [0, 2, 4].map((at) => parseInt(value.slice(at, at + 2), 16) / 255)
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

function contrast(front: string, back: string): number {
  const [a, b] = [luminance(front), luminance(back)]
  const [light, dark] = a > b ? [a, b] : [b, a]
  return (light + 0.05) / (dark + 0.05)
}

// 반투명 글자가 바탕 위에 포개져 **실제로 보이는 색**. /75 /90 같은 투명도는
// 대비를 깎으므로 토큰 값 그대로 재면 거짓말이 된다
function over(front: string, back: string, alpha: number): string {
  const part = (hex: string, at: number) => parseInt(hex.replace('#', '').slice(at, at + 2), 16)
  const mixed = [0, 2, 4].map((at) =>
    Math.round(part(front, at) * alpha + part(back, at) * (1 - alpha)),
  )
  return '#' + mixed.map((v) => v.toString(16).padStart(2, '0')).join('')
}

const PAPER = '#f4f4f4'
const CARD = '#ffffff'
const TOGGLE = '#e7e5e4'
// 윗머리 얼룩이 가장 진한 자리 (바탕 + --paper-wash 0.10 + --paper-wash-edge 0.06이 겹치는 오른쪽 위).
// 이 체계는 **글자가 실제로 올라가는 바탕**에서 재므로, 얼룩도 재는 바탕 한 칸이다
const WASH = '#efebdf'
const LIBRARY = '#2b1f18'
const LIBRARY_INK = '#f1e6d4'
// 천장 조명이 가장 세게 닿은 자리의 벽 (--library-lamp 0.26과 --library-glow 0.12가 겹친 값).
// 얼룩과 같은 까닭으로 **재는 바탕 한 칸**이다 — 도서관의 글자가 실제로 이 위에 올라간다
const LIT_WALL = '#755f45'

// 책꽂이의 책 천 6색과 제목 라벨 6색 (Bookcase.tsx의 CLOTHS·LABELS와 같은 값)
const CLOTHS = ['#6b3f3a', '#3f5345', '#474368', '#634925', '#5a3a46', '#3f4d57']
const LABELS = ['#4d2d2a', '#2d3c32', '#33304b', '#47351b', '#412a32', '#2d373f']
// 책등에서 글자가 올라가는 자리가 가장 밝아지는 경우: 둥근 면의 흰빛 3% + 천 결의 흰빛 3%
const brightest = (hex: string) => over('#ffffff', hex, 0.06)

// 책등 머리띠·돋을띠 (Bookcase.tsx와 같은 값)
const SHEET_ENDBAND = {
  backgroundImage:
    'repeating-linear-gradient(to right, rgba(255, 236, 203, 0.45) 0 2px, rgba(0, 0, 0, 0.3) 2px 4px)',
}
const SHEET_RIDGE = {
  backgroundImage:
    'linear-gradient(to bottom, rgba(255, 236, 203, 0.26), rgba(255, 255, 255, 0.05) 45%, rgba(0, 0, 0, 0.34))',
  boxShadow: '0 1px 2px rgba(0, 0, 0, 0.4)',
}

// 재는 바탕 한 칸
type On = { hex: string; label: string }
const ON_PAPER: On[] = [
  { hex: PAPER, label: '종이' },
  { hex: CARD, label: '흰 카드' },
  { hex: TOGGLE, label: '토글 바탕' },
  { hex: WASH, label: '얼룩 위' },
]

// text: true = **글자로 쓰는 색**. 배경으로만 쓰는 색에 대비를 적으면 거짓말이 된다
// onlyOn: 이 색이 **그 바탕에만** 올라가는 경우. 안 올라가는 바탕에 대비를 적으면 거짓 경고가 된다
type Swatch = { name: string; hex: string; role: string; text?: boolean; onlyOn?: string[] }

const SURFACES: Swatch[] = [
  { name: 'off-white 종이', hex: PAPER, role: '모든 화면의 바탕' },
  { name: '흰 종이', hex: CARD, role: '카드·패널' },
  { name: '버튼 종이', hex: '#e5e5e5', role: '버튼 바탕 (바탕보다 한 단계 진함)' },
  { name: '선', hex: TOGGLE, role: '구분선·테두리·토글 바탕' },
  { name: '머리카락 선', hex: '#a6a09b', role: '제목 아래 얕은 구분선 (꾸밈 전용, 글자 금지)' },
]

// 흐린 글자는 **한 단계뿐**이다 (D-106). 바탕이 밝은 종이라 4.5:1을 지키면서
// 더 흐린 회색을 하나 더 둘 자리가 없다 → 더 낮추고 싶으면 색이 아니라 크기·굵기로
const INKS: Swatch[] = [
  { name: '먹', hex: '#292524', role: '본문 글자', text: true },
  { name: '묽은 먹', hex: '#57534e', role: '덜 중요한 본문', text: true },
  { name: '흐린 회색', hex: '#6d6560', role: '보조 설명·수치·맨 아래 링크·안내문', text: true },
]

const ACCENTS: Swatch[] = [
  { name: '깊은 초록', hex: '#1f6b3a', role: '누르는 것·지금 위치·기록', text: true },
  { name: '더 깊은 초록', hex: '#185530', role: '호버·초록 글자', text: true },
  { name: '옅은 초록 물', hex: '#edf3ef', role: '지금 읽는 문장 바탕 (배경 전용)' },
  { name: '벽돌 빨강', hex: '#b4453c', role: '비추천·삭제·위험', text: true },
  // 등수는 흰 카드(뜨거운 게시판·작가 목록) 안에서만 나온다 → 흰 카드에서만 잰다
  { name: '금', hex: '#8d6814', role: 'Hot 1위 숫자 (흰 카드 안)', text: true, onlyOn: [CARD] },
  { name: '은', hex: '#6a6f76', role: 'Hot 2위 숫자 (흰 카드 안)', text: true, onlyOn: [CARD] },
  { name: '동', hex: '#96643a', role: 'Hot 3위 숫자 (흰 카드 안)', text: true, onlyOn: [CARD] },
]

const LIBRARY_COLORS: Swatch[] = [
  { name: '어두운 방', hex: LIBRARY, role: '도서관 바탕 (배경 전용)' },
  { name: '벽', hex: '#3a2a20', role: '오른쪽 문·틀 (배경 전용)' },
  { name: '뒤판', hex: '#1d140f', role: '책꽂이 속 (배경 전용)' },
  { name: '도서관 먹', hex: '#f1e6d4', role: '어두운 방의 글자 — 여기서는 이 한 가지뿐', text: true },
  { name: '널빤지 윗면', hex: '#a37a54', role: '조명을 정면으로 받는 면 (배경 전용)' },
  { name: '널빤지', hex: '#6d4a32', role: '책꽂이 앞면 (배경 전용)' },
  { name: '널빤지 위쪽 선', hex: '#8d6344', role: '윗면과 앞면 사이 (배경 전용)' },
  { name: '널빤지 아랫면', hex: '#432d1f', role: '널빤지 아래 그늘 (배경 전용)' },
]

const RULES = [
  ['The One Green Rule', '색을 가진 것은 초록 하나뿐. 빨강은 경고, 금·은·동은 랭킹 전용'],
  ['The Faded Paper Rule', '바탕이 off-white여야 흰 카드가 종이 두 장으로 보인다. 둘 중 하나만 바꾸면 무너짐'],
  ['The One Faded Grey Rule', '흐린 글자색은 한 단계뿐. 더 낮추려면 색이 아니라 크기·굵기로'],
  ['The Other Room Rule', '짙은 나무색은 도서관 한 화면의 것'],
  ['The Serif-Is-The-Story Rule', '명조는 사람이 쓴 문장과 작품 제목에만'],
  ['The Keep-All Rule', '한글은 단어 단위로 줄바꿈'],
  ['The Eleven-Pixel Floor', '기능 글자는 11px 아래로 안 내려감 (예외: 갈래 지도 칸의 아래 줄 9px)'],
  ['The Stacked-Not-Floating Rule', '그림자는 아래로만 얕게. 더 깊게 하려면 한 장을 더 포갬'],
  ['The No-Pill Rule', '완전히 둥근 버튼을 만들지 않음'],
]

export default function DesignSheetPage() {
  return (
    <main className="min-h-screen bg-paper px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-5xl">
        <header className="pb-10">
          <Link to="/" className="btn btn-nav">
            목록
          </Link>
          <h1 className="mt-6 font-serif text-4xl font-semibold tracking-tight text-stone-900">
            디자인 한 장 보기
          </h1>
          <p className="mt-3 text-sm text-stone-600">
            DESIGN.md에 적은 체계를 <b>실제 토큰과 실제 클래스로</b> 그린 화면이에요. 색을 고치면
            아래 숫자도 저절로 따라갑니다.
          </p>
          <p className="mt-4 inline-block bg-brand-50 px-3 py-2 font-serif text-[17px] text-brand-700">
            북극성 — “여럿이 돌려 쓴 공책”
          </p>
        </header>

        <Section
          title="색"
          note="글자 색은 실제로 올라가는 바탕마다 대비를 재서 적었어요. 본문 기준은 4.5:1 (WCAG AA)이고, 숫자는 이 화면을 그릴 때 계산합니다."
        >
          <SwatchRow label="바탕과 선" items={SURFACES} />
          <SwatchRow label="글자" items={INKS} on={ON_PAPER} />
          <SwatchRow label="포인트" items={ACCENTS} on={ON_PAPER.filter((o) => o.hex !== TOGGLE)} />
          <SwatchRow
            label="도서관 (이 화면에서만)"
            items={LIBRARY_COLORS}
            on={[
              { hex: LIBRARY, label: '어두운 방' },
              { hex: LIT_WALL, label: '빛 아래' },
            ]}
          />
          <Spines />
        </Section>

        <Section title="글꼴" note="명조는 사람이 쓴 문장에만, 나머지는 전부 고딕.">
          <div className="space-y-5 rounded-lg bg-white p-6 shadow-paper ring-1 ring-stone-200/60">
            <TypeRow name="Display · 명조 600 / 3rem">
              <span className="font-serif text-[3rem] leading-[1.1] font-semibold tracking-tight text-stone-900">
                옛날 옛적에
              </span>
            </TypeRow>
            <TypeRow name="Headline · 명조 600 / 1.5rem">
              <span className="font-serif text-2xl font-semibold tracking-tight text-stone-900">
                말하는 고양이
              </span>
            </TypeRow>
            <TypeRow name="Sentence · 명조 400 / 1.0625rem · 줄간격 1.8  ← 이 체계의 서명">
              <span className="font-serif text-sentence text-stone-800">
                옛날 옛적에 산골 마을에 말하는 고양이가 살았다.
              </span>
            </TypeRow>
            <TypeRow name="Title · 고딕 600 / 1.125rem">
              <span className="text-lg font-semibold text-stone-900">지금까지 이야기</span>
            </TypeRow>
            <TypeRow name="Body · 고딕 400 / 0.875rem">
              <span className="text-sm text-stone-700">
                다음 문장을 쓰는 첫 작가가 되어 보세요.
              </span>
            </TypeRow>
            <TypeRow name="Label · 고딕 500 / 0.8125rem">
              <span className="text-[13px] font-medium text-stone-600">작가 2명 · 4문장</span>
            </TypeRow>
          </div>
        </Section>

        <Section title="버튼" note="둥글지 않아요. 귀퉁이를 자르거나(꼬리표) 접습니다(쪽지). 눌러 보세요 — 1px 내려가고, 접힌 귀퉁이는 커집니다.">
          <div className="rounded-lg bg-white p-6 shadow-paper ring-1 ring-stone-200/60">
            <Row label="꼬리표 (.btn-tag), 기본">
              <button type="button" className="btn btn-tag btn-sm">작게</button>
              <button type="button" className="btn btn-tag">보통</button>
              <button type="button" className="btn btn-tag btn-primary">주요 동작</button>
              <button type="button" className="btn btn-tag btn-on">누른 상태</button>
              <button type="button" className="btn btn-tag btn-down">비추천</button>
              <button type="button" className="btn btn-tag btn-danger">삭제</button>
              <button type="button" className="btn btn-tag btn-ink">거르개</button>
              <button type="button" className="btn btn-tag" disabled>못 누름</button>
            </Row>
            <Row label="접힌 쪽지 (.btn-fold), 새로 시작하는 동작">
              <button type="button" className="btn btn-fold btn-sm">작게</button>
              <button type="button" className="btn btn-fold">글쓰기</button>
              <button type="button" className="btn btn-fold btn-lg btn-primary">새 이야기</button>
            </Row>
            <Row label="화살표 (.btn-nav), 돌아가는 길">
              <button type="button" className="btn btn-nav">목록</button>
            </Row>
            <Row label="조용한 버튼 (.btn-quiet), 아직 안 누른 추천">
              <button type="button" className="btn btn-quiet btn-vote">▲ 12</button>
              <button type="button" className="btn btn-quiet btn-vote">▼ 0</button>
            </Row>
          </div>
        </Section>

        <Section title="깊이" note="종이가 종이 위에 포개진 것. 떠 있지 않아요.">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-lg bg-white p-5 shadow-paper ring-1 ring-stone-200/60">
              <p className="text-sm font-semibold text-stone-800">놓임</p>
              <p className="mt-1 text-[13px] text-stone-600">카드의 쉬는 상태</p>
            </div>
            <div className="rounded-lg bg-white p-5 shadow-paper-lift ring-1 ring-stone-200/60">
              <p className="text-sm font-semibold text-stone-800">들림</p>
              <p className="mt-1 text-[13px] text-stone-600">생쥐를 올렸을 때</p>
            </div>
            <div className="rounded-lg bg-white p-5 ring-1 ring-stone-200/60">
              <p className="text-sm font-semibold text-stone-800">그림자 없음</p>
              <p className="mt-1 text-[13px] text-stone-600">선만으로 구분</p>
            </div>
          </div>
        </Section>

        <Section title="부품" note="이야기 표지 카드 · 문장 입력칸 · 책등.">
          <div className="grid gap-4 md:grid-cols-3">
            {/* 표지 카드 — 바깥은 종이, 안쪽 테두리가 책 표지 */}
            <article className="rounded-lg bg-white p-2 shadow-paper ring-1 ring-stone-200/60">
              <div className="flex h-full flex-col items-center rounded border border-stone-200 px-5 pt-6 pb-4 text-center">
                <h3 className="font-serif text-[18.5px] font-semibold tracking-tight text-stone-900">
                  말하는 고양이
                </h3>
                <span aria-hidden className="my-3 block h-px w-7 bg-hairline" />
                <p className="font-serif text-[15.5px] leading-[1.85] text-stone-600">
                  옛날 옛적에 산골 마을에 말하는 고양이가 살았다.
                </p>
                <p className="mt-3 text-[13px] text-stone-500">작가 2명 · 최장 4문장</p>
              </div>
            </article>

            {/* 문장 입력칸 — 테두리 없이 명조로, 종이에 바로 쓰는 느낌 */}
            <div className="rounded-lg border border-stone-300 bg-white p-4">
              <p className="font-serif text-sentence text-stone-400">
                다음 문장을 한 줄로 써 주세요
              </p>
              <div className="mt-3 flex items-center gap-2 text-sm">
                <span className="text-stone-400">0/100</span>
                <button type="button" className="btn btn-tag ml-auto">취소</button>
                <button type="button" className="btn btn-tag btn-primary">등록</button>
              </div>
            </div>

            {/* 책등 — 도서관에서만. 어두운 방을 작게 재현 (머리띠·돋을띠·제목 라벨) */}
            <div className="flex items-end justify-center rounded-lg bg-library p-3 ring-1 ring-shelf-dark">
              <div
                className="flex h-[13rem] w-[3.2rem] flex-col items-stretch gap-px overflow-hidden rounded-t-[3px] rounded-b-[2px] text-library-ink shadow-[2px_0_5px_-1px_rgba(0,0,0,0.5)]"
                style={{
                  backgroundColor: '#3f5345',
                  backgroundImage: [
                    'linear-gradient(to bottom, rgba(255,236,203,0.16), rgba(255,236,203,0) 16%)',
                    'linear-gradient(to right, rgba(255,255,255,0.2), rgba(255,255,255,0.03) 22%, rgba(0,0,0,0.1) 78%, rgba(0,0,0,0.3))',
                    'repeating-linear-gradient(to right, rgba(0,0,0,0.055) 0 1px, rgba(255,255,255,0.03) 1px 3px)',
                  ].join(','),
                }}
              >
                <span aria-hidden className="h-[3px] shrink-0" style={SHEET_ENDBAND} />
                <span aria-hidden className="h-[5px] shrink-0" style={SHEET_RIDGE} />
                <span
                  className="mx-[3px] flex min-h-0 flex-1 items-center justify-center rounded-[2px] px-[2px] py-px"
                  style={{
                    backgroundColor: '#2d3c32',
                    boxShadow: 'inset 0 0 0 1px rgba(255, 236, 203, 0.28)',
                  }}
                >
                  <span className="max-h-full truncate font-serif text-[13.5px] font-medium [text-orientation:upright] [writing-mode:vertical-rl]">
                    펴내기 한 바퀴
                  </span>
                </span>
                <span aria-hidden className="h-[5px] shrink-0" style={SHEET_RIDGE} />
                <span className="flex max-h-[6.5rem] justify-center overflow-hidden">
                  <span className="max-h-full truncate text-[11px] [text-orientation:upright] [writing-mode:vertical-rl]">
                    개발자 외 1명
                  </span>
                </span>
                <span aria-hidden className="h-[3px] shrink-0" style={SHEET_ENDBAND} />
              </div>
            </div>
          </div>
        </Section>

        <Section title="이름 붙인 규칙" note="앞으로 어떤 명령이 와도 이 여덟 줄을 깨지 않습니다.">
          <ul className="divide-y divide-stone-200 rounded-lg bg-white px-6 shadow-paper ring-1 ring-stone-200/60">
            {RULES.map(([name, body]) => (
              <li key={name} className="py-3.5">
                <p className="text-sm font-semibold text-stone-800">{name}</p>
                <p className="mt-0.5 text-[13px] text-stone-600">{body}</p>
              </li>
            ))}
          </ul>
        </Section>
      </div>
    </main>
  )
}

function Section({
  title,
  note,
  children,
}: {
  title: string
  note: string
  children: ReactNode
}) {
  return (
    <section className="border-t border-stone-300/80 py-10">
      <h2 className="font-serif text-2xl font-semibold tracking-tight text-stone-900">{title}</h2>
      <p className="mt-1.5 mb-5 text-[13px] text-stone-600">{note}</p>
      {children}
    </section>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="border-t border-stone-100 py-4 first:border-0 first:pt-0">
      <p className="mb-3 text-[13px] text-stone-600">{label}</p>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  )
}

function TypeRow({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="border-t border-stone-100 pt-5 first:border-0 first:pt-0">
      <p className="mb-2 text-[12px] text-stone-500">{name}</p>
      {children}
    </div>
  )
}

function SwatchRow({
  label,
  items,
  on,
}: {
  label: string
  items: Swatch[]
  // 이 색들을 어느 바탕에서 재는지. 비워 두면 대비를 안 적는다 (배경 전용 묶음)
  on?: On[]
}) {
  return (
    <div className="mb-6">
      <p className="mb-2 text-[13px] font-medium text-stone-600">{label}</p>
      <ul className="overflow-hidden rounded-lg bg-white shadow-paper ring-1 ring-stone-200/60">
        {items.map((item) => (
          <li
            key={item.hex + item.name}
            className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-stone-100 px-4 py-3 first:border-0"
          >
            <span
              aria-hidden
              className="h-7 w-7 shrink-0 rounded ring-1 ring-stone-900/10"
              style={{ backgroundColor: item.hex }}
            />
            <span className="w-32 shrink-0 text-sm font-medium text-stone-800">{item.name}</span>
            <code className="w-20 shrink-0 text-[12px] text-stone-500 tabular-nums">
              {item.hex}
            </code>
            <span className="min-w-0 flex-1 text-[13px] text-stone-600">{item.role}</span>
            {on && item.text && (
              <span className="flex shrink-0 flex-wrap gap-1.5">
                {on
                  .filter((back) => !item.onlyOn || item.onlyOn.includes(back.hex))
                  .map((back) => (
                  <Ratio key={back.hex} value={contrast(item.hex, back.hex)} on={back.label} />
                ))}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

// 책등 — 가장 까다로운 자리. 바탕이 책마다 다른 천 색인 데다 둥근 면·천 결의 흰빛이 얹히므로,
// 토큰 값만 보면 통과처럼 보인다. **가장 밝아지는 자리**에서 재야 맞다
//
// 전에는 제목을 도서관 먹 90%, 작가를 75%로 흐리게 썼는데 그 흰빛까지 포개면 4.3:1까지 내려갔다
// (2026-12-10). 지금은 제목을 어두운 라벨 위에 올리고 **둘 다 먹 한 가지**로 쓴다 — 덜 중요하다는
// 말은 크기로 한다 (The Dim-By-Size Rule)
function Spines() {
  return (
    <div className="mb-6">
      <p className="mb-2 text-[13px] font-medium text-stone-600">
        책등 (천 6색 + 제목 라벨. 흰빛까지 포갠 가장 밝은 자리에서 잼)
      </p>
      <ul className="overflow-hidden rounded-lg bg-white shadow-paper ring-1 ring-stone-200/60">
        {CLOTHS.map((cloth, at) => (
          <li
            key={cloth}
            className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t border-stone-100 px-4 py-3 first:border-0"
          >
            <span
              className="flex h-14 w-24 shrink-0 flex-col items-center justify-center gap-1 rounded-t-[3px] px-2"
              style={{
                backgroundColor: cloth,
                backgroundImage:
                  'linear-gradient(to right, rgba(255,255,255,0.2), rgba(255,255,255,0.03) 22%, rgba(0,0,0,0.1) 78%, rgba(0,0,0,0.3))',
              }}
            >
              <span
                className="rounded-[2px] px-2 font-serif text-[13.5px] font-medium text-library-ink"
                style={{
                  backgroundColor: LABELS[at],
                  boxShadow: 'inset 0 0 0 1px rgba(255, 236, 203, 0.28)',
                }}
              >
                제목
              </span>
              <span className="text-[11px] text-library-ink">작가 2명</span>
            </span>
            <code className="w-20 shrink-0 text-[12px] text-stone-500 tabular-nums">{cloth}</code>
            <span className="min-w-0 flex-1 text-[13px] text-stone-600">
              제목 = 먹 / 라벨 <code className="tabular-nums">{LABELS[at]}</code> · 작가 = 먹 / 천
            </span>
            <span className="flex shrink-0 gap-1.5">
              <Ratio value={contrast(LIBRARY_INK, brightest(LABELS[at]))} on="제목" />
              <Ratio value={contrast(LIBRARY_INK, brightest(cloth))} on="작가" />
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

// 대비 한 칸 — 4.5:1을 넘으면 통과, 3:1 위면 큰 글자만 통과, 그 아래는 미달
function Ratio({ value, on }: { value: number; on: string }) {
  const pass = value >= 4.5
  const large = !pass && value >= 3
  // 신호등 노랑·빨강은 **이 점검 화면 전용**이다. 제품 화면에서 쓰는 빨강은
  // 벽돌 빨강(text-down-600) 하나뿐 — The One Green Rule
  const tone = pass
    ? 'bg-brand-50 text-brand-700'
    : large
      ? 'bg-amber-50 text-amber-700'
      : 'bg-red-50 text-red-700'

  return (
    <span
      title={`${on} 위에서 ${value.toFixed(1)}:1, ${pass ? '통과' : large ? '큰 글자만 통과' : '기준 미달'}`}
      className={`rounded px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${tone}`}
    >
      {on} {value.toFixed(1)}
    </span>
  )
}

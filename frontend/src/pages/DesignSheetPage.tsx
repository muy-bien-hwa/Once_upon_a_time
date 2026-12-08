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

const PAPER = '#f7f4ee'
const CARD = '#ffffff'
const LIBRARY = '#2b1f18'

// text: true = **글자로 쓰는 색**. 배경으로만 쓰는 색에 대비를 적으면 거짓말이 된다
type Swatch = { name: string; hex: string; role: string; text?: boolean }

const SURFACES: Swatch[] = [
  { name: '바랜 종이', hex: PAPER, role: '모든 화면의 바탕' },
  { name: '흰 종이', hex: CARD, role: '카드·패널' },
  { name: '버튼 종이', hex: '#ebe5d8', role: '버튼 바탕 (바탕보다 한 단계 진함)' },
  { name: '선', hex: '#e7e5e4', role: '구분선·테두리' },
]

const INKS: Swatch[] = [
  { name: '먹', hex: '#292524', role: '본문 글자', text: true },
  { name: '묽은 먹', hex: '#57534e', role: '덜 중요한 본문', text: true },
  { name: '연한 회색', hex: '#79716b', role: '보조 설명·수치', text: true },
  { name: '아주 연한 회색', hex: '#a6a09b', role: '여백 글자·맨 아래 링크', text: true },
]

const ACCENTS: Swatch[] = [
  { name: '숲 초록', hex: '#2f7d5a', role: '누르는 것·지금 위치·기록', text: true },
  { name: '깊은 숲 초록', hex: '#256448', role: '호버·초록 글자', text: true },
  { name: '옅은 초록 물', hex: '#eef6f1', role: '지금 읽는 문장 바탕 (배경 전용)' },
  { name: '벽돌 빨강', hex: '#b4453c', role: '비추천·삭제·위험', text: true },
  { name: '금', hex: '#a97d18', role: 'Hot 1위 숫자', text: true },
  { name: '은', hex: '#767c83', role: 'Hot 2위 숫자', text: true },
  { name: '동', hex: '#96643a', role: 'Hot 3위 숫자', text: true },
]

const LIBRARY_COLORS: Swatch[] = [
  { name: '어두운 방', hex: LIBRARY, role: '도서관 바탕 (배경 전용)' },
  { name: '벽', hex: '#3a2a20', role: '오른쪽 문·틀 (배경 전용)' },
  { name: '도서관 먹', hex: '#f1e6d4', role: '어두운 나무 위 본문', text: true },
  { name: '도서관 흐린 먹', hex: '#c3ad92', role: '어두운 나무 위 보조', text: true },
  { name: '널빤지', hex: '#6d4a32', role: '책꽂이 면 (배경 전용)' },
  { name: '널빤지 윗면', hex: '#8d6344', role: '널빤지 위쪽 밝은 선 (배경 전용)' },
  { name: '널빤지 아랫면', hex: '#432d1f', role: '널빤지 아래 그늘 (배경 전용)' },
]

const RULES = [
  ['The One Green Rule', '색을 가진 것은 초록 하나뿐. 빨강은 경고, 금·은·동은 랭킹 전용'],
  ['The Faded Paper Rule', '바탕이 미색이어야 흰 카드가 종이 두 장으로 보인다. 둘 중 하나만 바꾸면 무너짐'],
  ['The Other Room Rule', '짙은 나무색은 도서관 한 화면의 것'],
  ['The Serif-Is-The-Story Rule', '명조는 사람이 쓴 문장과 작품 제목에만'],
  ['The Keep-All Rule', '한글은 단어 단위로 줄바꿈'],
  ['The Eleven-Pixel Floor', '기능 글자는 11px 아래로 안 내려감'],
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

        <Section title="색" note="글자 색은 종이 바탕·흰 카드 위에서 잰 대비를 함께 적었어요. 본문 기준은 4.5:1입니다.">
          <SwatchRow label="바탕과 선" items={SURFACES} />
          <SwatchRow label="글자" items={INKS} showContrast />
          <SwatchRow label="포인트" items={ACCENTS} showContrast />
          <SwatchRow label="도서관 (이 화면에서만)" items={LIBRARY_COLORS} against={LIBRARY} />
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
            <Row label="꼬리표 (.btn-tag) — 기본">
              <button type="button" className="btn btn-tag btn-sm">작게</button>
              <button type="button" className="btn btn-tag">보통</button>
              <button type="button" className="btn btn-tag btn-primary">주요 동작</button>
              <button type="button" className="btn btn-tag btn-on">누른 상태</button>
              <button type="button" className="btn btn-tag btn-down">비추천</button>
              <button type="button" className="btn btn-tag btn-danger">삭제</button>
              <button type="button" className="btn btn-tag btn-ink">거르개</button>
              <button type="button" className="btn btn-tag" disabled>못 누름</button>
            </Row>
            <Row label="접힌 쪽지 (.btn-fold) — 새로 시작하는 동작">
              <button type="button" className="btn btn-fold btn-sm">작게</button>
              <button type="button" className="btn btn-fold">글쓰기</button>
              <button type="button" className="btn btn-fold btn-lg btn-primary">새 이야기</button>
            </Row>
            <Row label="화살표 (.btn-nav) — 돌아가는 길">
              <button type="button" className="btn btn-nav">목록</button>
            </Row>
            <Row label="조용한 버튼 (.btn-quiet) — 아직 안 누른 추천">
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
                <span aria-hidden className="my-3 block h-px w-7 bg-stone-400" />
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

            {/* 책등 — 도서관에서만. 어두운 방을 작게 재현 */}
            <div className="flex items-end justify-center rounded-lg bg-library p-3 ring-1 ring-shelf-dark">
              <div
                className="flex h-[11.5rem] w-[3.2rem] flex-col items-center justify-between rounded-t-[3px] py-3 text-library-ink/90 shadow-[2px_0_4px_-1px_rgba(0,0,0,0.45)]"
                style={{
                  backgroundColor: '#3f5345',
                  backgroundImage:
                    'linear-gradient(to right, rgba(255,255,255,0.2), rgba(255,255,255,0.03) 22%, rgba(0,0,0,0.1) 78%, rgba(0,0,0,0.3))',
                }}
              >
                <span aria-hidden className="h-px w-3/5 bg-white/30" />
                <span className="my-1 flex-1 font-serif text-[13.5px] font-medium [writing-mode:vertical-rl]">
                  펴내기 한 바퀴
                </span>
                <span aria-hidden className="h-px w-3/5 bg-white/20" />
                <span className="mt-1 text-[10.5px] text-library-dim [writing-mode:vertical-rl]">
                  개발자 외 1명
                </span>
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
  showContrast = false,
  against,
}: {
  label: string
  items: Swatch[]
  // 종이·흰 카드 두 바탕에서 잰 대비를 함께 보여 줄지
  showContrast?: boolean
  // 도서관처럼 바탕이 다른 묶음은 그 바탕에서 잼
  against?: string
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
            {showContrast && item.text && (
              <span className="flex shrink-0 gap-1.5">
                <Ratio value={contrast(item.hex, PAPER)} on="종이" />
                <Ratio value={contrast(item.hex, CARD)} on="흰 카드" />
              </span>
            )}
            {against && item.text && <Ratio value={contrast(item.hex, against)} on="어두운 방" />}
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
  const tone = pass
    ? 'bg-brand-50 text-brand-700'
    : large
      ? 'bg-amber-50 text-amber-700'
      : 'bg-red-50 text-red-700'

  return (
    <span
      title={`${on} 위에서 ${value.toFixed(1)}:1 — ${pass ? '통과' : large ? '큰 글자만 통과' : '기준 미달'}`}
      className={`rounded px-1.5 py-0.5 text-[11px] font-medium tabular-nums ${tone}`}
    >
      {on} {value.toFixed(1)}
    </span>
  )
}

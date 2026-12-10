---
name: 옛날 옛적에
description: 한 문장씩 이어 써서 여럿이 하나의 이야기를 만드는 한국어 웹 서비스
colors:
  paper: "#f4f4f4"
  card: "#ffffff"
  ink: "#292524"
  ink-soft: "#57534e"
  muted: "#6d6560"
  hairline: "#a6a09b"
  rule: "#e7e5e4"
  brand: "#1f6b3a"
  brand-deep: "#185530"
  brand-wash: "#edf3ef"
  brand-wash-strong: "#d7e4dc"
  down: "#b4453c"
  medal-gold: "#8d6814"
  medal-silver: "#6a6f76"
  medal-bronze: "#96643a"
  btn-paper: "#e5e5e5"
  btn-paper-hover: "#d8d8d8"
  btn-ink: "#44403c"
  btn-ink-hover: "#1c1917"
  library: "#2b1f18"
  library-wall: "#3a2a20"
  library-ink: "#f1e6d4"
  library-dim: "#c3ad92"
  shelf: "#6d4a32"
  shelf-light: "#8d6344"
  shelf-dark: "#432d1f"
typography:
  display:
    fontFamily: "Noto Serif KR, Nanum Myeongjo, serif"
    fontSize: "3rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Noto Serif KR, Nanum Myeongjo, serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.02em"
  sentence:
    fontFamily: "Noto Serif KR, Nanum Myeongjo, serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.8
    letterSpacing: "-0.003em"
  title:
    fontFamily: "Pretendard Variable, Pretendard, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.4
  body:
    fontFamily: "Pretendard Variable, Pretendard, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Pretendard Variable, Pretendard, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.4
rounded:
  none: "0px"
  xs: "2px"
  sm: "4px"
  md: "8px"
  full: "9999px"
spacing:
  xs: "0.375rem"
  sm: "0.5rem"
  md: "0.875rem"
  lg: "1rem"
  xl: "1.5rem"
components:
  button-tag:
    backgroundColor: "{colors.btn-paper}"
    textColor: "{colors.btn-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0 1rem"
    height: "2.25rem"
  button-tag-hover:
    backgroundColor: "{colors.btn-paper-hover}"
    textColor: "{colors.btn-ink-hover}"
  button-primary:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.card}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0 1rem"
    height: "2.25rem"
  button-primary-hover:
    backgroundColor: "{colors.brand-deep}"
    textColor: "{colors.card}"
  button-fold-lg:
    backgroundColor: "{colors.brand}"
    textColor: "{colors.card}"
    rounded: "{rounded.xs}"
    padding: "0 1.875rem"
    height: "3rem"
  button-nav:
    backgroundColor: "{colors.btn-paper}"
    textColor: "{colors.btn-ink}"
    rounded: "{rounded.none}"
    padding: "0 1.125rem 0 1.625rem"
    height: "2.75rem"
  card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "1rem"
  panel-library:
    backgroundColor: "{colors.library}"
    textColor: "{colors.library-ink}"
    rounded: "{rounded.none}"
    padding: "0.75rem"
---

# Design System: 옛날 옛적에

## Overview

**Creative North Star: "여럿이 돌려 쓴 공책"**

한 권의 공책이 손에서 손으로 넘어간 뒤의 모습이다. 바탕은 갓 산 흰 종이가 아니라 한 톤 내린
off-white이고, 그 위에 흰 종이가 포개져 카드가 된다. 버튼은 알약이 아니라 **잘라 쓴 종이 조각**이다 —
귀퉁이를 비스듬히 자른 꼬리표, 모서리를 접은 쪽지, 왼쪽을 뾰족하게 깎은 화살표. 모든 모양이
"누가 손으로 다뤘다"는 신호를 남긴다.

밀도는 낮고 조용하다. 포인트 색은 차분한 초록 하나뿐이고, 화면의 대부분은 off-white·흰색·회색 글자다.
움직임은 작다 — 눌리면 1px 내려가고, 생쥐를 올리면 접힌 귀퉁이가 10px에서 15px로 자란다.
장식은 두 가지만 있고 둘 다 거의 안 보이게 깔려 있다: 종이 결(불투명도 1.8%)과 화면 오른쪽 끝의
책장 단면(10px). **눈에 띄면 실패한 장식**이다.

예외가 하나 있다. **도서관**은 같은 집 안의 다른 방이다. 짙은 나무색 바탕에 책등으로 책이 꽂혀
있고, 목록에서 오른쪽 문으로 **걸어 들어가는** 전환까지 붙어 있다. 종이 색 화면과 한눈에 달라야
한다는 것이 이 방의 존재 이유다.

**Key Characteristics:**

- off-white 종이 바탕 위에 흰 종이가 포개진 두 겹 구조
- 이야기 문장만 명조, 나머지는 전부 고딕 — 이 구분이 글의 신분증이다
- 종이 조각 모양 버튼 (잘린 귀퉁이 · 접힌 모서리 · 화살표). 둥근 알약은 쓰지 않는다
- 포인트 색은 차분한 초록 하나. 그라데이션 없음
- 그림자는 아래로만 떨어지는 얕은 것. 떠 있지 않고 포개져 있다
- 도서관만 짙은 나무색 — 같은 체계 안의 의도된 다른 방

## Colors

off-white와 흰색이 거의 전부이고, 색이라고 할 만한 것은 차분한 초록 하나다. 나무색 묶음은
도서관 한 화면에서만 쓴다.

### Primary

- **깊은 초록** (`#1f6b3a`): 누르는 것, 지금 위치, 기록 숫자. 화면에서 **색을 가진 거의 유일한 것**
- **더 깊은 초록** (`#185530`): 위의 호버·눌림 상태, 그리고 초록 글자
- **옅은 초록 물** (`#edf3ef`): 지금 읽는 문장을 표시하는 바탕, 배지 바탕

### Secondary

- **벽돌 빨강** (`#b4453c`): 비추천·삭제·위험. 초록과 분명히 다른 묶음임을 뜻한다

### Tertiary

- **금·은·동** (`#8d6814` · `#6a6f76` · `#96643a`): Hot 랭킹 1·2·3위에만. 등수는 16px 굵은
  글씨라 "큰 글자" 완화를 못 받으므로, 셋 다 off-white 바탕에서 4.5:1을 넘기는 값으로 잡았다
  (4.63 · 4.60 · 4.57)
- **나무색 묶음** (`#6d4a32` 널빤지 · `#8d6344` 윗면 · `#432d1f` 아랫면): 도서관 책꽂이 전용

### Neutral

- **off-white 종이** (`#f4f4f4`): 모든 화면의 바탕. 흰 카드가 떠 보이게 하는 것이 역할이다
- **흰 종이** (`#ffffff`): 카드·패널. 바탕 위에 포개진 한 장
- **윗머리 얼룩** (가장 진한 자리 `#efebdf`): 첫 화면 위쪽에만 깔리는 옛 종이의 노란 기운.
  장식이지만 **글자가 그 위에 올라가므로** 대비를 재는 바탕 한 칸이다 (`--paper-wash`)
- **먹** (`#292524`): 본문 글자
- **묽은 먹** (`#57534e`): 덜 중요한 본문
- **흐린 회색** (`#6d6560`): 보조 설명·수치·작가 이름·시간·맨 아래 링크·입력칸 안내문.
  흐린 글자는 이 **한 단계뿐**이다 (아래 The One Faded Grey Rule)
- **선** (`#e7e5e4`): 구분선·테두리·토글 바탕
- **머리카락 선** (`#a6a09b`): 제목 아래 1px 구분선처럼 **꾸밈에만**. 글자를 올리면 2.4:1이 된다
- **버튼 종이** (`#e5e5e5` / 호버 `#d8d8d8`): 버튼만 쓰는, 바탕보다 한 단계 진한 종이
- **어두운 방** (`#2b1f18` 바닥 · `#3a2a20` 벽): 도서관 바탕
- **도서관 먹·흐린 먹** (`#f1e6d4` · `#c3ad92`): 어두운 나무 위의 글자. 종이 화면의 먹·흐린 회색에 해당.
  흐린 먹은 **어두운 방 바탕에서만** 쓴다 — 책등(천 색) 위에서는 2.9:1까지 떨어진다
- **책 천 6색** (`#6b3f3a` · `#3f5345` · `#474368` · `#634925` · `#5a3a46` · `#3f4d57`): 책등 바탕.
  어떤 천 위에서도 제목(도서관 먹 90%)과 작가줄(75%)이 4.5:1을 넘도록 고른 값이다

### Named Rules

**The One Green Rule.** 색을 가진 것은 초록 하나뿐이다. 두 번째 포인트 색을 들이지 않는다.
빨강은 포인트가 아니라 **경고**이고, 금·은·동은 랭킹 세 칸을 벗어나지 않는다.

**The Faded Paper Rule.** 바탕은 흰색이 아니라 off-white(`#f4f4f4`)이다. 카드가 흰색인 것은
**바탕이 off-white일 때만 종이 두 장으로 보이기 때문**이다. 둘 중 하나만 바꾸면 은유가 무너진다.
노란 기운은 바탕에서 걷어내되 **첫 화면 위쪽에만 얼룩으로** 남겼다 — 한 번 쓰고 넘긴 공책의 윗머리다.
세기는 얼룩 위에서도 모든 글자가 4.5:1을 넘기는 선에서 멈춘다 (벽돌 빨강이 가장 먼저 걸린다).

**The Other Room Rule.** 짙은 나무색은 도서관 한 화면의 것이다. 다른 화면에 가져다 쓰면
"문을 열고 들어간다"는 장치가 값을 잃는다.

**The One Faded Grey Rule.** 흐린 글자색은 **한 단계뿐**이다(`#6d6560`). 바탕이 밝은 종이이므로
WCAG AA(4.5:1)를 지키면서 그보다 더 흐린 회색을 하나 더 둘 자리가 없다. 전에는 두 단계를 두었고
(`#79716b` 4.4:1 · `#a6a09b` 2.4:1) **둘 다 기준에 못 미쳤다**. 더 낮추고 싶으면 색이 아니라
**크기와 굵기**로 낮춘다. Tailwind의 `text-stone-400`·`text-stone-500`은 둘 다 이 한 값을 가리키도록
`index.css`에서 다시 맞춰 두었다 — 새로 쓸 때는 `text-stone-500` 하나만 쓴다.

**The Dim-By-Size Rule.** 글자를 `opacity`로 흐리게 지우지 않는다. 불투명도는 대비를 그대로
깎아서 5.2:1짜리 회색도 40%를 씌우면 1.8:1이 된다. 덜 중요하다는 말은 **크기·굵기**로 하고,
누를 수 없다는 말은 **모양**으로 한다(단추가 아니라 그냥 글자). 진짜로 못 누르는 단추
(`disabled`)만 예외다 — 꺼진 조작부는 기준에서 면제된다.

**The One Red Rule.** 빨강은 벽돌 빨강(`#b4453c`, `text-down-600`) 하나뿐이다. Tailwind 기본
`red-500`은 off-white 종이 위에서 3.8:1이라 쓰지 않는다. 오류 문구는 사람이 가장 읽어야 할
글자이므로 가장 잘 읽혀야 한다. (`/design` 화면의 신호등 뱃지만 예외 — 만드는 사람 전용이다.)
**The Measured-On-What-It-Sits-On Rule.** 대비는 토큰 값끼리 재는 것이 아니라, 글자가 **실제로
올라가는 바탕**에서 잰다. 그래서 세 군데가 따로 걸린다 — 토글 바탕(`#e7e5e4`)은 종이보다 어둡고,
책등은 책마다 천 색이 다르고, 반투명 글자(`/75` `/90`)는 바탕과 포개진 **뒤의** 색으로 재야 한다.
`/design` 화면이 이 셋을 모두 그릴 때 계산해 보여 준다.

## Typography

**Display Font:** Noto Serif KR (Nanum Myeongjo, serif 대체)
**Body Font:** Pretendard Variable (Pretendard, system-ui, Apple SD Gothic Neo 대체)

**Character:** 명조와 고딕을 섞되, 섞는 자리가 정해져 있다. 명조는 **이야기 자체**이고 고딕은
**이야기를 둘러싼 장치**다. 글꼴은 전부 우리 서버에서 내보낸다 — 방문자 주소가 구글·CDN으로
새지 않게 하려는 것이고, 이것은 개인정보 처리방침 제7조가 건 약속이다.

### Hierarchy

- **Display** (명조 600, 3rem, 1.1, -0.025em): 화면 제목. "옛날 옛적에", "도서관"
- **Headline** (명조 600, 1.5rem, 1.3, -0.02em): 이야기 제목, 책 제목
- **Sentence** (명조 400, **1.0625rem**, **1.8**, -0.003em): **이야기 문장 전용.** 이 서비스의
  서명이다. 한 줄 길이는 34em을 넘기지 않는다
- **Title** (고딕 600, 1.125rem, 1.4): 칸 제목, 커뮤니티 글 제목
- **Body** (고딕 400, 0.875rem, 1.6): 안내문, 설명
- **Label** (고딕 500, 0.8125rem, 1.4): 버튼, 메타 정보, 수치

### Named Rules

**The Serif-Is-The-Story Rule.** 명조는 **회원이 쓴 이야기 문장**과 작품 제목에만 쓴다.
안내문·버튼·오류 문구에 명조를 쓰면 시스템이 하는 말과 사람이 쓴 글이 구분되지 않는다.

**The Keep-All Rule.** 한글은 단어 단위로 줄바꿈한다(`word-break: keep-all`). 줄 끝에서
낱말이 잘리면 100자짜리 한 문장의 리듬이 깨진다.

**The Eleven-Pixel Floor.** 기능 글자는 11px 아래로 내려가지 않는다. 책등처럼 좁은 자리라도
예외가 아니다.

예외는 한 곳뿐이다 — **갈래 지도 칸의 아래 줄**(끝 표시·추천 수, 9px). 칸이 164×56px로 고정이라
11px로 올리면 제목 두 줄과 함께 넘친다. 같은 내용이 칸의 말풍선(`title`)과 본문에 들어 있고,
전에 덮어 두었던 `opacity-70`은 걷어내 칸의 제 글자색으로 또렷하게 나오도록 고쳤다.

## Layout

가운데 정렬된 한 덩어리(`max-w-6xl`, 72rem) 안에서 모든 것이 일어난다. 양옆 여백은 좁은
화면에서 1rem, 넓은 화면에서 1.5rem.

- **읽기 화면**은 두 칸이다 — 왼쪽 "지금까지 이야기"(5), 오른쪽 "다음 문장 고르기"(7).
  두 칸 사이는 2.5rem으로 벌려 **책의 접힌 자국**(1px 세로선)이 들어갈 자리를 만든다
- **휴대폰에서는 고른 칸만 보인다.** 왼쪽·오른쪽을 탭으로 바꿔 가며 본다
- **목록**은 1열과 여러 열(화면에 따라 2~3열)을 사람이 고른다. 카드 사이 간격 0.875rem
- 쪽 넘김이 있는 곳(이야기 책, 도서관 책꽂이)은 **한 칸의 높이를 고정**한다. 내용이 늘어도
  아래가 흔들리지 않게 하려는 것이다
- 누르는 것은 **최소 44px**. 손가락 기기에서는 작은 버튼이 한 단계 커진다

## Elevation & Depth

**종이가 종이 위에 포개진 것**이다. 떠 있지 않다. 그림자는 아래로만 떨어지고 아주 얕다 —
1px의 단단한 선 하나에 흐린 번짐을 더한 두 겹이고, 이 조합이 "한 장이 더 놓여 있다"는 느낌을
만든다. 깊이는 대부분 **그림자가 아니라 색 차이**(off-white 바탕 / 흰 카드)와 아주 연한 테두리
선(`ring-1`)이 만든다.

### Shadow Vocabulary

- **놓임** (`0 1px 0 0 rgba(120,113,108,.1), 0 2px 6px -2px rgba(68,64,60,.12)`):
  카드·패널의 기본. 쉬고 있는 상태
- **들림** (`0 2px 0 0 rgba(120,113,108,.1), 0 8px 18px -6px rgba(68,64,60,.18)`):
  생쥐를 올렸을 때, 그리고 도서관 책꽂이 틀처럼 무거운 것
- 도서관 뒤판만 **안으로 떨어지는 그림자**를 쓴다 (`inset 0 10px 18px -10px rgba(0,0,0,.65)`) —
  책꽂이 속이 어둡게 패인 느낌

### Named Rules

**The Stacked-Not-Floating Rule.** 그림자의 세로 번짐은 호버에서도 18px을 넘지 않고, 퍼지는
그림자(blur만 큰 것)나 색이 들어간 그림자는 쓰지 않는다. 더 깊어 보이게 하고 싶으면
그림자가 아니라 **한 장을 더 포갠다**.

## Shapes

둥근 모서리는 거의 쓰지 않는다. **카드는 8px**로 아주 약하게만 둥글고, **버튼은 둥글지 않다** —
대신 귀퉁이를 자르거나 접는다. 이 자르고 접는 모양이 이 서비스의 형태 언어 전체다.

- **잘린 꼬리표** (`.btn-tag`): 오른쪽 아래 귀퉁이를 8px 비스듬히 잘라낸다 (작은 버튼은 6px)
- **접힌 쪽지** (`.btn-fold`): 오른쪽 위 모서리를 10px 접고, 접힌 면에 그림자 삼각형을 깐다.
  생쥐를 올리면 **15px로 자란다** — 이 체계에서 가장 큰 움직임이다
- **화살표 꼬리표** (`.btn-nav`): 왼쪽 끝을 17px 뾰족하게 깎는다. 돌아가는 길에만 쓴다
- **책등**: 위만 3px 둥글고, 왼쪽에서 오른쪽으로 밝음→어둠 그라데이션을 깔아 둥근 면을 만든다
- 원은 **표식에만** 쓴다 (안 읽은 알림 점, Hot 창 점)

### Named Rules

**The No-Pill Rule.** 완전히 둥근 버튼(`rounded-full`)을 만들지 않는다. 둥근 알약은 종이가
아니라 플라스틱처럼 보인다.

## Components

### Buttons

**성격: 만지면 반응하는 종이 조각.**

- **모양:** 둥글지 않다. 자르거나(`.btn-tag`) 접는다(`.btn-fold`). 기본 높이 2.25rem,
  작은 것 1.75rem(손가락 기기 2rem), 큰 것 3rem
- **기본:** 버튼 종이(`#e5e5e5`) 바탕에 먹(`#44403c`) 글자. 바탕(off-white)보다 한 단계 진하다
- **주요 동작:** 깊은 초록(`#1f6b3a`) 바탕에 흰 글자. 호버에 깊은 초록(`#185530`)
- **호버 / 눌림:** 색은 150ms, 눌림은 80ms. **눌리면 1px 내려간다**(`translateY(1px)`).
  접힌 쪽지는 접힌 귀퉁이가 커진다. 돌아가기 화살표는 왼쪽으로 3px 밀린다
- **조용한 버튼**(`.btn-quiet`): 바탕 없이 연한 글자만. 아직 안 누른 추천·비추천에 쓴다 —
  신고 버튼과 나란히 있어도 서로 겹쳐 보이지 않게 하려는 것

### Cards / Containers

- **모서리:** 8px (`rounded-lg`)
- **바탕:** 흰색. 바탕이 off-white라 이것만으로 한 장이 떠오른다
- **그림자:** "놓임", 호버에 "들림"
- **테두리:** `ring-1`에 `#e7e5e4`를 20~60% 투명도로. 선이라기보다 **종이의 가장자리**다
- **안쪽 여백:** 1rem(작은 칸) ~ 1.75rem(글 본문)
- **이야기 카드는 카드 안에 테두리 한 겹을 더 둔다** — 이것이 **책 표지**다. 바깥은 종이,
  안쪽 테두리는 표지에 찍힌 테두리. 겹쳐 보이는 것이 아니라 의도된 한 겹이다

### Inputs / Fields

- **모양:** 테두리 1px(`#d6d3d1`)에 흰 바탕, 8px 모서리. 문장 입력칸만 **테두리 없이**
  명조 큰 글자로 — 쓰는 순간만큼은 종이에 바로 쓰는 느낌이 되게 한다
- **포커스:** 테두리가 깊은 초록으로 바뀐다
- **글자 수:** 입력칸 아래 왼쪽에 `12/100`. 넘치면 빨강

### Navigation

- 화면 위쪽에 **탭 세 개**(이야기 · 커뮤니티 · 작은지도). 고른 탭은 초록 글자에 아래 초록 선
- 돌아가는 길은 왼쪽 위 **화살표 꼬리표** 하나뿐이다
- 로그인 상태는 오른쪽 위 한 줄 (종 · 닉네임 · 로그아웃)

### 이야기 책 (signature)

읽은 문장들을 **책처럼 쪽으로 흘려** 보여 준다. 글을 쪽 너비의 단으로 흘리고, 한 쪽이 차면
옆 쪽으로 이어지며 ◀▶로 넘긴다. 한 줄 높이 32px × 10줄 = 320px로 **쪽 높이를 고정**한다.
지금 읽는 문장은 옅은 초록 바탕, 앞 문장은 눌러서 돌아갈 수 있는 링크, 작가 이름은 여백에
아주 작게.

### 도서관 책꽂이 (signature)

책을 표지가 아니라 **책등**으로 꽂는다. 천 색은 책 번호로 정해지고(여섯 가지 중 하나),
**두께는 문장 수로**, 키도 책 번호로 조금씩 다르다. 책등에는 세로쓰기로 제목과
"○○ 외 n명". 널빤지는 줄마다 **바탕 그림으로** 깔려서 마지막 줄이 덜 차도 칸 끝까지 이어진다.
생쥐를 올리면 책이 2px 뽑혀 나온다.

## Do's and Don'ts

### Do:

- **Do** 바탕은 off-white(`#f4f4f4`), 그 위 카드는 흰색으로 둔다. 두 겹이 이 체계의 기본 단위다
- **Do** 이야기 문장에는 명조(`Sentence` 1.0625rem/1.8)를, 그 밖의 모든 글자에는 고딕을 쓴다
- **Do** 새 버튼은 `.btn`에 `.btn-tag` 또는 `.btn-fold`를 붙여 만든다. 모양을 새로 그리지 않는다
- **Do** 색이 필요하면 깊은 초록(`#1f6b3a`) 하나를 쓴다
- **Do** 본문 글자 대비 4.5:1, 기능 글자 11px을 지킨다 (PRODUCT.md가 정한 기준)
- **Do** 움직임을 줄이는 설정(`prefers-reduced-motion`)에서는 전환을 끈다
- **Do** 고대비 설정(`prefers-contrast: more`)에서는 종이 결·책장 단면 같은 장식을 없앤다

### Don't:

- **Don't** 둥근 알약 버튼(`rounded-full`)을 만들지 않는다 — 종이가 아니라 플라스틱이 된다
- **Don't** 그라데이션을 배경이나 버튼에 쓰지 않는다. 그라데이션이 쓰이는 곳은 **접힌 귀퉁이의
  그림자 삼각형**과 **책등의 둥근 면**, 두 군데뿐이다
- **Don't** 두 번째 포인트 색을 들이지 않는다. 빨강은 경고이고 금·은·동은 랭킹 전용이다
- **Don't** 짙은 나무색을 도서관 밖으로 가져가지 않는다
- **Don't** 안내문·버튼·오류 문구에 명조를 쓰지 않는다
- **Don't** 떠 있는 그림자(큰 blur, 색이 든 그림자)를 쓰지 않는다. 깊이는 한 장을 더 포개서 낸다
- **Don't** 종이 결과 책장 단면을 눈에 띄게 만들지 않는다 — 보이면 실패한 장식이다

import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

// 화면이 옆으로 밀려 나간 **뒤에** 주소를 바꾸는 전환 (도서관으로 들어가고 나오기, PM 지시 2026-12-07)
//
// 길 하나뿐인 전환이라 라우터 전체를 건드리지 않음: 떠나는 화면은 스스로 밀려 나가고,
// 들어오는 화면은 스스로 들어온다 (index.css의 .slide-away-* / .slide-in-*)
// 이 시간은 index.css의 .slide-away와 **같아야** 한다 (다 밀려 나간 뒤에 주소가 바뀌도록)
const SLIDE_MS = 320

type Toward = 'left' | 'right'

export function useSlideAway() {
  const navigate = useNavigate()
  const [away, setAway] = useState<Toward | null>(null)
  const timer = useRef<number | undefined>(undefined)

  // 다른 길로 화면을 떠났으면 예약해 둔 이동을 취소 (엉뚱한 곳으로 끌고 가지 않게)
  useEffect(() => () => window.clearTimeout(timer.current), [])

  // to = 갈 주소 / toward = 보던 화면이 밀려 나가는 쪽 ('left' = 오른쪽으로 걸어 들어가는 느낌)
  function slideTo(to: string, toward: Toward) {
    // 움직임을 줄이도록 설정한 사람에게는 기다리지 않고 바로 (index.css도 전환을 끈다)
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      navigate(to)
      return
    }
    setAway(toward)
    // 어느 쪽으로 밀려 나갔는지 함께 보냄 → 들어오는 화면이 반대쪽에서 들어온다 (useSlideIn)
    timer.current = window.setTimeout(() => navigate(to, { state: { slide: toward } }), SLIDE_MS)
  }

  // 화면에 붙이는 클래스. **.slide-away는 늘 붙여 둔다** — 전환(transition)과 바뀐 값을 같은 순간에
  // 주면 브라우저가 건너뛰고 뚝 끊기듯 움직인다. 떠나는 중에는 아무것도 누를 수 없게 함
  const awayClass = `slide-away ${
    away === null ? '' : `slide-away-${away} pointer-events-none`
  }`

  return { slideTo, awayClass, leaving: away !== null }
}

// 들어오는 화면이 붙이는 클래스 — **이 길로 온 것이 아니면 빈 글자**
// (주소를 바로 열거나 뒤로 가기로 온 사람에게는 화면이 미끄러져 들어올 까닭이 없다)
export function useSlideIn(): string {
  const { state } = useLocation()
  const slide = (state as { slide?: Toward } | null)?.slide

  if (slide === 'left') return 'slide-in-right'
  if (slide === 'right') return 'slide-in-left'
  return ''
}

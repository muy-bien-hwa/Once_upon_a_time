# .impeccable — 검사기 설정과 디자인 체계 요약

`npx impeccable detect`(디자인 검사기)와 impeccable 스킬이 읽는 파일들.

## config.json — 끈 규칙 3개와 그 이유

이 셋은 **우리 디자인이 일부러 그렇게 한 것**이라 꺼 두었다. 버그가 아니다.

| 규칙 | 왜 껐나 |
|---|---|
| `cream-palette` | off-white(`#f4f4f4`)이 이 서비스의 정체성이다. "흰 바탕을 쓰라"는 조언이 The Faded Paper Rule과 정면으로 어긋난다 |
| `nested-cards` | 표지 카드가 **바깥 종이 + 안쪽 테두리** 두 겹인 것이 설계다. 종이 두 장이 포개진 모습을 내려고 그렇게 두었다 |
| `repeating-stripes-gradient` | 종이 결 무늬다. 불투명도 1.8% — **눈에 보이면 실패한** 장식이라 일부러 아주 옅다 |

끈 규칙을 다시 보려면:

```
npx impeccable ignores list
```

## design.json — 색·그림자·움직임·부품의 기계가 읽는 형태

`DESIGN.md`가 사람이 읽는 쪽, 이 파일이 도구가 읽는 쪽이다. **둘 중 하나만 고치면 어긋난다.**
색을 바꿀 때는 `frontend/src/index.css`의 `@theme`, `DESIGN.md`, 이 파일, 그리고
`/design` 화면(`frontend/src/pages/DesignSheetPage.tsx`) 네 곳을 같이 본다.

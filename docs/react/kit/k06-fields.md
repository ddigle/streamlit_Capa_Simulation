# K6 고르기 · 입력 칸

> 공통 부품 규격(머리 문서 [`docs/react/kit.md`](../kit.md)) 갈래 K6 — 세 층 · 맞춤 원칙 · 그물 · 견본은 머리 문서에 있다.

`Segmented`(하나 고름 — 잠긴 갈래 까닭 풍선 늘) · `Select` · `MultiSelect` · `NumberField`(오른쪽 맞춤 · 고른 폭 숫자) ·
`TextField` · `DateRange` · `MonthRange` · `FindBox` · `Field`(이름표 위 · 도움 ⓘ 자리 한 벌). 칸 바탕 `--t-field`, 높이는 단추와 같은 단.
고르기 묶음 키보드는 단추마다 Tab · Space/Enter. 지금 벌: 고르기 묶음 열셋 · 고르기 열넷 · 숫자 칸 여섯 · 날짜 일곱 · 찾기 넷.

- **`Toggle`**: 보기 하나를 켜고 끈다 — 밀이 단추 + 이름(이름 글을 눌러도 바뀜). `disabled` · `help`(이름 곁 ⓘ — 뜻이나 잠긴 까닭) · `labelHidden`(바로 곁에 같은
  글이 있을 때만). Tab 으로 닿고 Space 로 바꾸며 밀이 단추라고 말한다(role=switch). 높이는 단추와 같은 단, 크기 값 `--c-toggle-*`.
  화면 토글 여덟은 이름만 남은 감싸개(옛 겉 `TOGGLE_LOOKS`)다.
- **`MonthRange`**(지금 자리 `ui/stlike/MonthRangeField` — 날짜 칸 `DateRangeField` 의 짝): 이름 줄 + 값 칸 「26.11 → 27.12」, 누르면 조회기간과 같은 달 판.
  시작 · 끝은 늘 한 벌이고 「적용」 만 두 달을 함께 넘긴다(같은 범위면 잠김). 고를 달 목록 중간이 비면 빠진 달은 잠기고 빠른 선택의 끝은 안쪽
  가까운 달로 당긴다. 고를 달이 없으면 「고를 달 없음」 으로 잠그고 까닭은 풍선. 값을 어디에 두나(화면 값 · 세션)는 부르는 쪽 몫.

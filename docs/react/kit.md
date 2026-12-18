# 공통 부품 규격 — 새 화면 공용 부품 한 벌

> 새 화면(`frontend/`) 공용 부품을 갈래마다 한 벌로 짓는 규격의 정본이다. 규칙 id 는 [`docs/design_rules.md`](../design_rules.md),
> 규칙이 답하지 않는 갈래는 [`docs/design_principles.md`](../design_principles.md) 가 이긴다. 지금 앱(Streamlit)은 밖이다. 수치는
> 규칙집 4장 권하는 값이다. 이 문서는 색인 · 세 층 · 공통 규칙이고, 갈래 K1 ~ K13 규격은 하위 문서 한 장씩(`docs/react/kit/`)이다.

## 1. 세 층

```
바탕 토큰 --t-*          방향 값 한 벌(색 · 글꼴 · 간격 계단 · 높이 단 · 모서리 · 그림 색 차례)
   ↓                    원천 frontend/src/tokens/kit/<방향>.json → 생성물 tokens/gen/kit-<방향>.css(scripts/export_kit_tokens.py)
부품 크기 값 --c-<부품>-*  부품 CSS 머리 한 곳(폭 단계 · 여백 · 닫기 크기 …) — --t-* 를 가리키거나 부품 고유 값
   ↓
공용 부품 ui/kit/…       갈래마다 한 벌 — 짜임 · 동작 · 접근성 · 키보드
   ↓ 정해 둔 변형만
화면                     크기 단계 · 종류 · 슬롯 내용 · 켬/끔만 고른다
```

- **방향**: iX(`@siemens/ix` 5.3.0 classic-light · classic-dark). 원천 JSON 이 정본이다. 글꼴은 Noto Sans KR 이름(파일은
  따로 정함), 숫자는 같은 글꼴 + 고른 폭(`--t-num-variant`).
- **범위**: `--t-*` 는 `[data-kit-theme="<방향>"]` 칸 아래에서만 산다. 테마는 바깥 틀 `<html data-theme>`, 밀도는 그 칸 아래
  `data-density` 를 따른다. ④ 겉 입힘은 뿌리가 단다(skin-ix.css — 글꼴 · 가림막은 옛 겉을 걷을 때까지 지금 앱 값).
- **밀도 두 단**: `work`(촘촘 — 일하는 화면 · 팝업 · 사이드바), `view`(덜 — 보는 화면). 부품은 밀도를 묻지 않고 `--t-*` 를 읽는다.
- **옛 겉(look)**: 모으는 동안(② · ③)만 쓰는 닫힌 이름 목록 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴 바뀜 0. ④ 에서 화면마다
  `kit` 로 걷고, 새 자리는 처음부터 `kit` 다.

## 2. 차례

| 단계 | 하는 일 | 보이는 변화 |
|---|---|---|
| ① 규격 | 하위 문서 한 장 + 견본 `/_dev/kit` 에 모든 변형 | 없음 |
| ② 공용 부품 | `ui/kit` 에 한 벌. 옛 껍데기는 감싸개(옛 겉) | 없음 |
| ③ 화면 옮김 | 부르는 곳 · 손으로 지은 자리를 공용 부품으로 | 없음 |
| ④ 겉 입힘 | 옛 겉을 걷고 규격 겉 — 화면마다 따로 되돌림, 「지금 앱 잰 값」 시험은 규격 값 시험으로 갈음(수는 줄이지 않음) | 있음 — 전 · 후 |
| ⑤ 옛 것 지움 | 옛 부품 · CSS 뿌리 · 옛 모음 | 없음 |
| ⑥ 그물 조임 | 장부 0 · 들이기 금지 | 없음 |

남은 차례: 옛 겉 걷기 → (따로) 큰 표 바닥 옮김.

| 갈래(하위 문서) | 부품(`ui/kit/`) | 지금 단계 |
|---|---|---|
| [K1 팝업 · 확인창 · 붙여넣기 창](kit/k01-dialog.md) | `Dialog` · `ConfirmDialog` · `PasteWindow` | ② · ③ 끝 · 확인창은 ④ 까지 |
| [K2 편집 표](kit/k02-edit-grid.md) · [K3 읽기 표](kit/k03-data-table.md) | `TableTools` · `ColumnPicker` · `SmallTable` · `PeriodTable` | ③ 작은 표 · 달 표 끝 |
| [K4 그림 틀](kit/k04-figure-frame.md) · [K10 KPI 칸](kit/k10-kpi-card.md) | `FigureFrame` · `MonthSheetFrame` · `KpiCard` | ③ 끝 |
| [K5 단추 · 작업 줄 · 저장 줄](kit/k05-button.md) | `Button` · `ActionBar` | ② 끝 · 단추 부품 열다섯 ③ 끝 |
| [K6 고르기 · 입력 칸](kit/k06-fields.md) | `Segmented` · `Radio` · `Pills` · `Toggle` · `ProcessPicker` | 고르기 ③ 끝 · 공정 판 ④ 끝 · 입력 칸 ① |
| [K7 탭](kit/k07-tabs.md) | `Tabs` | ④ 끝 |
| [K8 옆 판](kit/k08-side-pane.md) · [K9 상태](kit/k09-state-box.md) | `ui/SidePane` · `ui/StateBox` · `StateLine` | ③ 남음 — K8 시나리오 목록 그릇 · K9 빈 줄 · 점선 자리 · 도는 표지 |
| [K11 펼침](kit/k11-expander.md) · [K13 칩 · 배지](kit/k13-chip-badge.md) | `Expander` · `Chip` · `Badge` | ③ 끝 |
| [K12 팝오버 · 메뉴](kit/k12-popover-menu.md) | `Popover` · `Menu` · `DownloadMenu` | ③ 끝 |

## 3. 맞춤 원칙

- 화면은 **정해 둔 변형만** 고른다. 변형이 모자라면 부품에 변형을 더하고 견본에 그린다 — 화면에서 갈라 짓지 않는다.
- 화면 CSS 는 부품 클래스 · 부품 토큰을 덮지 못한다. 자리 잡기(배치 · 격자 · 폭 몫)는 화면 몫이다.
- 업무 의도(무엇을 어떤 단위로 보나)는 화면 몫, 겉 · 동작은 부품 몫이다.
- 남의 화면 섬: Space 도면 편집기 안쪽 · 3D 그림 · 게임 판 안쪽은 같은 `--t-*` · `--c-*` 값만 읽어 겉을 맞춘다(3D · 커뮤니티 둘레의 단추 · 판 · 칸은
  공통 부품). 모듈 창 안쪽은 담당자 몫, 입장 커버는 따로.

## 4. 갈래 규격

칸: 부품 · 변형 · 상태 · 동작 · 키보드 · 접근성 · 토큰 · 해도 되는 · 안 되는 맞춤 · 지금 벌(남은 몫 「③ 남음」 — 2장 표도).
이 문서 글을 다시 적지 않고, 상한은 채운 크기다(`tests/test_doc_budget.py`).

## 5. 갈라 쓰기 금지 그물

장부는 줄기만 한다 — 새 낱벌도, 사라졌는데 남은 줄도 실패다.

| # | 그물 | 어디 | 지금 |
|---|---|---|---|
| N1 | 부품 정의 — 화면 부품은 공용 부품을 부르는 감싸개뿐, 옛 겉 자리는 장부뿐 | `ui/kit/kitCoverage.test.ts` | 걸림 |
| N2 | CSS 뿌리 · 덮기 — 부품 뿌리 이름(…-dialog · -tabs …) 장부 밖 금지, 화면은 `kit-…` · `--c-…` 를 못 덮음 | 같은 곳 | 걸림 |
| N3 | 원소 자리 — `<dialog>` · `<table>` · `<details>` · 탭 · 라디오 · 밀이 단추 · 글 칸(`st-input`) · 붙여넣기 손잡이는 공용 부품 + 장부, 브라우저 확인 창 없음 | 같은 곳 · `ui/modalCoverage.test.ts` | 걸림 |
| N4 | 낱값 치수 — 공용 부품 CSS 는 부품 크기 값(`--c-*`) 밖 px · rem 낱값 금지 | 같은 곳 | 걸림 |
| N5 | 들이기 — 옮김이 끝난 옛 모음을 다시 들이지 못함 | — | ⑥ 때 |
| N6 | 그림 — 화면의 그림 창구는 그림 틀 하나 | 같은 곳 | 걸림 |
| N7 | 규격 시험 — 부품마다 변형 · 토큰 이름 · 키보드 · 접근성 이름 | `ui/kit/*.test.tsx` | 지은 갈래 |
| N8 | 견본 — 모든 부품 · 변형을 그림, 바탕 토큰 범위 · 이름 벌 | `tests/test_frontend_kit_tokens.py` · `dev/KitDevPage.test.tsx` | 걸림 |

## 6. 견본 화면

`/_dev/kit` — 열세 갈래를 고른 방향 겉으로 한 장에 그린다. `?theme=dark`, `?density=view`. 지은 갈래는 부품 그대로(팝업은
`KitSpecimen` 안 제자리), 나머지는 견본 짜임이다. 확인 그림은 1280 · 1440 × 두 테마다.

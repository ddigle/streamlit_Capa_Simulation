# K12 팝오버 · 메뉴

> 공통 부품 규격(머리 문서 [`docs/react/kit.md`](../kit.md)) 갈래 K12 — 세 층 · 맞춤 원칙 · 그물 · 견본은 머리 문서에 있다.

- **팝오버 `Popover`**: 여는 단추(그림 · 글 · ▾ ↔ ▴ · 풍선)와 그 아래 판. 변형 — `quiet`(바탕 없는 여는 단추) · `size` sm · md · `iconOnly`(이름은 풍선) ·
  `align` start · end(줄 오른쪽 끝 단추) · 바깥이 쥔 열림 `open` · 판 안 동작이 받는 닫기(children 함수).
- **동작**: 닫기는 `ui/modal.ts` `usePopoverDismiss` 한 벌 — 바깥 누름 · Esc(판만 닫고 초점은 여는 단추로), 판은 늘 하나만 열림. 가로 자리는
  `ui/popoverPlace.ts` — 보이는 칸을 넘으면 단추 오른쪽 끝에 맞추고, 모자라면 칸 안으로 당긴다.
- **키보드 · 접근성**: 판 끝 Tab 은 끝 칸에 남는다(팝업 안이면 팝업 첫 칸). 여는 단추는 `aria-expanded` · 열린 동안 `aria-controls`, 판 이름은 단추 글.
- **토큰**: `--c-pop-min-w` · `-max-w` · `-gutter` · `-layer` · `--t-menu-*`(바탕 · 그림자 · 둥글기).
- **해도 되는 맞춤**: 판 안 짜임, 어느 줄 어느 끝에 서나.
- **안 되는 맞춤**: 화면이 제 팝오버 부품 · 닫기 짓기, 화면 CSS 로 판 여백 · 그림자.
- **지금 벌**: 화면 팝오버 부품 여섯은 이름만 남은 감싸개(장부 `POPOVER_WRAPPERS`) — 옛 겉(`POPOVER_LOOKS`)이 클래스 · 풍선 길 · 자리 셈을 쥔다.
  `Menu`(「<동사> ▾」) · `DownloadMenu` 하나 · `ContextMenu` 그대로 — 내려받기 메뉴는 아직 화면마다.

// Purpose: 3D 보기의 화면 글 한 벌 — 켜기 이름 · 잠김 까닭 · 풍선 · 지도 · 찾기 · 알림 · 데이터 창 꼬리표를 한 곳에 둔다.
// 글은 쉬운 말이다. 설명 · 조작법은 풍선(help)과 Guide 몫이고 화면에 늘 띄우지 않는다(UI-TXT-01). 상태 글은 알림(알림창 · Alarm)으로 간다.

/** 알림 코드 — 잠긴 통로 · 3D 를 끈 까닭 · 설 자리가 없는 설비. 층 사용 초안으로 옮기지 않은 경고는 층 목록 경고 코드(FL-03)를 그대로 쓴다. */
export const SPACE3D_CODES = { portal: 'SP3D-PORTAL', off: 'SP3D-OFF', stand: 'SP3D-STAND', held: 'FL-03' } as const

export const SPACE3D_TEXT = {
  /** 사이드바 「Space 도면」 상자의 켜기. */
  toggle: '3D 보기',
  toggleHelp: '층 도면을 3D 로 세워 걸어 다니며 봅니다. 벽 · 천장 높이와 설비 높이는 임의 값입니다.',
  lockFab: '층 도면에서 씁니다.',
  lockEdit: '배치 편집 중에는 쓰지 않습니다.',
  /** 3D 칸이 서는 동안 잠그는 도면 전용 토글(공식과 견주기 · 반입 일정)의 까닭. */
  lockIn3d: '3D 보기 중에는 쓰지 않습니다.',
  /** 칸의 접근성 이름 · 보는 법 두 칸. */
  paneLabel: '3D 층 보기',
  modeLabel: '보는 법',
  walk: '걷기',
  orbit: '둘러보기',
  help: [
    '**걷기** — `W` `A` `S` `D` · 방향키로 움직이고 `Q` `E` · ←/→ 로 돕니다. `Shift` 를 누르면 달립니다.',
    '칸을 누르면 마우스로 둘러봅니다(`Esc` 로 풂). 마우스를 잡지 못하는 창에서는 끌어서 둘러봅니다.',
    '바라본 설비 위에 그 설비의 데이터 창이 뜹니다.',
    '**둘러보기** — 끌어서 돌리고 휠로 가깝게 봅니다. 설비를 누르면 데이터 창, 빈 곳 · `Esc` 로 닫습니다.',
    '**통로** — 연결 층을 정한 문 · 반입구로 들어서면 그 층으로 옮깁니다.',
    '**지도** — `M`. 누른 곳으로 갑니다. 설비 찾기 `F`.',
  ].join('\n\n'),
  minimap: '작은 지도',
  /** 머리 조각 「지도」 단추 · 큰 지도의 접근성 이름. */
  map: '지도',
  /** 통로 표 — 큰 지도 · 3D 안내판의 「→ C1 2F」. */
  portalSign: (floor: string) => `→ ${floor}`,
  /** 데이터 창 — 거리 · 줄 접기. */
  distance: (meters: number) => `${meters} m`,
  more: (count: number) => `${count}줄 더 보기`,
  less: '접기',
  /** 알림 글. */
  portalLocked: (floor: string, why: string) => `${floor} · ${why}`,
  travelHeld: (floor: string) => `저장하지 않은 층 사용 편집이 있어 「${floor}」 층으로 옮기지 않았습니다.`,
  unavailable: '이 브라우저에서는 3D 를 그릴 수 없어 도면으로 돌아왔습니다.',
  contextLost: '3D 그리기가 멈춰 도면으로 돌아왔습니다.',
  loadFailed: '3D 보기를 불러오지 못해 도면으로 돌아왔습니다.',
  /** 큰 지도 「설비 찾기」 — 칸 이름 · 자리 글, 목록 이름, 빈 결과, 설비가 없는 층의 잠김 까닭(FAB 「설비 찾기」 칸과 같은 글), 설 자리가 없는 설비 알림. */
  find: '설비 찾기',
  findList: '설비 찾기 후보',
  findNone: '결과 없음',
  findLock: '찾을 설비가 없습니다',
  noStand: (name: string) => `「${name}」 앞에 설 빈 자리가 없어 옮기지 않았습니다.`,
} as const

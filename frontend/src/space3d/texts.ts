// Purpose: 3D 보기의 화면 글 한 벌 — 켜기 이름 · 잠김 까닭 · 풍선 · 지도 · 찾기 · 순회 · 기준일 · 알림 · 데이터 창 꼬리표 · 테 이름 · 개선 카드 핀을 한 곳에 둔다.
// 글은 쉬운 말이다. 설명 · 조작법은 풍선(help)과 Guide 몫이고 화면에 늘 띄우지 않는다(UI-TXT-01). 상태 글은 알림(알림창 · Alarm)으로 간다.
import { DEFAULT_DAYS } from '../improve/query.ts'

/** 알림 코드 — 잠긴 통로 · 3D 를 끈 까닭 · 설 자리가 없는 설비. 층 사용 초안으로 옮기지 않은 경고는 층 목록 경고 코드(FL-03)를 그대로 쓴다. */
export const SPACE3D_CODES = { portal: 'SP3D-PORTAL', off: 'SP3D-OFF', stand: 'SP3D-STAND', held: 'FL-03' } as const

export const SPACE3D_TEXT = {
  /** 사이드바 「Space 도면」 상자의 켜기. */
  toggle: '3D 보기',
  toggleHelp: '층 도면을 3D 로 세워 걸어 다니며 봅니다. 벽 · 천장 높이와 설비 높이는 임의 값입니다. 도면에서 고른 설비 앞에서 시작하고, 끄면 보던 설비를 도면에서 고릅니다.',
  lockFab: '층 도면에서 씁니다.',
  lockEdit: '배치 편집 중에는 쓰지 않습니다.',
  /** 3D 칸이 서는 동안 잠그는 도면 전용 토글(공식과 견주기 · 반입 일정)의 까닭. */
  lockIn3d: '3D 보기 중에는 쓰지 않습니다.',
  /** 칸의 접근성 이름 · 보는 법 두 칸. */
  paneLabel: '3D 층 보기',
  modeLabel: '보는 법',
  walk: '걷기',
  orbit: '둘러보기',
  // 좁은 창(폭 360)에서도 풍선 높이 끝(tip.css 18.75rem)을 넘지 않게 짧게 둔다 — 풍선은 굴려 볼 수 없다. 지도의 나머지(빈 곳 · 설비 · 통로마다
  // 가는 자리 · 작은 지도)는 Guide 몫이다.
  help: [
    '**걷기** — `W` `A` `S` `D` · 방향키, 돌기 `Q` `E` · ←/→, 달리기 `Shift`. 칸을 누르면 마우스로 둘러봅니다(`Esc` 로 풂).',
    '**둘러보기** — 끌기 · 휠. 오른쪽 단추나 `Shift` 로 끌면 보는 곳을 옮기고, `0` 은 전체 보기입니다.',
    '**데이터 창** — 바라본(둘러보기는 누른) 설비 곁에 뜹니다.',
    '**통로** — 연결 층을 정한 문 · 반입구로 들어서면 옮깁니다.',
    '**지도** — `지도` · `M`. 누른 곳으로 갑니다. 설비 찾기 `F`, 순회 `N` 다음 · `P` 앞.',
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
  /** 순회 — 띠의 접근성 이름, 찾기 줄 「순회 시작」 과 그 풍선 · 잠김 까닭. */
  tour: '순회',
  tourStart: '순회 시작',
  tourStartHelp: (count: number) => `찾은 ${count}대를 차례로 봅니다.`,
  tourNeedTwo: '두 대 이상 찾으면 순회합니다.',
  /** 순회 띠 단추 글 · 켜진 단추 풍선(키 안내) · 끝에 닿아 잠긴 까닭. */
  tourPrev: '앞',
  tourNext: '다음',
  tourEnd: '끝내기',
  tourPrevHelp: '앞 설비로 · P',
  tourNextHelp: '다음 설비로 · N',
  tourEndHelp: '순회 끝내기',
  tourFirst: '첫 설비입니다.',
  tourLast: '마지막 설비입니다.',
  /** 순회 띠 값 — 지금 차례 / 모두, 지금 도면에 없는 설비(그 날 없거나 공정 조건에 걸러진 것) 표지 · 풍선(그 쪽 설비가 모두 없어 잠긴 「앞」 · 「다음」 의 까닭도 이 글), 지금
   * 차례 설비가 없을 때의 이름. */
  tourCount: (index: number, count: number) => `${index} / ${count}`,
  tourMissing: (count: number) => `없음 ${count}대`,
  tourMissingHelp: (names: readonly string[]) => `지금 도면에 없는 설비 — ${names.join(' · ')}. 차례에서 건너뜁니다.`,
  tourGone: (name: string) => `${name}(없음)`,
  /** 큰 지도 풍선에서 설비 이름 뒤에 붙는 차례 번호. */
  tourMark: (index: number) => `순회 ${index}`,
  /** 설비 테 이름 — 도면 범례 · 편집기 풍선과 같은 이름(UI-CON-02). */
  ring: { pre: '반입 전', exit: '반출/이설 예정' },
  /** 큰 지도 설비 풍선 — 이름 · 범례 · 단계 · 테 이름. */
  unitTag: (name: string, words: readonly string[]) => [name, ...words].join(' · '),
  /** 발치 기준일 칸 — 이름(묶음 · 날짜 칸 · 날짜 판 제목) · 하루 넘김 · 오늘 · 잠긴 까닭. */
  day: '기준일',
  dayPrev: '전날',
  dayNext: '다음 날',
  dayPrevHelp: '전날 · [',
  dayNextHelp: '다음 날 · ]',
  today: '오늘',
  todayHelp: '오늘로',
  isToday: '이미 오늘',
  dayFirst: '고를 수 있는 처음 날입니다',
  dayLast: '고를 수 있는 마지막 날입니다',
  /** 색 기준 「필요 단축」 의 값 칸 — 도면 고정 줄 「기준일 … · 오늘 고정」 과 같은 표지(까닭은 서버 글 asOfPinned 풍선). */
  pinned: (day: string) => `${day} · 오늘 고정`,
  /** 풍선(help) 끝에 붙는 기준일 줄 — 기준일 칸이 서고 고정이 아닐 때만. */
  helpDay: '**기준일** — `[` 하루 앞 · `]` 하루 뒤.',
  /** 발치 「전체 보기」 단추(둘러보기) · 그 풍선. */
  fit: '전체 보기',
  fitHelp: '층 전체 보기 · 0',
  /** 화면 읽기 프로그램이 설비 앞에 멈춘 뒤 한 번 읽는 글(보이지 않음) — 이름 · 범례 · 단계 · 테 이름 · 거리(둘러보기는 거리 없음). */
  said: (name: string, words: readonly string[], distance: string | null) => [name, ...words, ...(distance ? [distance] : [])].join(' · '),
  /** 화면 읽기 — 기준일이 바뀐 때 · 순회를 옮긴 때. */
  saidDay: (day: string) => `기준일 ${day}`,
  saidTour: (index: number, count: number, name: string, words: readonly string[]) => [`순회 ${index} / ${count}`, name, ...words].join(' · '),
  /** 발치 범례 줄의 접근성 이름. */
  legend: '범례',
  /** 개선 카드 — 머리 줄 켜기 · 발치 범위 칸 이름 · 작은 창(접근성 이름 · 전 · 후 사진 · 「자세히」 · 닫기). 조작법은 Guide 몫이다(풍선 높이 끝 — 위 help). */
  improve: '개선 카드',
  improveRange: '카드 기간',
  /** 범위 칸 칩 — 개선 지도 「기간」 칩과 같은 낱말(UI-CON-02). */
  improveFollow: { label: `${DEFAULT_DAYS}일`, group: '보는 날까지', aria: `보는 날까지 ${DEFAULT_DAYS}일` },
  pinWindow: '개선 카드 핀',
  pinBefore: '전',
  pinAfter: '후',
  pinDates: '날짜',
  pinDetail: '자세히',
  pinClose: '닫기',
  /** 핀 읽기 이름 — 「<번호> <제목> · <상태> · <분류>」(도면 핀과 같은 꼴 — 분류가 없으면 뺌). */
  pinLabel: (no: number, title: string, state: string, cat: string | null) => [[String(no), title].filter(Boolean).join(' '), state, ...(cat ? [cat] : [])].join(' · '),
  /** 덧표시 낱말 — 도면 풍선과 같은 낱말 · 차례(UI-CON-02). */
  mark: { stopped: '정지 중', delay: '지연', storage: '보관', offline: '운영 비가동', flag: '미확인(오늘 기준)' },
} as const

// Purpose: 카드 목록 화면 낱말 한 곳 — 칸 머리 · 상태 · 빈 표 · 단추 · 사이드바 칸 · 분류 목록 창 · 알림 글.
import type { ImproveState } from '../../improve/types.ts'

export const SCREEN = 'improve_cards'
/** 알림 줄의 화면 칸(Alarm 「그 화면으로」). */
export const PAGE = { title: '카드 목록', href: 'improve_cards' } as const

export const HEAD = {
  thumb: '사진',
  no: '번호',
  title: '제목',
  floor: '층',
  place: '자리',
  cat: '분류',
  state: '상태',
  before: '전 날짜',
  after: '후 날짜',
  author: '쓴 사람',
  offPlan: '도면 밖',
} as const

/** 「도면 밖」 칸 머리 풍선 — 표에 보이는 표지의 뜻(숨은 데이터 안내 — UI-TXT-04). */
export const OFF_PLAN_HELP = '지금 공식 도면에서 그 자리 · 그 층이 빠진 카드 — 개선 지도에는 핀이 서지 않는다'

export const STATE_TEXT: Record<ImproveState, string> = { doing: '진행 중', done: '완료' }
export const NO_CATEGORY = '분류 없음'

/** 빈 표 한 줄(UI-LAY-10 — 무엇이 없는지만). */
export const EMPTY = { none: '개선 카드 없음', off: '개선 카드 저장소 없음' } as const

export const ACTION = {
  xlsx: '엑셀',
  categories: '분류 목록',
} as const

export const FIELD = {
  range: '기간',
  floors: '층',
  q: '찾기',
  hidden: '숨긴 카드',
  /** 기간 칩 — 오늘까지 기본 범위(서버 기본과 같은 셈) · 범위 없이. */
  chipRecent: '30일',
  chipRecentGroup: '오늘까지',
  chipRecentAria: '오늘까지 30일',
  chipAll: '전체',
  /** 범위를 싣지 않은 칸 글. */
  all: '전체',
  /** 층 · 찾기 값 칸 글. */
  allFloors: '전체',
  noWords: '없음',
  count: (n: number) => `${n}개`,
  apply: '적용',
} as const

export const WINDOW = {
  title: '분류 목록',
  apply: '적용',
  add: '＋ 분류',
  name: '이름',
  letter: '글자',
  up: '위로',
  down: '아래로',
  retired: '숨김',
  /** 줄 접근성 이름 — 「분류 n」. */
  row: (index: number) => `분류 ${index + 1}`,
  /** 「＋ 분류」 잠긴 까닭(40줄). */
  full: (max: number) => `분류는 ${max}개까지입니다`,
  /** 「적용」 잠긴 까닭 — 고친 것이 없음. */
  same: '바뀐 것이 없습니다',
} as const

/** 끈 서버(404 improve_off) 멈춤의 HOME 링크 글 — 서버 pending_view.HOME_LINK_LABEL 과 같다(숨긴 구현 중 멈춤은 서버가 싣는다). */
export const HOME_TEXT = 'HOME 으로'

/** 미리보기 사진을 못 받았을 때 알림(IM-09 — 같은 화면 한 번). */
export const THUMB_FAILED = '미리보기 사진을 받지 못했습니다 — 잠시 뒤 다시 불러오세요'

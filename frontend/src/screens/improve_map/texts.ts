// Purpose: 개선 지도 화면 글 — 화면 이름 · 「카드 넣기」 · 옆 판 이름 · 빈 옆 판 값 한 줄 · 기간 칩 · 보기 종류 상자 · 섬 낱말(범례 · 상태 · 묶음 · 분류 없음 · 구역 밖 · 도면 밖).
import { DEFAULT_DAYS } from '../../improve/query.ts'

export const SCREEN = 'improve_map'
export const TITLE = '개선 지도'
export const PAGE = { title: TITLE, href: SCREEN } as const
/** 이 화면 주소 — 넘어온 인자는 이 주소일 때만 읽는다(숨은 탭이 남의 주소를 읽지 않게). */
export const MAP_PATH = '/improve_map'

export const MAP_TEXT = {
  add: '카드 넣기',
  fabWhy: '층을 열어 넣습니다',
  rail: '카드 창',
  noCard: '고른 카드 없음',
  range: '기간',
  followLabel: `${DEFAULT_DAYS}일`,
  followGroup: '보는 날까지',
  followAria: `보는 날까지 ${DEFAULT_DAYS}일`,
  editsName: '개선 카드',
  editsTop: '개선 카드 저장 전',
} as const

/** 사이드바 화면 조작 상자 「개선 지도」 — 보기 종류(층 보기만). */
export const VIEW_TEXT = { box: '개선 지도', label: '보기 종류', pin: '핀', density: '밀도', zone: '구역' } as const

/** 섬 data 개선 칸의 낱말(words — 범례 · 상태 · 묶음 · 분류 없음 · 구역 범례 끝 · 도면 밖 가장자리 표지). */
export const ISLAND_WORDS = { doing: '진행 중', done: '완료', cluster: '카드', none: '분류 없음', legend: '개선 카드', outside: '구역 밖', off: '도면 밖' } as const

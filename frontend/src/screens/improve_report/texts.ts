// Purpose: 개선 보고 화면 낱말 한 곳 — 작업 줄 단추 · 사이드바 칸 · 쪽 머리 · 타일 · 목록 · 사진 마크 · 알림 글.
import { DEFAULT_DAYS } from '../../improve/query.ts'
import type { ImproveState } from '../../improve/types.ts'

export const SCREEN = 'improve_report'
/** 알림 줄의 화면 칸(Alarm 「그 화면으로」). */
export const PAGE = { title: '개선 보고', href: 'improve_report' } as const

export const ACTION = {
  print: 'PDF · 인쇄',
  mail: '메일 글 복사',
  /** 복사가 된 뒤 잠깐 바뀌는 단추 글. */
  copied: '복사함',
  xlsx: '엑셀',
} as const

export const FIELD = {
  range: '기간',
  /** 기간 칩 — 오늘까지 기본 범위(서버 기본과 같은 셈). */
  chipRecent: `${DEFAULT_DAYS}일`,
  chipRecentGroup: '오늘까지',
  chipRecentAria: `오늘까지 ${DEFAULT_DAYS}일`,
} as const

/** 복사가 막힌 곳(보안 연결 아님 · DRM)에서 펴는 읽기 전용 칸(UI-NTF-04). */
export const MAIL_WINDOW = { title: '메일 글', field: '메일 글' } as const

/** 미리 보기 자리 이름(읽기 도구). */
export const PREVIEW_LABEL = '개선 보고 A4 미리 보기'

export const EMPTY = { off: '개선 카드 저장소 없음' } as const

export const STATE_TEXT: Record<ImproveState, string> = { doing: '진행 중', done: '완료' }

/** 쪽 안 글 — 쪽 머리 · 타일 · 막대 · 그림 · 목록 · 마크. */
export const SHEET = {
  title: '개선 보고',
  doneTitle: '완료 — 전 · 후',
  listsTitle: '진행 중 · 카드 목록',
  made: (day: string) => `만든 날 ${day}`,
  /** 기간 끝이 오늘 뒤일 때 — 핀 · 상태를 본 날(min(끝, 오늘)). */
  viewDay: (day: string) => `보는 날 ${day}`,
  total: '개선',
  done: '완료',
  doing: '진행 중',
  started: '그중 새로 시작',
  byFloor: '층별',
  byCat: '분류별',
  sketches: '층 도면',
  doneList: (n: number) => `완료 ${n}`,
  doingList: (n: number) => `진행 중 ${n}`,
  listed: (n: number) => `기간에 든 카드 ${n}`,
  noDone: '완료 없음',
  noDoing: '진행 중 없음',
  before: '전',
  after: '후',
  noCategory: '분류 없음',
  author: (name: string) => `쓴 사람 ${name}`,
  /** 대표 사진이 없는 칸 · 끝내 읽지 못한 사진(UI-DAT-06 — 빈칸과 못 읽음을 가른다) · 아직 받지 못한 사진(미리 보기만). */
  noPhoto: '사진 없음',
  photoMissing: '사진 못 읽음',
  photoLater: '사진 받지 못함',
  /** 글을 읽지 못한 카드(답 unreadable). */
  textMissing: '글 못 읽음',
  listName: { done: '완료', doing: '진행 중', listed: '카드 목록' },
  folio: (page: number, pages: number) => `${page} / ${pages}`,
  /** 앞 쪽에서 이어진 목록 · 카드(쪽 아래 번호 줄 왼쪽). */
  continues: (what: string) => `${what} 이어짐`,
} as const

/** 알림 글 — 장 수 · 카드 수를 싣는다. */
export const NOTICE = {
  /** IM-09 — 일시 실패가 남아 인쇄하지 않음. */
  later: (n: number) => `개선 사진 ${n}장을 받지 못해 인쇄하지 않았습니다 — 잠시 뒤 다시 누르세요`,
  /** IM-10 — 끝내 읽지 못한 사진을 마크로 찍음. */
  missing: (n: number) => `개선 사진 ${n}장을 읽지 못해 「${SHEET.photoMissing}」 마크로 찍었습니다`,
  /** IM-08 — 글을 읽지 못한 카드. */
  unreadable: (n: number) => `개선 카드 ${n}장의 글을 읽지 못했습니다`,
  /** 인쇄 문서를 짓지 못함 · 기다림 마감. */
  printFailed: '인쇄 문서를 짓지 못했습니다 — 다시 누르세요',
  /** 보고를 받기 전에 머리 띠 Print 를 누름. */
  reading: '보고를 읽는 중입니다 — 보고가 선 뒤 다시 누르세요',
  /** 보고를 한 번도 받지 못한 채(본문 「데이터 Error」) 머리 띠 Print 를 누름. */
  unread: '보고를 읽지 못해 인쇄할 것이 없습니다',
} as const

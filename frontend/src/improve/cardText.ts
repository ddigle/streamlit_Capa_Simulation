// Purpose: 카드 창 글 · 날짜 판정 · 초안 견줌 · 알림 꼴 고치기 — 순수 셈이다. 날짜 거부 글과 서버 거부 글 몇은 서버(services/improve_range.check_dates · api/improve_gate.REFUSED_TEXTS)와 같은 글이고 pytest 가 맞댄다.
import type { AlertNote } from '../api/types.ts'
import type { EditBody } from './api.ts'
import type { ImproveCard, ImproveCategory, ImproveState } from './types.ts'

export const CARD_TEXT = {
  window: '카드 창',
  title: '제목',
  text: '글',
  cat: '분류',
  before: '전 날짜',
  after: '후 날짜',
  beforePhotos: '전 사진',
  afterPhotos: '후 사진',
  addBefore: '＋ 전 사진',
  addAfter: '＋ 후 사진',
  save: '저장',
  cancel: '취소',
  close: '닫기',
  edit: '고치기',
  hide: '숨기기',
  restore: '되살리기',
  purge: '영구 지우기',
  removePhoto: '사진 빼기',
  restorePhoto: '되살리기',
  dropStaged: '고른 사진 빼기',
  removed: '뺀 사진',
  place: '자리',
  author: '쓴 사람',
  noCat: '분류 없음',
  hidden: '숨긴 카드',
  openMap: '개선 지도에서 열기',
  photo: '사진',
  /** 되돌리기 어려운 것의 풍선(UI-NTF-09) — 숨기기 · 사진 빼기. */
  adminBack: '관리자만 30일 안 되살림',
  titleBlank: '제목을 적으세요',
  photoLocked: '층을 열어 올립니다',
  leaveTitle: '저장하지 않은 카드',
  leaveLost: '쓰던 카드 글과 고른 사진이 사라집니다',
  leaveMove: '버리고 이동',
  leaveClose: '버리고 닫기',
} as const

export const STATE_WORDS: Record<ImproveState, string> = { doing: '진행 중', done: '완료' }

/** 날짜 거부 글 — 서버 check_dates 와 같은 차례 · 같은 글. */
export const DATE_TEXTS = {
  before_missing: '전 날짜를 적으세요',
  before_future: '전 날짜는 오늘보다 뒤일 수 없습니다',
  after_no_photo: '후 날짜는 후 사진을 붙인 뒤에 적습니다',
  after_early: '후 날짜는 전 날짜보다 앞일 수 없습니다',
} as const

/** 화면이 미리 막는 서버 거부 글(REFUSED_TEXTS 의 그 칸). */
export const REFUSED_TEXTS = {
  photos_full: '그쪽 사진은 3장까지입니다',
  off_plan: '도면 안을 눌러 넣으세요',
} as const

export type DateProblem = { field: 'before' | 'after'; code: keyof typeof DATE_TEXTS; text: string }

/** 전 · 후 날짜 검사 — 처음 어긋난 하나(없으면 null). 날짜는 "YYYY-MM-DD" 라 글 견줌이 날 견줌이다. */
export function checkDates(before: string | null, after: string | null, today: string, hasAfterPhoto: boolean): DateProblem | null {
  const problem = (field: DateProblem['field'], code: DateProblem['code']): DateProblem => ({ field, code, text: DATE_TEXTS[code] })
  if (!before) return problem('before', 'before_missing')
  if (before > today) return problem('before', 'before_future')
  if (!after) return null
  if (!hasAfterPhoto) return problem('after', 'after_no_photo')
  if (after < before) return problem('after', 'after_early')
  return null
}

export type CardForm = { title: string; text: string; cat: number | null; before: string | null; after: string | null }

export function emptyForm(today: string): CardForm {
  return { title: '', text: '', cat: null, before: today, after: null }
}

export function formOf(card: ImproveCard): CardForm {
  return { title: card.title, text: card.text, cat: card.cat, before: card.before, after: card.after }
}

export function sameForm(a: CardForm, b: CardForm): boolean {
  return a.title === b.title && a.text === b.text && a.cat === b.cat && a.before === b.before && a.after === b.after
}

/** 고치기 본문 — 바뀐 칸만 싣고 판(rev)은 지금 카드의 것. */
export function editBody(card: ImproveCard, form: CardForm): EditBody {
  const body: EditBody = { rev: card.rev }
  if (form.title.trim() !== card.title) body.title = form.title.trim()
  if (form.text !== card.text) body.text = form.text
  if (form.cat !== card.cat) body.cat = form.cat
  if (form.before !== card.before && form.before) body.before = form.before
  if (form.after !== card.after) body.after = form.after
  return body
}

export function changedFields(body: EditBody): number {
  return Object.keys(body).filter((name) => name !== 'rev').length
}

/** 서버가 한 번 지어 준 알림 꼴을 다시 낼 때 — 같은 id 는 이 탭에서 한 번만 뜨므로 id 를 걷는다. */
export function freshNote(note: AlertNote): AlertNote {
  const copy = { ...note }
  delete copy.id
  return copy
}

/** 일부 사진 실패 알림 — 글의 「{n}」 을 장 수로. */
export function partialNote(note: AlertNote, count: number): AlertNote {
  const fill = (text: string) => text.replaceAll('{n}', String(count))
  return { ...freshNote(note), short: fill(note.short), full: fill(note.full) }
}

/** 쓰기 거절에 서버 알림이 없을 때 — 등급 · 없음 · 너무 새 판은 경고(FL-03), 그 밖은 실패(FL-04). */
export function fallbackNote(status: number, code: string | null, message: string | null): AlertNote {
  const text = message ?? code ?? String(status)
  const warn = status === 401 || status === 403 || status === 404 || code === 'gone' || code === 'too_new'
  return { code: warn ? 'FL-03' : 'FL-04', kind: 'event', level: warn ? 'check' : 'error', short: text, full: text }
}

/** 분류 고르기 선택지 — 숨긴 분류는 지금 카드가 쥔 것만 남긴다. */
export function catOptions(categories: readonly ImproveCategory[], held: number | null): ImproveCategory[] {
  return [...categories].filter((item) => !item.retired || item.id === held).sort((a, b) => a.order - b.order)
}

export function catLabel(item: ImproveCategory): string {
  return `${item.letter} ${item.name}`
}

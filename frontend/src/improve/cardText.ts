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
  /** 사진을 못 받았을 때 알림(IM-09 — 카드 목록 미리보기 알림의 짝, 같은 화면 한 번). */
  photoFailed: '사진을 받지 못했습니다 — 잠시 뒤 카드를 다시 여세요',
  /** 판이 달라 다시 읽은 카드에서 쓰던 칸을 남도 고침 — {fields} 는 칸 이름. */
  clashed: '다른 사람도 고친 칸: {fields} — 지금 값을 보고 다시 저장하세요',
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
  cat_unknown: '분류를 고르세요',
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

/** 고치기 칸 이름 — 겹친 칸 알림이 부르는 이름. */
export const FORM_FIELDS = ['title', 'text', 'cat', 'before', 'after'] as const
export type FormField = (typeof FORM_FIELDS)[number]
const FIELD_NAMES: Record<FormField, string> = {
  title: CARD_TEXT.title,
  text: CARD_TEXT.text,
  cat: CARD_TEXT.cat,
  before: CARD_TEXT.before,
  after: CARD_TEXT.after,
}

/** 고치기 본문 — 사용자가 손댄 칸(`base` 는 「고치기」 를 누를 때의 폼)만, 그 가운데 지금 카드와 다른 것만 싣고 판(rev)은 지금 카드의 것.
 *  손대지 않은 칸은 고치는 동안 카드가 바뀌어도(사진 쓰기 답 · 판이 달라 다시 읽음) 싣지 않는다 — 남의 고침 · 서버가 채운 후 날짜를 덮지 않게. */
export function editBody(card: ImproveCard, form: CardForm, base: CardForm): EditBody {
  const body: EditBody = { rev: card.rev }
  const touched = (field: FormField) => form[field] !== base[field]
  if (touched('title') && form.title.trim() !== card.title) body.title = form.title.trim()
  if (touched('text') && form.text !== card.text) body.text = form.text
  if (touched('cat') && form.cat !== card.cat) body.cat = form.cat
  if (touched('before') && form.before && form.before !== card.before) body.before = form.before
  if (touched('after') && form.after !== card.after) body.after = form.after
  return body
}

/** 고치는 동안 카드가 바뀌었을 때(사진 쓰기 답 · 판이 달라 다시 읽음) 폼을 새 카드에 맞춘다 — 손대지 않은 칸은 새 값으로 옮기고,
 *  손댄 칸은 쓰던 값을 둔 채 기준만 새 값으로 옮긴다. 손댄 칸을 남도 다른 값으로 고쳤으면 `clashed` 에 싣는다(부르는 쪽이 알린다).
 *  후 사진이 0장이 되면 서버가 후 날짜를 비우므로 폼도 비운다 — 그 칸은 후 사진이 없으면 잠겨 사용자가 비울 길이 없다. */
export function rebaseForm(form: CardForm, base: CardForm, next: ImproveCard): { form: CardForm; base: CardForm; clashed: FormField[] } {
  const fresh = formOf(next)
  const outForm: CardForm = { ...form }
  const outBase: CardForm = { ...base }
  const clashed: FormField[] = []
  const take = <K extends FormField>(field: K) => {
    if (form[field] === base[field]) {
      outForm[field] = fresh[field]
      outBase[field] = fresh[field]
      return
    }
    if (fresh[field] === base[field]) return
    if (fresh[field] !== form[field]) clashed.push(field)
    outBase[field] = fresh[field]
  }
  for (const field of FORM_FIELDS) take(field)
  if (!next.photos.after.length) {
    outForm.after = null
    outBase.after = null
  }
  return { form: outForm, base: outBase, clashed }
}

/** 판이 달라 다시 읽은 카드에서 사용자가 손댄 칸을 남도 고쳤을 때 — 어느 칸인지 한 줄(다시 저장하면 쓰던 값이 그 칸을 덮는다). */
export function clashNote(fields: readonly FormField[]): AlertNote {
  const text = CARD_TEXT.clashed.replace('{fields}', fields.map((field) => FIELD_NAMES[field]).join(' · '))
  return { code: 'IM-07', kind: 'event', level: 'check', short: text, full: text }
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

/** 분류를 꼭 골라야 하는가 — 숨기지 않은 분류가 하나라도 있으면(서버 `_check_cat` 의 live 와 같은 판정). 비면 「분류 없음」(null)이다. */
export function catRequired(categories: readonly ImproveCategory[]): boolean {
  return categories.some((item) => !item.retired)
}

/** 자리 줄 — 층 이름 · 그때 이름 가운데 빈 것은 빼고 「 · 」 로 잇는다(그때 이름이 비면 층 이름만). */
export function placeLine(floor: string, place: string | null | undefined): string {
  return [floor, place ?? ''].filter((part) => part.trim()).join(' · ')
}

/** 분류 고르기 선택지 — 숨긴 분류는 지금 카드가 쥔 것만 남긴다. */
export function catOptions(categories: readonly ImproveCategory[], held: number | null): ImproveCategory[] {
  return [...categories].filter((item) => !item.retired || item.id === held).sort((a, b) => a.order - b.order)
}

export function catLabel(item: ImproveCategory): string {
  return `${item.letter} ${item.name}`
}

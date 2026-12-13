// Purpose: 붙여넣기 창 크기 셈 · 기억 한 벌(지금 paste_window 잣대) — 폭 · 글 칸 높이 맞춤, 끈 크기, 그 브라우저 기억 칸, 창 상자에 크기를 칠하고 걷는 자.
// 잣대: 끌면 창 폭(가운데 놓인 창이라 손 이동의 두 배)과 글 칸 높이(손 이동만큼)가 따르고, 손을 떼면 그 브라우저 localStorage
// (「capa-paste-size:<칸>」 — 같은 꼴 창이 한 크기를 함께 씀, 읽기 · 쓰기 모두 try/catch)에 적는다. 두 번 누르면 기본 크기로 돌아가고 기억을
// 지운다. 폭은 [min(360, 창 − 32), 창 − 32], 글 칸은 [100, 창 높이 − 글 칸 밖 높이]. 서버로 보내지 않는 보기 상태다.

export const PASTE_SIZE_PREFIX = 'capa-paste-size:'
export const PASTE_HANDLE_LABEL = '창 크기 조절 — 끌거나 방향키로, 두 번 누르면 기본 크기'
export const PASTE_KEY_STEP = 40
const MIN_WIDTH = 360
const MIN_TEXT = 100
const VIEWPORT_GUTTER = 32
/** 글 칸 밖 높이의 기본값 — 글 칸이 아직 없어 잴 수 없을 때만. */
const WINDOW_CHROME = 230
/** 글 칸(과 그 아래 마지막 칸) 아래 창 여백과 창 · 화면 사이 틈. */
const FORM_BOTTOM_GAP = 32

export type PasteSize = { width: number; text: number }
export type Axes = { x: boolean; y: boolean }

/** 창 폭 · 글 칸 높이를 화면 안으로. `chrome` 은 화면 위 끝부터 글 칸 아래까지 글 칸 밖 높이. */
export function clampSize(size: PasteSize, viewport: { width: number; height: number }, chrome = WINDOW_CHROME): PasteSize {
  const maxWidth = Math.max(MIN_WIDTH, viewport.width - VIEWPORT_GUTTER)
  const maxText = Math.max(MIN_TEXT, viewport.height - chrome)
  const within = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))
  return {
    width: Math.round(within(size.width, Math.min(MIN_WIDTH, maxWidth), maxWidth)),
    text: Math.round(within(size.text, MIN_TEXT, maxText)),
  }
}

/** 끈 만큼의 크기 — 폭은 손 이동의 두 배, 글 칸은 손 이동만큼. */
export function dragSize(start: PasteSize, delta: { x: number; y: number }, axes: Axes): PasteSize {
  return { width: axes.x ? start.width + 2 * delta.x : start.width, text: axes.y ? start.text + delta.y : start.text }
}

export function parseSize(raw: string | null): PasteSize | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<PasteSize> | null
    if (value && typeof value.width === 'number' && Number.isFinite(value.width) && typeof value.text === 'number' && Number.isFinite(value.text)) {
      return { width: value.width, text: value.text }
    }
  } catch {
    return null
  }
  return null
}

export function loadSize(key: string): PasteSize | null {
  try {
    return parseSize(window.localStorage.getItem(PASTE_SIZE_PREFIX + key))
  } catch {
    return null
  }
}

export function saveSize(key: string, size: PasteSize | null): void {
  try {
    if (size) window.localStorage.setItem(PASTE_SIZE_PREFIX + key, JSON.stringify(size))
    else window.localStorage.removeItem(PASTE_SIZE_PREFIX + key)
  } catch {
    // 저장을 못 하면 이 창에서만 유지한다.
  }
}

/** 칠하기 전 서식(걷을 때 되돌린다) — DOM 표지 대신 기억해 창 짜임을 늘리지 않는다. */
const bases = new WeakMap<HTMLElement, { width: string; max: string; height: string }>()

/**
 * 창 상자 하나의 크기 칠하기 — 글 칸은 창 안 첫 <textarea>, `last` 는 글 칸 밖 높이를 잴 때 글 칸 아래 마지막 칸(없으면 글 칸).
 * 폭을 먼저 입혀 작업 줄 접힘이 정해진 뒤 글 칸 밖 높이를 잰다. 걷으면 칠하기 전 서식으로 돌아간다.
 */
export function pasteSizer(dialog: HTMLElement, last?: string) {
  const viewport = () => ({ width: window.innerWidth, height: window.innerHeight })
  const text = () => dialog.querySelector<HTMLTextAreaElement>('textarea')
  const measured = (): PasteSize => {
    const area = text()
    return { width: dialog.getBoundingClientRect().width || MIN_WIDTH, text: area ? area.getBoundingClientRect().height || MIN_TEXT : MIN_TEXT }
  }
  const outside = (): number => {
    const area = text()
    if (!area) return WINDOW_CHROME
    const rect = area.getBoundingClientRect()
    const tail = last ? dialog.querySelector<HTMLElement>(last) : null
    const bottom = tail ? tail.getBoundingClientRect().bottom : rect.bottom
    return Math.ceil(bottom + dialog.scrollTop - rect.height + FORM_BOTTOM_GAP)
  }
  const paint = (size: PasteSize): PasteSize => {
    const area = text()
    if (!bases.has(dialog)) {
      bases.set(dialog, { width: dialog.style.width, max: dialog.style.maxWidth, height: area?.style.height ?? '' })
      dialog.setAttribute('data-paste-sized', '')
    }
    dialog.style.width = `min(${clampSize(size, viewport()).width}px, calc(100vw - ${VIEWPORT_GUTTER}px))`
    dialog.style.maxWidth = `calc(100vw - ${VIEWPORT_GUTTER}px)`
    const fitted = clampSize(size, viewport(), outside())
    if (area) area.style.height = `${fitted.text}px`
    return fitted
  }
  const unpaint = () => {
    const base = bases.get(dialog)
    if (!base) return
    const area = text()
    dialog.style.width = base.width
    dialog.style.maxWidth = base.max
    if (area) area.style.height = base.height
    bases.delete(dialog)
    dialog.removeAttribute('data-paste-sized')
  }
  return { measured, paint, unpaint }
}

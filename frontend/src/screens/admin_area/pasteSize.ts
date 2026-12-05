// Purpose: Admin 「Excel 붙여넣기」 창 크기 조절 · 기억 — 지금 paste_window(창 오른쪽 아래 손잡이 · 변 둘)와 같은 셈(최소 폭 360 · 글 칸 100 · 창 안 32px 틈, 끌면 폭은 손 이동의 두 배 · 글 칸은 손 이동만큼,
// 두 번 누르면 기본 크기, 모서리 손잡이는 방향키 40px). 값은 창 요소의 CSS 변수(--adm-paste-w · --adm-paste-text-h)와 data-sized 에만 쓰고 서버로 보내지 않는다 —
// 그 브라우저의 localStorage(지금 키 「capa-paste-size:paste」, 읽기 · 쓰기 모두 try/catch)가 다음 창을 연 때의 값이다. 이 화면 안 Dialog(size="paste")만 쓴다.

export const PASTE_SIZE_STORAGE_KEY = 'capa-paste-size:paste'
export const PASTE_HANDLE_LABEL = '창 크기 조절 — 끌거나 방향키로, 두 번 누르면 기본 크기'
const MIN_WIDTH = 360
const MIN_TEXT = 100
const VIEWPORT_GUTTER = 32
/** 글 칸 밖 높이의 기본값 — 글 칸이 아직 없어 잴 수 없을 때만(지금 WINDOW_CHROME). */
const WINDOW_CHROME = 230
/** 글 칸 · 확인 체크 아래 창 여백과 창 · 화면 사이 틈(지금 FORM_BOTTOM_GAP). */
const FORM_BOTTOM_GAP = 32
export const PASTE_KEY_STEP = 40

export type PasteSize = { width: number; text: number }
export type Axes = { x: boolean; y: boolean }

/** 글 칸의 끝은 창의 글 칸 · 확인 체크가 화면 안에 들 만큼이다(`chrome` — 화면 위 끝부터 그 칸들 아래까지 글 칸 밖 높이). */
export function clampPasteSize(size: PasteSize, viewport: { width: number; height: number }, chrome: number = WINDOW_CHROME): PasteSize {
  const maxWidth = Math.max(MIN_WIDTH, viewport.width - VIEWPORT_GUTTER)
  const maxText = Math.max(MIN_TEXT, viewport.height - chrome)
  const within = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value))
  return {
    width: Math.round(within(size.width, Math.min(MIN_WIDTH, maxWidth), maxWidth)),
    text: Math.round(within(size.text, MIN_TEXT, maxText)),
  }
}

/** 창은 가운데 놓여 양쪽으로 넓어지므로 손 이동의 두 배가 폭이다. 위는 그대로라 글 칸은 손 이동만큼이다. */
export function dragPasteSize(start: PasteSize, delta: { x: number; y: number }, axes: Axes): PasteSize {
  return {
    width: axes.x ? start.width + 2 * delta.x : start.width,
    text: axes.y ? start.text + delta.y : start.text,
  }
}

export function parsePasteSize(raw: string | null): PasteSize | null {
  if (!raw) return null
  try {
    const value = JSON.parse(raw) as Partial<PasteSize> | null
    if (value && Number.isFinite(value.width) && Number.isFinite(value.text)) return { width: Number(value.width), text: Number(value.text) }
  } catch {
    return null
  }
  return null
}

export function loadPasteSize(): PasteSize | null {
  try {
    return parsePasteSize(window.localStorage.getItem(PASTE_SIZE_STORAGE_KEY))
  } catch {
    return null
  }
}

export function savePasteSize(size: PasteSize | null): void {
  try {
    if (size) window.localStorage.setItem(PASTE_SIZE_STORAGE_KEY, JSON.stringify(size))
    else window.localStorage.removeItem(PASTE_SIZE_STORAGE_KEY)
  } catch {
    // 저장을 못 하면 이 창에서만 유지한다.
  }
}

const TEXT_SELECTOR = '.adm-paste-text'
const LAST_SELECTOR = '.adm-paste-confirm'

/** 창 하나의 크기 칠하기 — 지금 paste_window install 의 paint · unpaint · measured · outsideText 와 같은 차례(폭을 먼저 입혀 작업 줄 접힘이 정해진 뒤 글 칸 밖 높이를 잰다). */
export function pasteSizer(dialog: HTMLElement) {
  const viewport = () => ({ width: window.innerWidth, height: window.innerHeight })
  const text = () => dialog.querySelector<HTMLElement>(TEXT_SELECTOR)
  const measured = (): PasteSize => {
    const area = text()
    return { width: dialog.getBoundingClientRect().width, text: area ? area.getBoundingClientRect().height : MIN_TEXT }
  }
  const outsideText = () => {
    const area = text()
    if (!area) return WINDOW_CHROME
    const rect = area.getBoundingClientRect()
    const last = dialog.querySelector<HTMLElement>(LAST_SELECTOR)
    const bottom = last ? last.getBoundingClientRect().bottom : rect.bottom
    return Math.ceil(bottom + dialog.scrollTop - rect.height + FORM_BOTTOM_GAP)
  }
  const paint = (size: PasteSize): PasteSize => {
    // 크기 서식이 걸리는 순간 글 칸 높이가 있어야 한다 — 없으면 재는 사이 글 칸이 접혀 창 스크롤이 튄다.
    if (!dialog.hasAttribute('data-sized')) {
      dialog.style.setProperty('--adm-paste-text-h', `${measured().text}px`)
      dialog.setAttribute('data-sized', '')
    }
    dialog.style.setProperty('--adm-paste-w', `${clampPasteSize(size, viewport()).width}px`)
    const fitted = clampPasteSize(size, viewport(), outsideText())
    dialog.style.setProperty('--adm-paste-text-h', `${fitted.text}px`)
    return fitted
  }
  const unpaint = () => {
    dialog.style.removeProperty('--adm-paste-w')
    dialog.style.removeProperty('--adm-paste-text-h')
    dialog.removeAttribute('data-sized')
  }
  return { root: dialog, measured, paint, unpaint }
}

// Purpose: 개선 보고 숨은 문서 틀 — 쪽 CSS 만 단 빈 srcdoc iframe 하나를 열어 칸을 재고(글꼴이 선 뒤), 인쇄 때는 쪽을 지어 사진 · 글꼴이 다 선 뒤 그 창의 인쇄를 부른다.
// @page(쪽 크기 · 여백 0)는 이 숨은 인쇄 문서 안에만 있다 — 앱 전역 @page · 줄인 미리 보기가 종이로 나가지 않는다. 기다림에는 마감이 있다.
import type { Section } from './paginate.ts'
import { PRINT_CSS, SHEET_CSS, adoptSheetCss, measureSections, type SheetInput } from './sheet.ts'
import type { SpecSection } from './specs.ts'

/** 재는 문서 · 인쇄 문서가 서기까지(글꼴 포함) 마감. */
export const FRAME_LIMIT_MS = 5_000
/** 인쇄 문서의 사진 · 글꼴이 다 서기까지 마감 — 넘으면 찍지 않는다. */
export const PRINT_READY_LIMIT_MS = 15_000

type Frame = { frame: HTMLIFrameElement; doc: Document; win: Window; close: () => void }

/** 마감 안에 끝나면 그 값, 넘으면 fallback. */
async function within<T>(work: Promise<T>, ms: number, fallback: T): Promise<T> {
  let timer = 0
  const late = new Promise<T>((resolve) => {
    timer = window.setTimeout(() => resolve(fallback), ms)
  })
  try {
    return await Promise.race([work, late])
  } finally {
    window.clearTimeout(timer)
  }
}

/** 빈 문서 — 쪽 CSS 는 문서가 선 뒤 만든 서식표로 단다(adoptSheetCss — 인라인 <style> 이 막힌 곳에서도). */
const SOURCE = '<!doctype html><html lang="ko"><head><meta charset="utf-8"></head><body></body></html>'

/** 보이지 않고 눌림도 받지 않는 용지 크기 틀을 연다(문서가 서면 풀림 · 마감이면 걷고 거절). */
function openFrame(css: string): Promise<Frame> {
  const frame = document.createElement('iframe')
  frame.setAttribute('aria-hidden', 'true')
  frame.setAttribute('tabindex', '-1')
  frame.dataset.testid = 'improve-report-frame'
  Object.assign(frame.style, { position: 'fixed', right: '0', bottom: '0', width: '210mm', height: '297mm', border: '0', opacity: '0', pointerEvents: 'none' })
  const close = () => frame.remove()
  const opened = new Promise<Frame>((resolve, reject) => {
    frame.addEventListener(
      'load',
      () => {
        const doc = frame.contentDocument
        const win = frame.contentWindow
        if (doc && win) {
          adoptSheetCss(doc, css)
          resolve({ frame, doc, win, close })
        } else reject(new Error('frame'))
      },
      { once: true },
    )
  })
  frame.srcdoc = SOURCE
  document.body.append(frame)
  return within<Frame | null>(opened, FRAME_LIMIT_MS, null).then((got) => {
    if (got) return got
    close()
    throw new Error('frame')
  })
}

async function fontsReady(doc: Document): Promise<void> {
  try {
    await doc.fonts?.ready
  } catch {
    // 글꼴 판이 없는 문서 — 시스템 글꼴 그대로.
  }
}

/** 그림 하나가 서기를 기다린다 — complete && naturalWidth > 0 이면 decode() 까지. 깨진 그림이면 거짓. */
async function imageReady(image: HTMLImageElement): Promise<boolean> {
  if (!image.complete) {
    await new Promise<void>((resolve) => {
      image.addEventListener('load', () => resolve(), { once: true })
      image.addEventListener('error', () => resolve(), { once: true })
    })
  }
  if (!(image.complete && image.naturalWidth > 0)) return false
  try {
    await image.decode()
  } catch {
    // 이미 그려진 그림은 decode 거절이어도 찍힌다(complete · naturalWidth 로 넉넉).
  }
  return true
}

/** 문서의 그림 모두 · 글꼴이 마감 안에 섰나. */
export async function documentReady(doc: Document, limitMs: number): Promise<boolean> {
  const work = Promise.all([...doc.querySelectorAll('img')].map(imageReady)).then(async (all) => {
    await fontsReady(doc)
    return all.every(Boolean)
  })
  return within(work, limitMs, false)
}

/** 칸 목록을 숨은 문서에서 잰다(글꼴이 선 뒤). 쪽 나눔은 부르는 쪽이 한다. */
export async function measureReport(sections: readonly SpecSection[], input: SheetInput): Promise<Section[]> {
  const opened = await openFrame(SHEET_CSS)
  try {
    await within(fontsReady(opened.doc), FRAME_LIMIT_MS, undefined)
    return measureSections(opened.doc, sections, input)
  } finally {
    opened.close()
  }
}

let printing: Frame | null = null

/** 쪽을 숨은 인쇄 문서에 지어(build) 사진 · 글꼴이 선 뒤 인쇄 창을 연다. 앞 인쇄 틀이 남았으면 걷는다. 다 서지 못하면(마감 · 깨진 그림) 찍지
 *  않고 'failed'. 인쇄 창이 닫히면(afterprint) 틀을 걷고, 틀이 쥔 초점은 누른 자리로 돌린다. */
export async function printReport(build: (doc: Document) => void, limitMs: number = PRINT_READY_LIMIT_MS): Promise<'printed' | 'failed'> {
  const back = document.activeElement instanceof HTMLElement ? document.activeElement : null
  printing?.close()
  printing = null
  let opened: Frame | null = null
  try {
    opened = await openFrame(SHEET_CSS + PRINT_CSS)
    build(opened.doc)
    if (!(await documentReady(opened.doc, limitMs))) {
      opened.close()
      return 'failed'
    }
    const held = opened
    printing = held
    const done = () => {
      if (printing !== held) return
      const focused = document.activeElement === held.frame
      held.close()
      printing = null
      if (focused) back?.focus({ preventScroll: true })
    }
    held.win.addEventListener('afterprint', () => window.setTimeout(done, 0), { once: true })
    held.win.focus()
    held.win.print()
    return 'printed'
  } catch {
    opened?.close()
    if (printing === opened) printing = null
    return 'failed'
  }
}

/** 시험 — 남은 인쇄 틀을 걷는다. */
export function closePrintFrame(): void {
  printing?.close()
  printing = null
}

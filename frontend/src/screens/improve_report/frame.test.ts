// Purpose: 시험 — 개선 보고 숨은 문서 틀: 그림 · 글꼴 기다림(complete · naturalWidth · decode · 마감), 재기는 쪽 CSS 만 실은 숨은 문서에서 하고 틀을 걷음, 인쇄는 그 문서에 쪽을 지어 그 창의 인쇄를 부르고(쪽 CSS 는 srcdoc 인라인이 아니라 문서에 단 서식표) 창이 닫히면 틀을 걷음 · 부르지 못하면 'failed'.
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ImproveReportView } from '../../improve/types.ts'
import { closePrintFrame, documentReady, measureReport, printReport } from './frame.ts'

type FakeImage = { complete: boolean; naturalWidth: number; decode: () => Promise<void>; addEventListener: (name: string, run: () => void) => void }

function image(extra: Partial<FakeImage> = {}): FakeImage {
  return { complete: true, naturalWidth: 40, decode: () => Promise.resolve(), addEventListener: () => undefined, ...extra }
}

function fakeDoc(images: FakeImage[], fonts: Promise<unknown> = Promise.resolve()): Document {
  return { querySelectorAll: (selector: string) => (selector === 'img' ? images : []), fonts: { ready: fonts } } as unknown as Document
}

afterEach(() => {
  closePrintFrame()
  document.querySelectorAll('iframe').forEach((frame) => frame.remove())
})

describe('기다림', () => {
  it('그림이 모두 서고(complete · naturalWidth > 0) 글꼴이 서면 참 — decode 거절은 넉넉히 본다', async () => {
    expect(await documentReady(fakeDoc([image(), image({ decode: () => Promise.reject(new Error('x')) })]), 200)).toBe(true)
  })

  it('깨진 그림(naturalWidth 0)은 거짓', async () => {
    expect(await documentReady(fakeDoc([image({ naturalWidth: 0 })]), 200)).toBe(false)
  })

  it('늦게 서는 그림은 load 를 기다린다 · 마감이 지나면 거짓(그림 · 글꼴)', async () => {
    let fire: () => void = () => undefined
    const slow = image({
      complete: false,
      naturalWidth: 0,
      addEventListener: (name, run) => {
        if (name === 'load') fire = run
      },
    })
    const waiting = documentReady(fakeDoc([slow]), 500)
    slow.complete = true
    slow.naturalWidth = 30
    fire()
    expect(await waiting).toBe(true)
    expect(await documentReady(fakeDoc([image({ complete: false })]), 20)).toBe(false)
    expect(await documentReady(fakeDoc([], new Promise(() => undefined)), 20)).toBe(false)
  })
})

/** 문서에 단 쪽 CSS 글 — 만든 서식표 규칙 · <style> 글을 함께. */
function sheetText(root: Document | null | undefined): string {
  if (!root) return ''
  const adopted = (root.adoptedStyleSheets ?? []).flatMap((sheet) => [...sheet.cssRules].map((rule) => rule.cssText))
  return [...adopted, ...[...root.querySelectorAll('style')].map((style) => style.textContent ?? '')].join('\n')
}

describe('숨은 문서', () => {
  const view = {} as ImproveReportView

  it('재기 — 쪽 CSS 만 실은 숨은 문서에서 재고 틀을 걷는다(@page 없음)', async () => {
    const sections = await measureReport([{ id: 'summary', specs: [{ kind: 'fixed', id: 'none', draw: 'none', text: '없음' }] }], { view, photos: new Map() })
    expect(sections).toEqual([{ id: 'summary', blocks: [{ kind: 'fixed', id: 'none', height: 0, keep: false }] }])
    expect(document.querySelector('iframe')).toBeNull()
  })

  it('인쇄 — 숨은 틀(보이지 않음 · 눌림 없음)에 쪽을 지어 그 창의 인쇄를 부르고, 인쇄 창이 닫히면 걷는다', async () => {
    const printed = vi.fn<() => void>()
    let frame: HTMLIFrameElement | null = null
    const result = await printReport((doc) => {
      frame = document.querySelector('iframe')
      const win = doc.defaultView as (Window & { print: () => void }) | null
      if (win) win.print = printed
      const page = doc.createElement('section')
      page.className = 'rp-page'
      doc.body.append(page)
    }, 200)
    expect(result).toBe('printed')
    expect(printed).toHaveBeenCalledTimes(1)
    const held = frame as HTMLIFrameElement | null
    const css = sheetText(held?.contentDocument)
    expect(css).toContain('.rp-page')
    expect(held?.srcdoc).not.toContain('<style')
    expect([held?.getAttribute('aria-hidden'), held?.style.opacity, held?.style.pointerEvents]).toEqual(['true', '0', 'none'])
    expect(held?.contentDocument?.querySelectorAll('.rp-page')).toHaveLength(1)
    held?.contentWindow?.dispatchEvent(new Event('afterprint'))
    await new Promise((resolve) => setTimeout(resolve, 5))
    expect(document.querySelector('iframe')).toBeNull()
  })

  it('인쇄를 부르지 못하면 찍지 않고 failed · 틀을 걷는다', async () => {
    const result = await printReport((doc) => {
      const win = doc.defaultView as unknown as { print?: unknown } | null
      if (win) win.print = undefined
    }, 200)
    expect(result).toBe('failed')
    expect(document.querySelector('iframe')).toBeNull()
  })
})

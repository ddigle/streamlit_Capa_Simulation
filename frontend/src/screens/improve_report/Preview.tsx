// Purpose: 개선 보고 줄인 A4 미리 보기 — 인쇄와 같은 쪽 DOM(sheet.ts)을 그림자 뿌리에 쪽 CSS 와 함께 그려 앱 CSS 와 섞이지 않게 하고, 쪽마다 같은 배율로 줄인 칸에 담는다.
// 종이는 어두운 테마에서도 흰 밝은 판이다. 쪽 나눔은 숨은 문서에서 잰 값 그대로다(미리 보기에서 다시 재지 않는다).
import { useLayoutEffect, useRef } from 'react'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import type { Page } from './paginate.ts'
import { SHEET_CSS, buildPage, type SheetInput } from './sheet.ts'
import type { Spec } from './specs.ts'

/** 미리 보기 배율 — A4 폭 210mm 가 약 357px. */
export const PREVIEW_SCALE = 0.45

const PREVIEW_CSS = `
:host { display: block; }
.rp-preview { display: flex; flex-wrap: wrap; gap: 16px; }
.rp-thumb { flex: none; width: calc(210mm * ${PREVIEW_SCALE}); height: calc(297mm * ${PREVIEW_SCALE}); overflow: hidden; background: #fff; outline: 1px solid ${TOKENS.palettes.light.BORDER_STRONG}; }
.rp-thumb > .rp-page { transform: scale(${PREVIEW_SCALE}); transform-origin: 0 0; }
`

export function ReportPreview(props: { pages: readonly Page[]; input: SheetInput; specs: ReadonlyMap<string, Spec>; line: number; label: string }) {
  const host = useRef<HTMLElement>(null)
  const { pages, input, specs, line } = props
  useLayoutEffect(() => {
    const node = host.current
    if (!node) return
    const root = node.shadowRoot ?? node.attachShadow({ mode: 'open' })
    const style = document.createElement('style')
    style.textContent = SHEET_CSS + PREVIEW_CSS
    const list = document.createElement('div')
    list.className = 'rp-preview'
    pages.forEach((page, index) => {
      const thumb = document.createElement('div')
      thumb.className = 'rp-thumb'
      thumb.append(buildPage(document, input, page, { index, count: pages.length }, specs, line))
      list.append(thumb)
    })
    root.replaceChildren(style, list)
  }, [pages, input, specs, line])
  return <section ref={host} className="imr-preview" aria-label={props.label} data-testid="improve-report-preview" />
}

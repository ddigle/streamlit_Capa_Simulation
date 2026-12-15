// Purpose: 공용 붙여넣기 창 — 크기 셈(폭 · 글 칸 끝 맞춤 · 끈 크기 · 기억 칸 글) · 손잡이 셋(모서리 Tab · 이름 · 방향키 · 두 번 누름 기본 크기) · 연 때 기억한 크기 · 겉마다 기본 크기 · 닫으면 기본 크기 · 제목 옆 작업 줄을 본다(다섯 창이 함께 쓰는 한 벌).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { LegacyLook } from './Dialog.tsx'
import { PasteWindow } from './PasteWindow.tsx'
import { clampSize, dragSize, PASTE_HANDLE_LABEL, PASTE_SIZE_PREFIX, parseSize, pasteSizer } from './pasteSize.ts'

const KEY = `${PASTE_SIZE_PREFIX}paste`

function Harness(props: { open?: boolean; sizeKey?: string }) {
  return (
    <PasteWindow
      title="Excel 붙여넣기 · DEMO"
      open={props.open ?? true}
      sizeKey={props.sizeKey}
      onClose={() => undefined}
      actions={
        <>
          <button type="button">붙여넣기 적용</button>
          <a href="/demo.csv">CSV 양식 다운로드</a>
        </>
      }
    >
      <textarea aria-label="붙여넣을 표" style={{ height: 220 }} />
    </PasteWindow>
  )
}

/** 연 뒤 한 그림(기억한 크기는 창이 선 다음 그림에 입힌다). */
async function frame(): Promise<void> {
  await act(async () => {
    await new Promise((done) => window.requestAnimationFrame(() => done(null)))
  })
}

const box = () => document.querySelector('dialog')!
const text = () => document.querySelector('textarea')!

beforeEach(() => window.localStorage.clear())
afterEach(cleanup)

describe('붙여넣기 창 크기 셈(지금 paste_window)', () => {
  it('폭은 [min(360, 창 − 32), 창 − 32] · 글 칸은 [100, 창 높이 − 글 칸 밖 높이] 로 맞춘다', () => {
    expect(clampSize({ width: 2000, text: 50 }, { width: 1440, height: 900 })).toEqual({ width: 1408, text: 100 })
    expect(clampSize({ width: 242, text: 178 }, { width: 390, height: 844 })).toEqual({ width: 360, text: 178 })
    expect(clampSize({ width: 900, text: 900 }, { width: 1440, height: 900 }, 300)).toEqual({ width: 900, text: 600 })
  })

  it('끈 크기 — 폭은 손 이동의 두 배(가운데 놓인 창), 글 칸은 손 이동만큼, 변 손잡이는 한 축만', () => {
    const start = { width: 1120, text: 220 }
    expect(dragSize(start, { x: -60, y: -40 }, { x: true, y: true })).toEqual({ width: 1000, text: 180 })
    expect(dragSize(start, { x: -60, y: -40 }, { x: true, y: false })).toEqual({ width: 1000, text: 220 })
    expect(dragSize(start, { x: -60, y: -40 }, { x: false, y: true })).toEqual({ width: 1120, text: 180 })
  })

  it('기억 칸 글은 수 둘일 때만 읽는다', () => {
    expect(parseSize('{"width":1000,"text":180}')).toEqual({ width: 1000, text: 180 })
    expect(parseSize('{"width":"a"}')).toBeNull()
    expect(parseSize('not json')).toBeNull()
    expect(parseSize(null)).toBeNull()
  })
})

describe('창 크기 칠하기 — 글 칸 밖 높이', () => {
  /** 글 칸(위 100 · 아래 300) 아래 마지막 칸(아래 340)이 있는 창 — 창 높이 900. */
  function frameWithTail(): HTMLElement {
    const dialog = document.createElement('div')
    const area = document.createElement('textarea')
    const tail = document.createElement('label')
    tail.className = 'tail'
    dialog.append(area, tail)
    document.body.append(dialog)
    const rect = (top: number, bottom: number) => ({ top, bottom, height: bottom - top, left: 0, right: 1000, width: 1000, x: 0, y: top, toJSON: () => ({}) })
    area.getBoundingClientRect = () => rect(100, 300) as DOMRect
    tail.getBoundingClientRect = () => rect(310, 340) as DOMRect
    dialog.getBoundingClientRect = () => rect(42, 400) as DOMRect
    return dialog
  }

  it('글 칸 끝은 글 칸 아래 마지막 칸(확인 체크)까지 화면 안에 들 만큼이다 — 없으면 글 칸 아래 틈만', () => {
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 900 })
    const dialog = frameWithTail()
    // 글 칸 밖 높이 = 마지막 칸 아래 340 − 글 칸 200 + 틈 32 = 172 → 글 칸 끝 900 − 172 = 728.
    expect(pasteSizer(dialog, '.tail').paint({ width: 800, text: 2000 }).text).toBe(728)
    // 마지막 칸 없이 = 글 칸 아래 300 − 200 + 32 = 132 → 768.
    expect(pasteSizer(dialog).paint({ width: 800, text: 2000 }).text).toBe(768)
    dialog.remove()
  })
})

describe('공용 붙여넣기 창', () => {
  it('제목 옆 작업 줄(왼쪽 적용 · 그 오른쪽 양식) 뒤 닫기, 종류 표지 paste', () => {
    render(<Harness />)
    expect(box().dataset.kind).toBe('paste')
    const head = box().querySelector('.kit-dialog-head')!
    expect([...head.children].map((node) => node.className)).toEqual(['kit-dialog-title', 'kit-dialog-actions', 'kit-dialog-close'])
    expect([...head.querySelectorAll('.kit-dialog-actions > *')].map((node) => node.textContent)).toEqual(['붙여넣기 적용', 'CSV 양식 다운로드'])
  })

  // 크기는 이 부품이 쥔다(큰 창) — 겉마다 그 자리 CSS 가 읽는 표지나 폭으로 풀린다. 기대값은 옮기기 전 다섯 창이 주던 값이다.
  it.each([
    [undefined, 'lg', undefined],
    ['stl', undefined, 'min(var(--capa-dialog-w-large), calc(100vw - 28px))'],
    ['stc', 'large', undefined],
    ['st', 'large', undefined],
    ['adm', 'paste', undefined],
    ['paste', undefined, undefined],
  ] as [LegacyLook | undefined, string | undefined, string | undefined][])('%s 겉의 기본 크기 — 표지 %s · 폭 %s', (look, mark, width) => {
    const markup = renderToStaticMarkup(
      <PasteWindow {...(look ? { look } : {})} title="DEMO" onClose={() => undefined}>
        <textarea />
      </PasteWindow>,
    )
    const opening = /^<dialog[^>]*>/.exec(markup)?.[0] ?? ''
    expect([/\sdata-size="([^"]*)"/.exec(opening)?.[1], /\sstyle="width:([^";]+)/.exec(opening)?.[1]]).toEqual([mark, width])
  })

  it('손잡이 셋 — 모서리는 탭 자리 · 이름 · 방향키로 크기를 바꾸고 기억, 두 번 누르면 기본 크기로 돌아가 기억을 지운다', () => {
    const view = render(<Harness />)
    expect(view.container.ownerDocument.querySelectorAll('[data-capa-paste-handle]')).toHaveLength(3)
    const corner = view.getByRole('button', { name: PASTE_HANDLE_LABEL })
    expect(corner.getAttribute('title')).toBe(PASTE_HANDLE_LABEL)
    fireEvent.keyDown(corner, { key: 'ArrowDown' })
    const saved = parseSize(window.localStorage.getItem(KEY))
    expect(saved).not.toBeNull()
    expect(text().style.height).toBe(`${saved?.text}px`)
    expect(box().hasAttribute('data-paste-sized')).toBe(true)
    fireEvent.doubleClick(corner)
    expect(window.localStorage.getItem(KEY)).toBeNull()
    expect(box().hasAttribute('data-paste-sized')).toBe(false)
    expect(text().style.height).toBe('220px')
  })

  it('기억한 크기가 있으면 연 뒤 그 크기로 서고, 기억 칸 이름은 창마다 고른다', async () => {
    window.localStorage.setItem(`${PASTE_SIZE_PREFIX}import`, JSON.stringify({ width: 900, text: 180 }))
    render(<Harness sizeKey="import" />)
    await frame()
    // 창 폭 서식(min(…px, 100vw − 32px))은 시험 DOM 이 읽지 못해 칠한 표지와 글 칸 높이로 본다.
    expect(box().hasAttribute('data-paste-sized')).toBe(true)
    expect(text().style.height).toBe('180px')
  })

  it('늘 붙어 있는 창은 닫으면 기본 크기로 돌아가고, 열 때마다 기억 칸을 다시 읽는다', async () => {
    window.localStorage.setItem(KEY, JSON.stringify({ width: 800, text: 200 }))
    const view = render(<Harness open={false} />)
    view.rerender(<Harness open />)
    await frame()
    expect(text().style.height).toBe('200px')
    view.rerender(<Harness open={false} />)
    window.localStorage.removeItem(KEY)
    view.rerender(<Harness open />)
    await frame()
    expect(box().hasAttribute('data-paste-sized')).toBe(false)
    expect(text().style.height).toBe('220px')
  })
})

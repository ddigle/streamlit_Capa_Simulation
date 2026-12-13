// Purpose: 일하는 면 창 끝 맞춤 공용 셈(ui/fitHeight) — 화면 칸 안에서 위끝 · 아래 글 · 칸 스크롤을 넣어 창 바닥 위 24px 까지 맞추고(최소 360), 맞춘 면이 보이는 동안 칸 아래 여백을 걷는 표지를 다는지 본다.
import { cleanup, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { FIT_BOTTOM_GAP, FIT_MIN_HEIGHT, fitHeightOf, useFitHeight } from './fitHeight.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

function rect(top: number, height: number): DOMRect {
  return { top, bottom: top + height, height, left: 0, right: 800, width: 800, x: 0, y: top, toJSON: () => ({}) } as DOMRect
}

/** 화면 칸(위 88 · 높이 712) 안에 본문 하나 — 그 안에 맞출 상자(위 `boxTop`)와 그 아래 글(`below`px), 옆 칸(`side`px — 상자 열 옆에 놓인 더 긴 이웃 열). */
function page(boxTop: number, boxH: number, below: number, scrollTop = 0, side = 0) {
  const screen = document.createElement('div')
  screen.className = 'capa-screen'
  const body = document.createElement('div')
  const frame = document.createElement('div')
  frame.style.display = 'flex'
  const column = document.createElement('div')
  const box = document.createElement('div')
  const after = document.createElement('div')
  const aside = document.createElement('div')
  column.append(box, after)
  frame.append(column, aside)
  body.append(frame)
  screen.append(body)
  document.body.append(screen)
  Object.defineProperty(screen, 'clientHeight', { value: 712 })
  Object.defineProperty(screen, 'scrollTop', { value: scrollTop })
  screen.getBoundingClientRect = () => rect(88, 712)
  box.getBoundingClientRect = () => rect(boxTop - scrollTop, boxH)
  after.getBoundingClientRect = () => rect(boxTop - scrollTop + boxH, below)
  aside.getBoundingClientRect = () => rect(boxTop - scrollTop, boxH + below + side)
  return { screen, box }
}

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
  vi.restoreAllMocks()
})

describe('창 끝 맞춤 셈', () => {
  it('상자 위끝부터 칸 아래끝 위 24px 까지에서 상자 아래 글을 뺀다', () => {
    const { box } = page(300, 200, 30)
    // 88 + 712 − 300 − 30 − 24 = 446
    expect(fitHeightOf(box)).toBe(88 + 712 - 300 - 30 - FIT_BOTTOM_GAP)
  })

  it('칸이 굴러 있어도 맨 위일 때의 자리로 센다', () => {
    const { box } = page(300, 200, 30, 120)
    expect(fitHeightOf(box)).toBe(446)
  })

  it('옆 칸이 더 길어도 상자 열 아래 글만 뺀다(옆 칸 길이로 상자가 줄지 않음)', () => {
    const { box } = page(300, 200, 30, 0, 400)
    expect(fitHeightOf(box)).toBe(446)
  })

  it('남는 자리가 360 보다 작으면 360(페이지가 구른다)', () => {
    const { box } = page(600, 200, 0)
    expect(fitHeightOf(box)).toBe(FIT_MIN_HEIGHT)
  })

  it('맞춘 면이 보이는 동안 화면 칸에 data-fit 을 달고, 면이 걷히면 뗀다', () => {
    const { screen, box } = page(300, 200, 30)
    Object.defineProperty(box, 'clientWidth', { value: 640 })
    let seen: number | null = null
    function Probe() {
      const ref = useRef<HTMLElement | null>(box)
      seen = useFitHeight(ref, true)
      return null
    }
    const view = render(<Probe />)
    expect(seen).toBe(446)
    expect(screen.dataset['fit']).toBe('')
    view.unmount()
    expect(screen.dataset['fit']).toBeUndefined()
  })

  it('표지가 선 화면 칸은 아래 여백을 걷는다(면 · 그 아래 글이 창 바닥 위 24px 에서 끝남)', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    const rule = css.slice(css.indexOf('.capa-screen[data-fit] {'))
    expect(rule.slice(0, rule.indexOf('}'))).toContain('padding-bottom: 0;')
  })
})

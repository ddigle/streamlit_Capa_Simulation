// Purpose: 공용 단추 부품(K5) — 종류 · 크기 표지, 까닭 있는 잠김은 aria-disabled(초점 · 풍선), 까닭 없는 잠김 · 일하는 중은 disabled, 고리 단추 · 그림만 · 글을 줄인 단추의 이름, 풍선(까닭이 먼저) · 여는 단추 · 켜고 끄는 단추 · 값 표지, 높이 세 단, 3D 둘레 겉(map3d)의 까닭 있는 잠김을 본다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Button } from './Button.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/button.css`, 'utf8')

afterEach(cleanup)

describe('공용 단추', () => {
  it('종류 · 크기 표지와 누름', () => {
    const onClick = vi.fn<() => void>()
    render(<Button label="적용" kind="primary" size="sm" icon="check" onClick={onClick} name="demo_apply" />)
    const button = screen.getByRole('button', { name: /적용/ })
    expect([button.className, button.dataset.kind, button.dataset.size, button.dataset.key]).toEqual(['kit-btn', 'primary', 'sm', 'demo_apply'])
    fireEvent.click(button)
    expect(onClick).toHaveBeenCalledTimes(1)
  })

  it('까닭 있는 잠김은 aria-disabled 로 초점을 받고 누름을 막는다 — 까닭 없는 잠김 · 일하는 중은 disabled', () => {
    const onClick = vi.fn<() => void>()
    const { unmount } = render(<Button label="저장" disabled why="바뀐 값이 없습니다" onClick={onClick} />)
    const soft = screen.getByRole('button', { name: /저장/ })
    expect([soft.getAttribute('aria-disabled'), soft.hasAttribute('disabled')]).toEqual(['true', false])
    fireEvent.click(soft)
    expect(onClick).not.toHaveBeenCalled()
    unmount()
    render(<Button label="보내기" busy />)
    const busy = screen.getByRole('button', { name: /보내기/ })
    expect([busy.hasAttribute('disabled'), busy.dataset.busy, busy.querySelector('.stl-spinner')]).toEqual([true, 'true', null])
  })

  it('고리 단추는 <a download>, 그림만 단추는 이름을 접근성 이름으로 갖는다', () => {
    render(
      <>
        <Button label="CSV 양식 다운로드" icon="download" href="/demo.csv" download />
        <Button label="전체 화면" icon="fullscreen" iconOnly kind="tertiary" />
      </>,
    )
    const link = screen.getByRole('link', { name: /CSV 양식 다운로드/ })
    expect([link.getAttribute('href'), link.hasAttribute('download')]).toEqual(['/demo.csv', true])
    expect(screen.getByRole('button', { name: '전체 화면' }).dataset.iconOnly).toBe('true')
  })

  it('풍선 글(help)은 늘, 잠긴 동안은 까닭(why)이 먼저다', () => {
    const { rerender } = render(<Button label="다시 계산" help="저장하지 않고 다시 셉니다" why="바뀐 값이 없습니다" />)
    expect(document.querySelector('[role=tooltip]')?.textContent).toBe('저장하지 않고 다시 셉니다')
    rerender(<Button label="다시 계산" disabled help="저장하지 않고 다시 셉니다" why="바뀐 값이 없습니다" />)
    expect(document.querySelector('[role=tooltip]')?.textContent).toBe('바뀐 값이 없습니다')
  })

  it('글을 줄인 단추(cut)는 원래 이름이 접근성 이름 · 풍선에 남는다', () => {
    render(<Button label="CSV 다운로드" cut=" 다운로드" />)
    const button = screen.getByRole('button', { name: 'CSV 다운로드' })
    expect(button.querySelector('.kit-btn-cut')?.textContent).toBe(' 다운로드')
    expect(document.querySelector('[role=tooltip]')?.textContent).toBe('CSV 다운로드')
    expect(CSS).toMatch(/@media \(max-width: 480px\) \{\s*\.kit-btn-cut \{\s*display: none;/)
  })

  it('여는 단추 · 켜고 끄는 단추 · 값 표지를 표지로 단다', () => {
    render(
      <>
        <Button label="칸 보이기" expanded controls="demo-panel" count={2} />
        <Button label="지도" pressed={false} shortcut="M" />
      </>,
    )
    const opener = screen.getByRole('button', { name: /칸 보이기/ })
    expect([opener.getAttribute('aria-expanded'), opener.getAttribute('aria-controls'), opener.querySelector('.kit-btn-count')?.textContent]).toEqual(['true', 'demo-panel', '2'])
    const toggle = screen.getByRole('button', { name: '지도' })
    expect([toggle.getAttribute('aria-pressed'), toggle.getAttribute('aria-keyshortcuts')]).toEqual(['false', 'M'])
  })

  it('높이는 세 단 이름만 읽는다 — 작은 24 · 보통 32 · 큰 40', () => {
    const heights = [...CSS.matchAll(/--c-btn-h: var\((--t-control-h[\w-]*)\)/g)].map((match) => match[1])
    expect(heights).toEqual(['--t-control-h', '--t-control-h-sm', '--t-control-h-lg'])
    const kit = JSON.parse(fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/kit/'))}/tokens/kit/ix.json`, 'utf8')) as { density: { work: Record<string, string> } }
    expect(['--t-control-h-sm', '--t-control-h', '--t-control-h-lg'].map((name) => kit.density.work[name])).toEqual(['24px', '32px', '40px'])
    render(<Button label="적용" size="lg" />)
    expect(screen.getByRole('button').dataset.size).toBe('lg')
  })

  it('3D 둘레 겉(map3d)은 까닭과 함께 잠긴 동안만 aria-disabled 로 초점을 받고 곁 풍선을 연다 — 켜짐 · 까닭 없는 잠김은 그 겉 그대로', () => {
    const onClick = vi.fn<() => void>()
    const { rerender } = render(<Button look="map3d" label="개선 카드" icon="push_pin" pressed={false} onClick={onClick} />)
    const button = screen.getByRole('button', { name: /개선 카드/ })
    expect([button.className, button.hasAttribute('aria-disabled'), button.hasAttribute('disabled'), button.getAttribute('aria-describedby'), document.querySelector('[role=tooltip]')]).toEqual([
      'capa-space3d-mapbtn',
      false,
      false,
      null,
      null,
    ])
    rerender(<Button look="map3d" label="개선 카드" icon="push_pin" pressed={false} disabled why="가정 배치에서는 개선 카드를 보이지 않습니다" onClick={onClick} />)
    expect([button.getAttribute('aria-disabled'), button.hasAttribute('disabled'), button.hasAttribute('title')]).toEqual(['true', false, false])
    expect(document.getElementById(button.getAttribute('aria-describedby') ?? '')?.textContent).toBe('가정 배치에서는 개선 카드를 보이지 않습니다')
    fireEvent.click(button)
    expect(onClick).not.toHaveBeenCalled()
    rerender(<Button look="map3d" label="개선 카드" icon="push_pin" pressed={false} disabled onClick={onClick} />)
    expect([button.hasAttribute('aria-disabled'), button.hasAttribute('disabled'), document.querySelector('[role=tooltip]')]).toEqual([false, true, null])
  })
})

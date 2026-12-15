// Purpose: 공용 작업 줄 · 저장 줄(K5) — 슬롯 차례(동작 → 도구, 저장 → 메모 → 그 밖 → 도구)와 빈 슬롯은 칸을 세우지 않음, 좁으면 내려앉는 줄을 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ActionRow, SaveRow } from './ActionBar.tsx'
import { Button } from './Button.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/actionBar.css`, 'utf8')

afterEach(cleanup)

const order = (host: Element | null) => [...(host?.children ?? [])].map((node) => node.className + (node.textContent ? `:${node.textContent}` : ''))

describe('공용 작업 줄 · 저장 줄', () => {
  it('작업 줄 — 주 동작 · 보조 · 오른쪽 끝 도구 차례, 도구가 없으면 칸도 없다', () => {
    const { container, rerender } = render(
      <ActionRow name="demo_row" tools={<Button label="전체 화면" iconOnly kind="tertiary" />}>
        <Button label="적용" kind="primary" />
        <Button label="붙여넣기" />
      </ActionRow>,
    )
    const bar = container.firstElementChild as HTMLElement
    expect([bar.className, bar.dataset.key]).toEqual(['kit-bar', 'demo_row'])
    expect(order(bar)).toEqual(['kit-btn:적용', 'kit-btn:붙여넣기', 'kit-bar-tools:전체 화면'])
    rerender(
      <ActionRow>
        <Button label="적용" kind="primary" />
      </ActionRow>,
    )
    expect(container.querySelector('.kit-bar-tools')).toBeNull()
  })

  it('저장 줄 — 저장이 맨 앞, 변경 메모 칸이 그 옆이고 그 밖 동작 · 도구가 뒤다', () => {
    const { container } = render(
      <SaveRow save={<Button label="저장" kind="primary" />} memo={<input aria-label="변경 메모" />} tools={<span>도구</span>}>
        <Button label="되돌리기" />
      </SaveRow>,
    )
    expect(order(container.firstElementChild)).toEqual(['kit-btn:저장', 'kit-bar-memo', 'kit-btn:되돌리기', 'kit-bar-tools:도구'])
  })

  it('줄은 좁으면 내려앉고(flex-wrap) 도구 자리는 오른쪽 끝으로 민다', () => {
    const bar = /\.kit-bar \{([^}]*)\}/.exec(CSS)?.[1] ?? ''
    expect(bar).toContain('flex-wrap: wrap;')
    expect(bar).not.toContain('overflow')
    expect(/\.kit-bar-tools \{([^}]*)\}/.exec(CSS)?.[1]).toContain('margin-left: auto;')
  })
})

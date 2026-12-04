// Purpose: 「데이터 Error」 마크 공용 부품 — 지금 data_error_mark_html 두 칸 상자 짜임(뿌리 · 칠한 칸 · 아이콘 · 둘째 칸 클래스 · role · data-code · data-key)과, 화면 소스가 마크를 손으로 짓지 않고 둘째 칸 글을 서버에서 넘기는지(그물)를 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { DataErrorMark } from './DataErrorMark.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

afterEach(() => cleanup())

describe('「데이터 Error」 마크 공용 부품', () => {
  it('지금 두 칸 상자 — 뿌리(role=status) 안에 칠한 칸(아이콘 · 글) · 둘째 칸, data-code · 기본 data-key', () => {
    const view = render(<DataErrorMark code="ST-20" text="데이터 Error" next="Alarm 확인 필요" />)
    const mark = view.container.firstElementChild as HTMLElement
    expect(mark.tagName).toBe('DIV')
    expect(mark.className).toBe('capa-data-error-mark')
    expect(mark.getAttribute('role')).toBe('status')
    expect(mark.dataset['code']).toBe('ST-20')
    expect(mark.dataset['key']).toBe('capa-data-error-mark')
    expect([...mark.children].map((child) => child.className)).toEqual(['capa-data-error-mark__label', 'capa-data-error-mark__next'])
    const label = mark.querySelector('.capa-data-error-mark__label') as HTMLElement
    const icon = label.firstElementChild as HTMLElement
    expect(icon.className).toBe('capa-data-error-mark__icon')
    expect(icon.getAttribute('aria-hidden')).toBe('true')
    expect(icon.textContent).toBe('!')
    expect(label.textContent).toBe('!데이터 Error')
    expect(mark.querySelector('.capa-data-error-mark__next')?.textContent).toBe('Alarm 확인 필요')
  })

  it('둘째 칸 글이 비면 칠한 칸만 · data-key 를 끄거나 시험 id 를 달 수 있다', () => {
    const view = render(<DataErrorMark code="PD-01" text="데이터 Error" next={null} dataKey={null} testId="t" />)
    const mark = view.container.firstElementChild as HTMLElement
    expect(mark.hasAttribute('data-key')).toBe(false)
    expect(mark.dataset['testid']).toBe('t')
    expect(mark.hasAttribute('title')).toBe(false)
    expect(mark.querySelector('.capa-data-error-mark__next')).toBeNull()
    expect(mark.textContent).toBe('!데이터 Error')
  })

  it('그물 — 화면 소스는 마크 클래스를 손으로 짓지 않고 이 부품을 쓰며, 부를 때마다 둘째 칸 글(next)을 넘긴다(UI-CON-04 · 서버 MARK_NEXT)', () => {
    const sources = fs
      .readdirSync(src, { recursive: true })
      .map((name) => String(name).replace(/\\/g, '/'))
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) && name !== 'ui/DataErrorMark.tsx')
    const hand = sources.filter((name) => fs.readFileSync(`${src}/${name}`, 'utf8').includes('capa-data-error-mark'))
    expect(hand).toEqual([])
    const calls = sources.flatMap((name) =>
      [...fs.readFileSync(`${src}/${name}`, 'utf8').matchAll(/<DataErrorMark\s[^>]*?\/>/gs)].map((match) => ({ name, call: match[0] })),
    )
    expect(calls.length).toBeGreaterThanOrEqual(18)
    expect(calls.filter((item) => !/\snext=\{/.test(item.call))).toEqual([])
    // 마크 글은 서버 글(MARK_LABEL) — 화면 소스가 「데이터 Error」 를 적어 넘기지 않는다.
    expect(calls.filter((item) => /text="/.test(item.call))).toEqual([])
  })
})

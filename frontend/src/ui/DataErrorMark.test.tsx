// Purpose: 「데이터 Error」 마크 공용 부품 — 짜임(아이콘 · 글 · 둘째 칸 · data-code · data-key)과, 화면 소스가 마크를 손으로 짓지 않는지(그물)를 본다.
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
  it('아이콘(읽지 않음) 뒤 글 한 칸 — data-code · 기본 data-key 를 단다', () => {
    const view = render(<DataErrorMark code="ST-20" text="데이터 Error" />)
    const mark = view.container.querySelector('.capa-data-error-mark') as HTMLElement
    expect(mark.dataset['code']).toBe('ST-20')
    expect(mark.dataset['key']).toBe('capa-data-error-mark')
    expect(mark.querySelector('.capa-data-error-mark-icon')?.getAttribute('aria-hidden')).toBe('true')
    expect(mark.textContent).toBe('!데이터 Error')
    expect(view.container.querySelector('.capa-data-error-mark-next')).toBeNull()
  })

  it('둘째 칸 글이 있으면 마크와 한 줄로 · data-key 를 끄거나 풍선 · 시험 id 를 달 수 있다', () => {
    const view = render(<DataErrorMark code="PD-01" text="데이터 Error" next="Alarm 확인 필요" dataKey={null} title="까닭" testId="t" />)
    const row = view.container.querySelector('.capa-data-error-mark-row') as HTMLElement
    const mark = row.querySelector('.capa-data-error-mark') as HTMLElement
    expect(mark.hasAttribute('data-key')).toBe(false)
    expect(mark.getAttribute('title')).toBe('까닭')
    expect(mark.dataset['testid']).toBe('t')
    expect(row.querySelector('.capa-data-error-mark-next')?.textContent).toBe('Alarm 확인 필요')
  })

  it('row 면 둘째 칸이 없어도 줄 칸으로 감싼다(부모 세로 flex 에서 글 폭 — 공정 Capa 상세)', () => {
    const view = render(<DataErrorMark code="PD-01" text="데이터 Error" row />)
    const row = view.container.firstElementChild as HTMLElement
    expect(row.className).toBe('capa-data-error-mark-row')
    expect(row.querySelector('.capa-data-error-mark')?.textContent).toBe('!데이터 Error')
    expect(row.querySelector('.capa-data-error-mark-next')).toBeNull()
  })

  it('그물 — 화면 소스는 마크 클래스를 손으로 짓지 않고 이 부품을 쓴다(UI-CON-04)', () => {
    const sources = fs
      .readdirSync(src, { recursive: true })
      .map((name) => String(name).replace(/\\/g, '/'))
      .filter((name) => /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) && name !== 'ui/DataErrorMark.tsx')
    const hand = sources.filter((name) => fs.readFileSync(`${src}/${name}`, 'utf8').includes('capa-data-error-mark'))
    expect(hand).toEqual([])
    const users = sources.filter((name) => fs.readFileSync(`${src}/${name}`, 'utf8').includes('<DataErrorMark '))
    expect(users.length).toBeGreaterThanOrEqual(15)
  })
})

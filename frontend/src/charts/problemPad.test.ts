// Purpose: 그림 문제 상자 안 여백은 상자 안 이름(--capa-box-pad · --capa-box-pad-x — 틀 지금 1rem · 1.5rem, iX 테마 층 밀도 상자 안 12 · 16)을 읽고 덩이 사이 이름을 빌리지 않는다(검토 R7).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/charts/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
const value = (css: string, name: string) => new RegExp(`${name}:\\s*([^;]+);`).exec(css)?.[1]?.trim()

describe('그림 문제 상자 안 여백', () => {
  it('상자 안 이름을 읽고, 틀은 지금 값 1rem · 1.5rem 이다', () => {
    const css = read('charts/charts.css')
    const body = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].find((match) => (match[1] ?? '').trim() === '.capa-chart-problem')?.[2] ?? ''
    expect(value(body, 'padding')).toBe('var(--capa-box-pad) var(--capa-box-pad-x)')
    expect(css).not.toMatch(/padding:[^;]*--capa-block-gap/)
    const shell = read('styles/shell.css')
    expect([value(shell, '--capa-box-pad'), value(shell, '--capa-box-pad-x')]).toEqual(['1rem', '1.5rem'])
  })
})

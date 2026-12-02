// Purpose: 화면 CSS 가 공용 클래스를 범위 없이 덮지 않는다 — 화면 CSS 는 그 화면을 처음 열 때 늦게 실리므로, 공용 CSS(바깥 틀 · 공용 부품)에 있는 클래스만으로 된 규칙을 화면 CSS 에 두면 그 화면을 한 번 연 뒤 다른 화면의 같은 클래스 모양이 바뀐다(B1 — 기준 정보 고름 칩 .capa-chip 이 머리 변경 칩을 초록으로 덮음).
// 화면 CSS 의 규칙은 화면 클래스 하나를 끼우거나, 공용 CSS 로 옮긴다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/styles/'))

function cssFiles(): string[] {
  return fs
    .readdirSync(src, { recursive: true })
    .map((name) => String(name).replace(/\\/g, '/'))
    .filter((name) => name.endsWith('.css') && !name.startsWith('grid/demo/'))
}

/** 규칙 머리(선택자)를 쉼표로 가른 조각들 — @ 규칙 머리 · 키프레임 단계는 뺀다. */
function selectors(path: string): string[] {
  const text = fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  const parts: string[] = []
  for (const match of text.matchAll(/([^{}]+)\{/g)) {
    const head = (match[1] ?? '').trim()
    if (!head || head.startsWith('@') || /^(from|to|\d+%)\b/.test(head)) continue
    parts.push(...head.split(',').map((part) => part.trim()))
  }
  return parts
}

function classesOf(selector: string): string[] {
  return [...selector.matchAll(/\.(-?[_a-zA-Z][\w-]*)/g)].map((match) => match[1] ?? '')
}

describe('화면 CSS 범위', () => {
  it('화면 CSS 에 공용 클래스만으로 된 규칙이 없다(속성 범위로 시작하는 규칙은 그 범위 안)', () => {
    const files = cssFiles()
    const shared = new Set(files.filter((name) => !name.startsWith('screens/')).flatMap((name) => selectors(name).flatMap(classesOf)))
    const leaks = files
      .filter((name) => name.startsWith('screens/'))
      .flatMap((name) =>
        selectors(name)
          .filter((selector) => !selector.startsWith('['))
          .filter((selector) => {
            const classes = classesOf(selector)
            return classes.length > 0 && classes.every((item) => shared.has(item))
          })
          .map((selector) => `${name} | ${selector}`),
      )
    expect(shared.has('capa-chip')).toBe(true)
    expect(leaks).toEqual([])
  })
})

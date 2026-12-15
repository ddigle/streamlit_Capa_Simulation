// Purpose: 앱 전체 단축키 등록표(keys.ts APP_KEYS · RESERVED_COMBOS) 소스 훑기 — frontend/src 의 keydown 리터럴이 모두 표에 있고, 표 줄의 파일이 그 키를 쓰며, 예약 조합(Ctrl+Tab · Ctrl+PgUp/PgDn · Ctrl+1~9 · Alt+←)을 쓰는 소스가 없다.
import { describe, expect, it } from 'vitest'
import { APP_KEYS, ctrlLetters, scanKeyUses, scanReserved } from './keys.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/grid/core/'))

function sources(): string[] {
  return fs
    .readdirSync(src, { recursive: true })
    .map((name) => String(name).replace(/\\/g, '/'))
    .filter((name) => /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) && !name.includes('/gen/'))
    .sort()
}

/** 표에 따라 파일 → 키 목록(앞서 적은 다른 갈래 자리 ahead 도 — 그 갈래가 처리를 지으면 정방향은 곧 초록). */
function tableUses(): Map<string, Set<string>> {
  const out = new Map<string, Set<string>>()
  for (const row of APP_KEYS) {
    for (const file of [...row.where, ...Object.keys(row.ahead ?? {})]) {
      if (!out.has(file)) out.set(file, new Set())
      out.get(file)?.add(row.key)
    }
  }
  return out
}

describe('앱 전체 단축키 등록표', () => {
  it('소스가 견주는 키는 모두 표에 그 파일로 있다(표에 없는 키를 쓰면 실패)', () => {
    const table = tableUses()
    const missing: string[] = []
    for (const name of sources()) {
      for (const key of scanKeyUses(fs.readFileSync(`${src}/${name}`, 'utf8'))) if (!table.get(name)?.has(key)) missing.push(`${name}: ${JSON.stringify(key)}`)
    }
    expect(missing).toEqual([])
  })

  it('표 줄의 파일은 그 키를 쓴다(역방향) — 다른 갈래가 지을 줄(ahead)은 그 갈래 몫 표지로 뺀다', () => {
    const files = new Set(sources())
    const stale: string[] = []
    for (const row of APP_KEYS) {
      for (const file of row.where) {
        if (!files.has(file)) stale.push(`${row.key}: 없는 파일 ${file}`)
        else if (!scanKeyUses(fs.readFileSync(`${src}/${file}`, 'utf8')).includes(row.key)) stale.push(`${row.key}: ${file} 가 쓰지 않음`)
      }
      for (const [file, owner] of Object.entries(row.ahead ?? {})) {
        expect(owner).toBe('shell-alerts-tabs')
        expect(row.where).not.toContain(file)
      }
    }
    expect(stale).toEqual([])
    // 한 키는 한 줄.
    const keys = APP_KEYS.map((row) => row.key)
    expect(new Set(keys).size).toBe(keys.length)
    for (const row of APP_KEYS) expect(row.does.trim()).not.toBe('')
  })

  it('예약 조합을 쓰는 소스가 없다', () => {
    const hits: string[] = []
    for (const name of sources()) for (const [combo, line] of scanReserved(fs.readFileSync(`${src}/${name}`, 'utf8'))) hits.push(`${name}:${line} ${combo}`)
    expect(hits).toEqual([])
  })

  it('그물이 잡는다 — 표에 없는 키 · 예약 조합을 쓴 소스는 걸린다(부정 수식키 · 다름 비교는 걸리지 않음)', () => {
    expect(scanKeyUses("if (event.key === 'F9') go()")).toEqual(['F9'])
    expect(scanKeyUses("if (['Home', 'End'].includes(key)) go()")).toEqual(['End', 'Home'])
    expect(scanKeyUses("switch (event.key) {\n  case 'Insert':\n}")).toEqual(['Insert'])
    expect(scanKeyUses("if (shortcutLetter(e.key, e.code) === 'q') go()")).toEqual(['Ctrl+Q'])
    expect(scanKeyUses("const RUN_CODES = ['ShiftLeft', 'KeyW', 'Slash'] as const")).toEqual(['KeyW', 'ShiftLeft'])
    expect(scanKeyUses("if (event.code === 'BracketLeft') go()")).toEqual(['BracketLeft'])
    expect(scanKeyUses("const label = 'KeyW'")).toEqual([])
    expect(scanKeyUses("if (event.code === 'Digit0' || event.code === 'Numpad0') fit()")).toEqual(['Digit0', 'Numpad0'])
    expect(scanKeyUses("const label = 'Enter'")).toEqual([])
    expect(scanReserved("if (event.ctrlKey && event.key === 'Tab') go()")).toEqual([['Ctrl+Tab', 1]])
    expect(scanReserved("if (e.ctrlKey && e.key === 'PageDown') go()")).toEqual([['Ctrl+PageUp/PageDown', 1]])
    expect(scanReserved("if (event.metaKey && event.code === 'Digit3') go()")).toEqual([['Ctrl+1~9', 1]])
    expect(scanReserved("if (event.altKey && event.key === 'ArrowLeft') back()")).toEqual([['Alt+ArrowLeft', 1]])
    expect(scanReserved("if (event.key !== 'Tab' || event.altKey || event.ctrlKey) return")).toEqual([])
    expect(scanReserved("if (!event.ctrlKey && event.key === 'Tab') go()")).toEqual([])
  })

  it('Ctrl 글자 줄은 등록부에서 뽑는다(nav.shortcutLetter 풀이)', () => {
    expect(ctrlLetters()).toEqual(['a', 'c', 'd', 'f', 'r', 'v', 'x', 'y', 'z'])
  })
})

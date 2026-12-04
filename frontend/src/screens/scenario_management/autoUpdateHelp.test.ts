// Purpose: 시험 — 자동 갱신 「자동 갱신 켜기」 토글 help ⓘ 가 브라우저 title 이 아니라 공용 Help(Markdown — 지금 st.toggle(help=) Streamlit 풍선)이고, 글 뒤 5px · 잠금 칸 밖에 선다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))
const read = (name: string) => fs.readFileSync(`${dir}/${name}`, 'utf8')

function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('자동 갱신 켜기 ⓘ(두 앱 장면 w10-scr-a tips-a1 · a4)', () => {
  it('공용 Help(Markdown) — title 풍선 없음, ⓘ 는 잠금 칸(smg-au-locked) 밖', () => {
    const tab = read('AutoUpdateTab.tsx')
    expect(tab).toContain("import { Help as TipHelp } from '../../ui/Tip.tsx'")
    expect(tab).toContain('<TipHelp text={settings.helps.enabled}')
    expect(tab).not.toContain('title={settings.helps.enabled}')
    const wrap = tab.slice(tab.indexOf('className="smg-au-toggle"'), tab.indexOf('<TipHelp text={settings.helps.enabled}'))
    expect(wrap).toContain("smg-au-locked")
    expect(wrap.split('</span>').length - 1).toBe(1)
  })

  it('ⓘ 는 토글 글 뒤 5px(지금 알약 · 토글 ⓘ)', () => {
    const css = rule(read('scenario.css'), '.smg-au-toggle')
    expect(css['display']).toBe('inline-flex')
    expect(css['gap']).toBe('5px')
  })
})

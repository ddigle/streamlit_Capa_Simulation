// Purpose: 시험 — 규격 겉 부품(ui/kit)이 옛 겉 팝업과 함께 서는 동안 글꼴은 지금 앱 글꼴이고 팝업 가림막은 두 겉 · 두 테마가 한 값이다(테마 층 skin-ix.css 가 바탕 토큰을 잇는다).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/styles/'))
const read = (name: string) => fs.readFileSync(`${src}/${name}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자(목록이면 그 가운데 하나)의 선언 글 — 같은 선택자가 여럿이면 잇는다. */
function rules(css: string, selector: string): string {
  return [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter((match) => (match[1] ?? '').split(',').some((part) => part.trim().replace(/"/g, "'") === selector))
    .map((match) => match[2] ?? '')
    .join('\n')
}

describe('규격 겉과 옛 겉이 함께 서는 동안', () => {
  const skin = read('styles/skin-ix.css')

  it('규격 부품의 글꼴 이름 셋은 지금 앱 글꼴을 읽는다 — iX 글꼴 이름은 꾸러미가 없어 대체 글꼴로 그려진다', () => {
    const root = rules(skin, ":root[data-kit-theme='ix']")
    for (const name of ['sans', 'num', 'display']) expect(root).toContain(`--t-font-${name}: var(--st-font);`)
  })

  it('가림막은 밝음 · 어둠 모두 옛 겉 팝업과 같은 값이다 — 어둠 바탕 토큰이 다시 덮지 못하게 어둠 덩이에도 적는다', () => {
    expect(rules(read('styles/shell.css'), '.capa-dialog::backdrop')).toContain('background: var(--capa-nav-shadow)')
    expect(rules(read('ui/kit/dialog.css'), '.kit-dialog::backdrop')).toContain('background: var(--t-scrim)')
    expect(rules(read('tokens/gen/kit-ix.css'), ":root[data-theme='dark'][data-kit-theme='ix']")).toContain('--t-scrim:')
    for (const selector of [":root[data-kit-theme='ix']", ":root[data-theme='dark'][data-kit-theme='ix']"]) expect(rules(skin, selector)).toContain('--t-scrim: var(--capa-nav-shadow);')
  })
})

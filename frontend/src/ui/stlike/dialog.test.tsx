// Purpose: 시험 — st.dialog 꼴 팝업(stlike Dialog)의 폭이 단계 이름(--capa-dialog-w-*)을 읽고, 틀에는 지금 st.dialog 잰 값(small 437.5 · medium 750 · large 1120), 테마 층은 iX 단계(480 · 720 · 1120)에 잇는다 · 좁은 창 양옆 14px · 손 팝업 small 꼴(지금 500 — 필요 단축 일정 「목표 확보율」 포함)도 한 이름.
import { describe, expect, it } from 'vitest'
import { dialogWidth, DIALOG_WIDTH } from './stlike.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8')
const value = (css: string, name: string) => new RegExp(`${name}:\\s*([^;]+);`).exec(css)?.[1]?.trim()

describe('st.dialog 꼴 팝업 폭', () => {
  it('단계 이름에서 멈추고 좁은 창은 창 − 28px', () => {
    expect(dialogWidth('large')).toBe('min(var(--capa-dialog-w-large), calc(100vw - 28px))')
    expect(dialogWidth('medium')).toBe('min(var(--capa-dialog-w-medium), calc(100vw - 28px))')
    expect(dialogWidth('small')).toBe('min(var(--capa-dialog-w-small), calc(100vw - 28px))')
  })

  it('틀은 지금 잰 값(437.5 · 750 · 1120), 테마 층은 원천 iX 단계(480 · 720 · 1120 — 보드 MA-NUM ④ 가)', () => {
    const shell = read('styles/shell.css')
    expect(DIALOG_WIDTH).toEqual({ small: 437.5, medium: 750, large: 1120 })
    for (const [step, px] of Object.entries(DIALOG_WIDTH)) expect(value(shell, `--capa-dialog-w-${step}`)).toBe(`${px}px`)
    const skin = read('styles/skin-ix.css')
    const kit = JSON.parse(read('tokens/kit/ix.json')) as { base: Record<string, string> }
    const steps = { small: 'sm', medium: 'md', large: 'lg' } as const
    for (const [step, short] of Object.entries(steps)) {
      expect(value(skin, `--capa-dialog-w-${step}`)).toBe(`var(--t-dialog-w-${short})`)
    }
    expect([kit.base['--t-dialog-w-sm'], kit.base['--t-dialog-w-md'], kit.base['--t-dialog-w-lg'], kit.base['--t-dialog-w-full']]).toEqual([
      '480px',
      '720px',
      '1120px',
      '95vw',
    ])
  })

  it('필요 단축 일정 「목표 확보율」 팝업(small)도 같은 이름 — 박은 420 대신 테마 층 sm 480(보드 지을 일 · 4장 「팝업 폭」)', () => {
    const body = read('screens/required_shortening/dialogs.tsx')
    expect(body).toContain("'min(var(--capa-dialog-w-form), calc(100vw - 32px))'")
    expect(/min\(420px/.test(body)).toBe(false)
  })

  it('손 팝업 small 꼴 넷(지금 500 — HOME 공정 필터 · 표준 목표 small · 생산 계획 st.dialog 기본 · Admin 기본)은 한 이름을 읽어 테마 층이 sm 480 에 잇는다(검토 R5)', () => {
    expect(value(read('styles/shell.css'), '--capa-dialog-w-form')).toBe('500px')
    expect(value(read('styles/skin-ix.css'), '--capa-dialog-w-form')).toBe('var(--t-dialog-w-sm)')
    const sites = [
      ['screens/home/home.css', ".capa-home-dialog[data-size='small']"],
      ['screens/standard_target_capa/standard_target.css', ".stc-dialog[data-size='small']"],
      ['screens/load_conversion/load_conversion.css', '.capa-st-dialog'],
      ['screens/admin_area/admin.css', '.adm-dialog'],
    ] as const
    for (const [path, selector] of sites) {
      const css = read(path).replace(/\/\*[\s\S]*?\*\//g, '')
      const body = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].find((match) => (match[1] ?? '').trim() === selector)?.[2] ?? ''
      expect({ path, width: value(body, 'width') }).toEqual({ path, width: 'min(var(--capa-dialog-w-form), calc(100vw - 32px))' })
      expect({ path, literal: /min\(500px/.test(css) }).toEqual({ path, literal: false })
    }
  })
})

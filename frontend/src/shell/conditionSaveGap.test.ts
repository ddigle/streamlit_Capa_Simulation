// Purpose: 시험 — 조회 조건 팝업 저장 구획(설비 시나리오 「저장」 · 시나리오 「새 리비전 저장」)의 칸 · 단추가 덩이 사이만큼 떨어져 선다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/shell/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8')

describe('조회 조건 팝업 저장 구획', () => {
  it('세로 줄 배치 · 덩이 사이 토큰 틈을 두 팝업이 함께 쓴다', () => {
    const css = read('styles/shell.css')
    const at = css.indexOf('\n.cnd-save {')
    expect(at).toBeGreaterThanOrEqual(0)
    const body = css.slice(at, css.indexOf('}', at))
    expect(body).toContain('flex-direction: column;')
    expect(body).toContain('gap: var(--capa-block-gap);')
    for (const file of ['shell/EquipmentPopup.tsx', 'shell/ConditionPopups.tsx']) expect(read(file)).toContain('className="cnd-save"')
  })
})

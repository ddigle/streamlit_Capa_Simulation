// Purpose: 팝업 · 팝오버 초점 한 벌 소스 훑기(shell-17) — 모든 <dialog> 는 공용 손잡이(useModal · MODAL_PROPS · 제자리 전체 화면 openInPlace)를 거치고(예외 넷), 손 팝오버 넷은 usePopoverDismiss 를 쓰고 판 끝 Tab 꼴은 맞댄 지금 판대로(칸 판 셋 · 겉이 같은 편집 표 「열 n개 숨김」 판 cycle · 「단축키」 판 free · 나머지 st.popover hold)이며, 전체 화면 표 둘은 닫을 때 「전체 화면」 단추로 초점을 돌린다(blur 없음).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (name: string) => fs.readFileSync(`${src}/${name}`, 'utf8')
/** 주석을 걷은 소스(주석 속 「<dialog>」 는 세지 않는다). */
const code = (name: string) => read(name).replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1')

// 예외 — 날짜 판 · Alarm 판 · 머리 칩 판(제 손 팝오버 꼴) · 편집 표 전체 화면(표로 가는 지금 꼴 — held_part).
const EXCEPT = new Set(['ui/stlike/DateRangeField.tsx', 'shell/AlertCenter.tsx', 'shell/HeaderChips.tsx', 'grid/view/EditGrid.tsx'])

function sources(): string[] {
  return fs
    .readdirSync(src, { recursive: true })
    .map((name) => String(name).replace(/\\/g, '/'))
    .filter((name) => /\.tsx$/.test(name) && !/\.test\.tsx$/.test(name))
    .sort()
}

describe('팝업 · 팝오버 초점 한 벌', () => {
  it('<dialog> 를 그리는 소스는 공용 손잡이를 거친다(예외 넷 밖)', () => {
    const bare = sources().filter((name) => {
      const body = code(name)
      if (!/<dialog[\s>]/.test(body) || EXCEPT.has(name)) return false
      return !/MODAL_PROPS|useModal\(|openInPlace\(/.test(body)
    })
    expect(bare).toEqual([])
    // 예외 목록은 지금 실제로 <dialog> 를 그리는 소스다(낡은 예외를 남기지 않는다).
    for (const name of EXCEPT) expect(code(name)).toMatch(/<dialog[\s>]/)
  })

  it('전체 화면 표 둘(읽기 표 · Space 층 표)은 열면 팝업 칸, 닫으면 「전체 화면」 단추 — blur 로 초점을 버리지 않는다', () => {
    for (const name of ['ui/DataTable.tsx', 'screens/space_status/FloorTable.tsx']) {
      const body = code(name)
      expect(body).toMatch(/openInPlace\(node\)/)
      expect(body).toMatch(/closeInPlace\(node, fullToggle\.current\)/)
      expect(body).toMatch(/(?:ref=\{|buttonRef: )fullToggle\b/)
      expect(body).not.toMatch(/\.blur\(\)/)
    }
  })

  it('손 팝오버 넷(내려받기 ▾ 두 벌 · 공정 Capa 상세 메뉴 · 부하 환산 「⋯」)은 공용 메뉴 부품으로 짓는다', () => {
    const cases: [string, string][] = [
      ['screens/calculation_result/controls.tsx', 'export function DownloadMenu'],
      ['screens/available_equipment_status/Gap.tsx', 'function DownloadMenu'],
      ['screens/process_capa_detail/Controls.tsx', 'export function DownloadMenu('],
      ['screens/load_conversion/GridTab.tsx', 'export function GridTab('],
    ]
    for (const [name, head] of cases) {
      const body = code(name)
      const at = body.indexOf(head)
      expect(at).toBeGreaterThanOrEqual(0)
      const next = body.indexOf('\nexport function ', at + head.length)
      const part = body.slice(at, next < 0 ? undefined : next)
      expect([name, /<(?:Menu|KitDownloadMenu)[\s>]/.test(part)]).toEqual([name, true])
      expect([name, /addEventListener\('keydown'/.test(part)]).toEqual([name, false])
    }
  })

  it('판 끝 Tab 꼴은 맞댄 지금 판대로 — 칸 보이기 · 숨기기 판 셋(읽기 표 · Space 층 표 · 편집 표 막대)과 겉이 같은 「열 n개 숨김」 판은 cycle, 「단축키」 판은 free, 나머지(지금 st.popover)는 기본 hold', () => {
    const modes: Record<string, string> = {
      // 칸 보이기 · 숨기기 한 벌 — 읽기 표 · Space 층 표 · 편집 표 막대 · 편집 표 「열 n개 숨김」.
      'ui/kit/ColumnPicker.tsx': "'cycle'",
      'grid/view/GridToolbar.tsx': "'free'",
      // 공용 팝오버 — 겉마다 정한 꼴(불러오기 줄 겉 eql 만 free — 초점이 나가면 닫힌다).
      'ui/kit/Popover.tsx': 'skin.tab',
    }
    const calls = sources().flatMap((name) =>
      [...code(name).matchAll(/usePopoverDismiss\((.*)\)\s*$/gm)].map((match) => {
        const args = (match[1] ?? '').split(/,(?![^(]*\))/).map((arg) => arg.trim())
        return [name, args.length > 4 ? args[4] : 'hold'] as const
      }),
    )
    expect(calls.length).toBeGreaterThanOrEqual(Object.keys(modes).length)
    expect([...code('ui/kit/Popover.tsx').matchAll(/\btab: '(\w+)'/g)].map((match) => match[1])).toEqual(['hold', 'hold', 'hold', 'hold', 'hold', 'hold', 'free', 'hold', 'hold', 'hold'])
    for (const [name, mode] of calls) expect([name, mode]).toEqual([name, modes[name] ?? 'hold'])
    for (const name of Object.keys(modes)) expect(calls.some(([file]) => file === name)).toBe(true)
    for (const name of ['ui/DataTable.tsx', 'grid/view/LocalBar.tsx']) expect([name, /<TableTools[\s>]/.test(code(name))]).toEqual([name, true])
    for (const name of ['ui/kit/TableTools.tsx', 'grid/view/HideColumns.tsx', 'screens/space_status/FloorTable.tsx']) expect([name, /<ColumnPicker[\s>]/.test(code(name))]).toEqual([name, true])
  })
})

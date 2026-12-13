// Purpose: 갈라 쓰기 금지 그물(docs/react/kit.md 「그물」) 소스 훑기 — 팝업 <dialog> 는 공용 팝업 부품과 장부의 자리에만 서고, 팝업 껍데기 · 단추 부품 정의와 팝업 CSS 뿌리 이름은 장부 밖에서 새로 생기지 않는다(장부는 줄기만 한다 — 낡은 줄도 실패).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/kit/'))
/** 주석을 걷은 소스(주석 속 「<dialog>」 는 세지 않는다). */
const code = (name: string) =>
  fs
    .readFileSync(`${src}/${name}`, 'utf8')
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/(^|[^:])\/\/.*$/gm, '$1')

function files(suffix: RegExp): string[] {
  return fs
    .readdirSync(src, { recursive: true })
    .map((name) => String(name).replace(/\\/g, '/'))
    .filter((name) => suffix.test(name) && !/\.test\.tsx?$/.test(name))
    .sort()
}

// N3 — <dialog> 를 그리는 자리. 공용 팝업 부품 하나 + 아직 옮기지 않은 손 팝업(규격 ③ 에서 공용 부품으로 — 줄기만 한다)
// + 제목 줄 없는 판 · 전체 화면 표(부품 밖 — 날짜 판 · Alarm 판 · 머리 칩 판 · 편집 표 · 읽기 표 · Space 층 표 전체 화면).
const KIT = 'ui/kit/Dialog.tsx'
const NOT_MOVED_YET = [
  'screens/available_equipment_status/CutoffDialog.tsx',
  'screens/calculation_result/ProcessPicker.tsx',
  'screens/home_settings/index.tsx',
  'screens/reference_data/StepDialog.tsx',
  'screens/reference_data/pickers.tsx',
  'shell/GuideDialog.tsx',
]
const OUTSIDE = [
  'grid/view/EditGrid.tsx',
  'screens/space_status/FloorTable.tsx',
  'shell/AlertCenter.tsx',
  'shell/HeaderChips.tsx',
  'ui/DataTable.tsx',
  'ui/stlike/DateRangeField.tsx',
]

// N1 — 팝업 껍데기 정의(화면 · 틀 · 옛 모음 안). 모두 공용 팝업 부품을 부르는 얇은 감싸개이고(제 <dialog> 없음), 규격 ③ 에서 부르는 곳을
// 공용 부품으로 옮기면 줄을 지운다.
const DIALOG_WRAPPERS: Record<string, string> = {
  'ui/stlike/stlike.tsx': 'export function Dialog(',
  'screens/standard_target_capa/widgets.tsx': 'export function Dialog(',
  'screens/load_conversion/dialogs.tsx': 'export function Modal(',
  'screens/home/HomeDialogs.tsx': 'function Modal(',
  'screens/admin_area/parts.tsx': 'export function Dialog(',
  'screens/required_shortening/dialogs.tsx': 'export function Modal(',
}

// N1 — 단추 부품 정의(지금 벌 — 단추 갈래 모음 차례에서 공용 단추 부품으로 옮기며 줄을 지운다). 새 단추 부품을 화면에 짓지 않는다.
const BUTTON_DEFINITIONS = [
  'grid/view/GridToolbar.tsx KeysButton',
  'grid/view/HideColumns.tsx HideColumnsButton',
  'grid/view/LocalBar.tsx BarButton',
  'screens/admin_area/parts.tsx Button',
  'screens/admin_area/parts.tsx LinkButton',
  'screens/calculation_result/controls.tsx DownloadButton',
  'screens/calculation_result/controls.tsx WideButton',
  'screens/home_settings/parts.tsx Button',
  'screens/process_capa_detail/Controls.tsx TertiaryButton',
  'screens/reference_data/index.tsx TipButton',
  'screens/space_status/widgets.tsx StButton',
  'shell/StopPanel.tsx CopyButton',
  'ui/DataTable.tsx ToolButton',
  'ui/controls.tsx Button',
  'ui/kit/Button.tsx Button',
  'ui/stlike/stlike.tsx StButton',
]

// N2 — 팝업 CSS 뿌리 이름(…-dialog). 지금 벌 밖의 새 뿌리는 짓지 않는다(겉은 공용 부품 · 부품 토큰으로).
const DIALOG_ROOTS = [
  'adm-dialog',
  'capa-date-dialog',
  'capa-dialog',
  'capa-guide-dialog',
  'capa-home-dialog',
  'capa-paste-dialog',
  'capa-st-dialog',
  'capa-table-dialog',
  'cg-dialog',
  'eq-dialog',
  'hs-dialog',
  'kit-dialog',
  'shk-dialog',
  'stc-dialog',
  'stl-dialog',
]

describe('갈라 쓰기 금지 그물 — 팝업 · 단추', () => {
  it('<dialog> 는 공용 팝업 부품과 장부의 자리에만 선다', () => {
    const drawing = files(/\.tsx$/).filter((name) => /<dialog[\s>]/.test(code(name)))
    expect(drawing).toEqual([KIT, ...NOT_MOVED_YET, ...OUTSIDE].sort())
  })

  it('팝업 껍데기 정의는 장부의 얇은 감싸개뿐이다 — 공용 팝업 부품을 부르고 제 <dialog> 를 짓지 않는다', () => {
    const defined = files(/\.tsx$/)
      .filter((name) => !name.startsWith('ui/kit/'))
      .flatMap((name) =>
        [...code(name).matchAll(/^(?:export )?function (Dialog|Modal)\(/gm)].map((match) => `${name} ${match[1] ?? ''}`),
      )
    expect(defined).toEqual(
      Object.entries(DIALOG_WRAPPERS)
        .map(([name, head]) => `${name} ${/function (\w+)\(/.exec(head)?.[1] ?? ''}`)
        .sort(),
    )
    for (const [name, head] of Object.entries(DIALOG_WRAPPERS)) {
      const body = code(name)
      const at = body.indexOf(head)
      const next = body.indexOf('\nfunction ', at + head.length)
      const nextExport = body.indexOf('\nexport function ', at + head.length)
      const end = [next, nextExport].filter((value) => value > 0).sort((a, b) => a - b)[0]
      const part = body.slice(at, end)
      expect([name, /<KitDialog[\s>]/.test(part), /<dialog[\s>]/.test(part)]).toEqual([name, true, false])
    }
  })

  it('단추 부품 정의는 장부 밖에서 새로 생기지 않는다', () => {
    const defined = files(/\.tsx$/).flatMap((name) =>
      [...code(name).matchAll(/^(?:export )?function (\w*Button)\b/gm)].map((match) => `${name} ${match[1] ?? ''}`),
    )
    expect(defined.sort()).toEqual([...BUTTON_DEFINITIONS].sort())
  })

  it('붙여넣기 · 양식 창 다섯은 공용 붙여넣기 창 한 부품이고, 창 크기 손잡이는 공용 부품에만 있다(보드 답 D2-POPUP P1 · UI-INP-08)', () => {
    const windows = [
      'screens/reference_data/PasteDialog.tsx',
      'screens/standard_target_capa/dialogs.tsx',
      'screens/load_conversion/dialogs.tsx',
      'screens/admin_area/parts.tsx',
      'screens/available_equipment_status/ImportDialog.tsx',
    ]
    for (const name of windows) expect([name, /<PasteWindow[\s>]/.test(code(name))]).toEqual([name, true])
    const handles = [...files(/\.tsx?$/), ...files(/\.css$/)].filter((name) => !name.startsWith('ui/kit/') && /paste-handle|PasteHandles|PasteResize|usePasteWindow/.test(code(name)))
    expect(handles).toEqual([])
  })

  it('팝업 CSS 뿌리 이름(…-dialog)은 장부 밖에서 새로 생기지 않는다', () => {
    const roots = new Set(
      files(/\.css$/).flatMap((name) => [...code(name).matchAll(/\.([a-z][a-z0-9-]*-dialog)\b/g)].map((match) => match[1] ?? '')),
    )
    expect([...roots].sort()).toEqual(DIALOG_ROOTS)
  })
})

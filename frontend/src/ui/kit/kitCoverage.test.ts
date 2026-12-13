// Purpose: 갈라 쓰기 금지 그물(docs/react/kit.md 「그물」) 소스 훑기 — 팝업 <dialog> 는 공용 팝업 부품과 장부의 자리에만 서고, 팝업 껍데기 · 단추 부품 정의 · 옛 겉 탈출구를 쓰는 곳과 팝업 CSS 뿌리 이름은 장부 밖에서 새로 생기지 않으며, 화면 CSS 는 부품 클래스 · 부품 크기 값을 덮지 못하고 부품 CSS 는 낱값 치수를 부품 크기 값에만 둔다(장부는 줄기만 한다 — 낡은 줄도 실패).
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

/** 맨 윗단 정의(function · const · let) 자리와 이름 — 화살표 함수 정의도 센다. */
const DEFINITION = /^(?:export )?(?:function|const|let)\s+(\w+)/gm

function definitionAt(body: string, at: number): string {
  let name = ''
  for (const match of body.matchAll(DEFINITION)) {
    if ((match.index ?? 0) > at) break
    name = match[1] ?? ''
  }
  return name
}

/** `<Name` 여는 꼬리표들 — 중괄호 안(속성 값 · 안쪽 JSX)은 걷고 맨 윗단 속성 글만 돌려준다. */
function openings(body: string, name: string): { at: number; attrs: string }[] {
  const out: { at: number; attrs: string }[] = []
  for (const match of body.matchAll(new RegExp(`<${name}(?=[\\s>/])`, 'g'))) {
    const at = match.index ?? 0
    let depth = 0
    let attrs = ''
    for (let i = at + match[0].length; i < body.length; i += 1) {
      const char = body[i] ?? ''
      if (char === '{') depth += 1
      else if (char === '}') depth -= 1
      else if (char === '>' && depth === 0) break
      else if (depth === 0) attrs += char
    }
    out.push({ at, attrs })
  }
  return out
}

/** 그 파일이 ui/kit 의 팝업 부품(Dialog · DialogBox · PasteWindow · ConfirmDialog)을 들인 이름들. */
function kitImports(body: string): { local: string; imported: string }[] {
  const out: { local: string; imported: string }[] = []
  for (const match of body.matchAll(/import\s*\{([^}]*)\}\s*from\s*'[^']*\/kit\/(?:Dialog|PasteWindow|ConfirmDialog)(?:\.tsx)?'/g)) {
    for (const part of (match[1] ?? '').split(',')) {
      const [imported, local] = part.trim().replace(/^type\s+/, '').split(/\s+as\s+/)
      if (imported && !part.trim().startsWith('type ')) out.push({ imported, local: local ?? imported })
    }
  }
  return out
}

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

// N1 — 팝업 껍데기 정의(화면 · 틀 · 옛 모음 안 — function · const 모두). 모두 공용 팝업 부품을 부르는 얇은 감싸개이고(제 <dialog> 없음),
// 규격 ③ 에서 부르는 곳을 공용 부품으로 옮기면 줄을 지운다.
const DIALOG_WRAPPERS: Record<string, string> = {
  'ui/stlike/stlike.tsx': 'export function Dialog(',
  'screens/standard_target_capa/widgets.tsx': 'export function Dialog(',
  'screens/load_conversion/dialogs.tsx': 'export function Modal(',
  'screens/home/HomeDialogs.tsx': 'function Modal(',
  'screens/admin_area/parts.tsx': 'export function Dialog(',
  'screens/required_shortening/dialogs.tsx': 'export function Modal(',
}

// D2-Q3 가 — 옛 겉(look)과 함께만 여는 탈출구(폭 · 옛 크기 표지 · Esc 먼저 받기 …)를 쓰는 곳. 감싸개 여섯 + 붙여넣기 창 다섯을 부르는 자리
// (컴포넌트 이름까지). ui/kit 밖에서 look 없이 부르는 팝업은 규격 겉이라 정해 둔 변형만 받는다(타입 DialogProps — 탈출구는 never).
const LEGACY_LOOK_CALLERS = [
  'screens/admin_area/parts.tsx Dialog',
  'screens/available_equipment_status/ImportDialog.tsx ImportDialog',
  'screens/home/HomeDialogs.tsx Modal',
  'screens/load_conversion/dialogs.tsx Modal',
  'screens/load_conversion/dialogs.tsx PasteDialog',
  'screens/reference_data/PasteDialog.tsx PasteDialog',
  'screens/required_shortening/dialogs.tsx Modal',
  'screens/standard_target_capa/dialogs.tsx PasteDialog',
  'screens/standard_target_capa/widgets.tsx Dialog',
  'ui/stlike/stlike.tsx Dialog',
]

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
        [...code(name).matchAll(/^(?:export )?(?:function|const|let)\s+(Dialog|Modal)\b/gm)].map((match) => `${name} ${match[1] ?? ''}`),
      )
    expect(defined).toEqual(
      Object.entries(DIALOG_WRAPPERS)
        .map(([name, head]) => `${name} ${/function (\w+)\(/.exec(head)?.[1] ?? ''}`)
        .sort(),
    )
    for (const [name, head] of Object.entries(DIALOG_WRAPPERS)) {
      const body = code(name)
      const at = body.indexOf(head)
      const end = [...body.matchAll(DEFINITION)].map((match) => match.index ?? 0).find((value) => value > at)
      const part = body.slice(at, end)
      expect([name, /<KitDialog[\s>]/.test(part), /<dialog[\s>]/.test(part)]).toEqual([name, true, false])
    }
  })

  it('단추 부품 정의는 장부 밖에서 새로 생기지 않는다', () => {
    const defined = files(/\.tsx$/).flatMap((name) =>
      [...code(name).matchAll(/^(?:export )?(?:function|const|let)\s+(\w*Button)\b/gm)].map((match) => `${name} ${match[1] ?? ''}`),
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
  it('옛 겉(look) 탈출구는 장부의 감싸개 · 붙여넣기 창 자리에서만 쓴다 — 배관(DialogBox)은 ui/kit 안, 견본 표지(KitSpecimen)는 개발 길 안', () => {
    const legacy = new Set<string>()
    const box: string[] = []
    const specimen: string[] = []
    for (const name of files(/\.tsx?$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      for (const { imported, local } of kitImports(body)) {
        if (imported === 'DialogBox') box.push(name)
        if (imported === 'KitSpecimen' && !name.startsWith('dev/')) specimen.push(name)
        for (const { at, attrs } of openings(body, local)) {
          if (/(?:^|\s)look=/.test(attrs)) legacy.add(`${name} ${definitionAt(body, at)}`)
        }
      }
    }
    expect([...legacy].sort()).toEqual([...LEGACY_LOOK_CALLERS].sort())
    expect(box).toEqual([])
    expect(specimen).toEqual([])
  })

  it('화면 CSS · 소스는 부품 클래스(kit-…)를 고르거나 달지 않고 부품 크기 값(--c-…)을 덮지 않는다(보드 답 D2-Q3 가 — 값 읽기는 남의 화면 섬 몫)', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)]
      .filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/'))
      .filter((name) => /(?:^|[^\w-])--c-[a-z][\w-]*['"]?\s*:|\.kit-[a-z]|['"`\s]kit-(?:dialog|btn)/m.test(code(name)))
    expect(touching).toEqual([])
  })

  it('공용 부품 CSS 의 px · rem 낱값은 부품 크기 값(--c-…) 정의에만 있다(규격 N4)', () => {
    const loose = files(/\.css$/)
      .filter((name) => name.startsWith('ui/kit/'))
      .flatMap((name) =>
        code(name)
          .split(/[;{}]/)
          .map((part) => part.trim())
          .filter((part) => /\d(?:px|rem)\b/.test(part) && !/^--c-[\w-]+\s*:/.test(part))
          .map((part) => `${name}: ${part}`),
      )
    expect(loose).toEqual([])
  })
})

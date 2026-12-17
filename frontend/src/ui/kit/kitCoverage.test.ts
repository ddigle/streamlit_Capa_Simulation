// Purpose: 갈라 쓰기 금지 그물(docs/react/kit.md 「그물」) 소스 훑기 — 팝업 <dialog> 는 공용 팝업 부품과 제목 줄 없는 판에만 서고 화면은 팝업 껍데기를 짓지 않으며, 화면 단추 부품은 공용 단추를 부르는 감싸개뿐이고, 옛 겉 팝업(겉 · 크기 단계까지) · 단추를 쓰는 곳과 팝업 CSS 뿌리 이름은 장부 밖에서 새로 생기지 않으며, 화면 CSS 는 부품 클래스 · 부품 크기 값을 덮지 못하고 부품 CSS 는 낱값 치수를 부품 크기 값에만 두고, 작은 부품(배지 · 칩 …) · 그림 틀 · 표는 화면 정의 · 옛 겉 자리 · CSS 뿌리 · 손으로 지은 요소가 장부뿐이다(장부는 줄기만 한다 — 낡은 줄도 실패).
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
const DEFINITION = /^(?:export (?:default )?)?(?:function|const|let)\s+(\w+)/gm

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

/** 여는 꼬리표의 속성 값 — 글로 적은 값 그대로, 식으로 준 값은 「?」(장부와 견줄 수 없음), 없으면 null. */
function written(attrs: string, name: string): string | null {
  const match = new RegExp(`(?:^|\\s)${name}=(?:"([^"]*)")?`).exec(attrs)
  return match ? (match[1] ?? '?') : null
}

/** 그 파일이 ui/kit 의 부품 파일에서 들인 이름들(기본은 팝업 — Dialog · DialogBox · PasteWindow · ConfirmDialog). */
function kitImports(body: string, modules = 'Dialog|PasteWindow|ConfirmDialog'): { local: string; imported: string }[] {
  const out: { local: string; imported: string }[] = []
  for (const match of body.matchAll(new RegExp(`import\\s*\\{([^}]*)\\}\\s*from\\s*'[^']*/kit/(?:${modules})(?:\\.tsx)?'`, 'g'))) {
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

// N3 — <dialog> 를 그리는 자리. 공용 팝업 부품 하나 + 제목 줄 없는 판 · 전체 화면 표(부품 밖 — 날짜 판 · Alarm 판 · 머리 칩 판 · 편집 표 ·
// 읽기 표 · Space 층 표 전체 화면).
const KIT = 'ui/kit/Dialog.tsx'
const OUTSIDE = [
  'grid/view/EditGrid.tsx',
  'screens/space_status/FloorTable.tsx',
  'shell/AlertCenter.tsx',
  'shell/HeaderChips.tsx',
  'ui/DataTable.tsx',
  'ui/stlike/DateRangeField.tsx',
]

// D2-Q3 가 — 옛 겉(look)으로 여는 팝업(컴포넌트 이름까지)과 그 겉 · 크기 단계 — 옮기기 전 그 자리 폭 · 크기 표지를 단계 이름으로 적은 것이다(한
// 컴포넌트가 여럿이면 「·」 로 차례대로). 「없음」 은 폭을 그 자리 CSS 가 쥐는 겉, 「제 폭」 은 창 폭을 따라 넓히는 팝업, 「붙여넣기」 는 크기를 공용
// 붙여넣기 창이 쥔 것. 화면마다 겉을 걷을 때(규격 ④) 줄을 지운다 — 새 팝업은 look 없이(규격 겉) 부른다. 겉 밖 탈출구(폭 · 닫기 이름)를
// 쓰는 줄은 LEGACY_HATCHES 가 따로 센다.
const LEGACY_LOOK_CALLERS: Record<string, string> = {
  'screens/admin_area/StartCheck.tsx TokenRow': 'adm 없음',
  'screens/admin_area/tabs.tsx PasteDialog': 'adm 붙여넣기',
  'screens/available_equipment_status/CutoffDialog.tsx CutoffDialog': 'eq 없음',
  'screens/available_equipment_status/ImportDialog.tsx ImportDialog': 'stl 붙여넣기',
  'screens/available_equipment_status/SaveHistory.tsx SaveHistory': 'stl lg',
  'screens/home/HomeDialogs.tsx KeyProcessDialog': 'home sm',
  'screens/home_settings/index.tsx HomeSettingsDialog': 'hs 없음',
  'screens/load_conversion/dialogs.tsx PasteDialog': 'st 붙여넣기',
  'screens/load_conversion/dialogs.tsx VirtualProductDialog': 'st md',
  'screens/reference_data/PasteDialog.tsx PasteDialog': 'paste 붙여넣기',
  'screens/reference_data/StepDialog.tsx StepDialog': 'ref lg',
  'screens/required_shortening/dialogs.tsx CumulativeDialog': 'shk md',
  'screens/required_shortening/dialogs.tsx LevelDialog': 'shk sm',
  'screens/required_shortening/qual.tsx QualDialog': 'shk 제 폭',
  'screens/scenario_management/CheckPanel.tsx CheckPanel': 'stl lg',
  'screens/scenario_management/OfficialDialog.tsx OfficialDialog': 'stl md',
  'screens/standard_target_capa/dialogs.tsx PasteDialog': 'stc lg · stc 붙여넣기',
  'screens/voc/postDialog.tsx NewPost': 'stl md',
  'screens/voc/postDialog.tsx VocPostDialog': 'stl md',
  'shell/ConditionPopups.tsx PeriodPopup': 'stl sm',
  'shell/ConditionPopups.tsx ScenarioPopup': 'stl md',
  'shell/EquipmentPopup.tsx EquipmentPopup': 'stl md',
  'shell/GuideDialog.tsx GuideDialog': 'guide 없음',
  'ui/stlike/MonthRangeField.tsx MonthRangeField': 'stl sm',
}
/** 옛 겉과 함께만 여는 탈출구를 쓰는 자리(속성 이름까지). */
const LEGACY_HATCHES = [
  'screens/available_equipment_status/CutoffDialog.tsx closeLabel',
  'screens/load_conversion/dialogs.tsx closeLabel',
  'screens/required_shortening/qual.tsx width',
  'shell/GuideDialog.tsx closeLabel',
]

// N1 — 화면 단추 부품 — 이름만 남은 얇은 감싸개(여는 판 · 복사 상태를 함께 쥔 것 셋 포함). 모두 공용 단추 부품을 부르고 제 <button> · <a> 를 짓지
// 않는다. 겉을 걷을 때(규격 ④) 줄을 지운다 — 새 단추 부품을 화면에 짓지 않는다.
const BUTTON_WRAPPERS = [
  'grid/view/GridToolbar.tsx KeysButton',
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
  'ui/stlike/stlike.tsx StButton',
]
// 편집 표 「열 n개 숨김」 — 공용 칸 보이기 · 숨기기(여는 단추 + 판)를 부르는 감싸개.
const PICKER_BUTTON = 'grid/view/HideColumns.tsx HideColumnsButton'
// 옛 겉(look) 단추를 그리는 곳 — 위 감싸개와 3D 보기 둘레 단추 둘뿐이다(화면이 옛 겉을 골라 쓰지 않는다 — 감싸개나 규격 겉만).
const LEGACY_BUTTON_CALLERS = [...BUTTON_WRAPPERS, 'space3d/DataPanel.tsx DataPanel', 'space3d/Space3DView.tsx Space3DView']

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
  it('<dialog> 는 공용 팝업 부품과 제목 줄 없는 판 · 전체 화면 표에만 선다', () => {
    const drawing = files(/\.tsx$/).filter((name) => /<dialog[\s>]/.test(code(name)))
    expect(drawing).toEqual([KIT, ...OUTSIDE].sort())
  })

  it('화면은 팝업 껍데기(Dialog · Modal 이름의 부품)를 짓지 않는다 — 공용 팝업 부품을 바로 부른다', () => {
    const defined = files(/\.tsx$/)
      .filter((name) => !name.startsWith('ui/kit/'))
      .flatMap((name) =>
        [...code(name).matchAll(/^(?:export )?(?:function|const|let)\s+(Dialog|Modal)\b/gm)].map((match) => `${name} ${match[1] ?? ''}`),
      )
    expect(defined).toEqual([])
  })

  it('화면 단추 부품은 장부의 얇은 감싸개뿐이다 — 공용 단추를 부르고 제 <button> · <a> 를 짓지 않는다', () => {
    const defined = files(/\.tsx$/)
      .filter((name) => !name.startsWith('ui/kit/'))
      .flatMap((name) =>
        [...code(name).matchAll(/^(?:export )?(?:function|const|let)\s+(\w*Button)\b/gm)].map((match) => {
          const body = code(name)
          const at = match.index ?? 0
          const end = [...body.matchAll(DEFINITION)].map((item) => item.index ?? 0).find((value) => value > at)
          const part = body.slice(at, end)
          expect([name, match[1], /<(?:KitButton|ColumnPicker)[\s>]/.test(part), /<(?:button|a)[\s>]/.test(part)]).toEqual([name, match[1], true, false])
          return `${name} ${match[1] ?? ''}`
        }),
      )
    expect(defined.sort()).toEqual([...BUTTON_WRAPPERS, PICKER_BUTTON].sort())
  })

  it('옛 겉 단추는 감싸개와 3D 보기 둘레에서만 그린다', () => {
    const drawn = new Set<string>()
    for (const name of files(/\.tsx$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      for (const { local } of kitImports(body, 'Button')) {
        for (const { at, attrs } of openings(body, local)) if (/(?:^|\s)look=/.test(attrs)) drawn.add(`${name} ${definitionAt(body, at)}`)
      }
    }
    expect([...drawn].sort()).toEqual([...LEGACY_BUTTON_CALLERS].sort())
  })

  it('붙여넣기 · 양식 창 다섯은 공용 붙여넣기 창 한 부품이고, 창 크기 손잡이는 공용 부품에만 있다(보드 답 D2-POPUP P1 · UI-INP-08)', () => {
    const windows = [
      'screens/reference_data/PasteDialog.tsx',
      'screens/standard_target_capa/dialogs.tsx',
      'screens/load_conversion/dialogs.tsx',
      'screens/admin_area/tabs.tsx',
      'screens/available_equipment_status/ImportDialog.tsx',
    ]
    for (const name of windows) expect([name, /<PasteWindow[\s>]/.test(code(name))]).toEqual([name, true])
    const handles = [...files(/\.tsx?$/), ...files(/\.css$/)].filter((name) => !name.startsWith('ui/kit/') && /paste-handle|PasteHandles|PasteResize|usePasteWindow/.test(code(name)))
    expect(handles).toEqual([])
  })

  it('브라우저 확인 창(confirm · alert · prompt)은 새 화면 소스에 없다 — 묻는 자리는 앱 안 확인창이다', () => {
    const native = files(/\.tsx?$/).filter((name) => /(?:\bwindow\.|(?<![\w.]))(?:confirm|alert|prompt)\(/.test(code(name)))
    expect(native).toEqual([])
  })

  it('팝업 CSS 뿌리 이름(…-dialog)은 장부 밖에서 새로 생기지 않는다', () => {
    const roots = new Set(
      files(/\.css$/).flatMap((name) => [...code(name).matchAll(/\.([a-z][a-z0-9-]*-dialog)\b/g)].map((match) => match[1] ?? '')),
    )
    expect([...roots].sort()).toEqual(DIALOG_ROOTS)
  })
  it('옛 겉(look) 팝업 · 탈출구는 장부의 자리에서만 그 겉 · 그 크기로 쓴다 — 배관(DialogBox)은 ui/kit 안, 견본 표지(KitSpecimen)는 개발 길 안', () => {
    const legacy: Record<string, string> = {}
    const hatches = new Set<string>()
    const box: string[] = []
    const specimen: string[] = []
    for (const name of files(/\.tsx?$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      for (const { imported, local } of kitImports(body)) {
        if (imported === 'DialogBox') box.push(name)
        if (imported === 'KitSpecimen' && !name.startsWith('dev/')) specimen.push(name)
        for (const { at, attrs } of openings(body, local)) {
          const look = written(attrs, 'look')
          if (look === null) continue
          const owner = `${name} ${definitionAt(body, at)}`
          const step = imported === 'PasteWindow' ? '붙여넣기' : (written(attrs, 'size') ?? (written(attrs, 'width') === null ? '없음' : '제 폭'))
          legacy[owner] = legacy[owner] ? `${legacy[owner]} · ${look} ${step}` : `${look} ${step}`
          for (const match of attrs.matchAll(/(?:^|\s)(width|closeLabel)=/g)) hatches.add(`${name} ${match[1] ?? ''}`)
        }
      }
    }
    expect(legacy).toEqual(LEGACY_LOOK_CALLERS)
    expect([...hatches].sort()).toEqual([...LEGACY_HATCHES].sort())
    expect(box).toEqual([])
    expect(specimen).toEqual([])
  })

  it('화면 CSS · 소스는 부품 클래스(kit-…)를 고르거나 달지 않고 부품 크기 값(--c-…)을 덮지 않는다(보드 답 D2-Q3 가 — 값 읽기는 남의 화면 섬 몫)', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)]
      .filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/'))
      .filter((name) => /(?:^|[^\w-])--c-[a-z][\w-]*['"]?\s*:|\.kit-[a-z]|['"`\s]kit-(?:dialog|btn|proc|badge|chip|toggle|exp|seg|radio|pill|tab|kpi|verdict)/m.test(code(name)))
    expect(touching).toEqual([])
  })

  it('공용 부품 CSS 의 px · rem 낱값은 부품 크기 값(--c-…) 정의에만 있다(규격 N4)', () => {
    const loose = files(/\.css$/)
      .filter((name) => name.startsWith('ui/kit/'))
      .flatMap((name) =>
        code(name)
          .split(/[;{}]/)
          .map((part) => part.trim())
          // 창 폭 갈림(@media)은 부품 크기 값으로 적을 수 없다 — 값은 규격 문서(K5 좁은 창)에.
          .filter((part) => /\d(?:px|rem)\b/.test(part) && !/^--c-[\w-]+\s*:/.test(part) && !/^@(?:media|container)/.test(part))
          .map((part) => `${name}: ${part}`),
      )
    expect(loose).toEqual([])
  })
})

// ------------------------------------------------------------------ 작은 부품(K6 · K7 · K10 · K11 · K13)
// N1 — 이름이 그 갈래인 화면 부품(Badge · Chip …)은 공용 부품을 부르는 얇은 감싸개(wrappers)뿐이고, 그 갈래가 아닌데 이름이 겹치는 것은 others 에
// 까닭과 함께 적는다. looks 는 화면이 공용 부품을 옛 겉(look)으로 바로 부르는 자리다 — 겉을 걷을 때(규격 ④) 줄을 지우고, 새 자리는 look 없이 부른다.
// N2 — css 는 그 갈래 이름(roots)으로 끝나는 화면 CSS 뿌리(지금 벌). 새 뿌리는 짓지 않는다(겉은 공용 부품 · 부품 토큰으로).
// N3 — drawn 은 화면이 그 뿌리 이름을 요소에 바로 다는 자리 — 묶는 칸이거나 그 갈래 밖의 것뿐이다(갈래 부품은 공용 부품이 그린다).
type Small = { names: string; roots: string; wrappers: string[]; others: string[]; looks: Record<string, string>; css: string[]; drawn: string[] }
const SMALL: Record<string, Small> = {
  Badge: {
    names: 'Badge',
    roots: 'badges?',
    wrappers: ['screens/process_capa_detail/Controls.tsx Badge', 'ui/controls.tsx Badge', 'ui/stlike/stlike.tsx Badge'],
    others: [],
    looks: {
      'screens/constraint_simulation/widgets.tsx InlineMarkdown': 'cs',
      'screens/home_settings/MonthlyTabs.tsx MonthlyEditor': 'hs',
      'screens/required_shortening/parts.tsx ProcessCard': 'shk · shk',
      'screens/required_shortening/progress.tsx ProgressCard': 'shk · prog',
      'screens/required_shortening/progress.tsx ProgressUnitsView': 'prog · prog · prog',
      'screens/scenario_management/SidePanels.tsx ChangesPanel': 'stl',
      'screens/standard_target_capa/index.tsx StandardTarget': 'stc',
      'screens/static_capa/index.tsx ResultBox': 'capa',
    },
    css: ['capa-badge', 'cs-badge', 'hs-badge', 'pcd-badge', 'shk-badge', 'shk-badges', 'shk-prog-badge', 'st-badge', 'stc-badge', 'stl-badge'],
    // 배지 둘을 묶는 칸.
    drawn: ['screens/required_shortening/parts.tsx shk-badges'],
  },
  Chip: {
    names: 'Chip',
    roots: 'chips?',
    wrappers: [],
    others: [
      // 머리 띠 칩(앱 틀 — 판을 여는 단추) 셋.
      'shell/HeaderChips.tsx ChangesChip',
      'shell/HeaderChips.tsx NoticeChip',
      'shell/HeaderChips.tsx ProcessChip',
      // 그림 위 겹층의 값 글(자리를 px 로 받는 그림 몫).
      'screens/home/overlay/Chip.tsx Chip',
    ],
    looks: {
      'screens/available_equipment_status/controls.tsx MultiSelect': 'eq',
      'screens/calculation_result/controls.tsx MultiSelect': 'calc',
      'screens/constraint_simulation/widgets.tsx MultiSelect': 'cs',
      'screens/home_settings/DisplayTab.tsx ProcessChips': 'hs',
      'screens/process_capa_detail/ConditionCard.tsx ProductFilter': 'pcd',
      'screens/required_shortening/parts.tsx ChipView': 'shk',
      'screens/scenario_management/ListGrid.tsx ListGrid': 'smg',
      // 3D 데이터 창 — 단계 · 테 칩과 덧표시 칩(테 없는 표지 — `data-mark`).
      'space3d/DataPanel.tsx DataPanel': 'map3d · map3d · map3dMark',
      'ui/ValueBand.tsx ValueBand': 'band',
      'ui/controls.tsx MultiSelect': 'st',
    },
    css: [
      'calc-chip',
      'capa-band-chip',
      'capa-chip',
      'capa-date-chip',
      'capa-home-chip',
      'capa-home-legend-chip',
      'capa-month-chip',
      'capa-multipick-chip',
      'capa-multipick-chips',
      'capa-space3d-chip',
      'capa-status-legend-chip',
      'cs-chip',
      'eq-chip',
      'eqm-chip',
      'eqm-chips',
      'hs-chip',
      'hs-chips',
      'pcd-chip',
      'shk-chip',
      'smg-calc-chip',
      'st-chip',
    ],
    drawn: [
      // 그림 범례의 색 네모(K4 범례 자리) · 그림 위 값 글.
      'screens/home/HomeBoard.tsx capa-status-legend-chip',
      'screens/home/LegendChips.tsx capa-home-legend-chip',
      'screens/home/LegendChips.tsx capa-status-legend-chip',
      'screens/home/overlay/Chip.tsx capa-home-chip',
      // 칩을 묶는 칸.
      'screens/home_settings/DisplayTab.tsx hs-chips',
      // 기준 정보 「표 조건」 여러 개 고르기 칸이 고른 값을 보이는 칩(K6 여럿 고르기 칸).
      'screens/reference_data/pickers.tsx capa-multipick-chip',
      'screens/reference_data/pickers.tsx capa-multipick-chips',
      // 머리 띠 칩(앱 틀).
      'shell/HeaderChips.tsx capa-chip',
      // 날짜 · 달 판의 빠른 선택(K6 날짜 칸).
      'ui/stlike/DateRangeField.tsx capa-date-chip',
      'ui/stlike/MonthRangePicker.tsx capa-month-chip',
    ],
  },
  Toggle: {
    names: 'Toggle|Switch',
    // 판 · 사이드바 · 편집 줄을 여닫는 단추(…-toggle)는 토글이 아니라 단추라 뺀다.
    roots: '(?<!popover-|sidebar-|card-)toggle|switch',
    wrappers: [
      'screens/calculation_result/controls.tsx Toggle',
      'screens/constraint_simulation/widgets.tsx Toggle',
      'screens/home/HomeSidebar.tsx Toggle',
      'screens/load_conversion/ConversionTab.tsx Toggle',
      'screens/process_capa_detail/Controls.tsx Toggle',
      'screens/space_status/widgets.tsx StToggle',
      'screens/standard_target_capa/widgets.tsx Toggle',
      'ui/controls.tsx Toggle',
    ],
    others: [
      // 고르기 묶음(K6 — 표 보기 · 생산계획 LOB 보기) 둘과 「주차별」 여는 단추.
      'screens/home/HomeBoard.tsx ViewSwitch',
      'screens/home/LobChartSwitch.tsx LobChartSwitch',
      'screens/required_shortening/parts.tsx WeeksToggle',
      // 도면 편집기 섬 안쪽(값만 맞춘다).
      'space/SpaceScreen.tsx LockableToggle',
    ],
    looks: {},
    css: [
      'calc-toggle',
      'capa-home-view-switch',
      'capa-st-toggle',
      'capa-toggle',
      'cs-toggle',
      'pcd-switch',
      'pcd-toggle',
      'smg-au-toggle',
      'st-toggle',
      'stc-toggle',
    ],
    drawn: [
      // 토글과 ⓘ 를 묶는 칸.
      'screens/scenario_management/AutoUpdateTab.tsx smg-au-toggle',
    ],
  },
  Expander: {
    names: 'Expander',
    roots: 'expander',
    wrappers: [
      'screens/admin_area/parts.tsx Expander',
      'screens/calculation_result/controls.tsx Expander',
      'screens/home/index.tsx Expander',
      'screens/process_capa_detail/Controls.tsx Expander',
      'screens/required_shortening/parts.tsx Expander',
      'screens/space_status/widgets.tsx StExpander',
      'screens/standard_target_capa/widgets.tsx Expander',
      'ui/controls.tsx Expander',
      'ui/stlike/stlike.tsx Expander',
    ],
    others: [],
    looks: {
      'screens/constraint_simulation/index.tsx ShortMonths': 'cs',
      'screens/home_settings/PastTab.tsx PastTableBox': 'hs',
      'screens/required_shortening/progress.tsx ProgressCard': 'out',
    },
    css: ['adm-expander', 'calc-expander', 'capa-home-expander', 'cs-expander'],
    drawn: [],
  },
  Segmented: {
    names: 'Segmented|Segments',
    roots: 'segmented|segments?|seg',
    wrappers: [
      'screens/available_equipment_status/controls.tsx Segmented',
      'screens/calculation_result/controls.tsx Segmented',
      'screens/constraint_simulation/widgets.tsx Segmented',
      'screens/process_capa_detail/Controls.tsx Segmented',
      'screens/space_status/LayerParts.tsx StSegmented',
      'screens/standard_target_capa/widgets.tsx Segmented',
      'ui/stlike/stlike.tsx Segmented',
    ],
    others: [],
    looks: {
      'screens/available_equipment_status/MasterGrid.tsx MasterGrid': 'eqm',
      'screens/home/HomeBoard.tsx ViewSwitch': 'homeview',
      'screens/home/HomeSidebar.tsx HomeViewCard': 'home',
      'screens/home/LobChartSwitch.tsx LobChartSwitch': 'homeview',
      'screens/load_conversion/ConversionTab.tsx ConversionTab': 'lc',
      'screens/reference_data/StepDialog.tsx StepDialog': 'kinds',
      'screens/reference_data/index.tsx ReferenceData': 'kinds',
      'screens/required_shortening/index.tsx BasisPick': 'shk',
      'screens/space_status/FloorList.tsx Buildings': 'space',
      'shell/AlertCenter.tsx AlarmPanel': 'alarm',
    },
    css: [
      'calc-segment',
      'calc-segmented',
      'capa-alarm-seg',
      'capa-segment',
      'capa-segmented',
      'capa-segments',
      'capa-st-segment',
      'capa-st-segmented',
      'cs-segment',
      'cs-segmented',
      'eq-segment',
      'eq-segmented',
      'eqm-seg',
      'pcd-segment',
      'pcd-segmented',
      'shk-segmented',
      'st-segmented',
      'stc-segment',
      'stc-segmented',
      'stl-segment',
      'stl-segmented',
    ],
    drawn: [],
  },
  Radio: {
    names: 'Radio',
    roots: 'radios?',
    wrappers: ['screens/space_status/widgets.tsx StRadio', 'ui/stlike/stlike.tsx Radio'],
    others: [],
    looks: {
      'screens/admin_area/GradePreview.tsx GradePreviewPopover': 'stlbare',
      'screens/home/HomeDialogs.tsx KeyProcessDialog': 'home',
      'screens/required_shortening/dialogs.tsx LevelBody': 'shk',
    },
    css: ['capa-home-radio', 'shk-radios', 'stl-radio'],
    drawn: [],
  },
  Pills: {
    names: 'Pills?',
    roots: 'pills?',
    wrappers: ['screens/process_capa_detail/Controls.tsx Pills', 'screens/space_status/LayerParts.tsx StPills'],
    others: [],
    looks: {
      'screens/available_equipment_status/MasterGrid.tsx BulkSet': 'eqm',
      'screens/available_equipment_status/NewUnit.tsx NewField': 'eqm',
      'screens/available_equipment_status/UnitDetail.tsx DetailField': 'eqm',
      'screens/constraint_simulation/widgets.tsx PresetNumber': 'cs',
      'screens/home/HomeSidebar.tsx Chips': 'home',
      'screens/home/HomeSidebar.tsx LineClassRow': 'home',
    },
    css: ['capa-pill', 'cs-pill', 'cs-pills', 'pcd-pill', 'pcd-pills', 'st-pill'],
    // 이름 줄과 칩 줄을 묶는 칸.
    drawn: ['screens/space_status/LayerParts.tsx st-pills'],
  },
  Tabs: {
    names: 'Tabs',
    // 탭 한 칸(…-tab)은 앱 탭 줄(틀)의 조각 이름이 많아 줄 이름으로만 본다.
    roots: 'tabs',
    wrappers: ['screens/available_equipment_status/controls.tsx ScreenTabs', 'screens/calculation_result/controls.tsx InnerTabs', 'ui/stlike/stlike.tsx Tabs'],
    // 앱 탭 줄(틀).
    others: ['shell/PageTabs.tsx PageTabs'],
    // 탭 줄은 옛 겉을 걷었다 — 모두 규격 겉이다.
    looks: {},
    css: ['capa-page-tabs'],
    drawn: ['shell/PageTabs.tsx capa-page-tabs'],
  },
  KpiCard: {
    names: 'KpiCard|Metric|Kpi',
    roots: 'metric|kpi',
    wrappers: ['screens/constraint_simulation/index.tsx Metric', 'screens/standard_target_capa/views.tsx Metric', 'ui/stlike/stlike.tsx Metric'],
    others: [],
    looks: {
      'screens/available_equipment_status/SummaryMore.tsx MoreResult': 'card',
      'screens/required_shortening/progress.tsx ProgressSummaryView': 'shk · shk · shk',
      'screens/required_shortening/qual.tsx Kpis': 'card',
      'screens/static_capa/index.tsx ResultBox': 'card',
    },
    css: ['capa-metric', 'shk-kpi', 'stc-metric'],
    // 공용 칸에 덧붙인 자리 이름.
    drawn: ['screens/constraint_simulation/index.tsx cs-metric'],
  },
  VerdictMark: {
    names: 'Verdict|VerdictMark',
    roots: 'verdict|verdict-mark',
    wrappers: [],
    others: [],
    looks: {
      'screens/home/SummaryNote.tsx SummaryNote': 'metric',
      'screens/home/SummaryNote.tsx TipBody': 'metric',
      'ui/ValueBand.tsx ValueBand': 'band',
    },
    css: ['adm-list-verdict', 'capa-band-verdict', 'capa-band-verdict-mark', 'capa-metric-verdict', 'capa-metric-verdict-mark'],
    // Admin 왼쪽 목록의 상태 점 + 낱말(확보율 판정이 아님).
    drawn: ['screens/admin_area/AdminList.tsx adm-list-verdict'],
  },
}

// N3 — 작은 부품이 맡은 요소 · 역할을 화면이 바로 적는 자리. 공용 부품 밖에 남은 것은 부품과 일이 다른 것뿐이다.
const ELEMENTS: Record<string, { pattern: RegExp; sites: string[] }> = {
  '밀이 단추(role=switch)': { pattern: /role="switch"/, sites: [] },
  '탭(role=tab · tablist)': {
    pattern: /role="tab(?:list)?"/,
    // 앱 탭 줄(틀) · Admin 왼쪽 세로 목록(면을 고르는 줄 — 밑줄 탭이 아님).
    sites: ['screens/admin_area/AdminList.tsx', 'shell/PageTabs.tsx'],
  },
  '펼침(<details>)': { pattern: /<details[\s>]/, sites: [] },
  '글 칸(공용 글 칸 겉 st-input)': {
    pattern: /className="st-input[\s"]/,
    sites: [
      // 공용 글 칸(TextInput · TextArea) 자리.
      'ui/controls.tsx',
      // 개선 분류 목록 창 줄 안 이름 · 글자 칸 — 공용 글 칸에 숨긴 이름표 · 초점 옮김 ref 가 없어 손으로 지었다(그 둘이 서면 옮긴다).
      'screens/improve_cards/CategoriesWindow.tsx',
    ],
  },
  '라디오(type=radio · role=radio · radiogroup)': {
    pattern: /type="radio"|role="radio(?:group)?"/,
    sites: [],
  },
  '켜고 끄는 단추(aria-pressed)': {
    pattern: /aria-pressed=/,
    sites: [
      // 편집 표 막대의 도구(전체 화면 · 변경 목록 · 조회 범위 밖).
      'grid/view/GridToolbar.tsx',
      // 그림 범례 · 그림 위 막대 단추(그림 틀 몫).
      'screens/home/LegendChips.tsx',
      'screens/home/ShareFocus.tsx',
      // 고르기 상자의 펼친 목록 한 줄.
      'screens/space_status/widgets.tsx',
      'ui/controls.tsx',
      // 앱 틀 — 테마 단추 · 탭 고정.
      'shell/HeaderBand.tsx',
      'shell/PageTabs.tsx',
      // 도면 편집기 섬 안쪽.
      'space/SpaceScreen.tsx',
      // 날짜 · 달 판의 칸과 빠른 선택.
      'ui/stlike/DateRangeField.tsx',
      'ui/stlike/MonthRangePicker.tsx',
    ],
  },
}

// 손 고르기(manual — 화살표는 초점만 옮기고 Enter · Space 로 고름)인 고르기 묶음 · 탭 줄 — 고르면 무거운 계산이 돌거나, 편집 표가 열려 초점을 받거나, 하던 것이 바뀌는
// 자리뿐이다. 나머지는 모두 화살표로 바로 고른다(잇달아 누르면 마지막 고름 한 번 — ui/kit/roving).
const MANUAL_PICKS = [
  // 생산 계획 탭 — PKG PLAN · 수율 편집 표를 열고 표가 초점을 받는다.
  'screens/load_conversion/index.tsx LoadConversion',
  // 기준 정보 종류 — 종류마다 편집 표를 새로 열고 표가 초점을 받는다.
  'screens/reference_data/index.tsx ReferenceData',
  // 점검 — 고른 리비전의 전체 기간 계산.
  'screens/scenario_management/ListManagement.tsx ListManagement',
  // 겹친 달 처리 — 합치기를 다시 셈한다.
  'screens/scenario_management/MergePanel.tsx MergePanel',
  // 등록 길 — 바꾸면 올린 파일을 놓는다.
  'screens/scenario_management/RegisterTab.tsx RegisterTab',
  // 동 묶음 — 그 동의 모든 층 사용을 한꺼번에 바꾼다.
  'screens/space_status/FloorList.tsx Buildings',
]

describe('갈라 쓰기 금지 그물 — 작은 부품', () => {
  /** 화면 · 틀의 소스(공용 부품 · 개발 견본 밖). */
  const outside = (suffix: RegExp) => files(suffix).filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/'))

  it.each(Object.entries(SMALL))('%s — 화면의 부품 정의는 공용 부품을 부르는 감싸개뿐이다(N1)', (kit, small) => {
    const found: Record<'wrappers' | 'others', string[]> = { wrappers: [], others: [] }
    for (const name of outside(/\.tsx$/)) {
      const body = code(name)
      for (const match of body.matchAll(new RegExp(`^(?:export )?(?:default )?(?:function|const|let)\\s+([A-Z]?\\w*(?:${small.names}))\\b(?=[(<:\\s])`, 'gm'))) {
        const owner = `${name} ${match[1] ?? ''}`
        if (!/^(?:St)?[A-Z]/.test(match[1] ?? '')) continue
        const at = match.index ?? 0
        const end = [...body.matchAll(DEFINITION)].map((item) => item.index ?? 0).find((value) => value > at)
        const drawn = kitImports(body, kit).some(({ local }) => new RegExp(`<${local}[\\s>]`).test(body.slice(at, end)))
        found[drawn ? 'wrappers' : 'others'].push(owner)
      }
    }
    expect(found.wrappers.sort()).toEqual([...small.wrappers].sort())
    expect(found.others.sort()).toEqual([...small.others].sort())
  })

  it.each(Object.entries(SMALL))('%s — 옛 겉(look)은 감싸개와 장부의 자리에서만 부른다(N1)', (kit, small) => {
    const looks: Record<string, string> = {}
    for (const name of outside(/\.tsx$/)) {
      const body = code(name)
      for (const { local } of kitImports(body, kit)) {
        for (const { at, attrs } of openings(body, local)) {
          const look = written(attrs, 'look')
          const owner = `${name} ${definitionAt(body, at)}`
          if (look === null || small.wrappers.includes(owner)) continue
          looks[owner] = looks[owner] ? `${looks[owner]} · ${look}` : look
        }
      }
    }
    expect(looks).toEqual(small.looks)
  })

  it.each(Object.entries(SMALL))('%s — 그 갈래 이름의 화면 CSS 뿌리는 장부 밖에서 새로 생기지 않는다(N2)', (_kit, small) => {
    const roots = new Set(
      outside(/\.css$/).flatMap((name) => [...code(name).matchAll(new RegExp(`\\.([a-z][a-z0-9-]*-(?:${small.roots}))(?![\\w-])`, 'g'))].map((match) => match[1] ?? '')),
    )
    expect([...roots].sort()).toEqual([...small.css].sort())
  })

  it.each(Object.entries(SMALL))('%s — 화면은 그 갈래의 요소를 손으로 짓지 않는다(N3)', (_kit, small) => {
    const drawn = new Set(
      outside(/\.tsx$/).flatMap((name) =>
        [...code(name).matchAll(/className=(?:"([^"]*)"|\{`([^`]*)`)/g)].flatMap((match) =>
          (match[1] ?? match[2] ?? '')
            .split(/\s+/)
            .filter((word) => new RegExp(`^[a-z][a-z0-9-]*-(?:${small.roots})$`).test(word))
            .map((word) => `${name} ${word}`),
        ),
      ),
    )
    expect([...drawn].sort()).toEqual([...small.drawn].sort())
  })

  it('판정 네모 「■」 은 공용 판정 글자만 그린다 — 화면이 네모를 손으로 세우지 않는다(UI-DAT-03)', () => {
    expect(outside(/\.tsx?$/).filter((name) => code(name).includes('■'))).toEqual([])
  })

  it.each(Object.entries(ELEMENTS))('%s 을 바로 적는 화면은 장부뿐이다(N3)', (_name, { pattern, sites }) => {
    expect(outside(/\.tsx$/).filter((name) => pattern.test(code(name)))).toEqual([...sites].sort())
  })

  it('고르기 묶음 · 탭 줄의 글쇠는 공용 한 벌이다 — 손 고르기로 두는 자리는 장부뿐이다', () => {
    const manual: string[] = []
    for (const name of outside(/\.tsx$/)) {
      const body = code(name)
      for (const part of ['Segmented', 'KitSegmented', 'Tabs', 'KitTabs', 'ScreenTabs', 'InnerTabs', 'StSegmented']) {
        for (const { at, attrs } of openings(body, part)) if (/(?:^|\s)manual(?:\s|$)/.test(attrs)) manual.push(`${name} ${definitionAt(body, at)}`)
      }
    }
    expect(manual.sort()).toEqual(MANUAL_PICKS)
  })
})

// ---------------------------------------------------------------- 팝오버 · 메뉴(K12)
// N1 — 화면 팝오버 부품 — 이름만 남은 얇은 감싸개. 모두 공용 팝오버를 부르고 제 여는 단추 · 판 · 닫기를 짓지 않는다. 겉을 걷을 때(규격 ④) 줄을 지운다.
const POPOVER_WRAPPERS = [
  'screens/admin_area/parts.tsx Popover',
  'screens/available_equipment_status/Loader.tsx Popover',
  'screens/required_shortening/parts.tsx Popover',
  'screens/space_status/widgets.tsx StPopover',
  'ui/stlike/stlike.tsx Popover',
]
// 옛 겉 메뉴 — 「내려받기 ▾」 감싸개 넷(산출 결과 · Static 대비 일정 · 공정 Capa 상세 · 필요 단축 일정)과 생산 계획 「⋯」.
const MENU_CALLERS = [
  'screens/available_equipment_status/Gap.tsx DownloadMenu',
  'screens/calculation_result/controls.tsx DownloadMenu',
  'screens/load_conversion/GridTab.tsx GridTab',
  'screens/process_capa_detail/Controls.tsx DownloadMenu',
  'screens/required_shortening/dialogs.tsx Downloads',
]
// 판 닫기 손잡이(usePopoverDismiss)를 바로 부르는 곳 — 공용 팝오버 말고는 맞댈 단추 꼴이 다른 판이다(표 칸 판 · 편집 표 「단축키」 판).
const DISMISS_CALLERS = ['grid/view/GridToolbar.tsx', 'ui/kit/ColumnPicker.tsx', 'ui/kit/Popover.tsx']

describe('갈라 쓰기 금지 그물 — 팝오버 · 메뉴', () => {
  it('옛 겉 팝오버는 장부의 얇은 감싸개에서만 부른다 — 감싸개는 제 단추 · 판을 짓지 않는다', () => {
    const drawn = new Set<string>()
    for (const name of files(/\.tsx$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      for (const { local } of kitImports(body, 'Popover')) {
        for (const { at, attrs } of openings(body, local)) {
          if (!/(?:^|\s)look=/.test(attrs)) continue
          const owner = definitionAt(body, at)
          const from = body.search(new RegExp(`^(?:export )?function ${owner}\\b`, 'm'))
          const end = [...body.matchAll(DEFINITION)].map((item) => item.index ?? 0).find((value) => value > from)
          expect([name, owner, /<(?:button|section|a)[\s>]/.test(body.slice(from, end))]).toEqual([name, owner, false])
          drawn.add(`${name} ${owner}`)
        }
      }
    }
    expect([...drawn].sort()).toEqual([...POPOVER_WRAPPERS].sort())
  })

  it('「내려받기 ▾」 · 「<동사> ▾」 메뉴는 공용 메뉴 하나다 — 옛 겉은 장부의 자리에서만, 배관(PopoverBox)은 ui/kit 안', () => {
    const drawn = new Set<string>()
    const box: string[] = []
    for (const name of files(/\.tsx$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      if (/\bPopoverBox\b/.test(body)) box.push(name)
      for (const { local } of kitImports(body, 'Menu')) {
        for (const { at, attrs } of openings(body, local)) if (/(?:^|\s)look=/.test(attrs)) drawn.add(`${name} ${definitionAt(body, at)}`)
      }
    }
    expect([...drawn].sort()).toEqual([...MENU_CALLERS].sort())
    expect(box).toEqual([])
    // 화면이 메뉴 그릇 · 메뉴 줄을 손으로 짓지 않는다(견본 화면 밖 — 오른쪽 누름 메뉴는 ui/ContextMenu).
    const hand = files(/\.tsx$/).filter((name) => /role="menu(?:item)?"/.test(code(name)))
    expect(hand).toEqual(['ui/ContextMenu.tsx'])
  })

  it('판 닫기 손잡이를 바로 부르는 곳은 장부뿐이다 — 새 판은 공용 팝오버로 짓는다', () => {
    const calling = files(/\.tsx$/).filter((name) => /\busePopoverDismiss\(/.test(code(name)))
    expect(calling).toEqual([...DISMISS_CALLERS].sort())
  })

  it('화면 CSS · 소스는 공용 팝오버 · 메뉴 클래스(kit-pop… · kit-menu…)를 달거나 고르지 않는다', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)].filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/') && /\bkit-(?:pop|menu)\b/.test(code(name)))
    expect(touching).toEqual([])
  })
})

// ---------------------------------------------------------------- 표(K2 · K3)
// N3 — <table> 을 그리는 자리와 그 수. 공용 표 셋(읽기 표 바닥 · 작은 표 · 달 · 주차 표)에 서고, 남은 자리는 아래 장부뿐이다 — 새 표는 공용 표로 짓는다.
const SHARED_TABLES: Record<string, number> = { 'ui/DataTable.tsx': 1, 'ui/kit/PeriodTable.tsx': 1, 'ui/kit/SmallTable.tsx': 1 }
const TABLES_LEFT: Record<string, number> = {
  // 큰 표 · 층 읽기 표 — 바닥 옮김 때(설비 마스터 · 층 사용 편집 · 층 읽기 표).
  'screens/available_equipment_status/MasterGrid.tsx': 1,
  'screens/space_status/FloorList.tsx': 1,
  'screens/space_status/FloorTable.tsx': 1,
  // 칸에 치는 작은 표 · 한 줄 고르는 목록.
  'screens/required_shortening/qual.tsx': 1,
  'screens/scenario_management/RegisterTab.tsx': 1,
  // 글 속 표(Guide) · 편집 표 「단축키」 판.
  'grid/view/GridToolbar.tsx': 1,
  'ui/Markdown.tsx': 1,
}
// 달 · 주차 표의 옛 겉 자리 — 겉을 걷을 때(규격 ④) 줄을 지운다.
const PERIOD_TABLES: Record<string, string> = {
  'screens/calculation_result/MonthTable.tsx MonthTable': 'calc',
  'screens/standard_target_capa/WeekTable.tsx WeekTable': 'stc',
}
// 손으로 지은 가로 막대 — 공용 막대와 동작이 달라 옮기지 않는다: HOME 은 손잡이 줄 오른쪽 끝에 달 넘기기 단추 자리를 비우고 키보드는 그 단추가 맡는다(막대에 Tab 이
// 닿지 않음), 표준 목표는 화살표 걸음이 주차 칸 하나(공용 80px)이고 손잡이 길이에 붙은 이름 칸 폭도 센다.
const BARS_LEFT = ['screens/home/HomeBoard.tsx', 'screens/standard_target_capa/WeekTable.tsx']

describe('갈라 쓰기 금지 그물 — 표', () => {
  it('표에 올리면 뜨는 막대는 공용 표 도구 막대 하나다 — 화면 · 표가 막대 · 칸 판 · 찾기 칸을 손으로 짓지 않는다', () => {
    const hand = files(/\.tsx$/).filter((name) => !name.startsWith('ui/kit/') && /["'`\s]capa-table-(?:tools|pick-menu|search)\b/.test(code(name)))
    expect(hand).toEqual([])
    const using = files(/\.tsx$/).filter((name) => !/^(?:ui\/kit|dev)\//.test(name) && /<TableTools[\s>]/.test(code(name)))
    expect(using).toEqual(['grid/view/LocalBar.tsx', 'screens/space_status/FloorTable.tsx', 'ui/DataTable.tsx'])
  })

  it('<table> 은 공용 표에만 선다 — 남은 자리는 장부의 파일 · 수뿐이다(규격 N3)', () => {
    const drawing: Record<string, number> = {}
    for (const name of files(/\.tsx$/)) {
      const count = [...code(name).matchAll(/<table[\s>]/g)].length
      if (count) drawing[name] = count
    }
    expect(drawing).toEqual({ ...SHARED_TABLES, ...TABLES_LEFT })
  })

  it('화면 CSS · 소스는 공용 작은 표 · 달 · 주차 표 클래스(kit-table · kit-period…)를 달거나 고르지 않는다', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)].filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/') && /\bkit-(?:table|period)\b/.test(code(name)))
    expect(touching).toEqual([])
  })

  it('달 · 주차 표의 옛 겉은 장부의 자리에서만 부른다 — 새 달 표는 look 없이(규격 겉) 부른다', () => {
    const looks: Record<string, string> = {}
    for (const name of files(/\.tsx$/)) {
      if (name.startsWith('ui/kit/')) continue
      const body = code(name)
      for (const { local } of kitImports(body, 'PeriodTable')) {
        for (const { at, attrs } of openings(body, local)) {
          const look = written(attrs, 'look')
          if (look !== null) looks[`${name} ${definitionAt(body, at)}`] = look
        }
      }
    }
    expect(looks).toEqual(PERIOD_TABLES)
  })

  it('가로 막대는 공용 하나(ui/HScrollbar)다 — 손잡이를 손으로 짓는 자리는 장부뿐이다', () => {
    const hand = files(/\.tsx$/).filter((name) => /scrollbar-thumb|role="scrollbar"/.test(code(name)))
    expect(hand).toEqual(['ui/HScrollbar.tsx', ...BARS_LEFT].sort())
  })
})

// ---------------------------------------------------------------- 그림(K4)
// N6 — 화면이 그림을 부르는 창구는 공용 그림 틀(FigureFrame) 하나다. 그림 그릇(charts 의 PlotlyFigure · VegaFigure · SlotState)은 틀과 개발 견본만 부른다.
const FIGURE_WINDOWS = ['ui/kit/FigureFrame.tsx']
// 옛 겉 제목 줄(look)이 선 자리 — 겉을 걷을 때(규격 ④) 줄을 지운다.
const FIGURE_LOOKS: Record<string, string> = {
  'screens/constraint_simulation/index.tsx ConstraintSimulation': 'cs · cs',
  'screens/load_conversion/ConversionTab.tsx ConversionTab': 'plan',
}
// 월 시트 틀 · 붙는 머리 줄의 옛 겉 자리.
const SHEET_LOOKS: Record<string, string> = {
  'screens/available_equipment_status/Gap.tsx SheetCanvas': 'gap',
  'screens/constraint_simulation/index.tsx SheetCanvas': 'cs',
  'screens/home/HomeBoard.tsx HomeBoard': 'home',
  'screens/load_conversion/ConversionTab.tsx SplitTable': 'split',
  'screens/process_capa_detail/Canvas.tsx Canvas': 'pcd · pcd',
}
// 틀 밖에서 라벨 칸 + 월 칸 격자를 쥔 자리 — HOME 판은 그림 여덟과 구획 제목 띠 · 겹층이 한 격자이고, 붙는 자리가 셋(손잡이 · 달 머리 · 구획 띠)이며 손잡이 줄 끝에 달
// 넘기기 단추가 선다. 틀로 옮기면 굴림마다 판 전체가 다시 그려진다.
const SHEETS_LEFT = ['screens/home/HomeBoard.tsx']
// 공용 막대 대신 선 브라우저 막대 — Static 대비 일정(읽기 도구 · Tab 밖의 막대 — 공용 막대로 바꾸면 Tab 자리와 손잡이 꼴이 바뀐다).
const NATIVE_BARS = ['screens/available_equipment_status/Gap.tsx']

describe('갈라 쓰기 금지 그물 — 그림', () => {
  const callers = (modules: string) => {
    const looks: Record<string, string> = {}
    for (const name of files(/\.tsx$/)) {
      if (/^(?:ui\/kit|dev)\//.test(name)) continue
      const body = code(name)
      const held = kitImports(body, modules).flatMap(({ local }) => openings(body, local)).sort((a, b) => a.at - b.at)
      for (const { at, attrs } of held) {
        const look = written(attrs, 'look')
        if (look === null) continue
        const owner = `${name} ${definitionAt(body, at)}`
        looks[owner] = looks[owner] ? `${looks[owner]} · ${look}` : look
      }
    }
    return looks
  }

  it('화면이 그림을 부르는 창구는 공용 그림 틀 하나다 — 그림 그릇을 바로 부르는 화면이 없다(규격 N6)', () => {
    const drawing = files(/\.tsx$/).filter((name) => !/^(?:charts|dev)\//.test(name) && /<(?:PlotlyFigure|VegaFigure|SlotState)[\s>]/.test(code(name)))
    expect(drawing).toEqual(FIGURE_WINDOWS)
  })

  it('옛 겉 제목 줄 · 월 시트 틀은 장부의 자리에서만 부른다 — 새 그림은 look 없이(규격 겉) 부른다', () => {
    expect(callers('FigureFrame')).toEqual(FIGURE_LOOKS)
    expect(callers('MonthSheetFrame|SheetHead')).toEqual(SHEET_LOOKS)
  })

  it('라벨 칸 + 월 칸 격자를 손으로 짓는 자리와 공용 막대 대신 선 브라우저 막대는 장부뿐이다', () => {
    const outside = files(/\.tsx$/).filter((name) => !/^(?:ui\/kit|dev)\//.test(name))
    const panes = (name: string) => [...code(name).matchAll(/className=(?:"([^"]*)"|\{`([^`]*)`)/g)].flatMap((match) => (match[1] ?? match[2] ?? '').split(/\s+/))
    expect(outside.filter((name) => panes(name).some((word) => /-(?:canvas-months|sheet-months|split-months|month-region|month-scroll)$/.test(word)))).toEqual(SHEETS_LEFT)
    expect(outside.filter((name) => kitImports(code(name), 'MonthSheetFrame').some(({ local }) => openings(code(name), local).some(({ attrs }) => /(?:^|\s)bar=/.test(attrs))))).toEqual(NATIVE_BARS)
  })

  it('화면 CSS · 소스는 그림 틀 클래스(kit-figure… · kit-sheet…)를 달거나 고르지 않는다', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)].filter((name) => !/^(?:ui\/kit|dev)\//.test(name) && /\bkit-(?:figure|sheet)\b/.test(code(name)))
    expect(touching).toEqual([])
  })
})

// ---------------------------------------------------------------- 상태(K9)
// 「불러오는 중…」 글(틀 글 `SHELL_TEXT.loading` 도) · 「…」 · 도는 표지가 서는 파일과 수 — 계산이 도는 자리(점검 · 부대공정 얹기)와 누른 일이 도는 동안(복제 · 파생 저장 ·
// 공식 지정 · 자동 갱신 · 파일 읽기 · 등록 · 조회 · 빠진 수요 셈)이고 무엇을 기다리는지 적는다. 처음 받는 동안은 공용 뼈대다(SKELETONS). 줄기만 한다.
// 텃밭마을의 가운데 판(`community/ConnectionMark`)은 게임 창 앞을 막는 연결 판이라 이 줄이 아니다.
const WAITING_LEFT: Record<string, number> = {
  'screens/load_conversion/GridTab.tsx': 1,
  'screens/scenario_management/AutoUpdateTab.tsx': 1,
  'screens/scenario_management/CheckPanel.tsx': 1,
  'screens/scenario_management/ClonePanel.tsx': 1,
  'screens/scenario_management/DeriveSave.tsx': 1,
  'screens/scenario_management/ExtraPanel.tsx': 1,
  'screens/scenario_management/OfficialDialog.tsx': 1,
  'screens/scenario_management/RegisterTab.tsx': 5,
  'screens/scenario_management/ShiftPanel.tsx': 1,
  // 앱 틀 — 신원 · 화면 목록을 받기 전의 첫 글.
  'shell/AppShell.tsx': 2,
}
// 처음 받는 동안의 뼈대(LoadingLine)가 서는 파일과 수 — 높이를 미리 모르는 팝업 · 옆 칸 · 펼침 · 처음 여는 탭(UI-PRF-05). 높이를 아는 표 · 그림은 같은 높이 빈 자리(StateBox)다.
const SKELETONS: Record<string, number> = {
  'improve/CardWindow.tsx': 1,
  'screens/admin_area/SettingHistory.tsx': 1,
  'screens/available_equipment_status/Baseline.tsx': 1,
  'screens/available_equipment_status/CutoffDialog.tsx': 1,
  'screens/available_equipment_status/NewUnit.tsx': 1,
  'screens/available_equipment_status/SaveHistory.tsx': 1,
  'screens/available_equipment_status/UnitDetail.tsx': 1,
  'screens/home/HomeDialogs.tsx': 1,
  'screens/home_settings/index.tsx': 1,
  'screens/process_capa_detail/Evidence.tsx': 1,
  'screens/required_shortening/qual.tsx': 1,
  'screens/scenario_management/AutoUpdateTab.tsx': 1,
  'screens/scenario_management/CheckPanel.tsx': 1,
  'screens/scenario_management/EquipmentCompare.tsx': 1,
  'screens/scenario_management/EquipmentTab.tsx': 1,
  'screens/scenario_management/MergePanel.tsx': 1,
  'screens/scenario_management/OfficialDialog.tsx': 1,
  'screens/scenario_management/RegisterTab.tsx': 1,
  'screens/scenario_management/ShiftPanel.tsx': 1,
  'screens/scenario_management/SidePanels.tsx': 2,
  'screens/scenario_management/index.tsx': 1,
  'shell/ConditionPopups.tsx': 2,
  'shell/EquipmentPopup.tsx': 1,
  'shell/GuideDialog.tsx': 1,
  'ui/kit/ProcessPicker.tsx': 1,
}

describe('갈라 쓰기 금지 그물 — 상태', () => {
  it('기다리는 글 · 도는 표지는 장부의 파일 · 수뿐이다 — 화면이 새로 짓지 않는다', () => {
    const waiting: Record<string, number> = {}
    for (const name of files(/\.tsx$/)) {
      if (/^(?:ui|dev|grid\/demo)\//.test(name)) continue
      const count = [...code(name).matchAll(/<Spinner\b|-spinner\b|[>']불러오는 중|SHELL_TEXT\.loading|>…</g)].length
      if (count) waiting[name] = count
    }
    expect(waiting).toEqual(WAITING_LEFT)
  })

  it('처음 받는 동안의 뼈대는 공용 하나(LoadingLine)이고, 서는 곳은 장부뿐이다 — 화면이 뼈대 줄을 손으로 짓지 않는다', () => {
    const using: Record<string, number> = {}
    const hand: string[] = []
    for (const name of files(/\.tsx$/)) {
      if (name.startsWith('dev/')) continue
      const count = [...code(name).matchAll(/<LoadingLine[\s/>]/g)].length
      if (count) using[name] = count
      if (name !== 'ui/kit/StateLine.tsx' && /\bkit-(?:loading|bone)\b/.test(code(name))) hand.push(name)
    }
    expect(using).toEqual(SKELETONS)
    expect(hand).toEqual([])
  })

  it('빈 결과 한 줄은 공용 상태 줄(EmptyLine)로만 그린다 — 화면이 그 클래스를 손으로 달지 않는다', () => {
    const hand = files(/\.tsx$/).filter((name) => !name.startsWith('ui/kit/') && /["'`\s](?:capa-empty-line|shk-empty)\b/.test(code(name)))
    expect(hand).toEqual([])
  })
})

// ---------------------------------------------------------------- 옆 판(K8)
describe('갈라 쓰기 금지 그물 — 옆 판', () => {
  it('칸막이 손잡이는 공용 하나다 — 끌기를 손으로 짓는 화면이 없고, 옆 판 그릇 · 손잡이를 쓰는 곳은 넷뿐이다', () => {
    const hand = files(/\.tsx$/).filter((name) => name !== 'ui/SidePane.tsx' && /aria-label="칸막이/.test(code(name)))
    expect(hand).toEqual([])
    const using = files(/\.tsx$/)
      .filter((name) => !name.startsWith('dev/') && /<(?:SidePane|SideGrip)[\s>]/.test(code(name)))
      .filter((name) => name !== 'ui/SidePane.tsx')
    expect(using).toEqual([
      'screens/available_equipment_status/MasterSide.tsx',
      'screens/improve_map/index.tsx',
      'screens/process_capa_detail/index.tsx',
      'screens/scenario_management/ListManagement.tsx',
    ])
  })
})

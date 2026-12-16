// Purpose: 갈라 쓰기 금지 그물(docs/react/kit.md 「그물」) 소스 훑기 — 팝업 <dialog> 는 공용 팝업 부품과 제목 줄 없는 판에만 서고 화면은 팝업 껍데기를 짓지 않으며, 화면 단추 부품은 공용 단추를 부르는 감싸개뿐이고, 옛 겉 팝업(겉 · 크기 단계까지) · 단추를 쓰는 곳과 팝업 CSS 뿌리 이름은 장부 밖에서 새로 생기지 않으며, 화면 CSS 는 부품 클래스 · 부품 크기 값을 덮지 못하고 부품 CSS 는 낱값 치수를 부품 크기 값에만 둔다(장부는 줄기만 한다 — 낡은 줄도 실패).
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
// 붙여넣기 창이 쥔 것. 화면마다 겉을 걷을 때(규격 ④) 줄을 지운다 — 새 팝업은 look 없이(규격 겉) 부른다. 겉 밖 탈출구(폭 · 닫기 이름 · 키 먼저
// 받기)를 쓰는 줄은 LEGACY_HATCHES 가 따로 센다.
const LEGACY_LOOK_CALLERS: Record<string, string> = {
  'screens/admin_area/StartCheck.tsx TokenRow': 'adm 없음',
  'screens/admin_area/tabs.tsx NoticeTab': 'adm 없음',
  'screens/admin_area/tabs.tsx PasteDialog': 'adm 붙여넣기',
  'screens/available_equipment_status/CutoffDialog.tsx CutoffDialog': 'eq 없음',
  'screens/available_equipment_status/ImportDialog.tsx ImportDialog': 'stl 붙여넣기',
  'screens/available_equipment_status/SaveHistory.tsx SaveHistory': 'stl lg',
  'screens/calculation_result/ProcessPicker.tsx ProcessPicker': 'calc 없음',
  'screens/home/HomeDialogs.tsx KeyProcessDialog': 'home sm',
  'screens/home/HomeDialogs.tsx ProcessFilterDialog': 'home lg',
  'screens/home_settings/index.tsx HomeSettingsDialog': 'hs 없음',
  'screens/load_conversion/dialogs.tsx PasteDialog': 'st 붙여넣기',
  'screens/load_conversion/dialogs.tsx VirtualProductDialog': 'st md',
  'screens/reference_data/PasteDialog.tsx PasteDialog': 'paste 붙여넣기',
  'screens/reference_data/StepDialog.tsx StepDialog': 'ref lg',
  'screens/reference_data/pickers.tsx ProcessDialog': 'ref sm',
  'screens/required_shortening/dialogs.tsx CumulativeDialog': 'shk md',
  'screens/required_shortening/dialogs.tsx LevelDialog': 'shk sm',
  'screens/required_shortening/qual.tsx QualDialog': 'shk 제 폭',
  'screens/scenario_management/CheckPanel.tsx CheckPanel': 'stl lg',
  'screens/scenario_management/OfficialDialog.tsx OfficialDialog': 'stl md',
  'screens/standard_target_capa/dialogs.tsx ClearDialog': 'stc sm',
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
  'screens/calculation_result/ProcessPicker.tsx onKeyDown',
  'screens/load_conversion/dialogs.tsx closeLabel',
  'screens/reference_data/pickers.tsx onKeyDown',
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
          for (const match of attrs.matchAll(/(?:^|\s)(width|closeLabel|onKeyDown)=/g)) hatches.add(`${name} ${match[1] ?? ''}`)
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
          // 창 폭 갈림(@media)은 부품 크기 값으로 적을 수 없다 — 값은 규격 문서(K5 좁은 창)에.
          .filter((part) => /\d(?:px|rem)\b/.test(part) && !/^--c-[\w-]+\s*:/.test(part) && !part.startsWith('@media'))
          .map((part) => `${name}: ${part}`),
      )
    expect(loose).toEqual([])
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
// N3 — <table> 을 그리는 자리와 그 수. 공용 표 둘(읽기 표 바닥 · 작은 표)에 서고, 남은 자리는 아래 장부뿐이다 — 새 표는 공용 표로 짓는다.
const SHARED_TABLES: Record<string, number> = { 'ui/DataTable.tsx': 1, 'ui/kit/SmallTable.tsx': 1 }
const TABLES_LEFT: Record<string, number> = {
  // 큰 표 · 층 읽기 표 — 바닥 옮김 때(설비 마스터 · 층 사용 편집 · 층 읽기 표).
  'screens/available_equipment_status/MasterGrid.tsx': 1,
  'screens/space_status/FloorList.tsx': 1,
  'screens/space_status/FloorTable.tsx': 1,
  // 달 · 주차 표 — 이름 칸 + 달 칸(읽기 표 month 변형 몫).
  'screens/calculation_result/MonthTable.tsx': 2,
  'screens/standard_target_capa/WeekTable.tsx': 1,
  // 칸에 치는 작은 표 · 한 줄 고르는 목록.
  'screens/required_shortening/qual.tsx': 1,
  'screens/scenario_management/RegisterTab.tsx': 1,
  // 글 속 표(Guide) · 편집 표 「단축키」 판.
  'grid/view/GridToolbar.tsx': 1,
  'ui/Markdown.tsx': 1,
}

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

  it('화면 CSS · 소스는 공용 작은 표 클래스(kit-table)를 달거나 고르지 않는다', () => {
    const touching = [...files(/\.css$/), ...files(/\.tsx?$/)].filter((name) => !name.startsWith('ui/kit/') && !name.startsWith('dev/') && /\bkit-table\b/.test(code(name)))
    expect(touching).toEqual([])
  })
})

// ---------------------------------------------------------------- 상태(K9)
// 「불러오는 중…」 글 · 「…」 · 도는 표지가 서는 파일과 수 — 처음 받는 동안(옆 칸 · 팝업 · 펼침 · 탭)과 누른 일이 도는 동안. 줄기만 한다.
const WAITING_LEFT: Record<string, number> = {
  'screens/available_equipment_status/Baseline.tsx': 1,
  'screens/available_equipment_status/NewUnit.tsx': 1,
  'screens/available_equipment_status/SaveHistory.tsx': 1,
  'screens/available_equipment_status/UnitDetail.tsx': 1,
  'screens/home/HomeDialogs.tsx': 2,
  'screens/load_conversion/GridTab.tsx': 1,
  'screens/process_capa_detail/Evidence.tsx': 1,
  'screens/required_shortening/qual.tsx': 1,
  'screens/scenario_management/AutoUpdateTab.tsx': 2,
  'screens/scenario_management/CheckPanel.tsx': 2,
  'screens/scenario_management/ClonePanel.tsx': 1,
  'screens/scenario_management/DeriveSave.tsx': 1,
  'screens/scenario_management/ExtraPanel.tsx': 1,
  'screens/scenario_management/MergePanel.tsx': 1,
  'screens/scenario_management/OfficialDialog.tsx': 2,
  'screens/scenario_management/RegisterTab.tsx': 6,
  'screens/scenario_management/ShiftPanel.tsx': 2,
}

describe('갈라 쓰기 금지 그물 — 상태', () => {
  it('기다리는 글 · 도는 표지는 장부의 파일 · 수뿐이다 — 화면이 새로 짓지 않는다', () => {
    const waiting: Record<string, number> = {}
    for (const name of files(/\.tsx$/)) {
      if (/^(?:ui|dev|grid\/demo)\//.test(name)) continue
      const count = [...code(name).matchAll(/<Spinner\b|-spinner\b|>불러오는 중|>…</g)].length
      if (count) waiting[name] = count
    }
    expect(waiting).toEqual(WAITING_LEFT)
  })

  it('처음 받는 동안의 뼈대(LoadingLine)는 견본에만 선다 — 이 자리의 꼴을 정하기 전이라 화면은 제자리 글 · 도는 표지 그대로다', () => {
    const using = files(/\.tsx$/).filter((name) => !name.startsWith('ui/kit/') && /<LoadingLine[\s/>]/.test(code(name)))
    expect(using).toEqual(['dev/KitDevPage.tsx'])
  })

  it('빈 결과 한 줄은 공용 상태 줄(EmptyLine)로만 그린다 — 화면이 그 클래스를 손으로 달지 않는다', () => {
    const hand = files(/\.tsx$/).filter((name) => !name.startsWith('ui/kit/') && /["'`\s](?:capa-empty-line|shk-empty)\b/.test(code(name)))
    expect(hand).toEqual([])
  })
})

// ---------------------------------------------------------------- 옆 판(K8)
describe('갈라 쓰기 금지 그물 — 옆 판', () => {
  it('칸막이 손잡이는 공용 하나다 — 끌기를 손으로 짓는 화면이 없고, 옆 판 그릇 · 손잡이를 쓰는 곳은 셋뿐이다', () => {
    const hand = files(/\.tsx$/).filter((name) => name !== 'ui/SidePane.tsx' && /aria-label="칸막이/.test(code(name)))
    expect(hand).toEqual([])
    const using = files(/\.tsx$/)
      .filter((name) => !name.startsWith('dev/') && /<(?:SidePane|SideGrip)[\s>]/.test(code(name)))
      .filter((name) => name !== 'ui/SidePane.tsx')
    expect(using).toEqual(['screens/available_equipment_status/MasterSide.tsx', 'screens/process_capa_detail/index.tsx', 'screens/scenario_management/ListManagement.tsx'])
  })
})

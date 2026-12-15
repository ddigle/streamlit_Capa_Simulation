// Purpose: 편집 표 바닥 — 편집 표 키 등록부(줄마다 키 조합 · 동작 · 표 갈래 · 판 글 열쇠). EditGrid 칸 키 처리가 이 표로 가른다.
// 줄 차례가 곧 가르는 차례다 — 한 사건은 그 모드(칸 · 편집기 · 끝 줄)에서 처음 맞는 줄 하나로 간다. 「하는 일」 글은 서버 껍데기 글 표
// (grid_drafts KEYS_TEXTS — 결정 4)의 `keyDo.<id>` 이고 이 파일은 글을 짓지 않는다. 로컬 편집 표(st.data_editor 짝)는 되돌리기 · 다시
// 실행이 없다(지금 glide — 12차 b28): 그 키는 「없음」 줄(noHistory)로 삼킨다. 「?」 같은 글자는 등록부에 없다 — 칸 편집기에 들어간다.
import { shortcutLetter } from './nav.ts'

/** 표 갈래 — 범용 편집 그리드 · 로컬 편집 표(st.data_editor 짝 — LocalBar). */
export type GridFlavor = 'generic' | 'local'
/** 키를 받는 자리 — 칸(편집기 닫힘) · 칸 편집기 · 로컬 표 끝 줄(줄 더하기 칸) · 표 도구 막대 찾기 칸. */
export type KeyMode = 'cell' | 'edit' | 'append' | 'find'

export interface KeyEventLike {
  key: string
  code?: string
  ctrlKey: boolean
  metaKey: boolean
  shiftKey: boolean
  altKey: boolean
}

/** 맞춤에 쓰는 지금 상태 — 편집기의 선택지 판이 열렸나(pick) · 편집기가 「입력」 모드인가(enter — 화살표가 확정 후 옮김). */
export interface KeyContext {
  pick?: boolean
  enter?: boolean
}

export interface GridKeyRow {
  /** 동작 id — EditGrid onKeyDown 의 `case '<id>':` 와 짝(그물 시험이 맞댄다). 판 글 열쇠는 `keyDo.<id>`. */
  id: string
  mode: KeyMode
  /** 판에 적는 조합 — aria-keyshortcuts 꼴(Control · Shift · Alt + 키 이름). */
  keys: readonly string[]
  flavors: readonly GridFlavor[]
  match: (event: KeyEventLike, context: KeyContext) => boolean
}

const BOTH: readonly GridFlavor[] = ['generic', 'local']
const GENERIC: readonly GridFlavor[] = ['generic']
const LOCAL: readonly GridFlavor[] = ['local']
const MOVE_KEYS: readonly string[] = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown', 'Home', 'End']

function ctrlOf(event: KeyEventLike): boolean {
  return event.ctrlKey || event.metaKey
}

/** Ctrl(⌘) 과 함께 친 단축키 글자 — 한글 자판도 자판 자리(code)로 읽는다(nav.shortcutLetter). Ctrl 이 없으면 빈 글. */
export function ctrlLetter(event: KeyEventLike): string {
  return ctrlOf(event) ? shortcutLetter(event.key, event.code ?? '') : ''
}

/**
 * 편집 표 키 등록부 — 모드마다 줄 차례가 가르는 차례다(지금 EditGrid onKeyDown 의 if 차례 그대로). 다시 실행 두 키(Ctrl+Y ·
 * Ctrl+Shift+Z)는 한 줄(grid-11).
 */
export const GRID_KEYS: readonly GridKeyRow[] = [
  // 칸 — 편집기가 닫힌 때.
  { id: 'find', mode: 'cell', keys: ['Control+F'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'f' && !e.altKey && !e.shiftKey },
  { id: 'findNext', mode: 'cell', keys: ['F3', 'Shift+F3'], flavors: BOTH, match: (e) => e.key === 'F3' },
  { id: 'escape', mode: 'cell', keys: ['Escape'], flavors: BOTH, match: (e) => e.key === 'Escape' },
  // 칸 작은 메뉴(grid-18 「이 칸 바뀐 것」) — 고른 칸 기준, 표 도구 막대가 선 범용 그리드만.
  { id: 'cellMenu', mode: 'cell', keys: ['ContextMenu', 'Shift+F10'], flavors: GENERIC, match: (e) => e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey) },
  { id: 'undo', mode: 'cell', keys: ['Control+Z'], flavors: GENERIC, match: (e) => ctrlLetter(e) === 'z' && !e.altKey && !e.shiftKey },
  {
    id: 'redo',
    mode: 'cell',
    keys: ['Control+Y', 'Control+Shift+Z'],
    flavors: GENERIC,
    match: (e) => !e.altKey && (ctrlLetter(e) === 'y' || (ctrlLetter(e) === 'z' && e.shiftKey)),
  },
  { id: 'noHistory', mode: 'cell', keys: ['Control+Z', 'Control+Y', 'Control+Shift+Z'], flavors: LOCAL, match: (e) => !e.altKey && (ctrlLetter(e) === 'z' || ctrlLetter(e) === 'y') },
  { id: 'selectAll', mode: 'cell', keys: ['Control+A'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'a' },
  { id: 'fillDown', mode: 'cell', keys: ['Control+D'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'd' },
  { id: 'fillRight', mode: 'cell', keys: ['Control+R'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'r' },
  { id: 'cut', mode: 'cell', keys: ['Control+X'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'x' && !e.altKey && !e.shiftKey },
  // 복사 · 붙여넣기는 막지 않고 지나간다(브라우저 copy · paste 사건이 맡는다).
  { id: 'clipboard', mode: 'cell', keys: ['Control+C', 'Control+V'], flavors: BOTH, match: (e) => ['c', 'v', 'x'].includes(ctrlLetter(e)) },
  { id: 'toggle', mode: 'cell', keys: ['Space'], flavors: BOTH, match: (e) => e.key === ' ' && !e.shiftKey && !ctrlOf(e) },
  { id: 'selectRow', mode: 'cell', keys: ['Shift+Space'], flavors: BOTH, match: (e) => e.key === ' ' && e.shiftKey },
  { id: 'selectCol', mode: 'cell', keys: ['Control+Space'], flavors: BOTH, match: (e) => e.key === ' ' && ctrlOf(e) },
  { id: 'tab', mode: 'cell', keys: ['Tab', 'Shift+Tab'], flavors: BOTH, match: (e) => e.key === 'Tab' },
  { id: 'edit', mode: 'cell', keys: ['Enter', 'F2'], flavors: BOTH, match: (e) => e.key === 'Enter' || e.key === 'F2' },
  { id: 'clear', mode: 'cell', keys: ['Delete'], flavors: BOTH, match: (e) => e.key === 'Delete' },
  { id: 'editEmpty', mode: 'cell', keys: ['Backspace'], flavors: BOTH, match: (e) => e.key === 'Backspace' },
  {
    id: 'move',
    mode: 'cell',
    keys: ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown', 'Home', 'End'],
    flavors: BOTH,
    match: (e) => MOVE_KEYS.includes(e.key),
  },
  // 칸 편집기 — 열린 동안.
  { id: 'pickMove', mode: 'edit', keys: ['ArrowUp', 'ArrowDown'], flavors: BOTH, match: (e, ctx) => Boolean(ctx.pick) && (e.key === 'ArrowDown' || e.key === 'ArrowUp') },
  { id: 'commit', mode: 'edit', keys: ['Enter', 'Shift+Enter', 'Control+Enter'], flavors: BOTH, match: (e) => e.key === 'Enter' },
  { id: 'commitTab', mode: 'edit', keys: ['Tab', 'Shift+Tab'], flavors: BOTH, match: (e) => e.key === 'Tab' },
  { id: 'cancel', mode: 'edit', keys: ['Escape'], flavors: BOTH, match: (e) => e.key === 'Escape' },
  { id: 'commitMove', mode: 'edit', keys: ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'], flavors: BOTH, match: (e, ctx) => Boolean(ctx.enter) && e.key.startsWith('Arrow') && !e.shiftKey },
  // 로컬 표 끝 줄(줄 더하기 칸)을 고른 동안 — 그 밖의 칸 동작 키는 삼킨다(Tab · Ctrl+C · Ctrl+F 는 지나감).
  { id: 'appendAdd', mode: 'append', keys: ['Enter'], flavors: LOCAL, match: (e) => e.key === 'Enter' },
  { id: 'appendLeave', mode: 'append', keys: ['ArrowUp'], flavors: LOCAL, match: (e) => e.key === 'ArrowUp' },
  { id: 'appendMove', mode: 'append', keys: ['ArrowLeft', 'ArrowRight'], flavors: LOCAL, match: (e) => e.key === 'ArrowLeft' || e.key === 'ArrowRight' },
  { id: 'appendStay', mode: 'append', keys: ['ArrowDown'], flavors: LOCAL, match: (e) => e.key === 'ArrowDown' },
  {
    id: 'appendPass',
    mode: 'append',
    keys: ['Tab', 'Control+C', 'Control+F'],
    flavors: LOCAL,
    match: (e) => e.key === 'Tab' || ['c', 'f'].includes(ctrlLetter(e)) || ['Shift', 'Control', 'Alt', 'Meta'].includes(e.key),
  },
  // 표 도구 막대 찾기 칸 — 판에만 싣는다(찾기 칸 키 처리는 GridToolbar findKeyAction · EditGrid onFindKey).
  { id: 'findStep', mode: 'find', keys: ['Enter', 'Shift+Enter', 'F3'], flavors: GENERIC, match: (e) => e.key === 'Enter' || e.key === 'F3' },
  { id: 'findClear', mode: 'find', keys: ['Escape'], flavors: GENERIC, match: (e) => e.key === 'Escape' },
]

/** 그 모드 · 갈래에서 이 사건이 가는 줄 id — 없으면 null(지금 키 처리가 받지 않는 키 — 글자는 칸 편집기로). */
export function gridKeyAction(event: KeyEventLike, mode: KeyMode, flavor: GridFlavor, context: KeyContext = {}): string | null {
  for (const row of GRID_KEYS) {
    if (row.mode === mode && row.flavors.includes(flavor) && row.match(event, context)) return row.id
  }
  return null
}

/** 「단축키」 판 줄 — 그 갈래의 줄 모두(로컬 갈래 몫 — 끝 줄 · 「없음」 줄은 범용 갈래에 없다). 판은 범용 편집 그리드 막대에만 선다. */
export function panelRows(flavor: GridFlavor): GridKeyRow[] {
  return GRID_KEYS.filter((row) => row.flavors.includes(flavor))
}

/** 조합 글 — 'Control+Shift+Z' → 'Ctrl+Shift+Z', 'ArrowDown' → '↓'(판에 보이는 꼴). */
export function keyLabel(combo: string): string {
  const names: Record<string, string> = { Control: 'Ctrl', Escape: 'Esc', ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Delete: 'Delete', Backspace: 'Backspace' }
  return combo
    .split('+')
    .map((part) => names[part] ?? part)
    .join('+')
}

// ---------------------------------------------------------------- 앱 전체 단축키 등록표(shell-16 — 위 편집 표 등록부를 넓힘)
// 키(키 이름 · Ctrl+글자) → 하는 일 · 쓰는 파일(화면). 소스 훑기 시험(keyScan.test)이 keydown 리터럴과 이 표를 두 쪽으로 맞댄다 — 표에 없는
// 키를 쓰면 실패, 표 줄의 파일이 그 키를 쓰지 않으면 실패(`ahead` 는 다른 갈래가 지을 처리를 미리 적은 자리 — 통합이 합친 뒤 걷는다).
// Space 편집기(섬 editor.js)의 표는 그 섬 안 한 곳(tests/test_space_editor_shortcuts_js.py) — 이 표는 frontend/src 만 본다.

export interface AppKeyRow {
  /** 키 이름(KeyboardEvent.key · code) 또는 'Ctrl+<글자>'. */
  key: string
  /** 하는 일 — 등록표 풀이(화면 글이 아니다). */
  does: string
  /** 그 키를 처리하는 파일(frontend/src 기준). */
  where: readonly string[]
  /** 다른 갈래가 지을 처리를 미리 적은 파일 → 갈래 이름(역방향 맞댐에서 뺀다). */
  ahead?: Readonly<Record<string, string>>
}

const GRID_FILES = ['grid/core/keys.ts', 'grid/view/EditGrid.tsx'] as const

export const APP_KEYS: readonly AppKeyRow[] = [
  {
    key: 'Enter',
    does: '확정 · 열기 · 고르기(칸 편집 · 팝업 확인 · 칸 하나짜리 팝업 주 동작 · 목록 고름 · 날짜 판 · Alarm 줄 「그 화면으로」 · ⓘ 풍선 고정)',
    where: [
      ...GRID_FILES,
      'grid/core/list/ime.ts',
      'grid/view/GridToolbar.tsx',
      'screens/available_equipment_status/Loader.tsx',
      'screens/available_equipment_status/MasterGrid.tsx',
      'screens/available_equipment_status/NewUnit.tsx',
      'screens/available_equipment_status/UnitDetail.tsx',
      'screens/calculation_result/ProcessPicker.tsx',
      'screens/constraint_simulation/widgets.tsx',
      'screens/home/BottleneckKeys.tsx',
      'screens/process_capa_detail/ConditionCard.tsx',
      'screens/required_shortening/index.tsx',
      'screens/required_shortening/parts.tsx',
      'screens/required_shortening/qual.tsx',
      'screens/required_shortening/upeh.tsx',
      'screens/scenario_management/AutoUpdateTab.tsx',
      'screens/scenario_management/ListGrid.tsx',
      'screens/scenario_management/RegisterTab.tsx',
      'screens/space_status/FloorList.tsx',
      'screens/space_status/FloorTable.tsx',
      'screens/space_status/widgets.tsx',
      'shell/AlertCenter.tsx',
      'space3d/MapFind.tsx',
      'ui/DataTable.tsx',
      'ui/kit/Dialog.tsx',
      'ui/kit/ProcessPicker.tsx',
      'ui/stlike/DateRangeField.tsx',
      'ui/stlike/MonthRangePicker.tsx',
      'ui/stlike/stlike.tsx',
    ],
  },
  {
    key: 'Escape',
    does: '닫기 · 취소 · 풀기(팝업 · 팝오버 · 편집기 · 찾기 · 전체 화면 · Alarm 판 · HOME 제품 비중 따라 보기 · 3D 큰 지도 · 3D 설비 찾기 글 · 3D 둘러보기 데이터 창 · 커뮤니티 게임 창이 쓰지 않은 Esc 를 바깥 판으로)',
    where: [
      ...GRID_FILES,
      'grid/view/GridToolbar.tsx',
      'grid/view/LocalBar.tsx',
      'screens/available_equipment_status/Loader.tsx',
      'screens/available_equipment_status/MasterGrid.tsx',
      'screens/available_equipment_status/UnitDetail.tsx',
      'screens/available_equipment_status/controls.tsx',
      'screens/calculation_result/ProcessPicker.tsx',
      'screens/calculation_result/controls.tsx',
      'screens/community/frameInput.ts',
      'screens/constraint_simulation/widgets.tsx',
      'screens/home/BottleneckKeys.tsx',
      'screens/home/ShareFocus.tsx',
      'screens/reference_data/pickers.tsx',
      'screens/required_shortening/dialogs.tsx',
      'screens/scenario_management/ListGrid.tsx',
      'screens/space_status/FloorList.tsx',
      'screens/space_status/FloorTable.tsx',
      'screens/space_status/widgets.tsx',
      'shell/AlertCenter.tsx',
      'shell/HeaderChips.tsx',
      'space3d/MapFind.tsx',
      'space3d/Space3DView.tsx',
      'ui/DataTable.tsx',
      'ui/ContextMenu.tsx',
      'ui/SelectionBand.tsx',
      'ui/Tip.tsx',
      'ui/controls.tsx',
      'ui/kit/ProcessPicker.tsx',
      'ui/modal.ts',
      'ui/stlike/DateRangeField.tsx',
    ],
  },
  {
    key: 'Tab',
    does: '다음 칸 · 팝업 안 돌리기(Shift 는 앞)',
    where: [...GRID_FILES, 'screens/available_equipment_status/MasterGrid.tsx', 'shell/AlertCenter.tsx', 'shell/HeaderChips.tsx', 'ui/ContextMenu.tsx', 'ui/modal.ts', 'ui/stlike/DateRangeField.tsx'],
  },
  {
    key: 'ArrowDown',
    does: '아래 칸 · 다음 선택지(Alt 는 목록 줄 옮김) · 3D 걷기 뒤로',
    where: [
      ...GRID_FILES,
      'screens/available_equipment_status/Loader.tsx',
      'screens/calculation_result/ProcessPicker.tsx',
      'screens/home/BottleneckKeys.tsx',
      'screens/scenario_management/ListGrid.tsx',
      'screens/space_status/widgets.tsx',
      'space3d/MapFind.tsx',
      'space3d/motion.ts',
      'ui/ContextMenu.tsx',
      'ui/controls.tsx',
      'ui/kit/ProcessPicker.tsx',
    ],
  },
  {
    key: 'ArrowUp',
    does: '위 칸 · 앞 선택지(Alt 는 목록 줄 옮김) · 3D 걷기 앞으로',
    where: [
      'grid/core/keys.ts',
      'screens/available_equipment_status/Loader.tsx',
      'screens/home/BottleneckKeys.tsx',
      'screens/scenario_management/ListGrid.tsx',
      'screens/space_status/widgets.tsx',
      'space3d/MapFind.tsx',
      'space3d/motion.ts',
      'ui/ContextMenu.tsx',
      'ui/controls.tsx',
      'ui/kit/ProcessPicker.tsx',
    ],
  },
  {
    key: 'ArrowLeft',
    does: '왼쪽 칸 · 앞 탭 · 앞 달 · 옆 판 칸막이 폭(Ctrl+Shift 는 탭 옮김) · 3D 걷기 왼쪽으로 돌기',
    where: ['grid/core/keys.ts', 'screens/calculation_result/controls.tsx', 'screens/home/BottleneckKeys.tsx', 'screens/scenario_management/ListManagement.tsx', 'shell/PageTabs.tsx', 'space3d/motion.ts', 'ui/SidePane.tsx', 'ui/kit/ProcessPicker.tsx'],
  },
  {
    key: 'ArrowRight',
    does: '오른쪽 칸 · 다음 탭 · 다음 달 · 옆 판 칸막이 폭(Ctrl+Shift 는 탭 옮김) · 3D 걷기 오른쪽으로 돌기',
    where: ['grid/core/keys.ts', 'screens/calculation_result/controls.tsx', 'screens/home/BottleneckKeys.tsx', 'screens/scenario_management/ListManagement.tsx', 'shell/PageTabs.tsx', 'space3d/motion.ts', 'ui/SidePane.tsx', 'ui/kit/ProcessPicker.tsx'],
  },
  // 3D 보기 걷기 · 지도 · 순회 · 기준일(`[` `]`) · 전체 보기(`0`) — 글쇠 자리(code)로 읽고 Ctrl · ⌘ · Alt 가 함께면 받지 않는다(Space3DView). 마우스 대안은 끌기 · 「둘러보기」 · 「지도」 · 작은 지도 · 찾기 칸 누름 · 순회 띠 · 발치 기준일 칸 · 「전체 보기」.
  { key: 'KeyW', does: '3D 걷기 앞으로(↑ 와 같음)', where: ['space3d/motion.ts'] },
  { key: 'KeyS', does: '3D 걷기 뒤로(↓ 와 같음)', where: ['space3d/motion.ts'] },
  { key: 'KeyA', does: '3D 걷기 왼쪽 옆걸음', where: ['space3d/motion.ts'] },
  { key: 'KeyD', does: '3D 걷기 오른쪽 옆걸음', where: ['space3d/motion.ts'] },
  { key: 'KeyQ', does: '3D 걷기 왼쪽으로 돌기(← 와 같음)', where: ['space3d/motion.ts'] },
  { key: 'KeyE', does: '3D 걷기 오른쪽으로 돌기(→ 와 같음)', where: ['space3d/motion.ts'] },
  { key: 'ShiftLeft', does: '3D 걷기 누르는 동안 달리기 · 3D 둘러보기 누른 채 끌면 보는 곳 옮기기', where: ['space3d/motion.ts'] },
  { key: 'ShiftRight', does: '3D 걷기 누르는 동안 달리기 · 3D 둘러보기 누른 채 끌면 보는 곳 옮기기', where: ['space3d/motion.ts'] },
  { key: 'KeyM', does: '3D 큰 지도 열고 닫기', where: ['space3d/Space3DView.tsx'] },
  { key: 'KeyF', does: '3D 큰 지도를 열고 설비 찾기 칸으로(열려 있으면 찾기 칸으로)', where: ['space3d/Space3DView.tsx'] },
  { key: 'KeyN', does: '3D 순회 다음 설비 앞으로', where: ['space3d/Space3DView.tsx'] },
  { key: 'KeyP', does: '3D 순회 앞 설비 앞으로', where: ['space3d/Space3DView.tsx'] },
  { key: 'BracketLeft', does: '3D 기준일 하루 전', where: ['space3d/Space3DView.tsx'] },
  { key: 'BracketRight', does: '3D 기준일 하루 뒤', where: ['space3d/Space3DView.tsx'] },
  { key: 'Digit0', does: '3D 둘러보기 전체 보기 — 층 전체를 처음 맞춤으로', where: ['space3d/Space3DView.tsx'] },
  { key: 'Numpad0', does: '3D 둘러보기 전체 보기(숫자판 0)', where: ['space3d/Space3DView.tsx'] },
  { key: 'PageUp', does: '한 화면 위(Alt 는 왼쪽 칸 묶음)', where: ['grid/core/nav.ts'] },
  { key: 'PageDown', does: '한 화면 아래(Alt 는 오른쪽 칸 묶음)', where: ['grid/core/nav.ts'] },
  { key: 'Home', does: '줄 첫 칸(Ctrl 은 표 첫 칸) · 메뉴 첫 줄 · 공정 판 첫 타일', where: ['grid/core/nav.ts', 'ui/ContextMenu.tsx', 'ui/kit/ProcessPicker.tsx'] },
  { key: 'End', does: '줄 끝 칸(Ctrl 은 표 끝 칸) · 메뉴 끝 줄 · 공정 판 끝 타일', where: ['grid/core/nav.ts', 'ui/ContextMenu.tsx', 'ui/kit/ProcessPicker.tsx'] },
  { key: 'F2', does: '칸 · 줄 이름 편집 열기', where: ['grid/core/keys.ts', 'screens/available_equipment_status/MasterGrid.tsx', 'screens/scenario_management/ListGrid.tsx'] },
  { key: 'F3', does: '찾기 다음 일치(Shift 는 이전)', where: ['grid/core/keys.ts', 'grid/view/GridToolbar.tsx'] },
  { key: 'Delete', does: '고른 칸 · 고른 줄 지우기', where: ['grid/core/keys.ts', 'screens/available_equipment_status/MasterGrid.tsx'] },
  { key: 'Backspace', does: '칸 비우고 편집 · 고른 줄 지우기', where: ['grid/core/keys.ts', 'screens/available_equipment_status/MasterGrid.tsx'] },
  {
    key: ' ',
    does: 'Space — 체크 · 고르기 · 단추 · ⓘ 풍선 고정(Shift 는 줄 · Ctrl 은 칸 고르기)',
    where: [
      'grid/core/keys.ts',
      'grid/core/list/ime.ts',
      'screens/available_equipment_status/MasterGrid.tsx',
      'screens/home/BottleneckKeys.tsx',
      'screens/required_shortening/parts.tsx',
      'screens/scenario_management/ListGrid.tsx',
      'screens/space_status/FloorTable.tsx',
      'screens/space_status/widgets.tsx',
    ],
  },
  { key: 'Process', does: '한글 조합 중 글쇠 — 칸 동작으로 쓰지 않음', where: ['grid/core/list/ime.ts'] },
  { key: 'Ctrl+A', does: '표 전체 고르기', where: ['grid/core/keys.ts'] },
  { key: 'Ctrl+D', does: '아래로 채우기', where: [...GRID_FILES] },
  // Ctrl+F 는 예외 줄 — 브라우저 찾기를 가져온다(표 도구 막대 찾기 칸 · 로컬 표 찾기만, 그 밖은 브라우저 찾기 그대로).
  { key: 'Ctrl+F', does: '표 찾기 칸(예외 — 브라우저 찾기 대신, 막대 · 로컬 표에서만)', where: ['grid/core/keys.ts', 'grid/view/GridToolbar.tsx'] },
  { key: 'Ctrl+R', does: '오른쪽으로 채우기', where: ['grid/core/keys.ts'] },
  { key: 'Ctrl+X', does: '잘라내기 없음 알림', where: ['grid/core/keys.ts'] },
  { key: 'Ctrl+Y', does: '다시 실행', where: [...GRID_FILES] },
  { key: 'Ctrl+Z', does: '되돌리기(Shift 는 다시 실행)', where: ['grid/core/keys.ts', 'screens/available_equipment_status/MasterGrid.tsx'] },
  // shell-15 F8(f8 (가)) · shell-03 탭 메뉴 키(close-many (가)) — 갈래 A 에서 미리 적은 줄(F22)을 통합이 처리 파일로 옮김(이음매 S1).
  { key: 'F8', does: 'Alarm 판 열고 가장 새 줄로', where: ['shell/alarmKey.ts'] },
  { key: 'ContextMenu', does: '메뉴 키 — 탭 · 칸 작은 메뉴 열기', where: ['grid/core/keys.ts', 'shell/PageTabs.tsx'] },
  { key: 'F10', does: 'Shift+F10 — 탭 · 칸 작은 메뉴 열기', where: ['grid/core/keys.ts', 'shell/PageTabs.tsx'] },
]

/**
 * 예약 조합 — 브라우저 · OS 가 먼저 가져가는 조합이라 앱이 쓰지 않는다(UI-INP-02): Ctrl+Tab · Ctrl+PgUp/PgDn(탭 바꿈) · Ctrl+1~9(탭 고름) ·
 * Alt+←(뒤로). 소스 한 줄에 그 수식키(부정 없이)와 그 키 같음 비교가 함께 서면 실패.
 */
export const RESERVED_COMBOS: readonly { combo: string; mod: RegExp; key: RegExp }[] = [
  { combo: 'Ctrl+Tab', mod: /(?<![!\w.])(?:\w+\.)?(?:ctrlKey|metaKey)\b|(?<![!\w.])ctrl\b/, key: /(?:\bkey|\.key|\.code)\s*===?\s*'Tab'/ },
  { combo: 'Ctrl+PageUp/PageDown', mod: /(?<![!\w.])(?:\w+\.)?(?:ctrlKey|metaKey)\b|(?<![!\w.])ctrl\b/, key: /(?:\bkey|\.key|\.code)\s*===?\s*'Page(?:Up|Down)'/ },
  { combo: 'Ctrl+1~9', mod: /(?<![!\w.])(?:\w+\.)?(?:ctrlKey|metaKey)\b|(?<![!\w.])ctrl\b/, key: /(?:\bkey|\.key|\.code)\s*===?\s*'(?:Digit)?[1-9]'/ },
  { combo: 'Alt+ArrowLeft', mod: /(?<![!\w.])(?:\w+\.)?altKey\b|(?<![!\w.])alt\b/, key: /(?:\bkey|\.key|\.code)\s*===?\s*'ArrowLeft'/ },
]

const KEY_NAMES: ReadonlySet<string> = new Set([
  'Enter',
  'Escape',
  'Tab',
  'ArrowUp',
  'ArrowDown',
  'ArrowLeft',
  'ArrowRight',
  'PageUp',
  'PageDown',
  'Home',
  'End',
  'Delete',
  'Backspace',
  ' ',
  'ContextMenu',
  'Insert',
  'Process',
  ...Array.from({ length: 12 }, (_, i) => `F${i + 1}`),
  // 3D 글쇠 자리(code) — 글자 키라 걷기는 `*_CODES` 묶음, 큰 지도 · 설비 찾기 · 순회 · 기준일 넘김 · 전체 보기는 code 같음 비교로만 견준다.
  'KeyW',
  'KeyA',
  'KeyS',
  'KeyD',
  'KeyQ',
  'KeyE',
  'ShiftLeft',
  'ShiftRight',
  'KeyM',
  'KeyF',
  'KeyN',
  'KeyP',
  'BracketLeft',
  'BracketRight',
  'Digit0',
  'Numpad0',
])

/** 소스 한 파일이 키로 견주는 키 이름 · Ctrl 글자 — `key|.key|.code ===/!== '<키>'` · `[…].includes(key)` · `case '<키>':` · 단축키 글자 비교 ·
 * 글쇠 자리 묶음 `<이름>_CODES = [ … ]`(3D 걷기 — 처리는 그 묶음을 모은 집합의 has(code)). */
export function scanKeyUses(source: string): string[] {
  const found = new Set<string>()
  for (const match of source.matchAll(/(?:\bkey|\.key|\.code)\s*[!=]==?\s*'([^']*)'/g)) if (KEY_NAMES.has(match[1] as string)) found.add(match[1] as string)
  for (const match of source.matchAll(/\[([^\]]*)\]\.includes\((?:[a-z]+\.)?key\)/g)) {
    for (const lit of (match[1] as string).matchAll(/'([^']*)'/g)) if (KEY_NAMES.has(lit[1] as string)) found.add(lit[1] as string)
  }
  for (const match of source.matchAll(/case '([^']*)':/g)) if (KEY_NAMES.has(match[1] as string)) found.add(match[1] as string)
  for (const match of source.matchAll(/\b[A-Z][A-Z_]*_CODES\s*=\s*\[([^\]]*)\]/g)) {
    for (const lit of (match[1] as string).matchAll(/'([^']*)'/g)) if (KEY_NAMES.has(lit[1] as string)) found.add(lit[1] as string)
  }
  for (const match of source.matchAll(/(?:\bletter|shortcutLetter\([^)]*\)|ctrlLetter\([^)]*\)|toLowerCase\(\))\s*===?\s*'([a-z])'/g)) found.add(`Ctrl+${(match[1] as string).toUpperCase()}`)
  return [...found].sort()
}

/** 소스 한 파일에서 예약 조합을 쓰는 줄 — [조합, 줄 번호(1 부터)]. */
export function scanReserved(source: string): [string, number][] {
  const out: [string, number][] = []
  source.split('\n').forEach((line, index) => {
    for (const rule of RESERVED_COMBOS) if (rule.mod.test(line) && rule.key.test(line)) out.push([rule.combo, index + 1])
  })
  return out
}

/** 등록부의 Ctrl 글자 줄 — nav.shortcutLetter 풀이의 글자 목록은 여기서 뽑는다. */
export function ctrlLetters(): string[] {
  const letters = new Set<string>()
  for (const row of GRID_KEYS) for (const combo of row.keys) {
    const match = /^Control\+(?:Shift\+)?([A-Z])$/.exec(combo)
    if (match?.[1]) letters.add(match[1].toLowerCase())
  }
  return [...letters].sort()
}

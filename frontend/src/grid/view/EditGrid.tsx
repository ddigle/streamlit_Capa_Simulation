// Purpose: 편집 표 바닥 — 범용 편집 표 부품(frontend 설계 7장).
// 줄 가상 스크롤(줄 높이 고정 · 창 높이만 잼) · 고정 칸 · 칸 · 범위 고르기 ·
// 키보드 이동 · 칸 편집기 · 한글 입력 · 엑셀 TSV 복사 · 여러 칸 붙여넣기 · 지우기 · 채우기(Ctrl+D/R) · 되돌리기(Ctrl+Z/Y — 서버가
// 정본) · 읽기 전용 · 상태 줄 요약. `toolbar` 를 켜면 지금 범용 그리드의 표 도구 막대(찾기 · 되돌리기 · 칸 폭 맞춤 · 적용 전 서랍 ·
// 전체 화면 — GridToolbar.tsx)와 머리 경계 끌기 · 두 번 눌러 맞춤이 선다. `valueHelp` 는 값 칸 머리 풍선(지금 eg_core egOnHeadOver).
//
// 한글(12장): 표가 초점을 가진 동안 숨은 입력 칸(<textarea>) 하나가 늘 초점을 쥐고 지금 칸 자리에 붙어 있다. 쉬는 동안 그 칸에는
// 고른 빈 글자 하나가 들어 있어, 글쇠를 치거나 조합이 시작되면 그 글자를 덮어쓰며 같은 칸이 그대로 편집기가 된다 — 조합이 이 칸
// 안에서 시작하므로 첫 자모부터 끊기지 않는다. 편집기는 제어하지 않는 입력(ref)이라 조합 중 React 가 값을 다시 쓰지 않고, 확정
// 때만 읽는다. 조합 중 keydown(isComposing · 229)은 칸 동작으로 쓰지 않고, 조합 중 Enter 는 기억했다가 조합이 끝난 뒤 한 번 확정한다.
import {
  memo,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ClipboardEvent as ReactClipboardEvent,
  type CSSProperties,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { parseClipboard, toTsv } from '../core/clip.ts'
import { fillByHandle, fillByKey, type FillPlan } from '../core/fill.ts'
import { formatValue, parseInput } from '../core/format.ts'
import { LOCAL_TEXT_KINDS } from '../core/localKinds.ts'
import { colAtX, columnLefts, frozenCount } from '../core/layout.ts'
import { ctrlLetter, gridKeyAction } from '../core/keys.ts'
import { composingKey, remembersEnter } from '../core/list/ime.ts'
import { moveCell, tabMove, type Cell } from '../core/nav.ts'
import { planPaste } from '../core/paste.ts'
import { rectNorm, rectSpan, rectSize, type Rect } from '../core/rect.ts'
import { searchCells, searchHas, searchIndex, searchNeedle, searchStep } from '../core/search.ts'
import { summaryAdd, summaryStart, summaryText, type SummaryTexts } from '../core/summary.ts'
import { nextSort, viewOrder, viewRank, type SortState } from '../core/view.ts'
import { dragWidth } from '../core/width.ts'
import type { OpSender, SenderStatus } from '../history/sender.ts'
import { gridCsv } from '../model/local.ts'
import { cellLocked, type GridStore, type GridTexts, type LocalCell } from '../model/store.ts'
import { ChangesDrawer, CHANGES_LIMIT, DRAG_HIGH, DRAG_LOW, FIND_MS, findKeyAction, GridToolbar, tbFill, tbNumber, tbText, useColumnWidths, type DrawerEntry } from './GridToolbar.tsx'
import { glideAutoWidth, growWidths, useFontsReady } from './glideWidth.ts'
import { LocalBar, LocalHeadCell, saveCsvText } from './LocalBar.tsx'
import { shortRowName } from './rowName.ts'
import { pasteWholeCell, stripPasted } from '../../text/excelCsv.ts'
import { ContextMenu } from '../../ui/ContextMenu.tsx'
import { useFitHeight } from '../../ui/fitHeight.ts'
import { pageHeadCover, revealBand, usePageHead } from '../../ui/pageHead.ts'
import { StateBox } from '../../ui/StateBox.tsx'
import './grid.css'

/**
 * 로컬 편집 꾸러미(st.data_editor 짝 — grid/model/local) 표 꼴. 지금 glide 표처럼 머리 편집 표지 · 줄 31px · 칸 글 12.25px · 표 위 막대
 * (줄 더하기 ↔ 고른 줄 지우기 · 칸 보이기 · CSV · 찾기 — 표에 올리면 선다) · 높이 상한(내용이 작으면 줄어듦) · 칸 폭은 glide 자동 폭 + 남는
 * 폭 고루 나눔이고 상태 줄이 없다. `dynamic` 이면 줄 표지 칸(올리면 네모 · 눌러 고름) · 끝 줄(눌러 줄 더하고 첫 칸 편집) · 고른 줄
 * 지우기(Delete 글쇠 · 막대)가 선다(지금 num_rows="dynamic" — 머리를 눌러도 정렬하지 않는다).
 */
export interface LocalGridOptions {
  dynamic?: boolean
  /** 끝에 빈 줄 하나를 더하고 그 원본 줄 번호를 돌려준다. */
  onAddRow?: () => number
  /** 고른 줄(원본 줄 번호)을 지운다. */
  onDeleteRows?: (rows: readonly number[]) => void
  /** 막대 CSV 내려받기 글(보이는 칸 번호) — 없으면 단추 없음(내려받기 등급 밖). */
  csv?: ((shown: readonly number[]) => string) | null
  /** 표 높이 상한 — 지금 st.data_editor 기본 25rem(350px). */
  maxHeight?: number
  /** 자동 폭 합이 그릇보다 넓으면 끝 늘림 칸을 그릇에 맞게 줄인다(glideWidth growWidths shrink — 지금 비가동 일정 표 잰 값: 비고 칸 = 그릇 − 앞 칸 합). */
  shrink?: boolean
  /** 표 높이를 못박는다(지금 st.data_editor height= — 내용이 적어도 그 높이). 없으면 내용 높이와 상한 가운데 작은 쪽. */
  fixedHeight?: number
  /**
   * 바깥 그릇이 구르는 표(팝업 몸 안 — 겹친 굴림을 걷음): 높이 상한 없이 내용 높이로 서고, 머리 줄은 바깥 그릇 굴림에 맞춰 위(그릇 위끝 +
   * 조상이 준 --capa-pagehead-inset)에 붙는다(ui/pageHead — 보드 답 MA-FIT 줄 9 · UI-DAT-13 가칭). 전체 화면에서는 쓰지 않는다.
   */
  pageHead?: boolean
  /** 막대 단추 data-key 앞머리. */
  name?: string
  /** 막대에 「전체 화면」 을 둔다(지금 st.data_editor 막대 — 팝업 밖 표만, 팝업 안 표는 없다). */
  fullscreen?: boolean
  /**
   * 고른 줄 띠(views-04 — Admin Proc Rename · 표시순서): 주면 줄을 고를 때마다 고른 수 · 지우기 · 풀기를 알리고(고른 줄이 없으면 null), 막대
   * 「고른 줄 지우기」 는 띠로 옮겨 막대에서 빠진다. 띠는 부르는 쪽이 작업 줄 자리에 그린다(ui/SelectionBand).
   */
  band?: ((state: LocalBand | null) => void) | undefined
  /** 표 아래 상태 줄을 둔다(지금 범용 그리드 꼴 표 — 접속 명단: 고른 칸 자리 · 잠긴 칸 까닭 · 못 읽은 칸 까닭). 기본은 glide 꼴대로 없음. */
  status?: boolean
}

/**
 * 서버 편집본 표(st.data_editor 짝 editorLook — Preference 입력 비가동)의 표 위 막대(preference-like-now (가) — 지금 st.data_editor 막대
 * 「칸 보이기 · 숨기기 · CSV 내려받기 · 찾기 · 전체 화면」). 줄이 정해진 표라 줄 더하기는 없다. 막대 꼴 · 자리 · 단추는 로컬 편집 표 막대
 * (LocalBar)와 같다.
 */
export interface EditorBarOptions {
  /** 막대 단추 data-key 앞머리. */
  name: string
  /** CSV 내려받기(보이는 칸 원본 — gridCsv). 거짓이면 단추 없음(내려받기 등급 밖 — 지금 toolbar_scope). */
  csv?: boolean
  /** 「전체 화면」 단추. */
  fullscreen?: boolean
}

/** 고른 줄 띠 상태 — 고른 수 · 고른 줄 지우기 · 선택 풀기(초점은 표로). */
export interface LocalBand {
  count: number
  remove: () => void
  clear: () => void
}

export interface EditGridProps {
  store: GridStore
  /** 보내기 장치 — 없으면 읽기 전용과 같다. */
  sender?: OpSender | null
  readOnly?: boolean
  /** 표 이름(접근성 이름). */
  label: string
  rowHeight?: number
  keyWidth?: number
  valueWidth?: number
  /** 스크롤 창 높이(px). */
  height?: number
  /**
   * 높이를 화면 아래 끝까지 맞춘다 — 지금 그리드 egLayout(창 높이 − 표 위 끝 − 상태 줄 − 아래 여백 24px, 최소 360px). 켜면 `height`
   * 는 재기 전 첫 값이다. 전체 화면(도구 막대 대화 상자)에서는 쓰지 않는다.
   */
  fitHeight?: boolean
  overscan?: number
  /** 글 표(서버가 준다 — 없으면 껍데기의 글 표). 문장은 서버가 짓고 이 부품은 `{n}` 만 채운다(결정 4). */
  texts?: GridTexts
  /**
   * 거른 보기 — 보일 원본 줄(양식 차례). 없으면 모든 줄. 거름은 보기만 좁히고(초안은 업무 키라 그대로) 좁힌 표에는 여러 줄을 붙이지
   * 않는다(지금 그리드 selNarrowed · 글 pasteFiltered — 덩어리 줄이 보이는 줄에 차례로 들어가 다른 줄 값이 바뀐다).
   */
  visibleRows?: Int32Array | null
  /** 상태 줄 맨 앞 편집 범위 글(지금 그리드 feed `scope` — 서버가 짓는다). */
  scope?: string | null
  /** 표 도구 막대(찾기 · 되돌리기 · 칸 폭 맞춤 · 적용 전 서랍 · 전체 화면)를 세운다 — 지금 범용 그리드와 같은 꼴. */
  toolbar?: boolean
  /** 값 칸 머리 풍선(서버 껍데기 valueHelp — 예 UPEH 「Main 행은 UPEH, MI 행은 ST(분)」). 없으면 머리 풍선은 「이름 · 눌러서 정렬」. */
  valueHelp?: string | null
  /** 칸 폭 저장 열쇠의 호스트 이름(표마다 브라우저 저장 — 지금 widthStoreKey). 없으면 표 이름. */
  widthHost?: string
  /**
   * 지금 앱에서 st.data_editor 인 표(Preference 입력 비가동 · HOME 설정 월별 표)의 칸 칠 — glide 칸처럼 분류 칸도 페이지 바탕(칠
   * 없음)이다. 'partial' 은 지금 disabled=[분류 칸] 갈래 — glide 는 그 칸 글을 60% 로 흐린다(faded). 'whole' 은 disabled=True 갈래 —
   * 표 전체가 잠기면 glide 는 흐리지 않는다(열람 장면 화소). 없으면 범용 편집 그리드 꼴.
   */
  editorLook?: 'partial' | 'whole'
  /** 로컬 편집 꾸러미 꼴(LocalGridOptions) — 없으면 범용 편집 그리드 · editorLook 꼴 그대로. */
  local?: LocalGridOptions | null
  /** 서버 편집본 표의 표 위 막대(EditorBarOptions — local 표는 local 이 막대를 정한다). 없으면 막대 없음(지금 꼴). */
  bar?: EditorBarOptions | null
  /** 감춘 칸(전체 칸 번호 — 보기만, 값은 그대로). */
  hiddenCols?: readonly number[]
  /**
   * 다시 여는 동안 새로 생길 값 칸(달 이름 — ui/newColumns) — 움직이지 않는 회색 뼈대 칸으로 먼저 세운다(grid-04 reload-look (가)). 자리는
   * 달 차례 — 있던 값 칸보다 뒤 달이면 표 오른쪽 끝, 앞 달(조회기간 시작을 앞당김)이면 고정 칸 뒤 그 달 자리에 끼우고 뒤 칸을 그만큼 민다(L17 X3).
   * 있던 칸은 부르는 쪽 흐림 그대로, 줄 높이 · 칸 폭 그대로. 새 표를 받으면 부르는 쪽이 비운다.
   */
  pendingCols?: readonly string[] | undefined
  /**
   * 적용 되돌리기(grid-09 apply-undo (가)) — 되돌릴 칸 고침이 없을 때의 Ctrl+Z · 막대 「되돌리기」 를 화면이 받는다(서버 껍데기 applyUndo 가
   * 있을 때만). 화면이 되돌리지 못하면(서버 거절) false — 「되돌릴 편집이 없습니다」.
   */
  onUndoApply?: (() => Promise<boolean>) | undefined
}

// 줄 높이 — 범용 편집 그리드 30px(줄 높이 단계 「보통」 TOKENS.rowSteps.regular — views-01 단계 이름, 값은 지금 MONTH_GRID_ROW_HEIGHT_PX 와 같음 · 이음매 S3).
// 머리 줄 — 범용 편집 그리드는 본문 줄 높이를 따른다(views-02 — 표 머리 줄 = 본문 줄, 12-04 M6 (가) · 9차 B25 의 32 를 내림). glide 꼴 표
// (st.data_editor 짝 — 로컬 편집 표 · editorLook)는 지금 glide 머리 32px 그대로(EDITOR_HEAD_H — formGrid 표 높이 셈도 이 값).
const ROW_H = TOKENS.rowSteps.regular
export const EDITOR_HEAD_H = 32
// st.data_editor 짝 표 줄 높이 — 지금 glide defaultRowHeight round(2.1875rem) = 31px(줄 선 1px 포함 — 잰 줄 간격 31).
export const EDITOR_ROW_H = 31
// 줄 표지 칸 폭 — 지금 glide 줄 표지 칸(선 포함 33px — 잰 값: 바탕 32 + 선 1).
const MARKER_W = 33
// 색인 칸 최소 폭 — 지금 glide minColumnWidth round(3.125rem) = 44px(잰 색인 칸 44px).
const INDEX_MIN_W = 44
// 고르기 글 칸 선택지 판 높이 상한(grid.css .cg-pick-menu max-height 와 같다).
const PICK_MENU_MAX_H = 248
// 새로 생길 값 칸 뼈대 무리 — 끼우는 자리(전체 칸 번호 — 그 칸 앞, 끝이면 칸 수) · 뼈대 왼쪽 끝(px) · 달 이름들.
type SkeletonGroup = { c: number; left: number; names: string[] }
const NO_SKELETON: readonly SkeletonGroup[] = []
// 줄 흐름 안 뼈대 자리(빈 칸 — 줄 높이 그대로, 늘거나 줄지 않음).
const GAP_STYLE = (width: number): CSSProperties => ({ width, flex: 'none', height: '100%' })
// 서버 편집본 표 막대의 쌓임 — 로컬 편집 표 막대(.cg-root.is-local > .capa-table-tools 9)와 같이 표 안 쌓임 위(칸 판이 머리 밑에 갇히지 않게).
const BAR_LAYER = 9
// 머리 줄 바깥 굴림 붙임을 켜지 않은 표 — 굴림 거리를 재지 않는다(ui/pageHead).
const NO_PAGE_HEAD = { current: null }
// 로컬 편집 표 높이 상한 — 지금 glide defaultTableHeight round(25rem) = 350px.
const LOCAL_MAX_H = 350
const KEY_W = 104
const VALUE_W = 80
const FROZEN_SHARE = 0.45
// 한 번에 붙일 수 있는 값 칸(서버 PASTE_CELL_LIMIT 과 같다 — 거절 글은 서버 글 표 pasteLimit).
const PASTE_LIMIT = 15_000
// 요약을 셀 칸 상한(넘으면 칸 수만).
const SUMMARY_LIMIT = 200_000
// 조합을 Enter 로 끝낸 뒤 따라오는 조합 아닌 Enter 를 한 번 거르는 시간(ms) — 두 번 옮기지 않게.
const TRAILING_ENTER_MS = 80
// 쉬는 동안 입력 칸에 넣어 두는 고른 글자 — 글쇠 · 조합이 이것을 덮어쓴다(복사 사건이 서게 비우지 않는다).
const IDLE_TEXT = ' '
// 값이 글인 형식(파이썬 `TEXT_KINDS`) — 정렬 때 수가 아니라 한국어 자연 차례로 견준다.
const TEXT_KINDS: readonly string[] = ['text', 'suggest', ...LOCAL_TEXT_KINDS]
// 머리 풍선 지연 — 껍데기 스타일 `--capa-tip-delay` 를 못 읽을 때(지금 eg_core EG_TIP_MS).
const TIP_MS = 1000
const TIP_VARIABLE = '--capa-tip-delay'
const NO_MATCH = new Int32Array(0)

type EditMode = 'enter' | 'edit'

interface Editing {
  r: number
  c: number
  mode: EditMode
}

interface Selection {
  anchor: Cell
  focus: Cell
}

// 보기(정렬) — 고른 칸 · 범위는 보기 줄이고, 저장소 · op 열쇠 · 미리보기는 원본 줄(order[보기 줄])이다. 정렬은 머리를 누른
// 때의 값으로 한 번 짓고 고침마다 다시 짓지 않는다(지금 egRebuildView 와 같다 — 고친 줄이 튀지 않게).
interface ViewState {
  sort: SortState | null
  order: Int32Array | null
}

function identityOrder(rows: number): Int32Array {
  const order = new Int32Array(rows)
  for (let r = 0; r < rows; r += 1) order[r] = r
  return order
}

const NO_STATUS = (): SenderStatus | null => null
const NO_MARKS: ReadonlySet<number> = new Set()

/** glide 꼴 표 칸 자동 폭 — 지금 glide measureColumn(grid/view/glideWidth). 편집 표지 자리는 고칠 수 있는 값 칸만. 분류 칸 폭을
 *  주면(지금 column_config width — small 75 · medium 200) 그 폭 + 칸 선 1px 이다(잰 값: 구분 76 · 공정 201). */
function localAutoWidths(store: GridStore, editable: boolean, keyWidth?: number): number[] {
  const out: number[] = []
  for (let c = 0; c < store.colCount; c += 1) {
    const isKey = c < store.keyCount
    if (isKey && keyWidth) {
      out.push(keyWidth + 1)
      continue
    }
    const label = isKey ? (store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? '') : (store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount))
    const vc = c - store.keyCount
    // 칸 폭을 준 값 칸(지금 column_config width)은 그 폭 + 칸 선 1px.
    const given = isKey ? null : (store.shell.valueWidths?.[vc] ?? null)
    if (given) {
      out.push(given + 1)
      continue
    }
    const texts: string[] = []
    // 불 칸은 글이 없다(체크 칸 — 지금 glide 는 머리 글 폭).
    if (isKey || store.fmtOf(vc).kind !== 'bool') for (let r = 0; r < store.rows; r += 1) texts.push(store.displayText(r, c))
    out.push(glideAutoWidth(label, texts, editable && !isKey && !store.shell.lockedCols?.[vc]))
  }
  return out
}

function countText(n: number): string {
  return Number(n).toLocaleString('ko-KR')
}
const NO_SUBSCRIBE = () => () => {}

/** 고른 칸 칠 갈래 — 'all' 은 고른 칸 모두(st.data_editor 짝 표 — 지금 glide), 'range' 는 두 칸 이상 범위의 지금 칸 밖 칸만 칠하고 범위
 *  둘레에 2px 선(지금 범용 편집 그리드 eg_select — 한 칸만 고르면 칠 없음), 'none' 은 칠하지 않는다. */
type SelPaint = 'all' | 'range' | 'none'

interface RowProps {
  store: GridStore
  /** 보기 줄(자리 · 접근성 번호). */
  r: number
  /** 원본 줄(저장소 칸). */
  src: number
  rowH: number
  headH: number
  widths: readonly number[]
  lefts: readonly number[]
  frozen: number
  total: number
  selC0: number
  selC1: number
  activeC: number
  /** 고른 칸 칠 갈래(SelPaint). */
  paint: SelPaint
  /** 이 줄이 범위 위 끝(1) · 아래 끝(2)인지 — paint 'range' 일 때만 쓴다. */
  edge: number
  gridId: string
  /** 찾기 일치 칸(보기 좌표 r × cols + c, 오름차순) · 지금 일치 칸 — 도구 막대가 없으면 빈 목록. */
  found: Int32Array
  nowCell: number
  /** 줄 표지 칸 폭(0 이면 없음) · 이 줄을 골랐나 · 감춘 칸. */
  markerW: number
  marked: boolean
  hidden: ReadonlySet<number> | null
  /** glide 꼴 표의 맨 끝 줄 — 아래 선이 표 둘레 선과 겹친다(지금 glide 는 줄 사이에만 선을 긋는다): 높이 한 줄 − 1px · 아래 선 없음. */
  last?: boolean
  /** 색인 칸 폭(0 이면 없음) — 로컬 편집 표 칸 판 「(index)」 를 켠 동안 줄 표지 칸 뒤에 원본 줄 번호(0 부터)를 흐린 글로 보인다. */
  indexW?: number
  /** 고친 줄 표지 — 바뀐 칸이 있는 줄의 보이는 첫 칸 왼쪽에 막대(범용 편집 그리드만 — 로컬 · editorLook 표는 끔, grid-07). */
  rowMark?: boolean
  /** 막대 「틀린 값 모두 표시」 를 켠 동안 — 불러온 값이 범위 밖인 칸에 칠(grid-14, 보기만). */
  showOut?: boolean
  /** 그 칸 앞에 끼운 새 달 뼈대 자리(전체 칸 번호 → 폭 — grid-04 · L17 X3). 자리만 비우고 뼈대는 표가 위에 그린다. */
  gaps?: ReadonlyMap<number, number> | null
}

const GridRow = memo(function GridRow(props: RowProps) {
  const { store, r, src, rowH, headH, widths, lefts, frozen, total, selC0, selC1, activeC, paint, edge, gridId, found, nowCell, markerW, marked, hidden, last, indexW = 0, rowMark = false, showOut = false, gaps = null } = props
  const subscribe = useCallback((listener: () => void) => store.subscribeRow(src, listener), [store, src])
  useSyncExternalStore(subscribe, () => store.rowVersion(src))
  const cells = []
  // 고친 줄 표지가 설 칸 — 보이는 첫 칸(감춘 칸 뒤 첫 칸). 줄에 바뀐 칸이 없으면 -1.
  let markAt = -1
  if (rowMark && store.rowDirty(src)) {
    markAt = 0
    while (markAt < store.colCount && hidden?.has(markAt)) markAt += 1
  }
  if (markerW) {
    cells.push(
      <div key="m" className="cg-marker" style={{ width: markerW }} aria-hidden="true">
        <span className="cg-check" />
      </div>,
    )
  }
  if (indexW) {
    cells.push(
      <div key="i" className="cg-cell cg-num cg-index" style={{ width: indexW }} aria-hidden="true">
        {src}
      </div>,
    )
  }
  for (let c = 0; c < store.colCount; c += 1) {
    const gap = gaps?.get(c)
    if (gap) cells.push(<div key={`g${c}`} className="cg-gap" style={GAP_STYLE(gap)} aria-hidden="true" />)
    if (hidden?.has(c)) continue
    const isKey = c < store.keyCount
    const vc = c - store.keyCount
    const bad = isKey ? null : store.badOf(src, vc)
    const dirty = !isKey && store.isDirty(src, vc)
    const selected = c >= selC0 && c <= selC1
    // 글 칸(글 · 글 + 후보 형식)은 왼쪽 맞춤 — 수 칸만 오른쪽(지금 glide 칸 맞춤).
    const kind = isKey ? '' : store.fmtOf(vc).kind
    let className = isKey ? 'cg-cell cg-key' : kind === 'bool' ? 'cg-cell cg-bool' : TEXT_KINDS.includes(kind) ? 'cg-cell cg-text' : 'cg-cell cg-num'
    // 지금 glide 가 흐리는 칸(고정 칸 · disabled=[칸] 갈래) — 글자색 60%.
    if (!isKey && store.shell.fadedCols?.[vc]) className += ' is-faded'
    // 잠긴 값 칸(lockedCols · 줄 잠금 rowLocks) — 칠 · 흐린 글 · 못 누름 커서(grid-30 lock-cell-look — 꼴은 grid.css, 표 전체 잠김은 root 표지로 걷힘).
    if (!isKey && cellLocked(store.shell, src, vc)) className += ' is-locked'
    if (c < frozen) className += c === frozen - 1 ? ' cg-frozen cg-frozen-last' : ' cg-frozen'
    if (dirty) className += ' is-dirty'
    else if (showOut && !isKey && store.isOutOfRange(src, vc)) className += ' is-out'
    if (bad) className += ' is-bad'
    // 빈 필수 칸(지금 required=True · 고칠 수 있는 칸) — glide 가 오른쪽 위에 강조색 세모를 그린다(로컬 편집 표 몫은 grid.css).
    else if (!isKey && store.shell.requiredCols?.[vc] && !cellLocked(store.shell, src, vc)) {
      const value = store.value(src, vc)
      if (value === null || value === '') className += ' is-missing'
    }
    if (selected && paint === 'all') className += ' is-sel'
    else if (selected && paint === 'range') {
      // 지금 eg_select selPaintCell — 범위 안 칸은 둘레 선(in-rng · sel-t/b/l/r), 지금 칸(앵커)은 칠하지 않는다.
      className += c === activeC ? ' in-rng' : ' in-rng is-sel'
      if (edge & 1) className += ' sel-t'
      if (edge & 2) className += ' sel-b'
      if (c === selC0) className += ' sel-l'
      if (c === selC1) className += ' sel-r'
    }
    if (c === activeC) className += ' is-active'
    if (c === markAt) className += ' has-row-mark'
    if (found.length) {
      const cellNo = r * store.colCount + c
      if (searchIndex(found, cellNo) >= 0) className += cellNo === nowCell ? ' is-match is-match-now' : ' is-match'
    }
    const style = c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }
    cells.push(
      // 가상 스크롤 표라 <table> 대신 ARIA grid 꼴(div + role)을 쓴다 — 보이는 줄만 그리고 aria-rowindex 로 자리를 알린다.
      <div
        key={c}
        id={`${gridId}-r${r}-c${c}`}
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
        role="gridcell"
        aria-colindex={c + 1}
        aria-selected={selected}
        aria-invalid={bad ? true : undefined}
        className={className}
        style={style}
      >
        {kind === 'bool' ? (
          // 불 칸 — 지금 glide 체크 칸(동그라미 · 고르면 강조색 칠 + 흰 표). 누르면 바뀐다(EditGrid onPointerDown).
          <span className="cg-bool-box" data-on={store.value(src, vc) === 1 || undefined} aria-hidden="true" />
        ) : (
          store.displayText(src, c)
        )}
      </div>,
    )
  }
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
    <div role="row" aria-rowindex={r + 2} className={`cg-row${marked ? ' is-marked' : ''}${last ? ' is-last' : ''}`} style={{ top: headH + r * rowH, height: last ? rowH - 1 : rowH, width: total }}>
      {cells}
    </div>
  )
})

export function EditGrid(props: EditGridProps) {
  const { store, sender = null, label } = props
  const texts: GridTexts | null = props.texts ?? store.shell.texts ?? null
  const local = props.local ?? null
  const localOn = local !== null
  // 지금 glide 표 꼴(로컬 편집 표 · st.data_editor 짝 editorLook 표) — 줄 31 · 머리 글 · 칸 폭 · 높이 상한 · 고른 칸 칠이 glide 를 따른다.
  const glideLook = localOn || Boolean(props.editorLook)
  const rowH = props.rowHeight ?? (glideLook ? EDITOR_ROW_H : ROW_H)
  // 머리 줄 높이 — 표 도구 막대가 선 범용 편집 그리드(생산 계획 PKG PLAN · 수율 · 기준 정보 9표)는 줄 높이(머리 = 줄 — views-02),
  // glide 꼴 표 · 막대 없는 바닥 표(데모)는 32.
  const headH = !glideLook && props.toolbar ? rowH : EDITOR_HEAD_H
  const overscan = props.overscan ?? 8
  const gridId = useId().replace(/:/g, '')
  const scroller = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const [scroll, setScroll] = useState({ top: 0, left: 0 })
  const [view, setView] = useState({ width: 1000, height: props.height ?? 480 })
  const [sel, setSel] = useState<Selection>({ anchor: { r: 0, c: store.keyCount }, focus: { r: 0, c: store.keyCount } })
  const [editing, setEditing] = useState<Editing | null>(null)
  const [note, setNote] = useState('')
  const [viewState, setViewState] = useState<ViewState>({ sort: null, order: null })
  const editingRef = useRef<Editing | null>(null)
  // 칸 편집을 열 때의 글 — 확정 때 같으면 보내지 않는다(지금 commitEdit 의 edit.original).
  const originalRef = useRef('')
  const selRef = useRef(sel)
  const composing = useRef(false)
  const enterAfterComposition = useRef(false)
  const swallowEnterUntil = useRef(0)
  const drag = useRef<{ id: number } | null>(null)
  // 머리 경계 끌기 — 누른 자리 · 그때 폭 · 지금 폭(지금 tbStartResize).
  const resize = useRef<{ id: number; c: number; startX: number; startW: number; width: number } | null>(null)
  // 채우기 손잡이 끌기 — 고른 범위 오른쪽 아래 모서리를 끌어 한 방향으로 되풀이(지금 그리드 eg_fill 손잡이, fillByHandle).
  const fillDrag = useRef<{ id: number; src: Rect } | null>(null)
  // 마지막 누름이 채우기 손잡이였나 — 손잡이 두 번 누름은 칸 두 번 누름(그 칸만 골라 편집)으로 보내지 않는다(고른 범위를 잃음).
  // 끌기가 스크롤 칸에 pointer capture 를 걸어 브라우저는 dblclick 을 손잡이가 아니라 스크롤 칸에 쏜다(지금 eg_fill fillOnDoubleClick).
  const pressedHandle = useRef(false)
  const [fillPreview, setFillPreview] = useState<Rect | null>(null)

  const storeVersion = useSyncExternalStore(
    useCallback((listener: () => void) => store.subscribe(listener), [store]),
    () => store.version(),
  )
  const subscribeSender = useMemo(() => (sender ? sender.subscribe.bind(sender) : NO_SUBSCRIBE), [sender])
  const senderSnapshot = useMemo(() => (sender ? sender.snapshot.bind(sender) : NO_STATUS), [sender])
  const status = useSyncExternalStore(subscribeSender, senderSnapshot)
  // 서버가 고침을 거절한 뒤(편집본을 잃음 등)는 읽기 전용 — 더 고쳐도 서버에 닿지 않는다(다시 열어야 한다).
  const readOnly = Boolean(props.readOnly) || !sender || status?.state === 'refused'

  const toolbarOn = Boolean(props.toolbar) && !localOn
  // 서버 편집본 표의 표 위 막대(preference-like-now) — 로컬 편집 표 막대와 같은 부품 · 찾기 · 칸 보이기 · 전체 화면.
  const barOn = !localOn && !toolbarOn && Boolean(props.bar)
  const localBarOn = localOn || barOn
  // 로컬 편집 표 — 줄을 더하고 지울 수 있나(읽기 전용이면 줄 표지 · 끝 줄 · 막대 더하기 · 지우기가 없다).
  const dynamic = localOn && Boolean(local?.dynamic) && !readOnly
  const markerW = dynamic ? MARKER_W : 0
  const appendOn = dynamic && Boolean(local?.onAddRow)
  // 색인 칸 — 지금 st.data_editor(hide_index=True)도 칸 판에 「(index)」 줄이 있고, 켜면 줄 표지 칸 뒤에 원본 줄 번호 칸(머리 빈칸 · 흐린 글 ·
  // 오른쪽 맞춤 · glide 자동 폭 — 잰 값 44px)이 선다(로컬 편집 표만).
  const [indexOn, setIndexOn] = useState(false)
  const indexW = localBarOn && indexOn ? Math.max(INDEX_MIN_W, glideAutoWidth('', [String(Math.max(store.rows - 1, 0))], false)) : 0
  const leadW = markerW + indexW
  // 감춘 칸 — 부르는 쪽 보기(props.hiddenCols) ∪ 막대 「칸 보이기 · 숨기기」.
  const [ownHidden, setOwnHidden] = useState<readonly number[]>([])
  const hiddenKey = [...(props.hiddenCols ?? []), ...ownHidden].join(',')
  // oxlint-disable-next-line react/memo-dependencies -- 글 열쇠(hiddenKey)로 같은 감춤이면 같은 집합을 쓴다
  const hidden = useMemo<ReadonlySet<number> | null>(() => (hiddenKey ? new Set(hiddenKey.split(',').map(Number)) : null), [hiddenKey])
  // 고른 줄(원본 줄 번호 — 줄 표지 칸). 표 꼴이 바뀌면(줄 더하기 · 지우기로 구움) 풀린다.
  const [marks, setMarks] = useState<{ shell: GridStore['shell'] | null; rows: ReadonlySet<number> }>({ shell: null, rows: NO_MARKS })
  const marked = marks.shell === store.shell ? marks.rows : NO_MARKS
  const widthBook = useColumnWidths(store, toolbarOn, props.keyWidth ?? KEY_W, props.valueWidth ?? VALUE_W, props.widthHost ?? store.shell.table)
  // 로컬 편집 표 칸 폭 — glide 자동 폭(머리 글 + 편집 표지 자리 · 표본 줄 글, 튀는 값 뺌)을 재고 남는 폭을 칸마다 고루 더한다(지금 width="stretch").
  // 표 꼴(양식 — 줄 더하기 · 지우기로 구움)이 바뀔 때만 다시 잰다 — 칸을 고칠 때마다 폭이 튀지 않게(지금 glide 도 칸 고침으로 폭을
  // 다시 재지 않는다).
  const shellNow = store.shell
  // 웹글꼴이 실린 뒤 한 번 더 잰다(처음 그림은 대체 글꼴 폭).
  const fontsReady = useFontsReady()
  const localBase = useMemo(() => {
    void shellNow
    void fontsReady
    return glideLook ? localAutoWidths(store, !readOnly, props.keyWidth) : null
    // oxlint-disable-next-line react/memo-dependencies
  }, [glideLook, store, shellNow, readOnly, props.keyWidth, fontsReady])
  const widths = useMemo(() => {
    const base = localBase ?? widthBook.widths
    const shown = base.map((width, c) => (hidden?.has(c) ? 0 : width))
    if (!localBase) return hidden ? shown : base
    // 분류 칸(고정 칸 — 지금 pinned)은 남는 폭을 받지 않는다.
    const pinnedTo = store.keyCount + (store.shell.pinnedCols ?? 0)
    return growWidths(
      shown,
      Math.max(view.width - leadW, 0),
      shown.map((_width, c) => c >= pinnedTo),
      Boolean(local?.shrink),
    )
  }, [localBase, widthBook.widths, hidden, view.width, leadW, store.keyCount, store.shell.pinnedCols, local?.shrink])
  // 고정 칸 — 분류 칸 + 앞 값 칸 pinned(지금 column_config pinned).
  const pinnedTo = store.keyCount + (store.shell.pinnedCols ?? 0)
  // 새로 생길 값 칸 뼈대(grid-04) — 달 차례 자리(전체 칸 번호 c — 그 칸 앞에 끼움, 끝이면 칸 수). 고정 칸 안으로는 끼우지 않는다(L17 X3).
  const skeletonCellW = props.valueWidth ?? VALUE_W
  const pendingKey = toolbarOn ? (props.pendingCols ?? []).join('|') : ''
  const pendingAt = useMemo(() => {
    const names = store.shell.valueCols
    return (pendingKey ? pendingKey.split('|') : [])
      .map((name) => {
        let k = 0
        while (k < names.length && (names[k] ?? '') < name) k += 1
        return { name, c: Math.max(store.keyCount + k, pinnedTo) }
      })
      .sort((a, b) => a.c - b.c || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))
  }, [pendingKey, store.shell.valueCols, store.keyCount, pinnedTo])
  const { lefts, total, skeleton } = useMemo(() => {
    const laid = columnLefts(widths)
    const base = leadW ? laid.lefts.map((x) => x + leadW) : laid.lefts
    const baseTotal = laid.total + leadW
    if (!pendingAt.length) return { lefts: base, total: baseTotal, skeleton: NO_SKELETON }
    // 끼운 자리 뒤 칸은 그 앞에 선 뼈대 수만큼 민다.
    const shifted = base.map((x, c) => x + skeletonCellW * pendingAt.filter((p) => p.c <= c).length)
    const groups: SkeletonGroup[] = []
    for (const p of pendingAt) {
      const last = groups.at(-1)
      if (last && last.c === p.c) {
        last.names.push(p.name)
        continue
      }
      const before = pendingAt.filter((q) => q.c < p.c).length
      groups.push({ c: p.c, left: (p.c < base.length ? (base[p.c] ?? baseTotal) : baseTotal) + skeletonCellW * before, names: [p.name] })
    }
    return { lefts: shifted, total: baseTotal + skeletonCellW * pendingAt.length, skeleton: groups }
  }, [widths, leadW, pendingAt, skeletonCellW])
  // 줄 · 머리 흐름에 비울 자리 — 표 끝 뒤 무리는 자리가 이미 비어 있어 뺀다.
  const skeletonGaps = useMemo(() => {
    const inner = skeleton.filter((group) => group.c < store.colCount)
    return inner.length ? new Map(inner.map((group) => [group.c, group.names.length * skeletonCellW])) : null
  }, [skeleton, store.colCount, skeletonCellW])
  const frozen = useMemo(() => frozenCount(widths, pinnedTo, view.width, FROZEN_SHARE), [widths, pinnedTo, view.width])
  const frozenWidth = frozen > 0 ? (lefts[frozen - 1] ?? 0) + (widths[frozen - 1] ?? 0) : markerW
  const visibleRows = props.visibleRows ?? null
  const narrowed = visibleRows !== null
  const rows = visibleRows ? visibleRows.length : store.rows
  const cols = store.colCount
  const identity = useMemo(() => visibleRows ?? identityOrder(store.rows), [visibleRows, store.rows])
  // 거름이 바뀌면 정렬을 풀고(보기 줄이 바뀐다) 고른 칸이 보기 밖이면 맨 위로 — 지금 그리드도 거름을 바꾸면 보기를 다시 짓는다.
  const [shownRows, setShownRows] = useState(visibleRows)
  if (shownRows !== visibleRows) {
    setShownRows(visibleRows)
    setViewState({ sort: null, order: null })
  }
  const order = viewState.order && viewState.order.length === rows ? viewState.order : identity
  const sort = viewState.order && viewState.order.length === rows ? viewState.sort : null
  // 보기 줄 → 원본 줄.
  const src = useCallback((r: number) => order[r] ?? r, [order])
  // glide 꼴 표의 가로 막대 두께(넘치지 않으면 0) — 그린 뒤 재어 높이에 더한다.
  const [hbar, setHbar] = useState(0)
  useLayoutEffect(() => {
    const node = scroller.current
    if (!node || !glideLook || typeof getComputedStyle !== 'function') return
    const style = getComputedStyle(node)
    const borders = (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0)
    const next = node.scrollWidth > node.clientWidth ? Math.max(0, Math.round(node.offsetHeight - node.clientHeight - borders)) : 0
    // 넘침이 바뀐(칸 폭 합 · 창 폭) 때만 다시 잰다 — 같은 값이면 상태를 건드리지 않는다.
    // oxlint-disable-next-line react/set-state-in-effect
    setHbar((held) => (held === next ? held : next))
    // 칸 폭 합(total) · 창 폭이 넘침을 바꾼다 — 그때 다시 잰다(값은 DOM 에서 읽는다).
    // oxlint-disable-next-line react/exhaustive-effect-dependencies
  }, [glideLook, total, view.width])
  // 로컬 편집 표는 누르거나 표에 초점이 들기 전에는 고른 칸을 그리지 않는다(지금 glide — 처음엔 고른 칸 없음).
  const [engaged, setEngaged] = useState(!glideLook)
  // 표에 초점이 있나 — 로컬 편집 표는 초점을 잃으면 고른 칸 칠이 걷히고 지금 칸 선 · 머리 칠만 남는다(지금 glide 고른 칸 흐림).
  const [focused, setFocused] = useState(false)
  const rect = rectNorm(sel.anchor, sel.focus)
  const { r0: selR0, r1: selR1, c0: selC0, c1: selC1 } = rect

  // 끝 줄(줄 더하기)을 고른 동안 — 지금 glide: 끝 줄에서 Enter 확정 · ArrowDown 이면 고른 칸이 끝 줄 같은 칸으로 가고, 거기서 Enter 는 줄을
  // 더해 그 칸 편집기를 연다(글쇠 · 한글 입력은 받지 않는다 — 두 앱 잰 값). 고른 칸(anchor)은 마지막 줄에 남고 끝 줄만 칠한다.
  const [onAppend, setOnAppendState] = useState(false)
  const onAppendRef = useRef(false)
  const setOnAppend = useCallback((on: boolean) => {
    onAppendRef.current = on
    setOnAppendState(on)
  }, [])
  const setSelection = useCallback((next: Selection) => {
    selRef.current = next
    setSel(next)
    // 다른 칸을 고르면 끝 줄 고름은 풀린다.
    if (onAppendRef.current) {
      onAppendRef.current = false
      setOnAppendState(false)
    }
  }, [])

  // 거른 보기가 줄어 고른 칸이 보기 밖으로 나가면 첫 줄로 옮긴다.
  useLayoutEffect(() => {
    const held = selRef.current
    if (rows > 0 && (held.anchor.r >= rows || held.focus.r >= rows)) {
      const at = { r: 0, c: held.anchor.c }
      setSelection({ anchor: at, focus: at })
    }
  }, [rows, setSelection])

  const setEdit = useCallback((next: Editing | null) => {
    editingRef.current = next
    setEditing(next)
  }, [])

  // 글 표의 글 — 없는 글은 빈 글. n 을 주면 `{n}` 을 천 단위 수로 채운다(지금 그리드 selText 와 같다).
  const say = useCallback(
    (name: string, n?: number): string => {
      const value = texts ? texts[name] : undefined
      const text = typeof value === 'string' ? value : ''
      return n === undefined ? text : text.replace('{n}', countText(n))
    },
    [texts],
  )

  // 못 읽은 칸의 까닭 — 칸마다 다른 글(colErrors[값 칸])이 표 글(errors)보다 먼저(지금 egErrorText 와 같다).
  const errorText = useCallback(
    (code: string, vc: number): string => {
      const own = ((texts?.colErrors ?? {}) as Record<string, Record<string, unknown> | undefined>)[String(vc)] ?? {}
      const errors = (texts?.errors ?? {}) as Record<string, unknown>
      const picked = own[code] ?? errors[code]
      return typeof picked === 'string' ? picked : code
    },
    [texts],
  )

  // 화면 아래 끝까지 맞춘 높이(fitHeight) — 공용 셈 ui/fitHeight(표 위 끝은 화면 칸이 맨 위일 때의 자리, 표 아래 상태 줄 · 그 아래 글을
  // 빼고 창 바닥 위 24px · 최소 360 — 지금 egLayout 과 같은 값). 전체 화면에서는 쓰지 않는다.
  const statusRef = useRef<HTMLDivElement>(null)
  const fitOn = Boolean(props.fitHeight)

  // 창 크기 — 숨긴 동안(0)은 마지막 값을 쓴다(0 크기로 줄을 내리지 않게).
  useLayoutEffect(() => {
    const node = scroller.current
    if (!node) return
    const measure = () => {
      if (node.clientHeight > 0 && node.clientWidth > 0) setView({ width: node.clientWidth, height: node.clientHeight })
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  const idle = useCallback(() => {
    const node = input.current
    if (!node) return
    node.value = IDLE_TEXT
    // glide 꼴 표(로컬 편집 표 · st.data_editor 짝)는 그리는 것만으로 초점을 가져가지 않는다 — select() 가 입력 칸에 초점을 주면 팝업을 연 채
    // 친 글이 첫 칸을 고치고 Esc 가 팝업을 닫지 못한다(지금 st.dialog 는 팝업 칸에 초점). 초점이 들 때 고른다(onFocus).
    if (glideLook && node.ownerDocument.activeElement !== node) return
    node.select()
  }, [glideLook])

  // 처음 · 다시 보일 때(Activity) 입력 칸을 쉬는 꼴로 — 열린 칸 편집이 있으면 그 글을 건드리지 않는다.
  useEffect(() => {
    if (!editingRef.current) idle()
  }, [idle])

  // 입력 칸에 줄바꿈이 들지 않게 한다 — 조합을 Enter 로 끝낸 플랫폼이 줄바꿈 입력을 따로 보내도 다음 칸 편집이 열리지 않는다.
  useEffect(() => {
    const node = input.current
    if (!node) return
    const refuseLineBreak = (event: InputEvent) => {
      if (event.inputType === 'insertLineBreak' || event.inputType === 'insertParagraph') event.preventDefault()
    }
    node.addEventListener('beforeinput', refuseLineBreak)
    return () => node.removeEventListener('beforeinput', refuseLineBreak)
  }, [])

  const focusInput = useCallback(() => {
    input.current?.focus({ preventScroll: true })
  }, [])

  const ensureVisible = useCallback(
    (cell: Cell) => {
      const node = scroller.current
      if (!node) return
      const bodyH = Math.max(view.height - headH, rowH)
      const top = cell.r * rowH
      // 바깥 그릇이 구르는 표(local.pageHead)는 그 줄이 바깥 그릇에서 보이게 — 붙은 머리 줄(+ 탭 줄 몫) 밑에 숨지 않게 비운다.
      if (node.classList.contains('capa-pagehead-box')) revealBand(node, headH + top, rowH, pageHeadCover(node))
      else if (top < node.scrollTop) node.scrollTop = top
      else if (top + rowH > node.scrollTop + bodyH) node.scrollTop = top + rowH - bodyH
      if (cell.c >= frozen) {
        const left = lefts[cell.c] ?? 0
        const right = left + (widths[cell.c] ?? 0)
        if (left < node.scrollLeft + frozenWidth) node.scrollLeft = Math.max(left - frozenWidth, 0)
        else if (right > node.scrollLeft + view.width) node.scrollLeft = right - view.width
      }
    },
    [view, rowH, headH, frozen, lefts, widths, frozenWidth],
  )

  const moveTo = useCallback(
    (target: Cell, extend: boolean) => {
      const current = selRef.current
      // 감춘 칸에는 서지 않는다 — 옮긴 쪽으로 다음 보이는 칸, 없으면 반대쪽.
      let cell = target
      if (hidden?.has(cell.c)) {
        const from = extend ? current.focus.c : current.anchor.c
        const dir = cell.c >= from ? 1 : -1
        let c = cell.c
        while (c >= 0 && c < cols && hidden.has(c)) c += dir
        if (c < 0 || c >= cols) {
          c = cell.c
          while (c >= 0 && c < cols && hidden.has(c)) c -= dir
        }
        if (c < 0 || c >= cols) return
        cell = { r: cell.r, c }
      }
      const next = extend ? { anchor: current.anchor, focus: cell } : { anchor: cell, focus: cell }
      setSelection(next)
      ensureVisible(cell)
    },
    [setSelection, ensureVisible, hidden, cols],
  )

  const valueCells = useCallback(
    (area: Rect) => {
      const c0 = Math.max(area.c0, store.keyCount)
      const rowsList: string[] = []
      const colsList: string[] = []
      for (let r = area.r0; r <= area.r1; r += 1) rowsList.push(store.rowKey(src(r)))
      for (let c = c0; c <= area.c1; c += 1) colsList.push(store.colName(c - store.keyCount))
      return { c0, rows: rowsList, cols: colsList }
    },
    [store, src],
  )

  const preview = useCallback(
    (r: number, vc: number, text: string): LocalCell => {
      const parsed = parseInput(text, store.fmtOf(vc), store.templateValue(r, vc))
      return parsed.error ? { r, vc, value: null, bad: { text: parsed.text ?? text, code: parsed.error } } : { r, vc, value: parsed.value, bad: null }
    },
    [store],
  )

  // 불 칸(지금 CheckboxColumn) 바꾸기 — 지금 칸의 반대 값을 고른 범위 줄의 그 칸 모두에(누름 · Space · Enter). 잠긴 칸 · 읽기 표는 그대로.
  const toggleBool = useCallback(() => {
    if (readOnly || !sender) return false
    const at = selRef.current.anchor
    const vc = at.c - store.keyCount
    if (vc < 0 || store.fmtOf(vc).kind !== 'bool' || cellLocked(store.shell, src(at.r), vc)) return false
    const next = store.value(src(at.r), vc) === 1 ? 'false' : 'true'
    const area = rectNorm(selRef.current.anchor, selRef.current.focus)
    const rowsList: string[] = []
    const cells: LocalCell[] = []
    for (let r = area.r0; r <= area.r1; r += 1) {
      if (cellLocked(store.shell, src(r), vc)) continue
      rowsList.push(store.rowKey(src(r)))
      cells.push(preview(src(r), vc, next))
    }
    sender.queue({ op: 'write', rows: rowsList, cols: [store.colName(vc)], values: [[next]] }, cells)
    return true
  }, [readOnly, sender, store, src, preview])

  // 고르기 글 칸(지금 SelectboxColumn) 편집기 — 선택지 판(친 글로 거름, null 이면 모두) · 밝힌 줄.
  const [pickQuery, setPickQuery] = useState<string | null>(null)
  const [pickHi, setPickHi] = useState(0)
  // 글쇠 처리기가 읽는 지금 선택지 판 · 밝힌 줄(그림마다 맞춘다).
  const pickList = useRef<readonly string[] | null>(null)
  const pickHiRef = useRef(0)

  const startEdit = useCallback(
    (mode: EditMode, seed: 'keep' | 'value' | 'empty') => {
      if (readOnly) return false
      const at = selRef.current.anchor
      const vcAt = at.c - store.keyCount
      if (at.c < store.keyCount || cellLocked(store.shell, src(at.r), vcAt)) {
        // 줄 잠금은 그 줄의 까닭(지금 줄 규칙 reason), 칸 잠금 · 분류 칸은 공용 글.
        setNote((at.c >= store.keyCount && store.shell.rowWhy?.[src(at.r)]) || say('locked'))
        // 조합 중에는 입력 칸 글을 건드리지 않는다(조합이 끝나면 비운다).
        if (!composing.current) idle()
        return false
      }
      // 불 칸은 편집기가 없다 — Enter · F2 · 두 번 누름은 바꾸고, 친 글자는 버린다(지금 glide 체크 칸).
      if (store.fmtOf(vcAt).kind === 'bool') {
        if (!composing.current) idle()
        if (seed === 'value') toggleBool()
        return false
      }
      const node = input.current
      originalRef.current = store.rawText(src(at.r), at.c)
      if (node && seed !== 'keep') {
        node.value = seed === 'value' ? originalRef.current : ''
        node.setSelectionRange(node.value.length, node.value.length)
      }
      const fmt = store.fmtOf(vcAt)
      if (fmt.kind === 'pick') {
        const options = fmt.options ?? []
        setPickQuery(seed === 'value' ? null : (node?.value ?? ''))
        setPickHi(seed === 'value' ? Math.max(options.indexOf(originalRef.current), 0) : 0)
      }
      setNote('')
      setEdit({ r: at.r, c: at.c, mode })
      ensureVisible(at)
      return true
    },
    [readOnly, store, idle, setEdit, ensureVisible, say, src, toggleBool],
  )

  const finishEdit = useCallback(
    (commit: boolean, all: boolean) => {
      const current = editingRef.current
      const node = input.current
      if (!current || !node) return
      const text = node.value
      setEdit(null)
      idle()
      if (!commit || !sender) return
      const vc = current.c - store.keyCount
      if (all) {
        const area = rectNorm(selRef.current.anchor, selRef.current.focus)
        if (area.r0 === area.r1 && area.c0 === area.c1 && text === originalRef.current) return
        const picked = valueCells(area)
        if (!picked.cols.length) {
          setNote(say('locked'))
          return
        }
        const cells: LocalCell[] = []
        for (let r = area.r0; r <= area.r1; r += 1) for (let c = picked.c0; c <= area.c1; c += 1) cells.push(preview(src(r), c - store.keyCount, text))
        if (!sender.queue({ op: 'write', rows: picked.rows, cols: picked.cols, values: [[text]] }, cells)) return
        const skipped = picked.rows.length * (area.c1 - area.c0 + 1 - picked.cols.length)
        setNote([say('filledAll', picked.rows.length * picked.cols.length), skipped ? say('pasteSkipped', skipped) : ''].filter(Boolean).join(' · '))
        return
      }
      if (text === originalRef.current) return
      const row = src(current.r)
      sender.queue({ op: 'write', rows: [store.rowKey(row)], cols: [store.colName(vc)], values: [[text]] }, [preview(row, vc, text)])
    },
    [sender, store, idle, setEdit, valueCells, preview, say, src],
  )

  const toAppend = useCallback(() => {
    setOnAppend(true)
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(() => {
        const node = scroller.current
        if (node) node.scrollTop = node.scrollHeight
      })
    }
  }, [setOnAppend])

  const step = useCallback(
    (key: string, shift: boolean) => {
      const at = selRef.current.anchor
      if (key === 'Tab') {
        const next = tabMove(at, shift, cols)
        if (next) moveTo(next, false)
        return
      }
      // 줄을 더할 수 있는 로컬 편집 표의 마지막 줄에서 Enter — 고른 칸이 끝 줄(줄 더하기) 같은 칸으로 가고 끝 줄이 보이게 맨 아래로 굴린다
      // (지금 glide).
      if (!shift && appendOn && at.r === rows - 1) {
        toAppend()
        return
      }
      const next = moveCell(at, shift ? 'ArrowUp' : 'ArrowDown', {}, rows, cols, 1, 1)
      if (next) moveTo(next, false)
    },
    [cols, rows, moveTo, appendOn, toAppend],
  )

  const copyText = useCallback(() => {
    const area = rectNorm(selRef.current.anchor, selRef.current.focus)
    const matrix: string[][] = []
    for (let r = area.r0; r <= area.r1; r += 1) {
      const line: string[] = []
      for (let c = area.c0; c <= area.c1; c += 1) line.push(store.rawText(src(r), c))
      matrix.push(line)
    }
    return toTsv(matrix)
  }, [store, src])

  const pasteText = useCallback(
    (text: string) => {
      if (readOnly || !sender) return
      const area = rectNorm(selRef.current.anchor, selRef.current.focus)
      const matrix = stripPasted(parseClipboard(text))
      if (matrix.length > 1 && narrowed) {
        setNote(say('pasteFiltered'))
        return
      }
      const plan = planPaste(area, matrix, rows, cols, store.keyCount)
      if (!plan.cells) {
        setNote(say(plan.skipped ? 'locked' : 'clipped', plan.clipped))
        return
      }
      if (plan.valueCells > PASTE_LIMIT) {
        setNote(say('pasteLimit'))
        return
      }
      const rowsList: string[] = []
      for (let r = plan.r0; r <= plan.r1; r += 1) rowsList.push(store.rowKey(src(r)))
      const colsList: string[] = []
      for (let c = plan.c0; c <= plan.c1; c += 1) colsList.push(store.colName(c - store.keyCount))
      const cells: LocalCell[] = []
      const h = plan.values.length
      const w = plan.values[0]?.length ?? 0
      for (let i = 0; i <= plan.r1 - plan.r0; i += 1) {
        for (let j = 0; j <= plan.c1 - plan.c0; j += 1) {
          const value = plan.values[i % h]?.[j % Math.max(w, 1)]
          if (value === null || value === undefined) continue
          cells.push(preview(src(plan.r0 + i), plan.c0 + j - store.keyCount, value))
        }
      }
      if (!sender.queue({ op: 'write', rows: rowsList, cols: colsList, values: plan.values }, cells)) return
      if (!plan.tiled) setSelection({ anchor: { r: plan.span.r0, c: plan.span.c0 }, focus: { r: plan.span.r1, c: plan.span.c1 } })
      const parts = [say('pasted', plan.cells)]
      if (plan.tiled) parts.push(say('pasteTiled'))
      if (plan.skipped) parts.push(say('pasteSkipped', plan.skipped))
      if (plan.clipped) parts.push(say('clipped', plan.clipped))
      setNote(parts.filter(Boolean).join(' · '))
    },
    [readOnly, sender, rows, cols, store, preview, setSelection, say, src, narrowed],
  )

  const clearSelection = useCallback(() => {
    if (readOnly || !sender) return
    const area = rectNorm(selRef.current.anchor, selRef.current.focus)
    const picked = valueCells(area)
    if (!picked.cols.length) {
      setNote(say('locked'))
      return
    }
    const cells: LocalCell[] = []
    for (let r = area.r0; r <= area.r1; r += 1) for (let c = picked.c0; c <= area.c1; c += 1) cells.push(preview(src(r), c - store.keyCount, ''))
    if (sender.queue({ op: 'clear', rows: picked.rows, cols: picked.cols }, cells)) setNote(say('cleared', picked.rows.length * picked.cols.length))
  }, [readOnly, sender, valueCells, preview, store, say, src])

  const sendFill = useCallback(
    (plan: FillPlan): boolean => {
      if (readOnly || !sender) return false
      const key = (r: number) => store.rowKey(src(r))
      const col = (c: number) => store.colName(c - store.keyCount)
      const sent = sender.queue({
        op: 'fill',
        rows: plan.rows.map(key),
        cols: plan.cols.map(col),
        src: { rows: plan.srcRows.map(key), cols: plan.srcCols.map(col) },
        dir: plan.dir,
      })
      if (sent) setNote([say('filled', plan.cells), plan.skipped ? say('pasteSkipped', plan.skipped) : ''].filter(Boolean).join(' · '))
      return sent
    },
    [readOnly, sender, store, say, src],
  )

  const fill = useCallback(
    (axis: 'down' | 'right') => {
      if (readOnly || !sender) return
      const area = rectNorm(selRef.current.anchor, selRef.current.focus)
      const plan = fillByKey(area, axis, store.keyCount)
      if ('error' in plan) {
        setNote(say(plan.error === 'noSource' ? 'fillNoSource' : 'locked'))
        return
      }
      sendFill(plan)
    },
    [readOnly, sender, store, say, sendFill],
  )

  // 적용 되돌리기 표지(grid-09)는 서버가 껍데기에 실은 그 판에서만 산다 — 서버 undo_target 이 편집 표 판(rev)이 그대로일 때만
  // 되돌리듯, 이 표가 칸 op 를 하나라도 보내면(보내는 중 · 판이 바뀜) 화면도 표지를 걷는다(「다음 칸 고친 뒤 Ctrl+Z 는 지금과 같음」 —
  // 고침을 되돌려 이력이 비어도 막대 「되돌리기」 는 꺼짐). 껍데기가 새로 오면(적용 뒤 replaceShell · 새 편집 표) 그때 판을 다시 잡는다.
  const shellAt = useMemo(() => ({ applyUndo: Boolean(store.shell.applyUndo), rev: sender ? sender.snapshot().rev : null }), [sender, store.shell])
  const applyUndoLive = useCallback(
    () => shellAt.applyUndo && Boolean(sender) && !sender?.hasPendingEdits() && sender?.snapshot().rev === shellAt.rev,
    [sender, shellAt],
  )
  // 적용 되돌리기를 보내 답을 기다리는 동안의 둘째 Ctrl+Z 는 조용히 넘긴다(「되돌릴 편집이 없습니다」 가 먼저 뜨지 않게).
  const undoingApply = useRef(false)

  // 되돌리기 · 다시 실행 — 서버 이력이 정본. 할 것이 없으면(서버 수가 0 이고 보내지 않은 고침도 없으면) 보내지 않고 알린다
  // (지금 egHistory 와 같다).
  const history = useCallback(
    (name: 'undo' | 'redo') => {
      if (readOnly || !sender) return
      const counts = sender.snapshot().counts
      if (!counts[name] && !(name === 'undo' && sender.hasPendingEdits())) {
        // 빈 이력의 되돌리기 — 바로 앞 적용을 되돌릴 수 있으면 화면 손잡이로(grid-09).
        const undoApply = props.onUndoApply
        if (name === 'undo' && undoApply && undoingApply.current) return
        if (name === 'undo' && undoApply && applyUndoLive()) {
          undoingApply.current = true
          void undoApply()
            .then((done) => {
              if (!done) setNote(say('undoEmpty'))
            })
            .finally(() => {
              undoingApply.current = false
            })
          return
        }
        setNote(say(name === 'undo' ? 'undoEmpty' : 'redoEmpty'))
        return
      }
      if (name === 'undo' ? sender.undo() : sender.redo()) setNote(say(name === 'undo' ? 'undone' : 'redone'))
    },
    [readOnly, sender, say, props.onUndoApply, applyUndoLive],
  )

  // 머리 누름 = 정렬(오름 → 내림 → 풂, 보기만). 지금 칸은 같은 원본 줄을 따라간다(지금 egSort 와 같다).
  const sortBy = useCallback(
    (c: number) => {
      const next = nextSort(sort, c)
      const anchorRow = src(selRef.current.anchor.r)
      let nextOrder: Int32Array | null = null
      if (next) {
        const vc = next.col - store.keyCount
        const numeric = vc >= 0 && !TEXT_KINDS.includes(store.fmtOf(vc).kind)
        const keyOf = (row: number): unknown => {
          if (vc < 0) return store.keyText(row, next.col)
          if (numeric) return store.badOf(row, vc) ? Number.NaN : (store.value(row, vc) ?? Number.NaN)
          return formatValue(store.value(row, vc), store.fmtOf(vc))
        }
        nextOrder = viewOrder(store.rows, [], null, next, keyOf, numeric)
        if (visibleRows) {
          const shown = new Set(visibleRows)
          nextOrder = nextOrder.filter((row) => shown.has(row))
        }
      }
      const rank = viewRank(nextOrder ?? identity, store.rows)
      const at = { r: Math.max(rank[anchorRow] ?? 0, 0), c: selRef.current.anchor.c }
      setViewState({ sort: next, order: nextOrder })
      setSelection({ anchor: at, focus: at })
      ensureVisible(at)
      setNote(say(next ? (next.dir === 'asc' ? 'sortedAsc' : 'sortedDesc') : 'sortCleared'))
    },
    [sort, src, store, identity, setSelection, ensureVisible, say, visibleRows],
  )

  // ---------------------------------------------------------------- 표 도구 막대(지금 eg_toolbar.js)
  // 찾기 — 보이는 글에서 대소문자 무시 부분 일치(보기 좌표). 지금 일치는 원본 줄 · 칸으로 쥐어 정렬 · 거름이 바뀌어도 같은 칸을 가리킨다.
  const [query, setQuery] = useState('')
  const [needle, setNeedle] = useState('')
  const [findTarget, setFindTarget] = useState<{ row: number; c: number } | null>(null)
  const [drawerOpen, setDrawerOpen] = useState(false)
  // 서랍 거름 — 칸 작은 메뉴 「이 칸 바뀐 것」 으로 고른 칸(원본 줄 · 값 칸)이 든 카드만(grid-18). 서랍을 닫으면 풀린다.
  const [drawerCell, setDrawerCell] = useState<{ row: number; col: number } | null>(null)
  // 칸 작은 메뉴 — 연 점 · 고른 칸(보기 좌표).
  const [cellMenu, setCellMenu] = useState<{ x: number; y: number; cell: Cell } | null>(null)
  // 열린 칸 메뉴 — 표 입력 칸이 받은 Esc 가 메뉴를 닫게 글쇠 처리(의존 목록 밖)에서 읽는다(L17 X1).
  const cellMenuOpen = useRef(false)
  useEffect(() => {
    cellMenuOpen.current = cellMenu !== null
  }, [cellMenu])
  const [full, setFull] = useState(false)
  const fitH = useFitHeight(scroller, fitOn && !full)
  // 바깥 그릇이 구르는 표(local.pageHead) — 머리 줄을 바깥 굴림에 붙인다(전체 화면 · 다른 표는 재지 않음).
  const pageHeadOn = Boolean(props.local?.pageHead) && !full
  usePageHead(pageHeadOn ? scroller : NO_PAGE_HEAD, ':scope > .cg-sizer > .cg-head', [pageHeadOn])
  // 「틀린 값 모두 표시」 — 서버가 범위 밖 칸 목록을 실은 표(기준 정보 효율 · Lot · WF 측정률)에만 막대 단추가 선다(grid-14).
  const outOn = toolbarOn && store.shell.outOfRange !== undefined
  const [showOut, setShowOut] = useState(false)
  // 로컬 편집 표 막대의 찾기 칸 — 찾기 단추 · Ctrl+F 로 연다(지금 st.data_editor 막대).
  const [searching, setSearching] = useState(false)
  const findInput = useRef<HTMLInputElement | null>(null)
  const findTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const rank = useMemo(() => viewRank(order, store.rows), [order, store.rows])
  const matchesOf = useCallback(
    (text: string): Int32Array => (text ? searchCells(rows, cols, (r, c) => !hidden?.has(c) && searchHas(store.displayText(src(r), c), text)) : NO_MATCH),
    [rows, cols, store, src, hidden],
  )
  const found = useMemo(() => {
    void storeVersion
    return toolbarOn || localBarOn ? matchesOf(needle) : NO_MATCH
    // 칸 값이 바뀌면(storeVersion) 다시 찾는다 — 저장소는 같은 객체라 판 수로 알린다.
    // oxlint-disable-next-line react/memo-dependencies
  }, [toolbarOn, localBarOn, needle, matchesOf, storeVersion])
  const findIndex = useMemo(() => {
    if (!findTarget) return -1
    const vr = findTarget.row < rank.length ? (rank[findTarget.row] ?? -1) : -1
    return vr >= 0 ? searchIndex(found, vr * cols + findTarget.c) : -1
  }, [findTarget, rank, found, cols])
  const nowCell = findIndex >= 0 ? (found[findIndex] ?? -1) : -1

  const selectFound = useCallback(
    (list: Int32Array, at: number) => {
      if (at < 0) return
      const cell = list[at] as number
      const r = Math.floor(cell / cols)
      const c = cell % cols
      setFindTarget({ row: src(r), c })
      moveTo({ r, c }, false)
    },
    [cols, src, moveTo],
  )

  // 찾기 칸 타이머가 부를 마지막 셈 — 타이머는 글을 친 때 걸어 그 사이 바뀐 보기를 따르게 ref 로 읽는다.
  const findLatest = useRef({ matchesOf, selectFound, cols })
  useLayoutEffect(() => {
    findLatest.current = { matchesOf, selectFound, cols }
  }, [matchesOf, selectFound, cols])
  useEffect(
    () => () => {
      if (findTimer.current) clearTimeout(findTimer.current)
    },
    [],
  )

  const focusFind = useCallback(() => {
    const node = findInput.current
    if (!node) {
      if (localBarOn) setSearching(true)
      return
    }
    node.focus()
    node.select()
  }, [localBarOn])

  const onQuery = useCallback((text: string) => {
    setQuery(text)
    if (findTimer.current) clearTimeout(findTimer.current)
    findTimer.current = setTimeout(() => {
      findTimer.current = null
      const next = searchNeedle(text)
      setFindTarget(null)
      setNeedle(next)
      // 찾을 글이 바뀌었다 — 지금 칸이나 그 뒤의 첫 일치로 간다(브라우저 찾기와 같다 — 지금 tbFindRun).
      const latest = findLatest.current
      const list = latest.matchesOf(next)
      const at = selRef.current.anchor
      if (list.length) latest.selectFound(list, searchStep(list, -1, 1, at.r * latest.cols + at.c))
    }, FIND_MS)
  }, [])

  // 다음 · 이전 일치 — 지금 칸이 일치 칸이면 거기서 한 걸음, 아니면 지금 칸에서 가까운 쪽(지금 tbFindGo). 찾을 글이 없으면 찾기 칸에 초점(false).
  const findStep = useCallback(
    (dir: number): boolean => {
      let text = needle
      let list = found
      if (findTimer.current) {
        clearTimeout(findTimer.current)
        findTimer.current = null
        text = searchNeedle(query)
        list = matchesOf(text)
        setNeedle(text)
      }
      if (!text) {
        focusFind()
        return false
      }
      if (!list.length) {
        setNote(`${tbText(texts, 'find', '찾기')} ${tbText(texts, 'findNone', '없음')}`)
        return true
      }
      const at = selRef.current.anchor
      const from = at.r * cols + at.c
      selectFound(list, searchStep(list, searchIndex(list, from), dir, from))
      return true
    },
    [needle, found, query, matchesOf, focusFind, texts, cols, selectFound],
  )

  const clearFind = useCallback(() => {
    if (findTimer.current) clearTimeout(findTimer.current)
    findTimer.current = null
    setQuery('')
    setNeedle('')
    setFindTarget(null)
  }, [])

  const findCount = needle
    ? found.length
      ? tbFill(tbText(texts, 'findCount', '{i}/{n}'), { i: tbNumber(findIndex + 1), n: tbNumber(found.length) })
      : tbText(texts, 'findNone', '없음')
    : ''

  // 전체 화면 — 그리드 뿌리를 싼 <dialog> 를 showModal()(top layer — 머리 띠 · 사이드바에 묻히지 않고 바깥은 inert). 뿌리는 제자리에
  // 그대로라 스크롤이 남는다. Esc(cancel) · 닫힘은 같은 길로 접는다.
  const fullBefore = useRef(full)
  useLayoutEffect(() => {
    const node = dialog.current
    // 처음 그릴 때는 닫힌 그대로다 — 여닫음이 바뀐 때만(처음부터 초점을 표로 끌지 않게).
    if (!node || fullBefore.current === full) return
    fullBefore.current = full
    if (full && !node.open && typeof node.showModal === 'function') {
      try {
        node.showModal()
      } catch {
        // 흉내 환경 — 열지 못하면 제자리 그대로.
      }
    } else if (!full && node.open && typeof node.close === 'function') node.close()
    // 여닫은 뒤 초점은 표로(지금 tbSetFull 의 focusGrid) — showModal 은 첫 단추(찾기 칸)에 초점을 준다.
    focusInput()
  }, [full, focusInput])

  const toggleFull = useCallback(() => {
    if (editingRef.current) finishEdit(true, false)
    setFull((on) => !on)
  }, [finishEdit])

  // 적용 전 변경 서랍 — 열린 동안만 목록을 짓는다(초안 · 미리보기가 바뀌면 다시).
  const drawer = useMemo(() => {
    void storeVersion
    return toolbarOn && drawerOpen ? store.changeListing(rank, CHANGES_LIMIT) : null
    // oxlint-disable-next-line react/memo-dependencies
  }, [toolbarOn, drawerOpen, store, rank, storeVersion])

  const rowLabel = useCallback(
    (row: number) => {
      if (!store.keyCount) return String(row + 1)
      const parts: string[] = []
      for (let j = 0; j < store.keyCount; j += 1) parts.push(store.keyText(row, j))
      return parts.join(' · ')
    },
    [store],
  )

  const goChange = useCallback(
    (entry: DrawerEntry) => {
      const vr = entry.row < rank.length ? (rank[entry.row] ?? -1) : -1
      if (vr < 0) {
        setNote(tbText(texts, 'changesHidden', '지금 보기(필터)에 없는 줄입니다'))
        return
      }
      moveTo({ r: vr, c: store.keyCount + Math.max(entry.col, 0) }, false)
      focusInput()
    },
    [rank, texts, moveTo, store, focusInput],
  )

  const revertChange = useCallback(
    (entry: DrawerEntry) => {
      if (readOnly || !sender) return
      sender.queue({ op: 'revert', rows: [store.rowKey(entry.row)], cols: [store.colName(entry.col)] }, [
        { r: entry.row, vc: entry.col, value: store.templateValue(entry.row, entry.col), bad: null },
      ])
    },
    [readOnly, sender, store],
  )
  // ---------------------------------------------------------------- 칸 작은 메뉴(grid-18 — 오른쪽 누름 · 메뉴 키 · Shift+F10, 표 도구 막대가 선 범용 그리드)
  const openCellMenu = useCallback(
    (cell: Cell, at: { x: number; y: number }) => {
      if (!toolbarOn) return false
      const held = selRef.current
      const inside = cell.r >= Math.min(held.anchor.r, held.focus.r) && cell.r <= Math.max(held.anchor.r, held.focus.r) && cell.c >= Math.min(held.anchor.c, held.focus.c) && cell.c <= Math.max(held.anchor.c, held.focus.c)
      if (!inside) setSelection({ anchor: cell, focus: cell })
      setCellMenu({ ...at, cell })
      return true
    },
    [toolbarOn, setSelection],
  )

  /** 메뉴 키 · Shift+F10 — 고른 칸 아래에 연다. */
  const openCellMenuAtSelection = useCallback(() => {
    const at = selRef.current.anchor
    const node = document.getElementById(`${gridId}-r${at.r}-c${at.c}`) ?? scroller.current
    const place = node?.getBoundingClientRect()
    return openCellMenu(at, { x: place?.left ?? 0, y: place?.bottom ?? 0 })
  }, [gridId, openCellMenu])

  const pickCellChanges = useCallback(
    (cell: Cell) => {
      const vc = cell.c - store.keyCount
      const row = src(cell.r)
      // 고른 때 판정(메뉴 줄은 잠그지 않음 — UI-INP-07): 바뀐 것이 없으면 상태 줄 한 마디.
      if (vc < 0 || !store.isDirty(row, vc)) {
        setNote(say('cellNoChange'))
        return
      }
      setDrawerCell({ row, col: vc })
      setDrawerOpen(true)
    },
    [store, src, say],
  )


  // 막대 단추를 마우스로 누르면 초점을 표로 돌린다 — 이어 누르는 Ctrl+Z · 화살표가 표에 간다(자판으로 누르면 단추에 남는다 — 지금 tbGridCommand).
  const gridCommand = useCallback(
    (event: ReactMouseEvent, run: () => unknown) => {
      const result = run()
      if (result !== false && event.detail > 0) focusInput()
    },
    [focusInput],
  )

  // ---------------------------------------------------------------- 로컬 편집 표 줄 더하기 · 지우기(지금 num_rows="dynamic")
  const toggleMark = useCallback(
    (row: number) => {
      setMarks((held) => {
        const next = new Set(held.shell === store.shell ? held.rows : NO_MARKS)
        if (next.has(row)) next.delete(row)
        else next.add(row)
        return { shell: store.shell, rows: next }
      })
    },
    [store],
  )
  const removeMarked = useCallback((): boolean => {
    if (!dynamic || !local?.onDeleteRows || !marked.size) return false
    if (editingRef.current) finishEdit(true, false)
    local.onDeleteRows([...marked].sort((a, b) => a - b))
    setMarks({ shell: null, rows: NO_MARKS })
    return true
  }, [dynamic, local, marked, finishEdit])
  // 고른 줄 띠(views-04) — 고른 수가 바뀔 때마다 부르는 쪽에 알린다(없으면 null). 표가 걷히면 띠도 걷는다.
  // 알림 손잡이 · 지우기 손잡이는 부르는 쪽이 그릴 때마다 새로 지을 수 있어 참조로 읽는다 — 알림은 띠를 켠 표에서 고른 수가 바뀔 때만.
  const bandOn = Boolean(local?.band)
  const markedCount = marked.size
  const bandRef = useRef(local?.band)
  const removeRef = useRef(removeMarked)
  useLayoutEffect(() => {
    bandRef.current = local?.band
    removeRef.current = removeMarked
  })
  useEffect(() => {
    if (!bandOn) return
    bandRef.current?.(
      markedCount
        ? {
            count: markedCount,
            remove: () => {
              removeRef.current()
              input.current?.focus({ preventScroll: true })
            },
            clear: () => {
              setMarks({ shell: null, rows: NO_MARKS })
              input.current?.focus({ preventScroll: true })
            },
          }
        : null,
    )
  }, [bandOn, markedCount])
  useEffect(() => () => bandRef.current?.(null), [])
  // 줄을 더한 뒤 그 줄이 보이게 — 표가 새 줄 높이로 다시 그려진 다음에 굴린다('cell' 은 고른 칸까지, 'end' 는 맨 아래까지).
  const reveal = useRef<'cell' | 'end' | null>(null)
  /** 끝에 줄 하나 — 끝 줄 누름(edit)은 새 줄 첫 칸을 골라 편집기를 열고(지금 glide trailing row), 막대 「줄 더하기」 는 줄만 더하고 맨
   *  아래로 굴린다(지금 Add row — 편집기 · 고른 칸 없음, 초점은 단추에 남음). */
  const appendRow = useCallback(
    (edit: boolean, column?: number) => {
      if (!dynamic || !local?.onAddRow) return
      if (editingRef.current) finishEdit(true, false)
      const row = local.onAddRow()
      if (!edit) {
        reveal.current = 'end'
        return
      }
      let c = column ?? 0
      while (hidden?.has(c) && c < cols - 1) c += 1
      const at = { r: row, c }
      setSelection({ anchor: at, focus: at })
      reveal.current = 'cell'
      focusInput()
      startEdit('enter', 'empty')
    },
    [dynamic, local, finishEdit, hidden, cols, setSelection, focusInput, startEdit],
  )
  useLayoutEffect(() => {
    const how = reveal.current
    if (!how) return
    reveal.current = null
    const node = scroller.current
    if (how === 'end' && node) node.scrollTop = node.scrollHeight
    else ensureVisible(selRef.current.anchor)
  })

  const onKeyDown = useCallback(
    (event: ReactKeyboardEvent<HTMLTextAreaElement>) => {
      setEngaged(true)
      const native = event.nativeEvent
      if (composingKey(native)) {
        if (editingRef.current && remembersEnter(native)) enterAfterComposition.current = true
        return
      }
      // 키 → 등록부 줄(grid/core/keys — 줄 차례가 가르는 차례). 아래 case 하나가 등록부 줄 하나다(그물 시험 keysMatch.test 가 맞댄다).
      const key = event.key
      const ctrl = event.ctrlKey || event.metaKey
      const flavor = localOn ? 'local' : 'generic'
      const current = editingRef.current
      if (current) {
        const options = pickList.current
        switch (gridKeyAction(event, 'edit', flavor, { pick: Boolean(options), enter: current.mode === 'enter' })) {
          case 'pickMove':
            // 선택지 판 — 화살표는 밝힌 줄을 옮긴다(지금 glide 고르기 편집기).
            event.preventDefault()
            if (options) setPickHi((at) => (options.length ? (at + (key === 'ArrowDown' ? 1 : -1) + options.length) % options.length : 0))
            return
          case 'commit': {
            if (options && options.length && input.current) {
              const chosen = options[pickHiRef.current]
              if (chosen !== undefined) input.current.value = chosen
            }
            event.preventDefault()
            finishEdit(true, ctrl)
            if (!ctrl) step('Enter', event.shiftKey)
            return
          }
          case 'commitTab':
            event.preventDefault()
            finishEdit(true, false)
            step('Tab', event.shiftKey)
            return
          case 'cancel':
            event.preventDefault()
            finishEdit(false, false)
            return
          case 'commitMove': {
            event.preventDefault()
            finishEdit(true, false)
            const next = moveCell(selRef.current.anchor, key, {}, rows, cols, 1, 1)
            if (next) moveTo(next, false)
            return
          }
          default:
            return
        }
      }
      if (key === 'Enter' && performance.now() < swallowEnterUntil.current) {
        event.preventDefault()
        return
      }
      if (onAppendRef.current) {
        // 끝 줄을 고른 동안 — Enter 는 줄을 더해 그 칸 편집기, ↑ 는 마지막 줄로, ← → 는 끝 줄 안에서 칸만 옮긴다(지금 glide).
        const at = selRef.current.anchor
        switch (gridKeyAction(event, 'append', 'local')) {
          case 'appendAdd':
            event.preventDefault()
            appendRow(true, at.c)
            return
          case 'appendLeave':
            event.preventDefault()
            setOnAppend(false)
            return
          case 'appendMove': {
            event.preventDefault()
            const next = moveCell(at, key, {}, rows, cols, 1, 1)
            if (next) {
              moveTo(next, false)
              setOnAppend(true)
            }
            return
          }
          case 'appendStay':
            event.preventDefault()
            return
          case 'appendPass':
            // Tab(표 밖으로) · Ctrl+C(복사 — 아래 onCopy) · Ctrl+F(찾기)만 그대로 지나간다.
            break
          default:
            // 그 밖의 칸 동작(Delete · Backspace · F2 · Space · Ctrl+D/R/X/Z/Y 등)은 받지 않는다 — 끝 줄은 칸이 없고, 고른 칸(anchor)은 가려진
            // 마지막 줄이라 거기로 번지면 안 된다.
            if (key !== 'Escape') event.preventDefault()
            return
        }
      }
      switch (gridKeyAction(event, 'cell', flavor)) {
        case 'find':
          if (!(toolbarOn || localBarOn)) return
          event.preventDefault()
          focusFind()
          return
        case 'cellMenu':
          if (!toolbarOn) return
          event.preventDefault()
          openCellMenuAtSelection()
          return
        case 'findNext':
          if (!(toolbarOn || localBarOn)) return
          event.preventDefault()
          if (needle) findStep(event.shiftKey ? -1 : 1)
          else focusFind()
          return
        case 'escape':
          event.preventDefault()
          // 칸 메뉴가 열린 채 초점이 표 입력 칸에 있으면(오른쪽 누름의 pointerdown 이 입력 칸에 초점을 둠) Esc 는 메뉴만 닫는다 — 초점은 연 칸
          // (표 입력 칸) 그대로(L17 X1).
          if (cellMenuOpen.current) {
            setCellMenu(null)
            return
          }
          if ((toolbarOn || localBarOn) && full) {
            setFull(false)
            return
          }
          setSelection({ anchor: selRef.current.anchor, focus: selRef.current.anchor })
          if (marked.size) setMarks({ shell: null, rows: NO_MARKS })
          return
        case 'undo':
        case 'redo':
          event.preventDefault()
          history(event.shiftKey || ctrlLetter(event) === 'y' ? 'redo' : 'undo')
          return
        case 'noHistory':
          // 로컬 편집 표는 되돌리기가 없다 — 지금 st.data_editor(glide)는 Ctrl+Z · Ctrl+Y · Ctrl+Shift+Z 에 칸이 그대로다(두 앱 잰 값).
          // 편집기가 열린 동안의 Ctrl+Z 는 입력 칸 제 되돌리기(위 편집 갈래)라 그대로.
          event.preventDefault()
          return
        case 'selectAll': {
          event.preventDefault()
          const span = rectSpan('all', selRef.current.anchor, selRef.current.focus, rows, cols)
          if (span) setSelection({ anchor: span.origin, focus: span.focus })
          return
        }
        case 'fillDown':
        case 'fillRight':
          event.preventDefault()
          fill(ctrlLetter(event) === 'd' ? 'down' : 'right')
          return
        case 'cut':
          event.preventDefault()
          setNote(say('cut'))
          return
        case 'clipboard':
          return
        case 'toggle':
          if (toggleBool()) event.preventDefault()
          return
        case 'selectRow':
        case 'selectCol': {
          event.preventDefault()
          const span = rectSpan(event.shiftKey ? 'row' : 'col', selRef.current.anchor, selRef.current.focus, rows, cols)
          if (span) setSelection({ anchor: span.origin, focus: span.focus })
          return
        }
        case 'tab': {
          // 줄 끝 · 첫 칸에서는 막지 않는다 — 초점이 표 밖으로 나간다(키보드만 쓰는 사람이 표를 빠져나갈 길).
          const next = tabMove(selRef.current.anchor, event.shiftKey, cols)
          if (next) {
            event.preventDefault()
            moveTo(next, false)
          }
          return
        }
        case 'edit':
          event.preventDefault()
          startEdit('edit', 'value')
          return
        case 'clear':
          // 고른 줄이 있으면 Delete · Backspace 는 그 줄을 지운다(지금 glide onDelete — 줄 고름이 칸보다 먼저).
          event.preventDefault()
          if (!removeMarked()) clearSelection()
          return
        case 'editEmpty':
          event.preventDefault()
          if (!removeMarked()) startEdit('enter', 'empty')
          return
        case 'move': {
          if (key === 'ArrowDown' && !event.shiftKey && !ctrl && !event.altKey && appendOn && selRef.current.anchor.r === rows - 1) {
            event.preventDefault()
            toAppend()
            return
          }
          const page = Math.max(Math.floor((view.height - headH) / rowH), 1)
          const from = event.shiftKey ? selRef.current.focus : selRef.current.anchor
          const next = moveCell(from, key, { ctrl, alt: event.altKey }, rows, cols, page, 4, (r, c) => store.isBlank(src(r), c))
          if (next) {
            event.preventDefault()
            moveTo(next, event.shiftKey)
          }
          return
        }
        default:
          return
      }
    },
    [finishEdit, step, rows, cols, moveTo, setSelection, fill, startEdit, clearSelection, view.height, rowH, headH, store, say, history, src, toolbarOn, localOn, localBarOn, focusFind, needle, findStep, full, removeMarked, marked, toggleBool, appendOn, appendRow, setOnAppend, toAppend, openCellMenuAtSelection],
  )

  const onInput = useCallback(() => {
    const current = editingRef.current
    if (current) {
      // 고르기 글 칸 — 친 글로 선택지를 거르고 첫 줄을 밝힌다.
      if (store.fmtOf(current.c - store.keyCount).kind === 'pick') {
        setPickQuery(input.current?.value ?? '')
        setPickHi(0)
      }
      return
    }
    if (composing.current) return
    if (readOnly || onAppendRef.current) {
      idle()
      return
    }
    startEdit('enter', 'keep')
  }, [readOnly, idle, startEdit, store])

  const onCompositionStart = useCallback(() => {
    composing.current = true
    enterAfterComposition.current = false
    if (!editingRef.current && !readOnly && !onAppendRef.current) startEdit('enter', 'keep')
  }, [readOnly, startEdit])

  const onCompositionEnd = useCallback(() => {
    composing.current = false
    if (readOnly || !editingRef.current) {
      idle()
      return
    }
    if (enterAfterComposition.current && editingRef.current) {
      enterAfterComposition.current = false
      finishEdit(true, false)
      step('Enter', false)
      swallowEnterUntil.current = performance.now() + TRAILING_ENTER_MS
    }
  }, [readOnly, idle, finishEdit, step])

  const onCopy = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) return
      event.preventDefault()
      event.clipboardData.setData('text/plain', copyText())
      setNote(say('copied', rectSize(rectNorm(selRef.current.anchor, selRef.current.focus)).cells))
    },
    [copyText, say],
  )

  // 잘라내기는 없다 — 복사하지 않고 까닭만 알린다(지금 그리드 selOnCut 과 같다).
  const onCut = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) return
      event.preventDefault()
      setNote(say('cut'))
    },
    [say],
  )

  const onPaste = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) {
        pasteWholeCell(event)
        return
      }
      event.preventDefault()
      // 끝 줄을 고른 동안은 붙이지 않는다(가려진 마지막 줄로 번지지 않게).
      if (onAppendRef.current) return
      pasteText(event.clipboardData.getData('text/plain'))
    },
    [pasteText],
  )

  const onBlur = useCallback(() => {
    if (editingRef.current && !composing.current) finishEdit(true, false)
  }, [finishEdit])

  // 화면이 숨을 때(Activity hidden — effect 정리) · 내릴 때: 열린 칸 편집은 칸 떠남과 같이 확정한다(숨은 표에서는 blur 가 오지
  // 않는 길이 있다 — 뒤로 가기 · Alt+←). 보일 때 숨기 직전 초점이 표에 있었으면 되돌린다. 정리는 한 번만 걸게 ref 로 부른다.
  const finishRef = useRef(finishEdit)
  useLayoutEffect(() => {
    finishRef.current = finishEdit
  }, [finishEdit])
  const focusedWhenHidden = useRef(false)
  useLayoutEffect(() => {
    const node = input.current
    if (focusedWhenHidden.current) {
      focusedWhenHidden.current = false
      node?.focus({ preventScroll: true })
    }
    return () => {
      focusedWhenHidden.current = node !== null && node.ownerDocument.activeElement === node
      if (editingRef.current) {
        composing.current = false
        finishRef.current(true, false)
      }
    }
  }, [])

  const cellAt = useCallback(
    (clientX: number, clientY: number): Cell | null => {
      const node = scroller.current
      if (!node) return null
      const box = node.getBoundingClientRect()
      // 스크롤 칸 테두리 안쪽에서 잰다(지금 cellAtPoint 의 clientLeft · clientTop) — 테두리만큼 밀리면 칸 경계 1px 앞 누름이 다음
      // 칸으로 간다(손잡이 가운데 누름이 아래 줄을 채움).
      const x = clientX - box.left - node.clientLeft
      const y = clientY - box.top - node.clientTop
      const r = Math.floor((y + node.scrollTop - headH) / rowH)
      const absolute = x < frozenWidth ? x : x + node.scrollLeft
      const c = colAtX(lefts, absolute)
      if (y < headH) return { r: -1, c: Math.min(Math.max(c, 0), cols - 1) }
      return { r: Math.min(Math.max(r, 0), rows - 1), c: Math.min(Math.max(c, 0), cols - 1) }
    },
    [rowH, headH, frozenWidth, lefts, cols, rows],
  )
  const onContextMenu = useCallback(
    (event: ReactMouseEvent<HTMLDivElement>) => {
      // 표 안 칸 · 편집기가 닫힌 때만 — 표 밖 · 머리 · 편집기 안 오른쪽 누름은 브라우저 메뉴 그대로.
      if (!toolbarOn || editingRef.current) return
      const target = event.target as HTMLElement
      const hitCell = target.closest('.cg-row .cg-cell')
      if (!hitCell || target.closest('.cg-append')) return
      // 누른 칸 — 칸 id(보기 좌표)가 정본, 없으면 누른 자리로 잰다.
      const named = /-r(\d+)-c(\d+)$/.exec(hitCell.id)
      const cell = named ? { r: Number(named[1]), c: Number(named[2]) } : cellAt(event.clientX, event.clientY)
      if (!cell || cell.r < 0) return
      event.preventDefault()
      openCellMenu(cell, { x: event.clientX, y: event.clientY })
    },
    [toolbarOn, cellAt, openCellMenu],
  )


  const onPointerDown = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      const target = event.target as HTMLElement
      pressedHandle.current = target.classList.contains('cg-fill-handle')
      if (event.button === 0) setEngaged(true)
      // 빈 표에서도 끝 줄은 눌린다(줄 0 — 첫 줄 더하기).
      if (event.button === 0 && target.closest('.cg-append')) {
        event.preventDefault()
        appendRow(true)
        return
      }
      if (event.button !== 0 || rows <= 0) return
      // 표 안을 누르면 끝 줄 고름은 풀린다(줄 표지 · 칸 · 머리 — 지금 glide 는 누른 곳으로 고름이 옮겨 간다).
      if (onAppendRef.current) setOnAppend(false)
      if (target === input.current && editingRef.current) return
      event.preventDefault()
      if (editingRef.current) finishEdit(true, false)
      focusInput()
      if (target.classList.contains('cg-fill-handle') && !readOnly) {
        fillDrag.current = { id: event.pointerId, src: rectNorm(selRef.current.anchor, selRef.current.focus) }
        try {
          scroller.current?.setPointerCapture(event.pointerId)
        } catch {
          // 흉내 환경 — 끌기만 안 된다.
        }
        return
      }
      if (target.closest('.cg-row .cg-marker')) {
        const cell = cellAt(event.clientX, event.clientY)
        if (cell && cell.r >= 0) toggleMark(src(cell.r))
        return
      }
      if (target.closest('.cg-head .cg-marker')) return
      if (target.classList.contains('cg-edge')) {
        const c = Number(target.dataset['edge'])
        const width = widths[c] ?? VALUE_W
        resize.current = { id: event.pointerId, c, startX: event.clientX, startW: width, width }
        try {
          scroller.current?.setPointerCapture(event.pointerId)
        } catch {
          // 흉내 환경 — 끌기만 안 된다.
        }
        return
      }
      const head = target.closest('[role="columnheader"]')
      // 줄을 더하고 지우는 로컬 편집 표는 머리를 눌러도 정렬하지 않는다(지금 data_editor num_rows="dynamic").
      if (head) {
        if (!dynamic) sortBy(Number(head.getAttribute('aria-colindex')) - 1)
        return
      }
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell) return
      if (cell.r < 0) {
        if (!dynamic) sortBy(cell.c)
        return
      }
      moveTo(cell, event.shiftKey)
      // 불 칸의 체크 동그라미를 누르면 바뀐다(지금 glide — 칸 고름과 함께, 끌기 없음).
      if (!event.shiftKey && target.closest('.cg-bool-box')) {
        toggleBool()
        return
      }
      drag.current = { id: event.pointerId }
      try {
        scroller.current?.setPointerCapture(event.pointerId)
      } catch {
        // 흉내 환경 · 이미 놓은 손가락 — 끌기만 안 된다.
      }
    },
    [rows, cellAt, focusInput, finishEdit, sortBy, moveTo, readOnly, widths, appendRow, toggleMark, src, dynamic, toggleBool, setOnAppend],
  )

  const onPointerMove = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      const sizing = resize.current
      if (sizing && sizing.id === event.pointerId) {
        const width = dragWidth(sizing.startW, sizing.startX, event.clientX, DRAG_LOW, DRAG_HIGH)
        if (width !== sizing.width) {
          sizing.width = width
          widthBook.setOne(sizing.c, width, false)
        }
        return
      }
      const filling = fillDrag.current
      if (filling && filling.id === event.pointerId) {
        const cell = cellAt(event.clientX, event.clientY)
        if (!cell || cell.r < 0) return
        const plan = fillByHandle(filling.src, cell, store.keyCount)
        setFillPreview(plan && !('error' in plan) ? plan.span : null)
        return
      }
      if (!drag.current || drag.current.id !== event.pointerId) return
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell || cell.r < 0) return
      const focus = selRef.current.focus
      if (focus.r !== cell.r || focus.c !== cell.c) setSelection({ anchor: selRef.current.anchor, focus: cell })
    },
    [cellAt, setSelection, store, widthBook],
  )

  const onPointerUp = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      const sizing = resize.current
      if (sizing && sizing.id === event.pointerId) {
        resize.current = null
        if (event.type === 'pointercancel' || sizing.width === sizing.startW) return
        widthBook.setOne(sizing.c, sizing.width, true)
        setNote(tbFill(tbText(texts, 'widthDone', '칸 폭 {width}px'), { width: sizing.width }))
        return
      }
      const filling = fillDrag.current
      if (filling && filling.id === event.pointerId) {
        fillDrag.current = null
        setFillPreview(null)
        const cell = cellAt(event.clientX, event.clientY)
        if (!cell || cell.r < 0 || event.type === 'pointercancel') return
        const plan = fillByHandle(filling.src, cell, store.keyCount)
        if (!plan) return
        if ('error' in plan) {
          setNote(say(plan.error === 'noSource' ? 'fillNoSource' : 'locked'))
          return
        }
        if (sendFill(plan)) setSelection({ anchor: { r: plan.span.r0, c: plan.span.c0 }, focus: { r: plan.span.r1, c: plan.span.c1 } })
        return
      }
      if (drag.current?.id === event.pointerId) drag.current = null
    },
    [cellAt, store, say, sendFill, setSelection, widthBook, texts],
  )

  // 두 번 누름 = 그 칸 편집(지금 값). 분류 칸 · 머리 · 채우기 손잡이는 아무것도 하지 않는다(지금 egOnDoubleClick · fillOnDoubleClick 과 같다).
  const onDoubleClick = useCallback(
    (event: ReactMouseEvent<HTMLDivElement>) => {
      if (pressedHandle.current) {
        event.preventDefault()
        return
      }
      const target = event.target as HTMLElement
      if (target.classList.contains('cg-edge')) {
        // 머리 경계 두 번 누름 = 그 칸만 글에 맞춤(저장).
        const width = widthBook.fitOne(Number(target.dataset['edge']))
        setNote(tbFill(tbText(texts, 'widthDone', '칸 폭 {width}px'), { width }))
        return
      }
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell || cell.r < 0 || cell.c < store.keyCount) return
      // 불 칸은 누를 때마다 바뀌었다 — 두 번 누름으로 한 번 더 바꾸지 않는다.
      if (store.fmtOf(cell.c - store.keyCount).kind === 'bool') return
      moveTo(cell, false)
      startEdit('edit', 'value')
    },
    [cellAt, store, moveTo, startEdit, widthBook, texts],
  )

  const frame = useRef(0)
  const onScroll = useCallback(() => {
    if (frame.current) return
    frame.current = requestAnimationFrame(() => {
      frame.current = 0
      const node = scroller.current
      if (node) setScroll({ top: node.scrollTop, left: node.scrollLeft })
    })
  }, [])
  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  const first = Math.max(Math.floor(scroll.top / rowH) - overscan, 0)
  const last = Math.min(Math.ceil((scroll.top + view.height) / rowH) + overscan, rows - 1)
  const anchor = sel.anchor
  // 범용 편집 표는 두 칸 이상 범위만 칠한다(지금 eg_select marks.multi) — st.data_editor 짝 표는 지금 glide 처럼 고른 칸 모두.
  const selPaint: SelPaint = props.editorLook || localOn ? 'all' : selR1 > selR0 || selC1 > selC0 ? 'range' : 'none'
  // glide 꼴 표 높이(지금 glide 잰 값 — 상자 = 머리 31 + 줄 31 × n + 둘레 2): glide 는 줄 사이에만 선을 그어 맨 끝 줄 아래 선이 표 둘레
  // 선과 겹친다 — 그래서 내용(머리 32 · 줄 31, 선 포함)은 1px 짧고 맨 끝 줄은 한 줄 − 1px · 아래 선 없음. 높이를 못박은 표(지금 height=)는
  // 내용 아래 빈자리에 glide 처럼 빈 줄(줄 선 · 칸 선 · 줄 표지 칸 머리 바탕)을 31px 마다 그린다(그때 끝 줄 선은 빈 줄과의 사이 선).
  const bodyRows = rows + (appendOn ? 1 : 0)
  const contentH = headH + bodyRows * rowH
  // 창 끝 맞춤(fitHeight)을 켠 glide 꼴 표는 맞춘 높이가 그 표의 높이 숫자를 갈음한다 — 못박은 표(fixedHeight)는 맞춘 높이로 못박고,
  // 상한 표는 맞춘 높이를 상한으로(내용이 적으면 내용 높이 그대로).
  const fitCap = fitOn && !full ? fitH : null
  const fixedH = glideLook && local?.fixedHeight !== undefined ? (fitCap ?? local.fixedHeight) : null
  const fillerH = fixedH !== null ? Math.max(fixedH - 2 - hbar - contentH, 0) : 0
  const trimLast = glideLook && bodyRows > 0 && fillerH === 0
  const sizerH = contentH - (trimLast ? 1 : 0)
  const rowElements = []
  // 새로 생길 값 칸 뼈대 — 값 칸 폭(VALUE_W)으로 달 차례 자리에 선다(무리마다 — 앞 달은 고정 칸 뒤, 뒤 달은 표 끝 · 보이는 줄만 — 줄 가상
  // 스크롤과 같은 범위). 자리 · 민 칸은 위 lefts 셈(pendingAt).
  const skeletonCells = (names: readonly string[]) =>
    names.map((name) => (
      <span key={name} className="cg-skeleton-cell capa-skeleton-cell" style={{ width: skeletonCellW }}>
        <span className="capa-skeleton-bar" />
      </span>
    ))
  const skeletonRows = []
  for (const group of skeleton) {
    for (let r = first; r <= last; r += 1) {
      skeletonRows.push(
        <div key={`${group.c}-${r}`} className="cg-skeleton-row" style={{ top: headH + r * rowH, height: rowH, left: group.left, width: group.names.length * skeletonCellW }}>
          {skeletonCells(group.names)}
        </div>,
      )
    }
  }
  const appendLeft = onAppend ? (lefts[anchor.c] ?? null) : null
  const appendWidth = widths[anchor.c] ?? 0
  for (let r = first; r <= last; r += 1) {
    const inRange = engaged && !onAppend && r >= rect.r0 && r <= rect.r1
    rowElements.push(
      <GridRow
        key={r}
        store={store}
        r={r}
        src={src(r)}
        rowH={rowH}
        headH={headH}
        rowMark={!glideLook}
        showOut={outOn && showOut}
        widths={widths}
        lefts={lefts}
        frozen={frozen}
        total={total}
        selC0={inRange ? rect.c0 : -1}
        selC1={inRange ? rect.c1 : -2}
        activeC={engaged && !onAppend && r === anchor.r ? anchor.c : -1}
        paint={selPaint}
        edge={selPaint === 'range' && inRange ? (r === rect.r0 ? 1 : 0) | (r === rect.r1 ? 2 : 0) : 0}
        gridId={gridId}
        found={found}
        nowCell={nowCell}
        markerW={markerW}
        marked={markerW > 0 && marked.has(src(r))}
        hidden={hidden}
        last={trimLast && !appendOn && r === rows - 1}
        indexW={indexW}
        gaps={skeletonGaps}
      />,
    )
  }
  const fillerRows = []
  if (fillerH > 0) {
    const cells = []
    if (markerW) cells.push(<div key="m" className="cg-marker" style={{ width: markerW }} />)
    if (indexW) cells.push(<div key="i" className="cg-cell" style={{ width: indexW }} />)
    for (let c = 0; c < cols; c += 1) {
      const gap = skeletonGaps?.get(c)
      if (gap) cells.push(<div key={`g${c}`} className="cg-gap" style={GAP_STYLE(gap)} aria-hidden="true" />)
      if (hidden?.has(c)) continue
      cells.push(<div key={c} className={c < frozen ? 'cg-cell cg-frozen' : 'cg-cell'} style={c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }} />)
    }
    for (let k = 0; k * rowH < fillerH; k += 1) {
      fillerRows.push(
        <div key={k} className="cg-row cg-blank" style={{ top: k * rowH, height: rowH, width: total }}>
          {cells}
        </div>,
      )
    }
  }

  const sortHint = say('sortHint')
  const help = typeof props.valueHelp === 'string' ? props.valueHelp : ''
  const resizeHint = tbText(texts, 'resizeHint', '끌어 칸 폭 바꾸기 · 두 번 눌러 맞춤')
  const tipId = `${gridId}-tip`
  const heads = useMemo(() => {
    const out = []
    if (markerW) out.push(<div key="m" className="cg-head-cell cg-marker" style={{ width: markerW }} aria-hidden="true" />)
    if (indexW) out.push(<div key="i" className="cg-head-cell cg-index" style={{ width: indexW }} aria-hidden="true" />)
    for (let c = 0; c < cols; c += 1) {
      const gap = skeletonGaps?.get(c)
      if (gap) out.push(<div key={`g${c}`} className="cg-head-cell cg-gap" style={GAP_STYLE(gap)} aria-hidden="true" />)
      if (hidden?.has(c)) continue
      const name = c < store.keyCount ? (store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? '') : (store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount))
      let className = c < store.keyCount ? 'cg-head-cell cg-key' : 'cg-head-cell cg-num'
      if (c < frozen) className += c === frozen - 1 ? ' cg-frozen cg-frozen-last' : ' cg-frozen'
      if (engaged && c >= selC0 && c <= selC1) className += ' is-sel'
      const sorted = sort && sort.col === c ? sort.dir : null
      if (glideLook) {
        // glide 꼴 머리 — 지금 glide 머리(편집 표지 · 흐린 글 · 왼쪽 맞춤 · 칸 help 풍선, 정렬 풍선 글 없음).
        out.push(
          <LocalHeadCell
            key={c}
            c={c}
            label={name}
            help={c >= store.keyCount ? (store.shell.valueHelps?.[c - store.keyCount] ?? (help || null)) : null}
            editable={!readOnly && c >= store.keyCount && !store.shell.lockedCols?.[c - store.keyCount]}
            sorted={sorted}
            className={className}
            style={c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }}
          />,
        )
        continue
      }
      out.push(
        <div
          key={c}
          // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
          role="columnheader"
          aria-colindex={c + 1}
          aria-sort={sorted ? (sorted === 'asc' ? 'ascending' : 'descending') : undefined}
          // 값 칸 머리 풍선이 있으면 그 칸은 풍선(aria-describedby)이 말하고, 그 밖은 「이름 · 눌러서 정렬」(지금 egHead).
          title={help && c >= store.keyCount ? undefined : sortHint ? `${name} · ${sortHint}` : undefined}
          aria-describedby={help && c >= store.keyCount ? tipId : undefined}
          className={className}
          style={c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }}
        >
          <span className="cg-head-label">{name}</span>
          {sorted ? <span className="cg-sort">{sorted === 'asc' ? '▲' : '▼'}</span> : null}
          {/* 값 칸 머리 풍선이 있는 칸은 손잡이 title 을 걷는다 — 올리면 머리 풍선과 브라우저 풍선이 함께 떴다(L17 X2 · shell-23). 이름은 aria-label 로 남긴다. */}
          {toolbarOn ? help && c >= store.keyCount ? <span className="cg-edge" data-edge={c} aria-label={resizeHint} /> : <span className="cg-edge" data-edge={c} title={resizeHint} /> : null}
        </div>,
      )
    }
    return out
  }, [cols, store, frozen, selC0, selC1, widths, lefts, sort, sortHint, help, tipId, toolbarOn, resizeHint, markerW, indexW, hidden, glideLook, readOnly, engaged, skeletonGaps])

  // 값 칸 머리 풍선 — 올려 두면 껍데기 풍선 지연 뒤 그 칸 아래에 선다(지금 egOnHeadOver · egOnHeadOut).
  const frameRef = useRef<HTMLDivElement>(null)
  const [tip, setTip] = useState<{ left: number; top: number } | null>(null)
  const tipCell = useRef<Element | null>(null)
  const tipTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  useEffect(
    () => () => {
      if (tipTimer.current) clearTimeout(tipTimer.current)
    },
    [],
  )
  const onHeadOver = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      if (!help) return
      const cell = event.target instanceof Element ? event.target.closest('.cg-head-cell.cg-num') : null
      if (!cell || tipCell.current === cell) return
      tipCell.current = cell
      if (tipTimer.current) clearTimeout(tipTimer.current)
      const frameNode = frameRef.current
      const raw = frameNode && typeof getComputedStyle === 'function' ? getComputedStyle(frameNode).getPropertyValue(TIP_VARIABLE) : ''
      const match = /^\s*(\d+(?:\.\d+)?)(ms|s)\s*$/.exec(raw || '')
      const delay = match ? Math.round(parseFloat(match[1] as string) * (match[2] === 's' ? 1000 : 1)) : TIP_MS
      tipTimer.current = setTimeout(() => {
        const box = frameRef.current
        if (tipCell.current !== cell || !box) return
        const frameBox = box.getBoundingClientRect()
        const cellBox = cell.getBoundingClientRect()
        setTip({ left: Math.max(cellBox.left - frameBox.left, 0), top: cellBox.bottom - frameBox.top + 4 })
      }, delay)
    },
    [help],
  )
  const onHeadOut = useCallback((event: ReactPointerEvent<HTMLDivElement>) => {
    const cell = event.target instanceof Element ? event.target.closest('.cg-head-cell') : null
    if (!cell || (event.relatedTarget instanceof Node && cell.contains(event.relatedTarget))) return
    tipCell.current = null
    if (tipTimer.current) clearTimeout(tipTimer.current)
    tipTimer.current = null
    setTip(null)
  }, [])

  const editLeft = anchor.c < frozen ? scroll.left + (lefts[anchor.c] ?? 0) : (lefts[anchor.c] ?? 0)
  // 채우기 손잡이 — 고른 범위에 값 칸이 있고 고칠 수 있을 때만, 범위 오른쪽 아래 모서리.
  const showHandle = engaged && !readOnly && !editing && rows > 0 && selC1 >= store.keyCount
  const edgeLeft = (c: number) => (c < frozen ? scroll.left : 0) + (lefts[c] ?? 0) + (widths[c] ?? 0)
  const handleStyle = { left: edgeLeft(selC1) - 4, top: headH + (selR1 + 1) * rowH - 4 }
  const previewStyle = fillPreview
    ? {
        left: (fillPreview.c0 < frozen ? scroll.left : 0) + (lefts[fillPreview.c0] ?? 0),
        top: headH + fillPreview.r0 * rowH,
        width: edgeLeft(fillPreview.c1) - ((fillPreview.c0 < frozen ? scroll.left : 0) + (lefts[fillPreview.c0] ?? 0)),
        height: (fillPreview.r1 - fillPreview.r0 + 1) * rowH,
      }
    : null
  const editorStyle = {
    left: editLeft,
    top: headH + anchor.r * rowH,
    // 편집기 폭 = 그 칸 폭(지금 egPlaceEditor — 편집 중에도 넓히지 않음).
    width: widths[anchor.c] ?? VALUE_W,
    // glide 꼴 표의 맨 끝 줄(한 줄 − 1px)에서는 편집기도 1px 짧게 — 바닥(sizer) 밖으로 나가 굴림 막대를 세우지 않게.
    height: Math.max(Math.min(rowH, sizerH - (headH + anchor.r * rowH)), 1),
  }
  // 고르기 글 칸 편집기의 선택지 판 — 편집기 바로 아래(창에 고정 — 스크롤 칸 · 높이 상한에 잘리지 않게, 지금 glide 편집기 겹).
  const pickVc = editing ? editing.c - store.keyCount : -1
  const pickFmt = pickVc >= 0 ? store.fmtOf(pickVc) : null
  const pickOptions = useMemo(() => {
    if (!pickFmt || pickFmt.kind !== 'pick') return null
    const all = pickFmt.options ?? []
    const needleText = (pickQuery ?? '').trim().toLowerCase()
    return pickQuery === null || !needleText ? all : all.filter((option) => option.toLowerCase().includes(needleText))
  }, [pickFmt, pickQuery])
  const [pickAt, setPickAt] = useState<{ left: number; top: number; width: number } | null>(null)
  useLayoutEffect(() => {
    pickList.current = pickOptions
    pickHiRef.current = pickHi
    const node = input.current
    if (!pickOptions || !node || typeof node.getBoundingClientRect !== 'function') {
      // 판이 없으면 자리를 걷는다(같은 값이면 그대로).
      // oxlint-disable-next-line react/set-state-in-effect
      setPickAt((held) => (held === null ? held : null))
      return
    }
    const box = node.getBoundingClientRect()
    // 판 높이(줄 31 · 위아래 여백 4 · 둘레 1 — 상한 248, grid.css .cg-pick-menu). 칸 아래 자리가 모자라고 위가 더 넓으면 칸 위로 연다
    // (창 아래 끝에 잘리지 않게 — 팝업 아래쪽 확보율 보정 표 등).
    const menuH = Math.min(PICK_MENU_MAX_H, pickOptions.length * EDITOR_ROW_H + 10)
    const room = typeof window === 'undefined' ? Infinity : window.innerHeight - box.bottom
    const up = room < menuH && box.top > room
    const next = { left: Math.round(box.left), top: Math.round(up ? box.top - menuH : box.bottom), width: Math.round(box.width) }
    setPickAt((held) => (held && held.left === next.left && held.top === next.top && held.width === next.width ? held : next))
    // 편집 칸 · 굴림이 바뀌면 판 자리를 다시 잰다(값은 DOM 에서 읽는다).
    // oxlint-disable-next-line react/exhaustive-effect-dependencies
  }, [pickOptions, pickHi, editing, scroll])
  const pickMenu =
    pickOptions && editing ? (
      // 편집기(입력 칸)가 초점을 쥔 채 고르는 판이라 고유 <select> 를 쓰지 않는다(지금 glide 고르기 편집기 겹 — aria 목록 꼴).
      <div
        className="cg-pick-menu"
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
        role="listbox"
        aria-label={store.colName(pickVc)}
        data-testid="cg-pick-menu"
        style={pickAt ? { left: pickAt.left, top: pickAt.top, minWidth: pickAt.width } : { visibility: 'hidden' }}
      >
        {pickOptions.map((option, at) => (
          <div
            key={option}
            // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
            role="option"
            aria-selected={at === pickHi}
            className={at === pickHi ? 'cg-pick-option is-hi' : 'cg-pick-option'}
            onPointerDown={(event) => {
              // 편집기 초점을 지킨다 — 누른 선택지를 칸에 넣고 확정한다.
              event.preventDefault()
              if (input.current) input.current.value = option
              finishEdit(true, false)
            }}
            onPointerEnter={() => setPickHi(at)}
          >
            {option}
          </div>
        ))}
      </div>
    ) : null

  const activeName = anchor.c < store.keyCount ? (store.shell.keyCols[anchor.c]?.label ?? store.shell.keyCols[anchor.c]?.name ?? '') : store.colName(anchor.c - store.keyCount)
  // 활성 칸 줄 이름 — 첫 식별 분류 칸(「구분」 으로 끝나는 칸은 건너뜀 — 리드 L21 D8), 비면 줄 이름.
  const activeRowName = store.keyCount ? shortRowName(store, src(anchor.r)) || rowLabel(src(anchor.r)) : String(anchor.r + 1)

  const summary = useMemo(() => {
    void storeVersion
    const area = { r0: selR0, r1: selR1, c0: selC0, c1: selC1 }
    const size = rectSize(area)
    if (size.cells <= 1) return ''
    const c0 = Math.max(area.c0, store.keyCount)
    const valueCount = Math.max(area.c1 - c0 + 1, 0) * size.h
    if (size.cells > SUMMARY_LIMIT) return say('summaryCells', size.cells)
    const acc = summaryStart()
    for (let r = area.r0; r <= area.r1; r += 1) {
      for (let c = c0; c <= area.c1; c += 1) {
        const bad = store.badOf(src(r), c - store.keyCount)
        summaryAdd(acc, bad ? bad.text : store.value(src(r), c - store.keyCount))
      }
    }
    return summaryText(acc, size.cells, valueCount, store.fmtOf(0), texts as SummaryTexts)
    // 칸 값이 바뀌면(storeVersion) 다시 센다 — 저장소는 같은 객체라 판 수로 알린다.
    // oxlint-disable-next-line react/memo-dependencies
  }, [selR0, selR1, selC0, selC1, store, texts, storeVersion, say, src])

  // 상태 줄 왼쪽 — 「표 › 줄 · 월」(지금 egWhere — 표 이름은 그리드 모델 title, 새 서버 껍데기는 같은 GridSpec.title). 줄은 서랍 거름 표지와
  // 같은 짧은 이름(첫 식별 분류 칸 — 「구분」 으로 끝나는 칸은 건너뜀, 리드 L21 D8 — 「DEMO-PKG-C · 202612」), 비면 분류 칸 전부. 보일 줄이
  // 없으면 빈 글.
  const whereRow = rows > 0 ? src(Math.min(anchor.r, rows - 1)) : -1
  const where =
    rows > 0
      ? `${store.shell.title || props.label} › ${shortRowName(store, whereRow) || rowLabel(whereRow)}${anchor.c >= store.keyCount ? ` · ${store.colName(anchor.c - store.keyCount)}` : ''}`
      : ''
  const counts = status?.counts ?? store.counts()
  const sendWord = status && status.state !== 'idle' ? say(status.state) : ''
  const activeBad = anchor.c >= store.keyCount ? store.badOf(src(anchor.r), anchor.c - store.keyCount) : null
  // 고친 수는 도구 막대 「적용 전 (n)」 하나가 말한다(UI-TXT-07) — 막대가 없는 표만 상태 줄에 적는다.
  const countsText = [
    counts.cells && !toolbarOn ? `${say('changesButton')} (${countText(counts.cells)})` : '',
    counts.errors ? say('errorCount', counts.errors) : '',
    sendWord,
    status?.toast ?? '',
  ]
    .filter(Boolean)
    .join(' · ')

  const undoOn = !readOnly && (Boolean(status?.counts.undo) || Boolean(sender?.hasPendingEdits()) || (Boolean(props.onUndoApply) && applyUndoLive()))
  const redoOn = !readOnly && Boolean(status?.counts.redo)
  // glide 꼴 표 — 높이는 내용(머리 + 줄 + 끝 줄 + 둘레)과 상한(350) 가운데 작은 쪽(지금 glide 표 높이). glide 는 막대가 자리를 차지하지
  // 않지만 브라우저 가로 막대는 자리를 차지하므로, 가로로 넘친 표는 막대 두께만큼 더해 마지막 줄을 덮지 않는다(상한 안에서).
  const localHeight = glideLook ? (fixedH ?? Math.min(pageHeadOn ? Number.POSITIVE_INFINITY : (fitCap ?? local?.maxHeight ?? LOCAL_MAX_H), sizerH + 2 + hbar)) : null
  const localColumns = useMemo(() => {
    if (!localBarOn) return []
    const out: { c: number; label: string; hidden: boolean }[] = []
    const fixed = new Set(props.hiddenCols ?? [])
    for (let c = 0; c < cols; c += 1) {
      if (fixed.has(c)) continue
      const name = c < store.keyCount ? (store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? '') : (store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount))
      out.push({ c, label: name, hidden: ownHidden.includes(c) })
    }
    return out
  }, [localBarOn, cols, store, props.hiddenCols, ownHidden])
  // 판에서 잠글 첫 고정 칸(grid-23) — spec.pinned 앞 칸 가운데 첫 칸이되, 고칠 수 있는 등급에서 앞에 붙는 「선택」 체크 칸(bool 고름 칸)은
  // 줄을 읽는 기준이 아니라 건너뛴다(비가동 일정 설비명 · 기존 보유대수 공정이 잠김). 고정 칸이 없으면 잠글 칸 없음.
  const localLocked = useMemo(() => {
    const lead = localColumns.find((column) => column.c < pinnedTo && !(column.c >= store.keyCount && store.fmtOf(column.c - store.keyCount).kind === 'bool'))
    return lead ? lead.c : null
  }, [localColumns, pinnedTo, store])
  const localCsv = local?.csv ?? (barOn && props.bar?.csv ? (shown: readonly number[]) => gridCsv(store, shown) : null)
  const barFull = localOn ? Boolean(local?.fullscreen) : barOn && Boolean(props.bar?.fullscreen)
  const localBar = localBarOn ? (
    <LocalBar
      name={local?.name ?? props.bar?.name ?? store.shell.table}
      layer={barOn ? BAR_LAYER : undefined}
      dynamic={dynamic}
      marked={marked.size}
      bandOn={Boolean(local?.band)}
      onAdd={() => appendRow(false)}
      onRemove={() => {
        removeMarked()
        focusInput()
      }}
      columns={localColumns}
      lockedCol={localLocked}
      onColumns={(next) => setOwnHidden(next.filter((c) => !(props.hiddenCols ?? []).includes(c)))}
      index={indexOn}
      onIndex={setIndexOn}
      onCsv={
        localCsv
          ? () => {
              const shown: number[] = []
              for (let c = 0; c < cols; c += 1) if (!hidden?.has(c)) shown.push(c)
              saveCsvText(localCsv(shown))
            }
          : null
      }
      query={query}
      findCount={needle ? found.length : null}
      findInput={findInput}
      onQuery={onQuery}
      onFindKey={(event) => {
        if (event.key === 'Escape') {
          // 찾기만 닫는다 — 기본 동작을 막아 팝업(대화 상자 cancel)으로 번지지 않는다.
          event.preventDefault()
          event.stopPropagation()
          clearFind()
          setSearching(false)
          focusInput()
        } else if (event.key === 'Enter') {
          event.preventDefault()
          findStep(event.shiftKey ? -1 : 1)
        }
      }}
      onFindStep={(dir) => findStep(dir)}
      onFindClose={() => {
        clearFind()
        setSearching(false)
        focusInput()
      }}
      searching={searching}
      onSearch={() => (searching ? (clearFind(), setSearching(false)) : setSearching(true))}
      full={full}
      onFull={barFull ? () => setFull((on) => !on) : null}
    />
  ) : null
  const rootClass = `cg-root${readOnly ? ' is-readonly' : ''}${props.editorLook ? ` is-editor-look is-editor-${props.editorLook}` : ''}${localOn ? ' is-editor-look is-local capa-table' : ''}${localOn && local?.status ? ' has-status' : ''}${barOn ? ' capa-table' : ''}${glideLook && focused ? ' is-focused' : ''}`
  const body = (
    <div className={rootClass} data-testid={localOn ? 'cg-local' : undefined}>
      {localBar}
      {toolbarOn ? (
        <GridToolbar
          texts={texts}
          title={store.shell.title || label}
          query={query}
          findCount={findCount}
          undoOn={undoOn}
          redoOn={redoOn}
          cells={counts.cells}
          drawerOpen={drawerOpen}
          full={full}
          findInput={findInput}
          onQuery={onQuery}
          onFindKey={(event) => {
            const action = findKeyAction({ ...event, isComposing: event.nativeEvent.isComposing })
            if (!action) return
            event.preventDefault()
            if (action === 'next' || action === 'prev') findStep(action === 'next' ? 1 : -1)
            else if (action === 'focus') focusFind()
            else {
              // 찾기만 지운다 — 기본 동작을 막아 전체 화면(대화 상자 cancel)으로 번지지 않는다.
              clearFind()
              focusInput()
            }
          }}
          onFindStep={(dir, event) => gridCommand(event, () => findStep(dir))}
          onHistory={(name, event) => gridCommand(event, () => history(name))}
          onFit={(event) =>
            gridCommand(event, () => {
              if (editingRef.current) finishEdit(true, false)
              const n = widthBook.fitAll()
              setNote(tbFill(tbText(texts, 'fitDone', '칸 폭 맞춤 — {n}칸'), { n: tbNumber(n) }))
            })
          }
          onChanges={(event) => gridCommand(event, () => setDrawerOpen((open) => !open))}
          onFull={toggleFull}
          showOut={outOn ? showOut : null}
          onShowOut={(event) => gridCommand(event, () => setShowOut((on) => !on))}
        />
      ) : null}
      <div ref={frameRef} className={drawer ? 'cg-frame has-drawer' : 'cg-frame'}>
        <div
          ref={scroller}
          className={pageHeadOn ? 'cg-scroll capa-pagehead-box' : 'cg-scroll'}
          style={{ height: localHeight ?? fitCap ?? props.height ?? 480 }}
          onScroll={onScroll}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
          onDoubleClick={onDoubleClick}
          onContextMenu={onContextMenu}
        >
          <div
            className="cg-sizer"
            role="grid"
            aria-label={label}
            aria-rowcount={rows + 1}
            aria-colcount={cols}
            aria-readonly={readOnly}
            aria-multiselectable
            style={{ width: total, height: sizerH }}
          >
            {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role */}
            <div role="row" aria-rowindex={1} className={pageHeadOn ? 'cg-head capa-pagehead-row' : 'cg-head'} style={{ height: headH, width: total, '--cg-head-h': `${headH}px` } as CSSProperties} onPointerOver={onHeadOver} onPointerOut={onHeadOut}>
              {heads}
            </div>
            {rowElements}
            {skeleton.length ? (
              <div className="cg-skeleton" aria-hidden="true" data-testid="cg-skeleton">
                {skeleton.map((group) => (
                  <div key={group.c} className="cg-skeleton-row cg-skeleton-head" style={{ top: 0, height: headH, left: group.left, width: group.names.length * skeletonCellW }}>
                    {skeletonCells(group.names)}
                  </div>
                ))}
                {skeletonRows}
              </div>
            ) : null}
            {appendOn ? (
              // 끝 줄 — 누르면 줄을 더하고 그 줄 첫 칸 편집기가 열린다(지금 glide trailingRowOptions — 머리 바탕 칠 · 올리면 「+」).
              <div className={trimLast ? 'cg-row cg-append is-last' : 'cg-row cg-append'} style={{ top: headH + rows * rowH, height: trimLast ? rowH - 1 : rowH, width: total }} data-testid="cg-append" aria-hidden="true">
                <div className="cg-marker" style={{ width: markerW }} />
                <div className="cg-cell cg-append-cell" style={{ width: total - markerW }}>
                  {onAppend && appendLeft !== null ? <span className="cg-append-sel" style={{ left: appendLeft - markerW, width: appendWidth }} /> : null}
                  <span className="cg-append-plus">+</span>
                </div>
              </div>
            ) : null}
            {fillerRows.length ? (
              <div className="cg-filler" style={{ top: contentH, height: fillerH, width: total }} aria-hidden="true">
                {fillerRows}
              </div>
            ) : null}
            {previewStyle ? <div className="cg-fill-preview" style={previewStyle} aria-hidden="true" /> : null}
            {showHandle ? <div className="cg-fill-handle" style={handleStyle} aria-hidden="true" data-testid="cg-fill-handle" /> : null}
            <textarea
              ref={input}
              className={editing ? 'cg-input is-editing' : 'cg-input'}
              style={editorStyle}
              // 글 칸 편집기는 왼쪽 맞춤(수 칸 편집기만 오른쪽 · 숫자 글꼴).
              data-align={anchor.c >= store.keyCount && TEXT_KINDS.includes(store.fmtOf(anchor.c - store.keyCount).kind) ? 'left' : undefined}
              aria-label={`${label} — ${activeRowName} · ${activeName}`}
              aria-activedescendant={`${gridId}-r${anchor.r}-c${anchor.c}`}
              aria-readonly={readOnly}
              autoComplete="off"
              autoCorrect="off"
              spellCheck={false}
              rows={1}
              onKeyDown={onKeyDown}
              onInput={onInput}
              onCompositionStart={onCompositionStart}
              onCompositionEnd={onCompositionEnd}
              onCopy={onCopy}
              onCut={onCut}
              onPaste={onPaste}
              onBlur={() => {
                setFocused(false)
                onBlur()
              }}
              onFocus={() => {
                setFocused(true)
                if (glideLook && !editingRef.current) idle()
              }}
            />
          </div>
        </div>
        {/* 보이는 줄이 없으면 표 아래 점선 상자 한 줄(지금 그리드 eg-empty — 표가 있고 보기 줄이 0 일 때만, 글은 서버 texts.empty). */}
        {rows === 0 ? (
          // 상태 그릇의 빈 상태 — 지금 빈 표 상자 꼴 그대로(높이 · 자리는 grid.css .cg-empty).
          <StateBox state="empty" className="cg-empty">
            {tbText(texts, 'empty', '')}
          </StateBox>
        ) : null}
        {drawer ? (
          <ChangesDrawer
            texts={texts}
            store={store}
            entries={drawer.entries}
            total={drawer.total}
            cards={store.cards()}
            filter={drawerCell}
            onClearFilter={() => setDrawerCell(null)}
            rowLabel={rowLabel}
            onGo={goChange}
            onRevert={revertChange}
            onClose={() => {
              setDrawerOpen(false)
              setDrawerCell(null)
              focusInput()
            }}
          />
        ) : null}
        {help ? (
          <div id={tipId} role="tooltip" className="cg-tip" hidden={!tip} style={tip ?? undefined}>
            {help}
          </div>
        ) : null}
      </div>
      {pickMenu}
      {cellMenu ? (
        <ContextMenu
          label={tbText(texts, 'cellMenu', '칸 메뉴')}
          at={cellMenu}
          dataKey="cg-cell-menu"
          items={[{ key: 'cg-cell-changes', label: tbText(texts, 'cellChanges', '이 칸 바뀐 것'), onPick: () => pickCellChanges(cellMenu.cell) }]}
          onClose={() => {
            setCellMenu(null)
            // 메뉴가 닫히면 초점은 연 칸(표 입력 칸)으로.
            focusInput()
          }}
          // 바깥 누름은 pointerdown 으로 듣는다(L17 X1) — 칸 pointerdown 이 preventDefault 라 브라우저가 mousedown 을 내지 않아 표 안 다른 칸을
          // 눌러도 메뉴가 남았다. 닫기만 하고 초점은 누른 곳 그대로(표 안 칸이면 그 칸 누름이 표 입력 칸으로 가져간다).
          onOutside={() => setCellMenu(null)}
        />
      ) : null}
      <div ref={statusRef} className="cg-status" aria-live="polite" hidden={glideLook && !local?.status}>
        {/* 지금 그리드 상태 줄 차례 — 고른 칸 자리(표 › 분류 · 월) · 알림 · 요약 · 편집 범위(좁으면 범위 글이 먼저 준다). */}
        <span className="cg-status-where" title={where}>
          {where}
        </span>
        <span className="cg-status-note">{activeBad ? `${activeBad.text} — ${errorText(activeBad.code, anchor.c - store.keyCount)}` : note}</span>
        <span className="cg-status-summary">{summary}</span>
        {outOn && showOut ? (
          // 켠 동안 범위 밖 칸 수 — 색만으로 말하지 않는다(grid-14).
          <span className="cg-status-out" data-testid="cg-status-out">
            {say('outOfRangeCount', store.outOfRangeCount())}
          </span>
        ) : null}
        {props.scope ? (
          <span className="cg-status-scope" title={props.scope}>
            {props.scope}
          </span>
        ) : null}
        <span className="cg-status-counts">{countsText}</span>
      </div>
    </div>
  )
  if (!toolbarOn && !barFull) return body
  return (
    <dialog
      ref={dialog}
      className="cg-dialog"
      aria-label={full ? tbText(texts, 'fullLabel', `${store.shell.title || label} 전체 화면`) : undefined}
      onCancel={(event) => {
        event.preventDefault()
        setFull(false)
      }}
      onClose={() => {
        if (full) setFull(false)
      }}
    >
      {body}
    </dialog>
  )
}

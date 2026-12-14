// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미(st.data_editor 짝)의 표 위 막대 · 머리 편집 표지 · 머리 풍선.
// 지금 st.data_editor 막대 차례 그대로 — 「줄 더하기」(고른 줄이 있으면 그 자리에 「고른 줄 지우기」) · 칸 보이기 · 숨기기 · CSV 내려받기 ·
// 찾기 · 전체 화면(팝업 밖 표만 — 팝업 안 표는 지금 Streamlit 처럼 없다). 막대는 표에 올리거나 표 안에 초점이 있을 때 표 오른쪽 위에 선다(읽기 표
// DataTable 과 같은 막대 꼴 `.capa-table-tools`). 단추 이름은 지금 Streamlit 풍선(공용 풍선 — title 아님)으로 보인다.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type ReactNode, type Ref, type RefObject } from 'react'
import { FIRST_PINNED_LOCKED, PickRow, usePickMenu } from '../../ui/DataTable.tsx'
import { FindBox } from '../../ui/FindBox.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'

export const LOCAL_TEXT = {
  /** 고른 줄 띠(views-04 — 띠를 켠 표): 고른 수 · 풀기. */
  bandCount: '고른 {n}줄',
  bandClear: '선택 해제',
  add: '줄 더하기',
  remove: '고른 줄 지우기',
  columns: '칸 보이기 · 숨기기',
  allColumns: '모두 고르기',
  index: '(index)',
  csv: 'CSV 내려받기',
  search: '찾기',
  full: '전체 화면',
  fullExit: '전체 화면 닫기',
  toolbar: '표 도구',
} as const

/** 머리 편집 표지 — 지금 glide 「editable」 머리 아이콘(Streamlit 번들 headerIcons.editable 의 그림 그대로, 16px · 머리 글색). */
export function EditMark() {
  return (
    <svg className="cg-edit-mark" viewBox="0 96 960 960" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="m800.641 679.743-64.384-64.384 29-29q7.156-6.948 17.642-6.948 10.485 0 17.742 6.948l29 29q6.948 7.464 6.948 17.95 0 10.486-6.948 17.434l-29 29Zm-310.64 246.256v-64.383l210.82-210.821 64.384 64.384-210.821 210.82h-64.383Zm-360-204.872v-50.254h289.743v50.254H130.001Zm0-162.564v-50.255h454.615v50.255H130.001Zm0-162.307v-50.255h454.615v50.255H130.001Z" />
    </svg>
  )
}

/** 막대 단추 — 이름은 공용 풍선(지금 Streamlit 막대 단추 풍선). */
function BarButton({
  ref,
  ...props
}: {
  label: string
  icon: string
  onClick: () => void
  disabled?: boolean
  expanded?: boolean
  dataKey?: string
  onKeyDown?: (event: ReactKeyboardEvent<HTMLButtonElement>) => void
  ref?: Ref<HTMLButtonElement>
  /** 값 표지(눈 단추 — 숨긴 칸 수, grid-21). 0 · 없으면 없음. */
  count?: number
}) {
  const tip = useTip('center')
  return (
    <span className="cg-bar-slot" {...tip.handlers}>
      <button
        ref={ref}
        type="button"
        className="capa-tool"
        aria-label={props.label}
        aria-describedby={tip.open ? tip.id : undefined}
        aria-expanded={props.expanded}
        disabled={props.disabled}
        data-key={props.dataKey}
        onClick={() => {
          tip.hide()
          props.onClick()
        }}
        onKeyDown={props.onKeyDown}
      >
        <Icon name={props.icon} />
        {props.count ? (
          <span className="capa-tool-count" data-testid="capa-tool-count">
            {props.count}
          </span>
        ) : null}
      </button>
      <TipBubble tip={tip} text={props.label} />
    </span>
  )
}

export interface LocalBarProps {
  /** 줄을 더하고 지울 수 있는 표(지금 num_rows="dynamic"). */
  dynamic: boolean
  /** 고른 줄 수 — 있으면 「줄 더하기」 자리에 「고른 줄 지우기」(띠를 켠 표는 띠로 옮겨 막대는 「줄 더하기」 그대로 — views-04). */
  marked: number
  /** 고른 줄 띠를 켠 표(LocalGridOptions band) — 「고른 줄 지우기」 는 띠 한 곳에. */
  bandOn?: boolean
  onAdd: () => void
  onRemove: () => void
  columns: readonly { c: number; label: string; hidden: boolean }[]
  /** 판에서 켜진 채 잠글 첫 고정 칸(전체 칸 번호 — spec.pinned · 분류 칸이 있는 표, grid-23). 없으면 판 그대로. */
  lockedCol?: number | null | undefined
  onColumns: (hidden: readonly number[]) => void
  /** 색인 칸을 보이나(칸 판 「(index)」 — 지금 st.data_editor hide_index=True 도 판에 있음). 없으면 판에 줄이 없다. */
  index?: boolean
  onIndex?: (on: boolean) => void
  onCsv: (() => void) | null
  query: string
  /** 맞은 칸 수 — 찾을 글이 없으면 null(찾기 상자 안내 글). */
  findCount: number | null
  findInput: RefObject<HTMLInputElement | null>
  onQuery: (text: string) => void
  onFindKey: (event: ReactKeyboardEvent<HTMLInputElement>) => void
  onFindStep: (dir: number) => void
  onFindClose: () => void
  /** 찾기 칸이 열렸나(Ctrl+F · 찾기 단추). */
  searching: boolean
  onSearch: () => void
  name: string
  /** 전체 화면(팝업 밖 표만 — 지금 st.data_editor 막대 끝 단추). 없으면 단추 없음. */
  onFull?: (() => void) | null
  full?: boolean
  /** 막대 쌓임(z-index) — 서버 편집본 표 막대(EditGrid bar)가 로컬 편집 표 막대와 같은 층에 서게. 없으면 CSS 그대로. */
  layer?: number | undefined
}

/** 표 위 막대 — 지금 stElementToolbar 차례. */
export function LocalBar(props: LocalBarProps) {
  const { findInput, query, findCount, onQuery, onFindKey, onFindStep, onFindClose, searching } = props
  const [picking, setPicking] = useState(false)
  const pickBox = useRef<HTMLSpanElement>(null)
  // 칸 판 자리 — 판 꼴(.capa-table-pick-menu)은 창에 고정이라 공용 읽기 표와 같은 자리 셈(단추 오른쪽 끝 · 아래, 자리가 없으면 위)을
  // 받는다(주지 않으면 창 왼쪽 위 — 팝업 밖). 열면 초점이 판 자체에 선다(지금 st.data_editor 칸 판 — st.dataframe 칸 판 · 공용 읽기 표와 같은 걸음).
  const { pickToggle, pickMenu } = usePickMenu(picking, true)
  const closePick = useMemo(() => () => setPicking(false), [])
  // 판 끝 Tab 은 돌고(cycle — 끝 칸 Tab 은 첫 칸, 첫 칸 Shift+Tab 은 끝 칸), 판은 늘 하나만 연다(공용 팝오버 손잡이 — 읽기 표 칸 판과 같음).
  usePopoverDismiss(picking, closePick, pickBox, pickToggle, 'cycle')
  // 판 밖 누름이면 닫는다(지금 Streamlit 판과 같다). 표 칸 누름은 pointerdown 을 막아(EditGrid onPointerDown) 브라우저가 mousedown 을
  // 내지 않아 공용 손잡이의 바깥 누름(mousedown)이 듣지 못한다 — 그 누름을 pointerdown 으로 듣는다.
  useEffect(() => {
    if (!picking) return
    const onDown = (event: PointerEvent) => {
      if (pickBox.current && event.target instanceof Node && !pickBox.current.contains(event.target)) setPicking(false)
    }
    document.addEventListener('pointerdown', onDown, true)
    return () => document.removeEventListener('pointerdown', onDown, true)
  }, [picking])
  const pickEscape = (event: ReactKeyboardEvent) => {
    if (event.key !== 'Escape') return
    // 판만 닫는다 — 팝업(대화 상자 cancel)으로 번지지 않는다.
    event.preventDefault()
    event.stopPropagation()
    setPicking(false)
    pickToggle.current?.focus()
  }
  const hiddenNow = props.columns.filter((column) => column.hidden).map((column) => column.c)
  const indexRow = props.onIndex !== undefined
  // 「모두 고르기」 — 색인 칸까지 모두 보이면 고름, 모두 숨으면 비움, 그 밖은 가로줄(지금 판 — 읽기 표 칸 판과 같은 셈).
  const locked = props.lockedCol ?? null
  const lockable = props.columns.filter((column) => column.c !== locked)
  const allOn = hiddenNow.length === 0 && (!indexRow || Boolean(props.index))
  const noneOn = hiddenNow.length === lockable.length && (!indexRow || !props.index)
  const open = searching || picking
  let first: ReactNode = null
  if (props.dynamic) {
    first = props.marked && !props.bandOn ? (
      <BarButton label={LOCAL_TEXT.remove} icon="delete" onClick={props.onRemove} dataKey={`${props.name}_remove`} />
    ) : (
      <BarButton label={LOCAL_TEXT.add} icon="add" onClick={props.onAdd} dataKey={`${props.name}_add`} />
    )
  }
  return (
    <>
    {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role */}
    <div className="capa-table-tools cg-local-bar" role="toolbar" aria-label={LOCAL_TEXT.toolbar} data-open={open || undefined} data-testid="cg-local-bar" style={props.layer ? { zIndex: props.layer } : undefined}>
      {first}
      {props.columns.length ? (
        <span className="capa-table-pick" ref={pickBox}>
          <BarButton
            label={LOCAL_TEXT.columns}
            icon="visibility"
            count={hiddenNow.length}
            expanded={picking}
            dataKey={`${props.name}_columns`}
            onClick={() => setPicking((on) => !on)}
            onKeyDown={pickEscape}
            ref={pickToggle}
          />
          {picking ? (
            // 판 자체는 열 때 초점이 서는 자리(tabIndex -1 — 지금 st.data_editor 칸 판)라 그 Esc 도 판만 닫는다(칸 줄 Esc 는 줄이 받음).
            // oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
            <fieldset
              ref={pickMenu}
              className="capa-table-pick-menu"
              tabIndex={-1}
              aria-label={LOCAL_TEXT.columns}
              data-key={`${props.name}_columns_menu`}
              onKeyDown={(event) => event.target === event.currentTarget && pickEscape(event)}
            >
              {/* 판 줄은 공용 읽기 표 칸 판과 같은 줄(지금 판 체크 상자 — 고르면 주 색 바탕 흰 표지, 일부만 고른 「모두 고르기」 는 가로줄). */}
              <div className="capa-table-pick-list">
                <PickRow
                  label={LOCAL_TEXT.allColumns}
                  checked={allOn}
                  mixed={!allOn && !noneOn}
                  onChange={(checked) => {
                    // 첫 고정 칸은 「모두 고르기」 를 꺼도 남는다(grid-23).
                    props.onColumns(checked ? [] : lockable.map((column) => column.c))
                    props.onIndex?.(checked)
                  }}
                  onKeyDown={pickEscape}
                />
                <hr className="capa-table-pick-rule" />
                {indexRow ? <PickRow label={LOCAL_TEXT.index} checked={Boolean(props.index)} onChange={(checked) => props.onIndex?.(checked)} onKeyDown={pickEscape} /> : null}
                {props.columns.map((column) => (
                  <PickRow
                    key={column.c}
                    label={column.label}
                    checked={!column.hidden}
                    locked={column.c === locked ? FIRST_PINNED_LOCKED : undefined}
                    onChange={(checked) => props.onColumns(checked ? hiddenNow.filter((c) => c !== column.c) : [...hiddenNow, column.c])}
                    onKeyDown={pickEscape}
                  />
                ))}
              </div>
            </fieldset>
          ) : null}
        </span>
      ) : null}
      {props.onCsv ? <BarButton label={LOCAL_TEXT.csv} icon="download" onClick={props.onCsv} dataKey={`${props.name}_csv`} /> : null}
      <BarButton label={LOCAL_TEXT.search} icon="search" onClick={props.onSearch} dataKey={`${props.name}_search`} />
      {props.onFull ? (
        <BarButton
          label={props.full ? LOCAL_TEXT.fullExit : LOCAL_TEXT.full}
          icon={props.full ? 'fullscreen_exit' : 'fullscreen'}
          onClick={props.onFull}
          dataKey={`${props.name}_full`}
        />
      ) : null}
    </div>
    {/* 찾기 상자 — 지금 glide 찾기처럼 표 오른쪽 위에 뜬다(막대 밖 · 읽기 표와 같은 FindBox). */}
    {searching ? (
      <FindBox
        query={query}
        count={findCount}
        inputRef={findInput}
        dataKey={`${props.name}_find`}
        onQuery={onQuery}
        onStep={onFindStep}
        onClose={onFindClose}
        onKeyDown={onFindKey}
      />
    ) : null}
    </>
  )
}

/** 머리 칸 풍선 — 지금 column_config help(Streamlit 풍선). 머리 칸에 올리면 공용 풍선 지연 뒤 칸 위에 선다. */
export function useHeadTip() {
  return useTip('start')
}

/** CSV 글을 파일로 내려받는다(지금 st.data_editor 막대 — 이름은 「YYYY-MM-DDTHH-MM_export.csv」, UTC). */
export function saveCsvText(text: string, now: Date = new Date()): string {
  const name = `${now.toISOString().slice(0, 16).replace(':', '-')}_export.csv`
  if (typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') return name
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8;' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  return name
}

/** 로컬 편집 표 머리 칸 — 편집 표지(고칠 수 있는 칸) · 머리 글 · 정렬 표지 · 풍선(help 가 있으면). */
export function LocalHeadCell(props: {
  c: number
  label: string
  help: string | null
  editable: boolean
  sorted: 'asc' | 'desc' | null
  className: string
  style: { width?: number | undefined; left?: number | undefined }
}) {
  const tip = useHeadTip()
  const help = props.help || null
  return (
    <div
      // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
      role="columnheader"
      aria-colindex={props.c + 1}
      aria-sort={props.sorted ? (props.sorted === 'asc' ? 'ascending' : 'descending') : undefined}
      aria-describedby={help && tip.open ? tip.id : undefined}
      className={props.className}
      style={props.style}
      {...(help ? { onPointerEnter: tip.handlers.onPointerEnter, onPointerLeave: tip.handlers.onPointerLeave } : {})}
    >
      {props.editable ? <EditMark /> : null}
      {/* 정렬 표지는 지금 glide 처럼 머리 글 앞 화살표. */}
      {props.sorted ? <span className="cg-sort">{props.sorted === 'asc' ? '↑' : '↓'}</span> : null}
      <span className="cg-head-label">{props.label}</span>
      {help ? <TipBubble tip={tip} text={help} markdown /> : null}
    </div>
  )
}

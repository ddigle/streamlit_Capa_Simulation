// Purpose: 공용 표 도구 막대(규격 K2 · K3) — 닫힌 단추 목록 한 차례: 줄 더하기 ↔ 고른 줄 지우기 → 칸 보이기 · 숨기기 → CSV → 찾기 → 전체 화면. 켬/끔은 부르는 쪽이 할 일을 주느냐로 정하고, 단추는 그림 + 이름 풍선이다.
// 읽기 표(ui/DataTable) · Space 층 표 · 로컬 편집 표(grid/view/LocalBar)가 함께 쓴다 — 화면이 제 막대를 짓지 않는다. 늘 선 편집 표 막대(찾기 칸 ·
// 되돌리기 · 칸 폭 · 적용 전 · 단축키)는 grid/view/GridToolbar 하나다. look 은 옮기는 동안만 쓰는 옛 겉 이름(표에 올리면 오른쪽 위에 뜨는 막대).
import { useState, type Ref } from 'react'
import { Button } from './Button.tsx'
import { ColumnPicker, type ColumnChoice } from './ColumnPicker.tsx'
import './tableTools.css'

/** 막대 단추 이름 — 어느 표에서나 같은 글(지금 Streamlit 막대 단추 풍선). */
export const TOOL_TEXT = {
  add: '줄 더하기',
  remove: '고른 줄 지우기',
  csv: 'CSV 내려받기',
  search: '찾기',
  full: '전체 화면',
  fullExit: '전체 화면 닫기',
  toolbar: '표 도구',
} as const

/** 겉 — kit: 작업 줄 오른쪽 끝에 선 그림 단추 묶음, tool: 읽기 표에 올리면 뜨는 막대(옛 겉), bar: 편집 표에 올리면 뜨는 막대(옛 겉). */
export type TableToolsLook = 'kit' | 'tool' | 'bar'

export type TableToolsProps = {
  look?: TableToolsLook | undefined
  /** 이름(data-key) 앞머리 — 단추마다 `<앞머리>_csv` 꼴. */
  name?: string | undefined
  /** 표에서 벗어나도 막대를 남기나(찾기 · 전체 화면이 열린 동안 — 칸 판은 막대가 안다). */
  open?: boolean | undefined
  /** 줄을 더하고 지우는 표 — 고른 줄이 있으면 「줄 더하기」 자리에 「고른 줄 지우기」. */
  rows?: { marked: boolean; onAdd: () => void; onRemove: () => void } | null | undefined
  columns?: ColumnChoice | null | undefined
  onCsv?: (() => void) | null | undefined
  onFind?: (() => void) | null | undefined
  full?: { on: boolean; onToggle: () => void; buttonRef?: Ref<HTMLButtonElement> | undefined } | null | undefined
  /** 막대 쌓임(z-index) — 서버 편집본 표 막대가 로컬 편집 표 막대와 같은 층에 서게(bar 만). */
  layer?: number | undefined
}

export function TableTools(props: TableToolsProps) {
  const { look = 'kit', name, rows, columns, onCsv, onFind, full } = props
  const [picking, setPicking] = useState(false)
  // 칸 판을 연 채 칸 단추가 걷히면(표가 비었다) 막대가 열린 채 남지 않게 — 단추가 돌아오면 닫힌 채 다시 선다.
  if (picking && !columns) setPicking(false)
  const key = (part: string) => (name ? `${name}_${part}` : undefined)
  const tool = (text: string, icon: string, onClick: () => void, part: string | undefined, buttonRef?: Ref<HTMLButtonElement>) =>
    look === 'kit' ? (
      <Button label={text} icon={icon} iconOnly kind="tertiary" name={part} onClick={onClick} buttonRef={buttonRef} />
    ) : (
      <Button look={look} label={text} icon={icon} iconOnly name={part} onClick={onClick} buttonRef={buttonRef} />
    )
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 도구 막대(그림 단추 묶음 — ARIA 도구 막대 꼴)
    <div
      className={look === 'kit' ? 'kit-tools' : look === 'bar' ? 'capa-table-tools cg-local-bar' : 'capa-table-tools'}
      role="toolbar"
      aria-label={TOOL_TEXT.toolbar}
      data-open={props.open || picking || undefined}
      data-testid={look === 'bar' ? 'cg-local-bar' : undefined}
      style={props.layer ? { zIndex: props.layer } : undefined}
    >
      {rows ? (rows.marked ? tool(TOOL_TEXT.remove, 'delete', rows.onRemove, key('remove')) : tool(TOOL_TEXT.add, 'add', rows.onAdd, key('add'))) : null}
      {columns ? <ColumnPicker look={look} name={key('columns')} {...columns} onOpenChange={setPicking} /> : null}
      {onCsv ? tool(TOOL_TEXT.csv, 'download', onCsv, key('csv')) : null}
      {onFind ? tool(TOOL_TEXT.search, 'search', onFind, key('search')) : null}
      {full ? tool(full.on ? TOOL_TEXT.fullExit : TOOL_TEXT.full, full.on ? 'fullscreen_exit' : 'fullscreen', full.onToggle, key('full'), full.buttonRef) : null}
    </div>
  )
}

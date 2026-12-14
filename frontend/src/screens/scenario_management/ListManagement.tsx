// Purpose: 목록 관리 두 칸 — 왼쪽 시나리오 표, 칸막이(끌어 폭 바꾸기 · 접기 · 폭 기억), 오른쪽 칸 고르기 다섯(상세 · 점검 · 저장 전 변경 · 공식 이력 · 보관함 — 「저장 전 변경」 은 실무자부터)과 그 본문.
// 오른쪽 칸 · 칸막이 폭은 화면 값 칸 ·
// 브라우저 저장소(이 판의 키 — 지금 앱 키의 꼴은 읽지 않는다)다.
import { useLayoutEffect, useRef, useState } from 'react'
import type { ListDraft, ListView, ListBlock, RevisionsBlock, ScenarioView } from '../../api/scenarioMgmt.ts'
import type { Cell } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Caption, Segmented } from '../../ui/stlike/stlike.tsx'
import { block, SCREEN } from './common.ts'
import { ListGrid, moveBefore } from './ListGrid.tsx'
import { ArchivePanel, ChangesPanel, HistoryPanel } from './SidePanels.tsx'
import { CheckPanel } from './CheckPanel.tsx'
import { DetailPanel } from './DetailPanel.tsx'

const SIDE_DETAIL = '상세'
const SIDE_CHECK = '점검'
const SIDE_CHANGES = '저장 전 변경'
const SIDE_HISTORY = '공식 이력'
const SIDE_ARCHIVE = '보관함'
const SPLIT_KEY = 'capa-scenario-list-side-react-v1'
const KEYS_HELP =
  '이름 칸: 연 줄이면 한 번 눌러 고칩니다(처음 누르면 엽니다) · Enter · F2 어느 줄이든 고치기 · Enter 확정 · Esc 취소 · Tab ↑ ↓ 옆·위아래 칸 · Space 열기 · 손잡이를 끌어 옮기기 · Alt+↑ ↓ 줄 옮기기 · 순서 칸에 자리 번호'
const KEYS_HELP_READONLY = '줄을 누르면 엽니다 · ← → ↑ ↓ 칸 옮기기 · Space · Enter 열기'

/** 왼쪽 몫 하한 — 오른쪽 칸 상한 몫(--capa-split-right-max — 틀 shell.css 에 지금 0.75, 테마 층 iX 0.5 · 보드 MA-NUM ③ 가)을 그 틀에서
 *  읽어 1 − 상한 몫(0.25 아래로는 가지 않음). */
export function leftFloor(node: Element | null): number {
  if (!node || typeof getComputedStyle !== 'function') return 0.25
  const value = Number.parseFloat(getComputedStyle(node).getPropertyValue('--capa-split-right-max'))
  return value > 0 && value <= 0.75 ? 1 - value : 0.25
}

/** 오른쪽 칸 상한 폭(px) — 틀 이름 --capa-split-right-cap(틀 shell.css 에 창 폭 — 상한 없음, 테마 층 iX 760px · 보드 MA-NUM ③ 가). px 가 아니면 없음. */
export function rightCapPx(node: Element | null): number | null {
  if (!node || typeof getComputedStyle !== 'function') return null
  const found = /^(\d+(?:\.\d+)?)px$/.exec(getComputedStyle(node).getPropertyValue('--capa-split-right-cap').trim())
  return found ? Number(found[1]) : null
}

/** 지금 폭의 틀에서 왼쪽 몫 하한 — 몫 하한(leftFloor)과 오른쪽 칸이 상한 폭을 넘지 않는 몫 가운데 큰 값(0.75 까지). 오른쪽 칸 =
 *  칸 폭 × (1 − 몫) − 12(왼쪽 칸은 몫 − 12px, 칸막이 24) — scenario.css .smg-left 의 max() 와 같은 셈. */
export function leftFloorAt(node: HTMLElement | null): number {
  const floor = leftFloor(node)
  const cap = rightCapPx(node)
  if (!node || cap === null) return floor
  const style = getComputedStyle(node)
  const width = node.clientWidth - (Number.parseFloat(style.paddingLeft) || 0) - (Number.parseFloat(style.paddingRight) || 0)
  if (!(width > 0)) return floor
  return Math.min(0.75, Math.max(floor, 1 - (cap + 12) / width))
}

function readShare(): number {
  try {
    const value = Number(window.localStorage.getItem(SPLIT_KEY))
    return value >= 0.25 && value <= 0.75 ? value : 0.6
  } catch {
    return 0.6
  }
}

export function rowsOf(table: { columns: { name: string }[]; rows: Cell[][] } | undefined): Record<string, Cell | undefined>[] {
  if (!table) return []
  return table.rows.map((row) => Object.fromEntries(table.columns.map((column, index) => [column.name, row[index]])))
}

export function ListManagement(props: {
  view: ScenarioView
  listed: ListView | undefined
  draft: ListDraft
  setDraft: (draft: ListDraft) => void
  refresh: () => void
}) {
  const { view, listed, draft, setDraft } = props
  const [side, setSide] = useScreenValue<string>(SCREEN, 'side', SIDE_DETAIL)
  const [collapsed, setCollapsed] = useScreenValue(SCREEN, 'side_collapsed', false)
  const [share, setShareState] = useState(readShare)
  const shareRef = useRef(share)
  const setShare = (value: number) => {
    shareRef.current = value
    setShareState(value)
  }
  const frame = useRef<HTMLDivElement>(null)
  const [floor, setFloor] = useState(0.25)
  useLayoutEffect(() => setFloor(leftFloor(frame.current)), [])
  const leftShare = Math.max(floor, share)
  const blocks = listed?.blocks ?? view.blocks
  const list = block<ListBlock>(blocks, 'list')
  const revisions = block<RevisionsBlock>(blocks, 'revisions')
  const sides = view.ui.sides
  const current = sides.includes(side) ? side : SIDE_DETAIL
  const canEdit = view.ui.can.list_edit
  const opened = draft.opened ?? list?.open ?? null
  const officialLock = listed?.official_lock ?? view.official_lock ?? null

  const rename = (kind: 'scenarios' | 'revisions', id: string, text: string, shown: string) => {
    const held = draft[kind][id]
    const seen = held ? held.seen : (kind === 'scenarios' ? list?.marks[list.ids.indexOf(id)]?.saved : revisions?.marks[revisions.ids.indexOf(id)]?.saved) ?? shown
    const next = { ...draft[kind] }
    if (text.trim() === seen.trim()) delete next[id]
    else next[id] = { seen, text: text.trim() }
    setDraft({ ...draft, [kind]: next })
  }
  const move = (id: string, before: string | null) => {
    if (!list) return
    const order = moveBefore(list.ids, id, before)
    setDraft({ ...draft, order, order_base: draft.order_base ?? list.ids })
  }

  const startDrag = (event: React.PointerEvent<HTMLButtonElement>) => {
    const box = frame.current?.getBoundingClientRect()
    if (!box) return
    event.currentTarget.setPointerCapture(event.pointerId)
    const onMove = (moveEvent: PointerEvent) => {
      const next = Math.min(0.75, Math.max(leftFloorAt(frame.current), (moveEvent.clientX - box.left) / box.width))
      setShare(next)
    }
    const onUp = () => {
      window.removeEventListener('pointermove', onMove)
      window.removeEventListener('pointerup', onUp)
      try {
        window.localStorage.setItem(SPLIT_KEY, String(shareRef.current))
      } catch {
        // 막힌 저장소 — 이 문서 동안만 남는다.
      }
    }
    window.addEventListener('pointermove', onMove)
    window.addEventListener('pointerup', onUp)
  }

  return (
    <div
      className="smg-split"
      ref={frame}
      data-key="scenario_list_frame"
      data-collapsed={collapsed || undefined}
      style={{ ['--smg-left' as string]: `${(leftShare * 100).toFixed(2)}%` }}
    >
      <div className="smg-left" data-key="scenario_list_left">
        {list && list.ids.length ? (
          <ListGrid
            label="시나리오 목록"
            name="scenario_list_table"
            columns={[
              { key: 'place', head: '순서', width: '64px', align: 'right' },
              { key: 'name', head: '시나리오명', editable: true, tip: true },
              { key: 'latest', head: '최신', width: '56px' },
              { key: 'official', head: '공식버전', width: '116px', tip: true },
              { key: 'updated', head: '최근 수정', width: '120px' },
            ]}
            rows={rowsOf(list)}
            ids={list.ids}
            marks={list.marks}
            selected={opened}
            readonly={!canEdit}
            movable
            tools
            keysHelp={canEdit ? KEYS_HELP : KEYS_HELP_READONLY}
            onSelect={(id) => setDraft({ ...draft, opened: id, picked: null })}
            onRename={(id, text, shown) => rename('scenarios', id, text, shown)}
            onMove={move}
          />
        ) : (
          <Caption>{view.ui.texts.list_empty}</Caption>
        )}
      </div>
      <div className="smg-splitter">
        <button
          type="button"
          className="smg-splitter-grip"
          aria-label="칸막이 — 끌거나 ← → 로 폭 바꾸기"
          onPointerDown={startDrag}
          onKeyDown={(event) => {
            // 그려진 몫(상한 폭 하한까지) 에서 한 걸음 — 보이지 않는 걸음이 없게.
            const low = leftFloorAt(frame.current)
            const at = Math.max(low, leftShare)
            if (event.key === 'ArrowLeft') setShare(Math.max(low, at - 0.02))
            if (event.key === 'ArrowRight') setShare(Math.min(0.75, at + 0.02))
          }}
        />
        <button
          type="button"
          className="smg-collapse"
          aria-label={collapsed ? '오른쪽 칸 펴기' : '오른쪽 칸 접기'}
          onClick={() => setCollapsed(!collapsed)}
        >
          <Icon name={collapsed ? 'chevron_left' : 'chevron_right'} />
        </button>
      </div>
      <div className="smg-right" data-key="scenario_list_right" hidden={collapsed}>
        <Segmented label="오른쪽 칸" labelHidden options={sides} value={current} onChange={setSide} name="scenario_list_side_v1" compact />
        <div className="smg-side-body" data-key="scenario_list_side_body">
          {current === SIDE_DETAIL ? (
            <DetailPanel
              view={view}
              revisions={revisions}
              draft={draft}
              setDraft={setDraft}
              canEdit={canEdit}
              officialLock={officialLock}
              onRename={(id, text, shown) => rename('revisions', id, text, shown)}
              refresh={props.refresh}
            />
          ) : current === SIDE_CHECK ? (
            <CheckPanel view={view} revisions={revisions} draft={draft} setDraft={setDraft} />
          ) : current === SIDE_CHANGES ? (
            <ChangesPanel view={view} changes={listed?.changes ?? view.changes} draft={draft} setDraft={setDraft} refresh={props.refresh} />
          ) : current === SIDE_HISTORY ? (
            <HistoryPanel />
          ) : current === SIDE_ARCHIVE ? (
            <ArchivePanel view={view} refresh={props.refresh} />
          ) : null}
        </div>
      </div>
    </div>
  )
}

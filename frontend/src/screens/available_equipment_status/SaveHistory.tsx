// Purpose: 오른쪽 「저장 이력」 — 칸 안에는 저장 줄 목록(시각 · 리비전 · 리비전명 · 저장자)과 「공통 대장 저장 이력 n건」 한 줄만, 리비전 표 · 공통 대장 표 · 그때 그대로 세 표는 ⤢ 전체 화면에서(보드 답 D3-Q7 가 · UI-LAY-09 옆 칸 안에 표 전체를 두지 않음).
// 줄을 누르면 그 리비전으로 전체 화면을 연다(⤢ 는 지금 고른 리비전). 「공통 대장 저장 이력 n건」 줄은 전체 화면의 그 구획을 펼쳐 보인다. 전체 화면 안은 지금
// _render_history 차례 그대로 — 리비전 표 → 「공통 대장 저장 이력」 펼침 → 「조회 리비전」(리비전 번호 · 이름만) → 「조회 조건」 펼침(공정소분류 · 동 ·
// 층 · 설비명 · 비가동유형 · 비가동 일정 기간) → 그때 그대로 세 표(펼침).
// 조회 조건 · 조회 리비전은 보기 조건이라 화면 값 칸에 둔다(다른 탭에 갔다 와도 남음 — 지금 persist_state="session").
import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import type { TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { blockPointer, DataTable, ToolButton } from '../../ui/DataTable.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Expander, Help, Notice, Select } from '../../ui/stlike/stlike.tsx'
import { send, SCREEN } from './api.ts'
import { MultiSelect } from './controls.tsx'

type HistoryPayload = {
  blocks: Record<string, TableBlock>
  empty: { text: string; help: string } | null
  scenario: string | null
  caption?: string | null
  captionHelp?: string
  commonLabel?: string | null
  choices: [string, string][]
  /** 표 도구 막대 CSV 를 세우나(서버 화면 등급 — 설비 화면 내려받기, 관리자부터). */
  export?: boolean
}

type SnapshotPayload = {
  empty: string | null
  error?: string | null
  options: Record<string, string[]>
  period?: { start: string; end: string; default: [string, string]; limits?: [string, string]; today?: string }
  tables: { label: string; table: TableBlock }[]
  export?: boolean
}

const FILTERS: [string, string][] = [
  ['process', '공정소분류'],
  ['building', '동'],
  ['floor', '층'],
  ['id', '설비명'],
  ['downtime_type', '비가동유형'],
]
const HISTORY_PATH = '/equipment/revisions'
const REVISIONS = `${SCREEN}/history.revisions`
const COMMONS = `${SCREEN}/history.commons`

type Picks = Record<string, string[]>

/** 전체 화면 단추 · 창 이름(공용 표 막대 「전체 화면」 과 같은 글). */
const FULL_LABEL = '전체 화면'
// 저장 줄 목록에 싣는 리비전 표 칸(서버 history.revisions 칸 이름) — 시각 · 리비전 · 리비전명 · 저장자.
const LIST_COLUMNS = ['저장시각', '리비전', '리비전명', '저장자'] as const

type SaveLine = { id: string; cells: string[] }

/** 리비전 표 줄 → 저장 줄 목록(고르기 차례 choices 와 같은 차례 — 서버가 같은 차례로 짓는다). */
export function saveLines(table: TableBlock | undefined, choices: [string, string][]): SaveLine[] {
  if (!table) return []
  const at = LIST_COLUMNS.map((name) => table.columns.findIndex((column) => column.name === name || column.label === name))
  return table.rows.flatMap((row, index) => {
    const id = choices[index]?.[0]
    if (!id) return []
    return [{ id, cells: at.map((column) => (column >= 0 ? (row[column]?.text ?? '') : '')) }]
  })
}

export function SaveHistory(props: { draftId: string }) {
  const history = useQuery({
    queryKey: [SCREEN, 'history', props.draftId],
    queryFn: () => send<HistoryPayload>('GET', HISTORY_PATH),
    staleTime: 30_000,
  })
  const [revision, setRevision] = useScreenValue<string>(SCREEN, 'history.revision', '')
  const [picks, setPicks] = useScreenValue<Picks>(SCREEN, 'history.filters', {})
  const [period, setPeriod] = useScreenValue<{ start: string; end: string } | null>(SCREEN, 'history.period', null)
  const [filtersOpen, setFiltersOpen] = useScreenValue(SCREEN, 'history.filtersOpen', false)
  const [commonOpen, setCommonOpen] = useScreenValue(SCREEN, 'history.commonOpen', false)
  // 펼침 둘은 이 칸이 숨거나(다른 탭 · 화면 — <Activity hidden>) 걷히면 접힌다 — 지금 앱은 「저장 이력」 을 다시 그리는 회차에 st.expander
  // 가 새로 서 접힌 채다(고른 조회 조건 값은 세션에 남음). 고른 값 · 리비전 · 기간은 그대로 남긴다.
  useEffect(
    () => () => {
      setFiltersOpen(false)
      setCommonOpen(false)
    },
    [setFiltersOpen, setCommonOpen],
  )
  const [closed, setClosed] = useScreenValue<string[]>(SCREEN, 'history.closed', [])
  // 그때 그대로 세 표 전체 화면 — 칸이 숨거나 걷히면 닫힌다(위 펼침과 같은 결).
  const [full, setFull] = useState(false)
  useEffect(() => () => setFull(false), [])
  // 「공통 대장 저장 이력 n건」 줄로 열면 전체 화면의 그 구획을 펼쳐 보인다(열린 뒤 한 번).
  const commonBox = useRef<HTMLDivElement>(null)
  const toCommons = useRef(false)
  useEffect(() => {
    if (!full || !toCommons.current) return
    toCommons.current = false
    commonBox.current?.scrollIntoView?.({ block: 'start' })
  }, [full])
  const data = history.data
  const choices = data?.choices ?? []
  const chosen = choices.some(([id]) => id === revision) ? revision : (choices[0]?.[0] ?? '')
  const params = new URLSearchParams()
  for (const [key] of FILTERS) for (const value of picks[key] ?? []) params.append(key, value)
  if (period) {
    params.set('start', period.start)
    params.set('end', period.end)
  }
  const search = params.toString()
  const snapshotPath = `${HISTORY_PATH}/${encodeURIComponent(chosen)}${search ? `?${search}` : ''}`
  const snapshot = useQuery({
    queryKey: [SCREEN, 'history-snapshot', props.draftId, chosen, search],
    queryFn: () => send<SnapshotPayload>('GET', `${HISTORY_PATH}/${encodeURIComponent(chosen)}`, undefined, search ? `?${search}` : ''),
    // 그때 그대로 세 표는 전체 화면을 연 때만 받는다(칸 안에는 줄 목록뿐).
    enabled: Boolean(chosen) && full,
    placeholderData: (previous) => previous,
    staleTime: 30_000,
  })
  if (!data) return <LoadingLine />
  if (data.empty) {
    return (
      <div className="eqm-side" data-testid="equipment_history">
        <p className="eqm-caption-help">
          <Caption>{data.empty.text}</Caption>
          <Help text={data.empty.help} />
        </p>
      </div>
    )
  }
  const revisions = data.blocks[REVISIONS]
  const commons = data.blocks[COMMONS]
  const lines = saveLines(revisions, choices)
  const shot = snapshot.data
  const range = period ?? (shot?.period ? { start: shot.period.default[0], end: shot.period.default[1] } : null)
  const openAt = (id: string) => {
    setRevision(id)
    setFull(true)
  }
  return (
    <div className="eqm-side" data-testid="equipment_history">
      <div className="eqm-history-head">
        {data.caption ? (
          <p className="eqm-caption-help">
            <Caption>{data.caption}</Caption>
            <Help text={data.captionHelp} />
          </p>
        ) : (
          <span />
        )}
        {chosen ? <ToolButton label={FULL_LABEL} icon="fullscreen" dataKey="equipment_history_full" onClick={() => setFull(true)} /> : null}
      </div>
      {lines.length ? (
        <ul className="eqm-history-lines" data-key="equipment_history_lines" aria-label={data.caption ?? undefined}>
          {lines.map((line) => (
            <li key={line.id}>
              <button type="button" className="eqm-history-line" data-current={line.id === chosen || undefined} onClick={() => openAt(line.id)}>
                {line.cells.map((text, index) => (
                  <span key={LIST_COLUMNS[index]} className={`eqm-history-cell eqm-history-${index}`}>
                    {text}
                  </span>
                ))}
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {commons && data.commonLabel ? (
        <button
          type="button"
          className="eqm-history-line eqm-history-common"
          data-key="equipment_common_history_open"
          onClick={() => {
            setCommonOpen(true)
            toCommons.current = true
            setFull(true)
          }}
        >
          <span className="eqm-history-cell">{data.commonLabel}</span>
        </button>
      ) : null}
      <Dialog
        look="stl"
        size="lg"
        title={`${data.caption ?? ''} · ${FULL_LABEL}`}
        icon="history"
        open={full}
        onClose={() => setFull(false)}
        name="equipment_history_full_dialog"
      >
        <div className="eqm-history-full-body">
          {revisions ? (
            <DataTable screen={SCREEN} name="history.revisions" table={revisions} csv={data.export ? { src: HISTORY_PATH, ptr: blockPointer(REVISIONS) } : null} />
          ) : null}
          {commons && data.commonLabel ? (
            <div ref={commonBox}>
              <Expander label={data.commonLabel} open={commonOpen} onToggle={setCommonOpen} name="equipment_common_history_v1">
                {/* 펼침 첫 표 앞 띄움 — 지금 _render_common_history 의 toolbar_clearance(24px — 도구 막대가 펼침 머리 오른쪽 끝을 덮지 않게). */}
                <div className="capa-table-room" aria-hidden="true" />
                <DataTable screen={SCREEN} name="history.commons" table={commons} csv={data.export ? { src: HISTORY_PATH, ptr: blockPointer(COMMONS) } : null} />
              </Expander>
            </div>
          ) : null}
          <Select label="조회 리비전" options={choices.map(([value, label]) => ({ value, label }))} value={chosen || null} onChange={setRevision} name="equipment_history_revision_id_v4" />
          {shot?.empty ? <Caption>{shot.empty}</Caption> : null}
          {shot && !shot.empty ? (
            <>
              <Expander label="조회 조건" open={filtersOpen} onToggle={setFiltersOpen} name="equipment_history_filters_v1">
                <div className="eqm-filters">
                  {FILTERS.map(([key, label]) => (
                    <MultiSelect
                      key={key}
                      label={label}
                      options={(shot.options[label] ?? []).map((value) => ({ value, label: value }))}
                      value={picks[key] ?? []}
                      onChange={(next) => setPicks({ ...picks, [key]: next })}
                      placeholder="Choose options"
                      testId={`equipment_history_${key}_filter_v3`}
                    />
                  ))}
                  {range ? (
                    <DateRangeField
                      label="비가동 일정 기간"
                      mode="range"
                      start={range.start}
                      end={range.end}
                      min={shot.period?.limits?.[0] ?? range.start}
                      max={shot.period?.limits?.[1] ?? range.end}
                      bounded={false}
                      today={shot.period?.today ?? range.end}
                      name="equipment_history_event_start_v3_date_panel"
                      testId="equipment_history_period"
                      onApply={(next) => {
                        // 지금 date_range_field(clearable 아님) — 「적용」 은 늘 두 날을 싣는다.
                        if (next.start && next.end) setPeriod({ start: next.start, end: next.end })
                      }}
                    />
                  ) : null}
                </div>
              </Expander>
              {shot.error ? <Notice kind="error">{shot.error}</Notice> : null}
              {shot.tables.map(({ label, table }, index) => (
                <Expander
                  key={label}
                  label={label}
                  open={!closed.includes(label)}
                  onToggle={(open) => setClosed(open ? closed.filter((item) => item !== label) : [...closed, label])}
                  name={`equipment_history_view_${index}`}
                >
                  <DataTable
                    screen={SCREEN}
                    name={`history.view.${index}`}
                    table={table}
                    csv={shot.export && !snapshot.isPlaceholderData ? { src: snapshotPath, ptr: `/tables/${index}/table` } : null}
                  />
                </Expander>
              ))}
            </>
          ) : null}
        </div>
      </Dialog>
    </div>
  )
}

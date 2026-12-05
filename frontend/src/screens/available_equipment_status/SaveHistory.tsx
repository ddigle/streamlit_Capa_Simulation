// Purpose: 오른쪽 「저장 이력」 — 지금 _render_history 의 꼴.
// 「<설비 시나리오>」 의 일정 리비전(풍선 — 「공통」 칸 · 공통만 바꾼 저장) →
// 리비전 표 → 「공통 대장 저장 이력 n건」 펼침(공통 리비전 · 저장자 · 메모 · 이 시나리오 일정) → 「조회 리비전」(리비전 번호 ·
// 이름만) → 「조회 조건」 펼침(공정소분류 · 동 · 층 · 설비명 · 비가동유형 · 비가동 일정 기간) → 그때 그대로 세 표(펼침). 조회
// 조건 · 조회 리비전은 보기 조건이라 화면 값 칸에 둔다(다른 탭에 갔다 와도 남음 — 지금 persist_state="session").
import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import type { TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { blockPointer, DataTable } from '../../ui/DataTable.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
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
    enabled: Boolean(chosen),
    placeholderData: (previous) => previous,
    staleTime: 30_000,
  })
  if (!data) return <p className="eqm-side-empty">…</p>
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
  const shot = snapshot.data
  const range = period ?? (shot?.period ? { start: shot.period.default[0], end: shot.period.default[1] } : null)
  return (
    <div className="eqm-side" data-testid="equipment_history">
      {data.caption ? (
        <p className="eqm-caption-help">
          <Caption>{data.caption}</Caption>
          <Help text={data.captionHelp} />
        </p>
      ) : null}
      {revisions ? (
        <DataTable screen={SCREEN} name="history.revisions" table={revisions} csv={data.export ? { src: HISTORY_PATH, ptr: blockPointer(REVISIONS) } : null} />
      ) : null}
      {commons && data.commonLabel ? (
        <Expander label={data.commonLabel} open={commonOpen} onToggle={setCommonOpen} name="equipment_common_history_v1">
          {/* 펼침 첫 표 앞 띄움 — 지금 _render_common_history 의 toolbar_clearance(24px — 도구 막대가 펼침 머리 오른쪽 끝을 덮지 않게). */}
          <div className="capa-table-room" aria-hidden="true" />
          <DataTable screen={SCREEN} name="history.commons" table={commons} csv={data.export ? { src: HISTORY_PATH, ptr: blockPointer(COMMONS) } : null} />
        </Expander>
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
  )
}

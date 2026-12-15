// Purpose: 설비 시나리오 탭 「견주기」 칸 — 위에서 고른 리비전(기준)과 견줄 리비전의 호기별 날짜 · 한쪽에만 있는 호기 · 공정×월 가용 차이 표 셋과 엑셀 한 파일.
// 접힌 동안은 부르지 않는다(가용을 두 번 세는 값). 고른 견줄 쪽 · 펼침 · 보던 표는 화면 값 칸이 들고, 고른 리비전이 없어지면 서버가 기본을 고른다.
import { compareFileHref, useEquipmentCompare, type RevisionPair } from '../../api/equipmentCompare.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { staleMark } from '../../ui/stale.ts'
import { Caption, Expander, Help, Notice as Place, Select, StButton, Tabs } from '../../ui/stlike/stlike.tsx'
import { errorText, SCREEN } from './common.ts'
import './compare.css'

const LABEL = '견주기'

export function EquipmentCompare(props: { base: RevisionPair; active: boolean; version: number }) {
  const [open, setOpen] = useScreenValue(SCREEN, 'eq_compare_open', false)
  return (
    <Expander label={LABEL} open={open} onToggle={setOpen} name="equipment_scenario_compare">
      {open ? <CompareBody {...props} /> : null}
    </Expander>
  )
}

function CompareBody(props: { base: RevisionPair; active: boolean; version: number }) {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const [other, setOther] = useScreenValue<RevisionPair | null>(SCREEN, 'eq_compare_other', null)
  const [shown, setShown] = useScreenValue(SCREEN, 'eq_compare_table', '')
  const source = { revision, period }
  const view = useEquipmentCompare(source, props.base, other, props.active, props.version)
  const data = view.data
  if (view.isError) return <Place kind="error">{errorText(view.error)}</Place>
  if (!data) return <Caption>{SHELL_TEXT.loading}</Caption>
  if (data.empty) return <Caption>{data.empty}</Caption>
  const picked = data.picked
  const tables = data.tables ?? []
  const current = tables.find((item) => item.key === shown) ?? tables[0]
  return (
    <div className="smg-compare" data-stale={staleMark(view)}>
      <div className="smg-compare-picks">
        <div className="stl-field smg-compare-base" data-key="equipment_scenario_compare_base">
          <span className="stl-label">{data.texts.base}</span>
          <span className="smg-compare-value">{data.base}</span>
        </div>
        <Select
          label={data.texts.scenario}
          options={(data.scenarios ?? []).map((item) => ({ value: item.id, label: item.name }))}
          value={picked?.scenario ?? null}
          onChange={(scenario) => setOther({ scenario, revision: null })}
          name="equipment_scenario_compare_scenario"
        />
        <Select
          label={data.texts.revision}
          options={(data.revisions ?? []).map((item) => ({ value: item.id, label: item.label }))}
          value={picked?.revision ?? null}
          onChange={(next) => picked && setOther({ scenario: picked.scenario, revision: next })}
          name="equipment_scenario_compare_revision"
        />
        {data.file && picked ? (
          <span className="smg-compare-file">
            <StButton icon="download" href={compareFileHref(source, props.base, picked)} download={data.file} name="equipment_scenario_compare_file">
              {data.texts.file}
            </StButton>
          </span>
        ) : null}
      </div>
      {data.error ? <Place kind="error">{data.error}</Place> : null}
      {current ? (
        <>
          <div className="stl-caption smg-compare-summary" data-key="equipment_scenario_compare_summary">
            <span>{data.summary}</span>
            {(data.marks ?? []).map((mark) => (
              <span key={mark.text} className="smg-compare-mark">
                {mark.text}
                <Help text={mark.help} label={mark.text} />
              </span>
            ))}
          </div>
          <Tabs label={LABEL} tabs={tables.map((item) => ({ key: item.key, label: item.label }))} value={current.key} onChange={setShown} />
          {current.table.rows.length ? (
            <div className="smg-compare-table">
              <DataTable key={current.key} screen={SCREEN} name={`equipment_compare_${current.key}`} table={current.table} label={current.label} />
            </div>
          ) : (
            <Caption>{current.empty}</Caption>
          )}
        </>
      ) : null}
    </div>
  )
}

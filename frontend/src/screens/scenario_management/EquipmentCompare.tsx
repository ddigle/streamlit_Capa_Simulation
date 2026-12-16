// Purpose: 설비 시나리오 탭 「견주기」 칸 — 위에서 고른 리비전(기준)과 견줄 리비전의 호기별 날짜 · 한쪽에만 있는 호기 · 공정×월 가용 차이 표 셋과 엑셀 한 파일.
// 접힌 동안은 부르지 않는다(가용을 두 번 세는 값). 고른 견줄 쪽 · 펼침 · 보던 표는 화면 값 칸이 들고, 고른 리비전이 없어지거나 기준이 되면 서버가 기본을 고른다. 기준이 그 사이 사라졌으면(남이 보관) 탭에 알려 목록을 다시 받게 한다.
import { useEffect, useState } from 'react'
import { downloadCompareFile, revisionGone, useEquipmentCompare, type RevisionPair } from '../../api/equipmentCompare.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'
import { staleMark } from '../../ui/stale.ts'
import { Caption, Expander, Help, Notice as Place, Select, StButton, Tabs } from '../../ui/stlike/stlike.tsx'
import { announce, errorText, SCREEN } from './common.ts'
import './compare.css'

const LABEL = '견주기'

/** 고른 견줄 쪽 — `base` 는 고를 때의 기준 시나리오. */
type Choice = RevisionPair & { base: string }

/** 실어 보낼 견줄 쪽 — 최신으로 고른 시나리오(리비전 없음)의 그 최신이 뒤에 기준이 되면 없는 것으로 본다(그대로 보내면 고른 적 없는 앞 리비전이 선다). 그 시나리오를 기준으로 둔 채 고른 것은 그대로다. */
function liveChoice(held: Choice | null, { base, newest }: PanelProps): RevisionPair | null {
  const overtaken = held !== null && held.revision === null && newest && held.scenario === base.scenario && held.base !== base.scenario
  return overtaken ? null : held
}

/** `newest` — 기준이 그 시나리오의 최신 리비전인가 · `onGone` — 견주던 리비전이 사라졌다(탭이 목록을 다시 받는다). */
type PanelProps = { base: RevisionPair; newest: boolean; active: boolean; version: number; onGone: () => void }

export function EquipmentCompare(props: PanelProps) {
  const [open, setOpen] = useScreenValue(SCREEN, 'eq_compare_open', false)
  return (
    <Expander label={LABEL} open={open} onToggle={setOpen} name="equipment_scenario_compare">
      {open ? <CompareBody {...props} /> : null}
    </Expander>
  )
}

function CompareBody(props: PanelProps) {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const [held, setHeld] = useScreenValue<Choice | null>(SCREEN, 'eq_compare_other', null)
  const [shown, setShown] = useScreenValue(SCREEN, 'eq_compare_table', '')
  const source = { revision, period }
  const view = useEquipmentCompare(source, props.base, liveChoice(held, props), props.active, props.version)
  const choose = (next: RevisionPair) => setHeld({ ...next, base: props.base.scenario })
  const data = view.data
  const [saving, setSaving] = useState(false)
  const { onGone } = props
  const gone = revisionGone(view.error) ? view.error : null
  useEffect(() => {
    if (gone) onGone()
    // 거절 하나에 한 번만 — 부르는 쪽 함수가 새로 서도 다시 부르지 않는다.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [gone])
  const save = async (other: RevisionPair, name: string) => {
    setSaving(true)
    try {
      await downloadCompareFile(source, props.base, other, name)
    } catch (error) {
      announce([{ kind: 'error', text: errorText(error, '엑셀을 받지 못했습니다.') }])
      if (revisionGone(error)) onGone()
    } finally {
      setSaving(false)
    }
  }
  if (view.isError) return <Place kind="error">{errorText(view.error)}</Place>
  if (!data) return <Caption>{SHELL_TEXT.loading}</Caption>
  if (data.empty) return <EmptyLine look="line">{data.empty}</EmptyLine>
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
          onChange={(scenario) => choose({ scenario, revision: null })}
          name="equipment_scenario_compare_scenario"
        />
        <Select
          label={data.texts.revision}
          options={(data.revisions ?? []).map((item) => ({ value: item.id, label: item.label }))}
          value={picked?.revision ?? null}
          onChange={(next) => picked && choose({ scenario: picked.scenario, revision: next })}
          name="equipment_scenario_compare_revision"
        />
        {data.file && picked ? (
          <span className="smg-compare-file">
            <StButton icon="download" busy={saving} name="equipment_scenario_compare_file" onClick={() => void save(picked, data.file ?? '')}>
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
            <EmptyLine look="line">{current.empty}</EmptyLine>
          )}
        </>
      ) : null}
    </div>
  )
}

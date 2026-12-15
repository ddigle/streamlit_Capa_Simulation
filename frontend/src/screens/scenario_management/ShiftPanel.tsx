// Purpose: 「연도 Shift」 — 이동할 시나리오 · 리비전(씨앗.
// 올라와 있으면 그 리비전, 아니면 최신) · 이동할 연수 · 이동 전후 월 범위 ·
// 「12개 월표 전후 비교」(펼침) · 저장 구획(출처 메모 · 새 시나리오 이름 · 추가 메모 · 「새 시나리오로 저장」). 연수가 0 이면
// 저장 단추를 잠그고 까닭을 풍선에 둔다(UI-INP-07). 저장은 실무자부터(등급 밖이면 미리보기만).
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { postJson, useShiftPreview, useShiftSources, type Notice } from '../../api/scenarioMgmt.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Expander, Metric, Notice as Place, NumberInput, Select, Spinner, StButton, TextArea, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, asTable, errorText, SCREEN } from './common.ts'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'

export function ShiftPanel(props: { texts: Record<string, string>; canCreate: boolean }) {
  const { texts } = props
  const queryClient = useQueryClient()
  const revision = useApp((state) => state.revision)
  const [scenario, setScenario] = useScreenValue<string | null>(SCREEN, 'shift_scenario', null)
  const [picked, setPicked] = useScreenValue<string | null>(SCREEN, 'shift_revision', null)
  const [years, setYears] = useScreenValue<number>(SCREEN, 'shift_years', 0)
  const [compareOpen, setCompareOpen] = useState(true)
  const [provenanceOpen, setProvenanceOpen] = useState(false)
  // 사용자가 고친 이름(없으면 null — 기본 이름이 원본 · 연수를 따라간다. 지금 이름 씨앗 규칙).
  const [typedName, setTypedName] = useState<string | null>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const [saved, setSaved] = useState<{ key: string; help: string } | null>(null)
  const sources = useShiftSources({ revision, period: null }, scenario, true)
  const revisions = sources.data?.revisions ?? []
  const chosen = picked && revisions.some((item) => item.id === picked) ? picked : (sources.data?.seed ?? null)
  const preview = useShiftPreview(scenario ? chosen : null, years)
  const data = preview.data

  const name = typedName ?? data?.default_name ?? ''

  const requestKey = `${chosen ?? ''}|${years}`
  const save = async () => {
    if (!chosen) return
    setBusy(true)
    setRefused(null)
    try {
      const done = await postJson<{ scenario_id: string; revision_id: string; saved_help: string; notices: Notice[] }>('/scenario-mgmt/shift', {
        revision_id: chosen,
        years,
        name,
        note,
      })
      announce(done.notices)
      setSaved({ key: requestKey, help: done.saved_help })
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (error) {
      setRefused(errorText(error, '저장하지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="smg-shift" data-key="scenario_shift">
      <Select
        label={texts.source_scenario ?? ''}
        options={(sources.data?.scenarios ?? []).map((item) => ({ value: item.id, label: item.name }))}
        value={scenario}
        placeholder={texts.source_placeholder}
        onChange={(value) => {
          setScenario(value)
          setPicked(null)
        }}
        name="shift_source_scenario"
      />
      {scenario ? (
        <Select
          label={texts.source_revision ?? ''}
          options={revisions.map((item) => ({ value: item.id, label: item.label }))}
          value={chosen}
          help={texts.source_revision_help}
          onChange={setPicked}
          name="shift_source_revision"
        />
      ) : null}
      {scenario && chosen ? (
        <>
          <NumberInput label={texts.shift_years ?? ''} value={years} onChange={setYears} min={-9998} max={9998} help={texts.shift_years_help} name="scenario_shift_years" />
          {preview.isError ? <Place kind="error">{errorText(preview.error)}</Place> : null}
          {data ? (
            <>
              <div className="smg-metrics">
                <Metric label={texts.shift_before ?? ''} value={data.before} />
                <Metric label={texts.shift_after ?? ''} value={data.after} />
              </div>
              <Expander label={texts.shift_compare ?? ''} open={compareOpen} onToggle={setCompareOpen}>
                <DataTable screen={SCREEN} name="shift_compare" table={asTable(data.table)} label={texts.shift_compare ?? ''} />
              </Expander>
              {!props.canCreate ? null : years === 0 ? (
                <div>
                  <StButton kind="primary" disabled help={texts.shift_zero_help} name="scenario_shift_save_locked">
                    {texts.derived_submit}
                  </StButton>
                </div>
              ) : (
                <div className="smg-form" data-key="scenario_shift_save_form">
                  <Expander label={texts.derived_provenance ?? ''} open={provenanceOpen} onToggle={setProvenanceOpen}>
                    <pre className="smg-pre">{data.provenance}</pre>
                  </Expander>
                  <TextInput
                    label={texts.derived_name ?? ''}
                    value={name}
                    onChange={(value) => setTypedName(value === data.default_name ? null : value)}
                    name="scenario_shift_name"
                  />
                  <TextArea label={texts.derived_note ?? ''} value={note} onChange={setNote} height={80} name="scenario_shift_note" />
                  <div>
                    <StButton
                      kind="primary"
                      busy={busy}
                      disabled={saved?.key === requestKey}
                      help={saved?.key === requestKey ? saved.help : texts.derived_help}
                      onClick={save}
                    >
                      {texts.derived_submit}
                    </StButton>
                  </div>
                  {busy ? <Spinner text={texts.derived_spinner ?? ''} /> : null}
                  {refused ? <Place kind="error">{refused}</Place> : null}
                </div>
              )}
            </>
          ) : preview.isFetching ? (
            <LoadingLine />
          ) : null}
        </>
      ) : null}
    </div>
  )
}

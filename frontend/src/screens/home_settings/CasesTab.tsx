// Purpose: `비교 · 주요 Case` 탭 — 비교 시나리오(두 상자 세로) : 주요 Case(Case 두 칸 나란히) = 2 : 3. 고르는 것이 곧 저장이다(저장 단추 없음).
// 시나리오를 고르면 서버가 그 첫 리비전을 함께 짝으로 쓴다(Q9 가 — 그리는 회차 메우기를 없앰). 주요 Case 는 화면이 그린 짝을 함께
// 보내 그 사이 남이 바꿨으면 409 로 거절받고(그 Case 칸 안 알림), 새 저장본을 다시 받는다.
import { useEffect } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import type { Comparison, MainCase, MainCases, SettingsData } from './api.ts'
import { Box, Caption, Heading, HelpTip, NoticeLine, SelectField, useSaver } from './parts.tsx'
import { homeSettingsStore, useHomeSettingsDialog } from './state.ts'

type T = Record<string, string>

const UNSET = '__unset__'

function ComparisonPicker(props: { data: SettingsData; view: Comparison }) {
  const t = props.data.texts.comparison as T
  const view = props.view
  const saver = useSaver('home_comparison')
  const readOnly = props.data.read_only
  if (!view.scenarios.length) {
    return (
      <Box name="home_comparison">
        <Heading icon={t.icon ?? ''} title={t.title ?? ''} />
        <Caption>{t.no_scenarios}</Caption>
      </Box>
    )
  }
  const byId = new Map(view.scenarios.map((item) => [item.id, item.name]))
  if (readOnly) {
    const revision = view.revisions.find((item) => item.id === view.revision_id)
    return (
      <Box name="home_comparison">
        <Heading icon={t.icon ?? ''} title={t.title ?? ''} />
        <p className="hs-value-line">
          {view.scenario_id ? (
            <>
              <strong>{byId.get(view.scenario_id)}</strong> · {revision?.label ?? '—'}
            </>
          ) : (
            t.unset
          )}
        </p>
      </Box>
    )
  }
  return (
    <Box name="home_comparison">
      <Heading icon={t.icon ?? ''} title={t.title ?? ''} />
      <SelectField
        name="home_preference_comparison_scenario"
        label={t.scenario_label ?? ''}
        value={view.scenario_id ?? UNSET}
        options={[{ value: UNSET, label: t.unset ?? '' }, ...view.scenarios.map((item) => ({ value: item.id, label: item.name }))]}
        disabled={saver.busy}
        onChange={(value) => void saver.run('PUT', '/profiles/comparison', { scenario_id: value === UNSET ? null : value })}
      />
      {view.scenario_id ? (
        view.revisions.length ? (
          <SelectField
            name="home_preference_comparison_revision"
            label={t.revision_label ?? ''}
            value={view.revision_id ?? ''}
            options={view.revisions.map((item) => ({ value: item.id, label: item.label }))}
            disabled={saver.busy}
            onChange={(value) => void saver.run('PUT', '/profiles/comparison', { scenario_id: view.scenario_id, revision_id: value })}
          />
        ) : (
          <Caption>{t.no_revisions}</Caption>
        )
      ) : null}
      {view.note ? (
        <Caption help={view.note.help}>
          <strong>{view.note.label}</strong> · {view.note.text}
        </Caption>
      ) : null}
      <NoticeLine notice={saver.notice} />
    </Box>
  )
}

function CaseSlot(props: { data: SettingsData; view: MainCases; slot: MainCase; focused: boolean }) {
  const t = props.data.texts.main_cases as T
  const { view, slot } = props
  const saver = useSaver(`home_main_case_${slot.case_no}`)
  const readOnly = props.data.read_only
  const byId = new Map(view.scenarios.map((item) => [item.id, item.name]))
  const choose = (scenario: string | null, revision: string | null) =>
    void saver.run('PUT', `/profiles/main-case/${slot.case_no}`, { scenario_id: scenario, revision_id: revision, expected_pair: slot.seen })
  return (
    <div className="hs-case" data-key={`home_main_case_slot${slot.case_no}`} data-focused={props.focused || undefined}>
      <div className="hs-case-head">
        <strong>{slot.head}</strong>
      </div>
      {readOnly ? (
        <p className="hs-value-line">
          {slot.scenario_id ? (
            <>
              <strong>{byId.get(slot.scenario_id)}</strong> · {slot.revisions.find((item) => item.id === slot.revision_id)?.label ?? '—'}
            </>
          ) : (
            view.unset
          )}
        </p>
      ) : (
        <>
          <SelectField
            name={`home_preference_case${slot.case_no}_scenario`}
            label={t.scenario_label ?? ''}
            value={slot.scenario_id ?? UNSET}
            options={[{ value: UNSET, label: view.unset }, ...view.scenarios.map((item) => ({ value: item.id, label: item.name }))]}
            disabled={saver.busy}
            onChange={(value) => choose(value === UNSET ? null : value, null)}
          />
          {slot.scenario_id === null ? (
            <SelectField
              name={`home_preference_case${slot.case_no}_revision_idle`}
              label={t.revision_label ?? ''}
              value=""
              options={[{ value: '', label: t.idle_revision ?? '' }]}
              disabled
              onChange={() => undefined}
            />
          ) : slot.error ? (
            <span className="hs-data-error">
              <Icon name="error" />
              {slot.error}
            </span>
          ) : slot.revisions.length ? (
            <SelectField
              name={`home_preference_case${slot.case_no}_revision`}
              label={t.revision_label ?? ''}
              value={slot.revision_id ?? ''}
              options={slot.revisions.map((item) => ({ value: item.id, label: item.label }))}
              disabled={saver.busy}
              onChange={(value) => choose(slot.scenario_id, value)}
            />
          ) : (
            <Caption>{t.no_revisions}</Caption>
          )}
        </>
      )}
      <NoticeLine notice={saver.notice} />
    </div>
  )
}

function MainCasePicker(props: { data: SettingsData; view: MainCases }) {
  const t = props.data.texts.main_cases as T
  const view = props.view
  const focused = useHomeSettingsDialog((state) => state.focusCase)
  // 미지정 칩으로 열면 그 Case 칸을 잠깐(약 1.4초) 강조하고 걷는다(지금 MAIN_CASE_FOCUS_SECONDS).
  useEffect(() => {
    if (focused === null) return
    const timer = window.setTimeout(() => homeSettingsStore.setState({ focusCase: null }), 1600)
    return () => window.clearTimeout(timer)
  }, [focused])
  return (
    <Box name="home_main_cases">
      <Heading icon={t.icon ?? ''} title={t.title ?? ''} caption={view.caption} />
      <p className="hs-value-line">
        <Icon name="verified" /> {view.official.replace(/: (.*)$/, ': ')}
        <strong>{view.official.split(': ').slice(1).join(': ')}</strong>
        <HelpTip text={t.official_help ?? ''} />
      </p>
      <div className="hs-columns hs-columns-even">
        {view.cases.map((slot) => (
          <CaseSlot key={`${slot.case_no}:${view.version}`} data={props.data} view={view} slot={slot} focused={focused === slot.case_no} />
        ))}
      </div>
      {view.overlaps.map((note) => (
        <Caption key={note} help={t.overlap_help}>
          <strong>{t.overlap_label}</strong> · {note}
        </Caption>
      ))}
    </Box>
  )
}

export function CasesTab(props: { data: SettingsData }) {
  return (
    <div className="hs-columns hs-columns-cases">
      <ComparisonPicker data={props.data} view={props.data.comparison} />
      <MainCasePicker data={props.data} view={props.data.main_cases} />
    </div>
  )
}

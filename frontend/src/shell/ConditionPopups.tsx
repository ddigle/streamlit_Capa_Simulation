// 사이드바 「조회 조건」 팝업 둘 — 시나리오 · 리비전(불러오기 구획: 머리 「올라와 있음」 줄 · 「불러오기」 · 시나리오 고르기 ·
// 리비전 라디오와 캡션 · 「시나리오 관리에서 이름 바꾸기」)과 조회기간(달 판 · 빠른 선택 · 「적용」). 글 · 목록은 서버가
// 짓고(결정 4), 불러오기 · 적용은 이 탭의 리비전 · 조회기간을 바꾼다(결정 7) — 화면 창구들이 새 값으로 다시 묻는다.
// 「신규 리비전 저장」 구획은 서버 편집본이 서는 웨이브 몫이다(저장할 편집이 아직 없다).
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ApiError, useMe } from '../api/client.ts'
import { fetchActivation, noticeAlert, usePeriodBounds, useScenarioPicker } from '../api/scenarioMgmt.ts'
import { alertsStore } from '../state/alerts.ts'
import { writeScreenValue } from '../state/screenValues.ts'
import { appStore, useApp } from '../state/app.ts'
import { MonthRangePicker } from '../ui/stlike/MonthRangePicker.tsx'
import { clampRange, fromNumber, toNumber } from '../ui/stlike/monthRange.ts'
import { Badge, Caption, Dialog, Notice, Radio, Select, StButton } from '../ui/stlike/stlike.tsx'

export type ConditionSlug = 'scenario' | 'period'

function ScenarioPopup(props: { onClose: () => void; onManagement: (() => void) | null }) {
  const queryClient = useQueryClient()
  const revision = useApp((state) => state.revision)
  const [scenario, setScenario] = useState<string | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [failure, setFailure] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const picker = useScenarioPicker({ revision, period: null }, scenario, true)
  const data = picker.data
  const chosen = picked && data?.revisions.some((item) => item.id === picked) ? picked : (data?.seed ?? null)

  const load = async () => {
    if (!chosen || !data) return
    setBusy(true)
    setFailure(null)
    try {
      const done = await fetchActivation(data.picked, chosen)
      appStore.getState().activate(done.revision_id, done.period)
      alertsStore.getState().ingest(done.notices.map(noticeAlert), { title: '', href: '' })
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
      props.onClose()
    } catch (error) {
      setFailure(error instanceof ApiError ? (error.detail ?? '불러오지 못했습니다.') : '불러오지 못했습니다.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dialog title={data?.title ?? '시나리오·리비전'} icon="layers" width="medium" open onClose={props.onClose} name="sidebar_scenario_dialog">
      {data ? (
        <>
          {data.head ? (
            <Caption className="smg-icon-line">
              {data.head.text}
              {data.head.badge ? <Badge color={data.head.badge.color}>{data.head.badge.text}</Badge> : null}
            </Caption>
          ) : (
            <Caption>{data.head_empty}</Caption>
          )}
          {data.empty ? (
            <Caption>{data.empty}</Caption>
          ) : (
            <>
              <div className="cnd-actions">
                <StButton
                  kind="primary"
                  icon="download"
                  busy={busy}
                  disabled={!chosen}
                  help={chosen ? null : data.texts.no_revision_help}
                  name="sidebar_load_revision"
                  onClick={load}
                >
                  {data.texts.load}
                </StButton>
              </div>
              {failure ? <Notice kind="error">{failure}</Notice> : null}
              <Select
                label={data.texts.scenario ?? '시나리오'}
                options={data.scenarios.map((item) => ({ value: item.id, label: item.label }))}
                value={data.picked}
                onChange={(value) => {
                  setScenario(value)
                  setPicked(null)
                }}
                name="sidebar_scenario_select"
              />
              {data.no_revisions ? (
                <Caption>{data.no_revisions}</Caption>
              ) : (
                <Radio
                  label={data.texts.revision ?? '리비전'}
                  options={data.revisions.map((item) => ({ value: item.id, label: item.label, caption: item.caption }))}
                  value={chosen}
                  onChange={setPicked}
                  name="sidebar_revision_select"
                />
              )}
              {props.onManagement ? (
                <div>
                  <StButton kind="tertiary" icon="edit" name="sidebar_rename_route" onClick={props.onManagement}>
                    {data.texts.rename}
                  </StButton>
                </div>
              ) : null}
            </>
          )}
        </>
      ) : picker.isError ? (
        <Notice kind="error">불러오지 못했습니다</Notice>
      ) : null}
    </Dialog>
  )
}

function PeriodPopup(props: { onClose: () => void }) {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const bounds = usePeriodBounds({ revision, period: null }, true)
  const data = bounds.data
  return (
    <Dialog title={data?.title ?? '조회기간'} icon="date_range" width="small" open onClose={props.onClose} name="sidebar_period_dialog">
      {data && period ? (
        <MonthRangePicker
          applied={clampRange({ start: fromNumber(period[0]), end: fromNumber(period[1]) }, fromNumber(data.bounds[0]), fromNumber(data.bounds[1]))}
          minMonth={fromNumber(data.bounds[0])}
          maxMonth={fromNumber(data.bounds[1])}
          thisMonth={fromNumber(data.this_month)}
          onApply={(range) => {
            appStore.getState().setPeriod([toNumber(range.start), toNumber(range.end)])
            props.onClose()
          }}
        />
      ) : null}
    </Dialog>
  )
}

export function ConditionPopups(props: { open: ConditionSlug | null; activeScreen: string; onClose: () => void; onGo: (screen: string) => void }) {
  const me = useMe()
  const canRename = me.data ? me.data.grade !== 'viewer' : false
  if (props.open === 'scenario') {
    // 이름 바꾸는 곳(시나리오 관리)으로 가는 단추 — 그 화면에서 연 팝업이거나 이름을 바꿀 수 없는 등급이면 없다.
    const onManagement =
      props.activeScreen !== 'scenario_management' && canRename
        ? () => {
            // 시나리오 관리 「Capa 시나리오」 탭을 연다(지금 open_scenario_management_tab — 탭 기억 칸을 적고 옮김).
            writeScreenValue('scenario_management', 'tab', ':material/database: Capa 시나리오')
            props.onClose()
            props.onGo('scenario_management')
          }
        : null
    return <ScenarioPopup onClose={props.onClose} onManagement={onManagement} />
  }
  if (props.open === 'period') return <PeriodPopup onClose={props.onClose} />
  return null
}


// 「설비 시나리오」 탭 — 설비 시나리오 표(이름 · 상태 · 최신 · 리비전 수 · 저장된 배치 차이 · 올라와 있음) · 「설비
// 시나리오」 고르기 · 리비전 표 · 수 줄 · 「리비전」 고르기 · 「이 리비전 불러오기」 팝오버. 고른 쌍은 이 탭의 브라우저 값
// (결정 7 — id 둘)이고, 불러오기는 서버가 합쳐지는지 본 뒤 바꾼다 — 바꾼 쌍은 모든 창구 요청에 실려(api/client.ts) 설비 화면 ·
// 계산 · 저장이 그 쌍을 따른다. 저장하지 않은 설비 편집이 있으면 「변경을 버리고 불러오기」 확인을 받는다. 설비 시나리오 쓰기
// 여섯은 다음 웨이브 몫이다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { discardEquipmentEdits, fetchEquipmentActivation, useEquipmentEdits, useEquipmentView } from '../../api/scenarioMgmt.ts'
import type { AlertNote, TableBlock } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Caption, Checkbox, Notice as Place, Popover, Select, StButton } from '../../ui/stlike/stlike.tsx'
import { announce, errorText, SCREEN, TITLE } from './common.ts'

const VIEW = 'scenario_management@설비 시나리오'
// 쌍을 바꿔도 다시 받지 않는 질의(신원 · 화면 표 · 가이드).
const STABLE_KEYS = new Set(['me', 'guide'])

export function EquipmentTab(props: { active: boolean }) {
  const pair = useApp((state) => state.equipment)
  const [picked, setPicked] = useScreenValue<string | null>(SCREEN, 'eq_scenario', null)
  const [revisionPick, setRevisionPick] = useScreenValue<string | null>(SCREEN, 'eq_revision', null)
  const [version, setVersion] = useState(0)
  const [failure, setFailure] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [discard, setDiscard] = useState(false)
  const queryClient = useQueryClient()
  const view = useEquipmentView(pair, picked, true, version)
  const edits = useEquipmentEdits(props.active)
  const gated = Boolean(edits.data?.unsaved)
  const data = view.data
  const texts = data?.texts ?? {}

  useEffect(() => {
    if (!data || !props.active) return
    const notes = (data.blocks[`${VIEW}/alerts`] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [data, props.active])

  if (view.isError) return <Place kind="error">{errorText(view.error)}</Place>
  if (!data) return null
  if (data.empty) return <Caption>{data.empty}</Caption>
  const scenarios = data.blocks[`${VIEW}/scenarios`] as TableBlock | undefined
  const revisions = data.blocks[`${VIEW}/revisions`] as TableBlock | undefined
  const revisionItems = data.revisions ?? []
  const chosenRevision =
    revisionPick && revisionItems.some((item) => item.id === revisionPick) ? revisionPick : (data.revision_default ?? null)
  const chosenScenario = data.picked ?? null
  const scenarioName = data.scenarios.find((item) => item.id === chosenScenario)?.name ?? ''
  const revisionNo = revisionItems.find((item) => item.id === chosenRevision)?.no

  const load = async (close: () => void) => {
    if (!chosenScenario || (gated && !discard)) return
    setBusy(true)
    setFailure(null)
    try {
      const done = await fetchEquipmentActivation(chosenScenario, chosenRevision)
      // 확인한 불러오기 — 저장하지 않은 설비 편집(설비 마스터 · Space 배치)을 먼저 버린다(지금 DISCARD_KEY).
      if (gated) {
        await discardEquipmentEdits()
        appStore.getState().bumpEdits()
      }
      appStore.getState().setEquipment({ scenario: done.scenario_id, revision: done.schedule_revision_id })
      // 설비 화면 · 계산 값이 새 쌍으로 다시 받게 낡힌다(신원 · 화면 표 · 가이드 말고 모두).
      await queryClient.invalidateQueries({ predicate: (query) => !STABLE_KEYS.has(String(query.queryKey[0])) })
      announce(done.notices)
      setDiscard(false)
      setVersion(version + 1)
      close()
    } catch (error) {
      setFailure(errorText(error, '불러오지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="smg-equipment" data-key="equipment_scenario_tab">
      {scenarios ? <DataTable screen={SCREEN} name="equipment_scenarios" table={scenarios} label="설비 시나리오" /> : null}
      <div className="smg-actions smg-bottom">
        <Select
          label={texts.scenario ?? '설비 시나리오'}
          options={data.scenarios.map((item) => ({ value: item.id, label: item.name }))}
          value={chosenScenario}
          onChange={(value) => {
            setPicked(value)
            setRevisionPick(null)
          }}
          name="equipment_scenario_manage_scenario"
        />
      </div>
      {revisions ? (
        <>
          <DataTable screen={SCREEN} name="equipment_revisions" table={revisions} label="리비전" />
          {data.count_line ? <Caption>{data.count_line}</Caption> : null}
          <Select
            label={texts.revision ?? '리비전'}
            options={revisionItems.map((item) => ({ value: item.id, label: item.label }))}
            value={chosenRevision}
            onChange={setRevisionPick}
            name="equipment_scenario_manage_revision"
          />
          <div className="smg-actions">
            <Popover label={texts.load ?? '이 리비전 불러오기'} icon="download" name="equipment_scenario_manage_load">
              {(close) => (
                <>
                  <Caption>
                    {scenarioName} {revisionNo !== undefined ? `r${revisionNo}` : ''}
                  </Caption>
                  {gated && edits.data ? (
                    <Checkbox label={edits.data.discard} checked={discard} onChange={setDiscard} name="equipment_scenario_discard_unsaved" />
                  ) : null}
                  <StButton
                    kind="primary"
                    stretch
                    busy={busy}
                    disabled={gated && !discard}
                    help={gated && !discard ? (edits.data?.discard_help ?? null) : null}
                    onClick={() => void load(close)}
                  >
                    {texts.load_button ?? '불러오기'}
                  </StButton>
                  {failure ? <Place kind="error">{failure}</Place> : null}
                </>
              )}
            </Popover>
          </div>
        </>
      ) : data.empty_revisions ? (
        <Caption>{data.empty_revisions}</Caption>
      ) : null}
    </div>
  )
}

// 사이드바 「설비 시나리오」 팝업 — 지금 equipment_scenario_status 팝업: 머리 「올라와 있음 · 운영 일정 · r3」 + 배지, 구획
// 「불러오기 · 저장」(저장은 편집본을 세우는 화면 — 가용설비 현황 · 필요 단축 일정 — 에서 비가동이라도 저장하는 등급만, 서버가
// 정한다). 불러오기는 「변경을 버리고 불러오기」(미저장일 때) · 「불러오기」 · 설비 시나리오 고르기 · 리비전 라디오(최근 50 —
// 캡션: 저장 시각 · 저장자 · 공식 · 올라와 있음 · 메모)와 한도 줄. 저장은 낡음 경고 · 버려질 칸 · 「최신 rN 불러오기(변경 버림)」 ·
// 변경 메모 · 저장자 · 「설비 데이터 저장」. 고른 쌍은 이 탭의 브라우저 값이다(결정 7) — 불러오기는 서버가 합쳐지는지 본 뒤
// 바꾸고, 미저장이면 서버 편집본을 먼저 버린다.
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { noteEquipmentEdits, sendEquipmentWrite, useEquipmentPopup, type EquipmentPopupData } from '../api/equipmentScenario.ts'
import { ApiError } from '../api/client.ts'
import { discardEquipmentEdits, fetchEquipmentActivation, noticeAlert } from '../api/scenarioMgmt.ts'
import { invalidateSharedData } from '../api/queries.ts'
import { newIdempotencyKey } from '../api/write.ts'
import { alertsStore } from '../state/alerts.ts'
import { appStore, useApp } from '../state/app.ts'
import { Badge, Caption, Checkbox, Dialog, Notice, Radio, Segmented, Select, StButton, TextInput } from '../ui/stlike/stlike.tsx'

// 쌍을 바꿔도 다시 받지 않는 질의(신원 · 화면 표 · 가이드).
const STABLE_KEYS = new Set(['me', 'guide'])

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? (error.detail ?? fallback) : fallback
}

/** 쌍을 옮긴다 — 미저장 편집을 버리라고 했으면 서버 편집본을 먼저 버리고, 설비 화면 · 계산 값을 새 쌍으로 다시 받게 한다. */
async function movePair(
  queryClient: ReturnType<typeof useQueryClient>,
  scenario: string,
  revision: string | null,
  discard: boolean,
): Promise<void> {
  const done = await fetchEquipmentActivation(scenario, revision)
  if (discard) {
    await discardEquipmentEdits()
    appStore.getState().bumpEdits()
  }
  appStore.getState().setEquipment({ scenario: done.scenario_id, revision: done.schedule_revision_id })
  await queryClient.invalidateQueries({ predicate: (query) => !STABLE_KEYS.has(String(query.queryKey[0])) })
  alertsStore.getState().ingest(done.notices.map(noticeAlert), { title: '', href: '' })
}

function LoadSection(props: { data: EquipmentPopupData; onScenario: (id: string) => void; onClose: () => void }) {
  const load = props.data.load
  const queryClient = useQueryClient()
  const [picked, setPicked] = useState<string | null>(null)
  const [discard, setDiscard] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  if (!load) return null
  const ids = load.revisions.map((item) => item.id)
  const chosen = picked && ids.includes(picked) ? picked : load.seed
  const gated = Boolean(load.discard)
  const locked = !chosen || (gated && !discard)
  const help = !chosen ? load.no_revisions_help : gated && !discard ? load.discard_help : null

  const submit = async () => {
    if (locked || !chosen) return
    setBusy(true)
    setFailure(null)
    try {
      await movePair(queryClient, load.picked, chosen, gated)
      props.onClose()
    } catch (error) {
      setFailure(errorText(error, '불러오지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      {gated && load.discard ? (
        <Checkbox label={load.discard} checked={discard} onChange={setDiscard} name="sidebar_equipment_discard_unsaved" />
      ) : null}
      <div className="cnd-actions">
        <StButton kind="primary" icon="download" busy={busy} disabled={locked} help={help} name="sidebar_equipment_load_revision" onClick={submit}>
          {load.texts.load}
        </StButton>
      </div>
      {failure ? <Notice kind="error">{failure}</Notice> : null}
      <Select
        label={load.texts.scenario}
        options={load.scenarios.map((item) => ({ value: item.id, label: item.label }))}
        value={load.picked}
        onChange={(value) => {
          props.onScenario(value)
          setPicked(null)
        }}
        name="sidebar_equipment_scenario_id"
      />
      {load.no_revisions ? (
        <Caption>{load.no_revisions}</Caption>
      ) : (
        <Radio
          label={load.texts.revision}
          options={load.revisions.map((item) => ({ value: item.id, label: item.label, caption: item.caption }))}
          value={chosen}
          onChange={setPicked}
          name="sidebar_equipment_schedule_revision_id"
        />
      )}
      {load.count_line ? <Caption>{load.count_line}</Caption> : null}
    </>
  )
}

function SaveSection(props: { data: EquipmentPopupData; onClose: () => void }) {
  const save = props.data.save
  const queryClient = useQueryClient()
  const [note, setNote] = useState('')
  const [savedBy, setSavedBy] = useState('')
  const [busy, setBusy] = useState(false)
  const [key, setKey] = useState(newIdempotencyKey)
  if (!save) return null
  if (save.empty) return <Caption>{save.empty}</Caption>
  const latest = save.load_latest

  const submit = async () => {
    setBusy(true)
    try {
      const outcome = await sendEquipmentWrite('/equipment-scenarios/save', { note, saved_by: savedBy }, key)
      if (!outcome.ok) {
        // 아무것도 저장하지 않은 거부 — 그 자리에 고칠 입력이 없어 알림창 · Alarm 으로만(지금 queue_flash popup_only).
        alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: outcome.message })], { title: '', href: '' })
        setKey(newIdempotencyKey())
        return
      }
      alertsStore.getState().ingest(outcome.reply.notices.map(noticeAlert), { title: '', href: '' })
      // 쌍을 든 탭은 저장한 새 리비전으로 옮긴다(지금 앱 — 저장한 세션이 새 리비전으로).
      const follow = outcome.reply.follow
      if (follow) appStore.getState().setEquipment({ scenario: follow.scenario_id, revision: follow.schedule_revision_id })
      appStore.getState().bumpEdits()
      noteEquipmentEdits(queryClient)
      invalidateSharedData(queryClient)
      void queryClient.invalidateQueries({ queryKey: ['shell'] })
      props.onClose()
    } finally {
      setBusy(false)
    }
  }

  const loadLatest = async () => {
    if (!latest) return
    setBusy(true)
    try {
      await movePair(queryClient, latest.scenario_id, latest.schedule_revision_id, true)
      props.onClose()
    } catch (error) {
      alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: errorText(error, '불러오지 못했습니다.') })], { title: '', href: '' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cnd-save" data-key="sidebar_equipment_save_section">
      {save.stale ? (
        <Notice kind="warning" icon="lock_clock">
          {save.stale}
        </Notice>
      ) : null}
      {save.refusal ? (
        <Notice kind="warning" icon="block">
          {save.refusal}
        </Notice>
      ) : null}
      {latest ? (
        <div>
          <StButton icon="download" busy={busy} help={latest.help} name="sidebar_equipment_load_latest" onClick={loadLatest}>
            {latest.label}
          </StButton>
        </div>
      ) : null}
      <TextInput label="변경 메모" labelHidden value={note} placeholder={save.note_placeholder} onChange={setNote} name="sidebar_equipment_save_note" />
      <TextInput
        label="저장자(선택)"
        labelHidden
        value={savedBy}
        placeholder={save.saved_by_placeholder}
        maxLength={40}
        onChange={setSavedBy}
        name="sidebar_equipment_save_saved_by"
      />
      <div className="cnd-actions">
        <StButton
          kind="primary"
          icon="save"
          busy={busy}
          disabled={!save.has_changes}
          help={save.help}
          name="sidebar_equipment_save"
          onClick={submit}
        >
          {save.button}
        </StButton>
      </div>
    </div>
  )
}

export function EquipmentPopup(props: { activeScreen: string; onClose: () => void }) {
  const pair = useApp((state) => state.equipment)
  const [scenario, setScenario] = useState<string | null>(null)
  const [mode, setMode] = useState<string | null>(null)
  const popup = useEquipmentPopup(pair, scenario, props.activeScreen, 0)
  const data = popup.data
  const modes = data?.modes ?? []
  const shown = mode && modes.includes(mode) ? mode : (data?.open_mode ?? null)
  const saving = Boolean(data && modes.length > 1 && shown === modes[1])
  return (
    <Dialog title={data?.title ?? '설비 시나리오'} icon="account_tree" width="medium" open onClose={props.onClose} name="sidebar_equipment_scenario_dialog">
      {data ? (
        data.empty ? (
          <Caption>{data.empty}</Caption>
        ) : (
          <>
            {data.head ? (
              <Caption className="smg-icon-line">
                {data.head.text}
                {data.head.badge ? <Badge color={data.head.badge.color}>{data.head.badge.text}</Badge> : null}
              </Caption>
            ) : null}
            {modes.length > 1 && shown ? (
              <Segmented label="구획" labelHidden options={modes} value={shown} onChange={setMode} name="sidebar_equipment_scenario_dialog_mode" />
            ) : null}
            {saving ? (
              <SaveSection data={data} onClose={props.onClose} />
            ) : (
              <LoadSection data={data} onScenario={setScenario} onClose={props.onClose} />
            )}
          </>
        )
      ) : popup.isError ? (
        <Notice kind="error">불러오지 못했습니다</Notice>
      ) : null}
    </Dialog>
  )
}

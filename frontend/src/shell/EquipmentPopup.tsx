// Purpose: 사이드바 「설비 시나리오」 팝업 — 지금 equipment_scenario_status 팝업.
// 머리 「올라와 있음 · 운영 일정 · r3」 + 배지, 구획
// 「불러오기 · 저장」(저장은 편집본을 세우는 화면 — 가용설비 현황 · 필요 단축 일정 — 에서 비가동이라도 저장하는 등급만, 서버가
// 정한다). 불러오기는 「변경을 버리고 불러오기」(미저장일 때) · 「불러오기」 · 설비 시나리오 고르기 · 리비전 라디오(최근 50 —
// 캡션: 저장 시각 · 저장자 · 공식 · 올라와 있음 · 메모)와 한도 줄. 저장은 낡음 경고 · 버려질 칸 · 「최신 rN 불러오기(변경 버림)」 ·
// 변경 메모 · 저장자 · 「설비 데이터 저장」. 고른 쌍은 이 탭의 브라우저 값이다(결정 7) — 불러오기는 서버가 합쳐지는지 본 뒤
// 바꾸고, 미저장이면 서버 편집본을 먼저 버린다.
import { useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { followPair, moveEquipmentPair, noteEquipmentEdits, sendEquipmentWrite, useEquipmentPopup, type EquipmentPopupData } from '../api/equipmentScenario.ts'
import { ApiError } from '../api/client.ts'
import { noticeAlert } from '../api/scenarioMgmt.ts'
import { invalidateSharedData } from '../api/queries.ts'
import { newIdempotencyKey } from '../api/write.ts'
import { alertsStore, currentPage } from '../state/alerts.ts'
import { appStore, useApp } from '../state/app.ts'
import { dropFloorDraft, useFloorDraftPending } from '../state/spaceFloorDraft.ts'
import { Badge, Caption, Checkbox, Dialog, Notice, Radio, Segmented, Select, StButton, TextInput } from '../ui/stlike/stlike.tsx'

function errorText(error: unknown, fallback: string): string {
  return error instanceof ApiError ? (error.detail ?? fallback) : fallback
}

function LoadSection(props: { data: EquipmentPopupData; onScenario: (id: string) => void; onClose: () => void }) {
  const load = props.data.load
  const queryClient = useQueryClient()
  const [picked, setPicked] = useState<string | null>(null)
  const [discard, setDiscard] = useState(false)
  const [busy, setBusy] = useState(false)
  const [failure, setFailure] = useState<string | null>(null)
  const floorPending = useFloorDraftPending()
  if (!load) return null
  const ids = load.revisions.map((item) => item.id)
  const chosen = picked && ids.includes(picked) ? picked : load.seed
  // 가정 설비 시나리오를 고름 — 층 사용 초안은 공식에서만 산다(Q3). 공식 id 를 모르는 옛 답은 가르지 않는다.
  const assumption = load.official_scenario != null && load.picked !== load.official_scenario
  // Space 층 사용 초안이 있고 가정 시나리오를 고르면 그 초안을 버리므로 「변경을 버리고 불러오기」 를 묻는다(지금 floor_draft) —
  // 공식의 다른 리비전은 묻지 않는다.
  const floorDraft = floorPending && assumption
  const discardLabel = load.discard ?? (floorDraft ? (load.discard_label ?? null) : null)
  const gated = Boolean(load.discard) || floorDraft
  const locked = !chosen || (gated && !discard)
  const help = !chosen ? load.no_revisions_help : gated && !discard ? load.discard_help : null

  const submit = async () => {
    if (locked || !chosen) return
    setBusy(true)
    setFailure(null)
    try {
      // 가정 시나리오를 불러오면 층 사용 편집을 끄고 초안을 버린다 — 서버가 쌍을 받아 준 뒤 · 쌍을 바꾸기 전(옮긴 쌍으로 다시 받은
      // Space 가 잠그며 버리면 버린 층 수를 또 알린다 — 지금 팝업 회차의 discard_floor_state_draft, 물었으므로 알리지 않음).
      await moveEquipmentPair(queryClient, load.picked, chosen, gated, assumption ? dropFloorDraft : undefined)
      props.onClose()
    } catch (error) {
      setFailure(errorText(error, '불러오지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      {gated && discardLabel ? (
        <Checkbox label={discardLabel} checked={discard} onChange={setDiscard} name="sidebar_equipment_discard_unsaved" />
      ) : null}
      {floorDraft && load.floor_draft_note ? <Caption>{load.floor_draft_note}</Caption> : null}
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
  // 겹침 막는 열쇠와 그 열쇠로 보낸 내용(변경 메모 · 저장자) — 같은 내용이면 같은 저장이다. 답이 끊긴 누름(서버가 썼는지 모름) 뒤 같은
  // 내용으로 다시 누르면 같은 열쇠로 보내 첫 저장의 답(새 리비전)을 받는다(서버는 쓴 답만 열쇠에 남긴다 — write_gate.BOOK). 내용이
  // 바뀌었거나 서버가 답한 거절 · 저장 뒤에는 새 열쇠다.
  const sent = useRef<{ key: string; body: string } | null>(null)
  if (!save) return null
  if (save.empty) return <Caption>{save.empty}</Caption>
  const latest = save.load_latest

  const submit = async () => {
    const body = { note, saved_by: savedBy }
    const text = JSON.stringify(body)
    const key = sent.current?.body === text ? sent.current.key : newIdempotencyKey()
    sent.current = { key, body: text }
    setBusy(true)
    try {
      const outcome = await sendEquipmentWrite('/equipment-scenarios/save', body, key)
      if (!outcome.ok) {
        // 아무것도 저장하지 않은 거부 — 그 자리에 고칠 입력이 없어 알림창 · Alarm 으로만(지금 queue_flash popup_only).
        alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: outcome.message })], currentPage())
        if (!outcome.lost) sent.current = null
        return
      }
      sent.current = null
      alertsStore.getState().ingest(outcome.reply.notices.map(noticeAlert), currentPage())
      // 쌍을 든 탭은 저장한 새 리비전으로 옮긴다(지금 앱 — 저장한 세션이 새 리비전으로).
      followPair(queryClient, outcome.reply.follow)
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
      await moveEquipmentPair(queryClient, latest.scenario_id, latest.schedule_revision_id, true)
      props.onClose()
    } catch (error) {
      alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: errorText(error, '불러오지 못했습니다.') })], currentPage())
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

// Purpose: 사이드바 「조회 조건」 팝업 둘 — 시나리오 · 리비전(지금 scenario_status 팝업.
// 구획 「불러오기 · 새 리비전 저장」, 불러오기 구획은
// 머리 「올라와 있음」 줄 · 적용 전 편집 줄 · 시나리오 고르기 · 리비전 라디오와 캡션 · 「시나리오 관리에서 이름 바꾸기」 · 끝 아래 줄
// (「변경을 버리고 불러오기」 확인 · 「불러오기」 맨 앞), 저장 구획은 이 탭의 두 화면 편집본을 한 리비전으로)과 조회기간(달 판 · 빠른 선택 · 「적용」).
// 글 · 목록은 서버가 짓고(결정 4), 불러오기 · 저장 · 적용은 이 탭의 리비전 · 조회기간을 바꾼다(결정 7).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { ApiError, useMe } from '../api/client.ts'
import {
  activateLoaded,
  confirmLoad,
  discardScenarioEdits,
  forgetEditCopies,
  needsDiscard,
  saveScenarioRevision,
  useScenarioEdits,
  type SaveNotice,
  type ScenarioEditsState,
} from '../api/scenarioEdits.ts'
import { noticeAlert, usePeriodBounds, useScenarioPicker } from '../api/scenarioMgmt.ts'
import { alertsStore, currentPage } from '../state/alerts.ts'
import { writeScreenValue } from '../state/screenValues.ts'
import { appStore, useApp } from '../state/app.ts'
import { homeStore } from '../state/home.ts'
import { takeScenarioPopupPreselect } from '../state/scenarioPopup.ts'
import { readStandardTargetPreset } from '../screens/standard_target_capa/conditions.ts'
import { MonthRangePicker } from '../ui/stlike/MonthRangePicker.tsx'
import { clampRange, fromNumber, toNumber } from '../ui/stlike/monthRange.ts'
import { Dialog } from '../ui/kit/Dialog.tsx'
import { LoadingLine } from '../ui/kit/StateLine.tsx'
import { Badge, Caption, Checkbox, Notice, Radio, Segmented, Select, StButton, TextArea, TextInput } from '../ui/stlike/stlike.tsx'
import { EquipmentPopup } from './EquipmentPopup.tsx'

export type ConditionSlug = 'scenario' | 'period' | 'equipment'

/** 「새 리비전 저장」 구획 — 지금 `_render_revision_save`: 적용 전 편집 줄 · 버리고 저장 확인 · 새 리비전명 · 변경 메모 · 저장 단추.
 *  저장은 이 탭의 두 화면 편집본(생산 계획 · 기준 정보)을 한 리비전으로 싣고, 그 리비전을 올린다. */
function SaveSection(props: { state: ScenarioEditsState; onSaved: () => void }) {
  const { state } = props
  const texts = state.texts
  const queryClient = useQueryClient()
  const revision = useApp((app) => app.revision)
  const period = useApp((app) => app.period)
  const [name, setName] = useState('')
  const [note, setNote] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [line, setLine] = useState<{ text: string; kind: 'info' | 'warning' | 'error' } | null>(null)

  const submit = async () => {
    if (busy) return
    setBusy(true)
    setLine(null)
    try {
      // 표준 목표 여섯 칸(B04) — 이 탭이 이 리비전에서 표준 목표 화면을 열어 푼 값(없으면 null — 불러온 프리셋 그대로).
      const standardTarget = readStandardTargetPreset(revision)
      // 공정 필터 — 이 탭의 HOME 판정 대상 포함 목록(지금 capture_scenario_preset 의 세션 공정 선택 · 고치지 않았으면 null).
      const include = homeStore.getState().include
      const reply = await saveScenarioRevision(revision, period, {
        name,
        note,
        discard_confirmed: confirmed,
        standard_target: standardTarget,
        include,
      })
      if (reply.refusal) {
        setLine({ text: reply.refusal.text, kind: reply.refusal.code === 'pending' ? 'warning' : 'error' })
        return
      }
      if (!reply.saved) {
        if (reply.notice) setLine({ text: reply.notice.text, kind: 'info' })
        return
      }
      const notes = [reply.notice, reply.warning].filter((item): item is SaveNotice => Boolean(item))
      alertsStore.getState().ingest(
        notes.map((item) => noticeAlert({ kind: item.kind, text: item.text, goto: item.goto ?? null, target: item.target ?? null })),
        currentPage(),
      )
      if (reply.revision_id) {
        // 서버가 저장한 리비전 위에 새로 연 생산 계획 편집본을 그 리비전 키에 심는다(글 표는 앞 편집본 것) — 생산 계획 화면이
        // 옛 번호로 다시 묻지 않게.
        const before = queryClient.getQueryData<{ texts?: unknown }>(['load_conversion', 'ws', revision])
        if (reply.ws && before?.texts) {
          queryClient.setQueryData(['load_conversion', 'ws', reply.revision_id], { ...reply.ws, texts: before.texts })
        }
        appStore.getState().saved(reply.revision_id, period ?? [0, 0])
      }
      forgetEditCopies(queryClient, reply.revision_id ?? null)
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
      props.onSaved()
    } catch (error) {
      setLine({ text: error instanceof ApiError ? (error.detail ?? '저장하지 못했습니다.') : '저장하지 못했습니다.', kind: 'error' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="cnd-save" data-key="sidebar_revision_save">
      {state.pending.length ? (
        <>
          <Caption>
            <Badge color="orange">{texts.savePendingBadge}</Badge> {state.pending.join(', ')}
          </Caption>
          <Checkbox
            label={texts.saveDiscardLabel}
            help={texts.saveDiscardHelp}
            checked={confirmed}
            onChange={setConfirmed}
            name="sidebar_save_discards_pending_edits"
          />
        </>
      ) : null}
      <TextInput label={texts.saveName} value={name} placeholder={texts.saveNamePlaceholder} onChange={setName} name="sidebar_revision_name" />
      <TextArea label={texts.saveNote} value={note} onChange={setNote} height={80} name="sidebar_revision_note" />
      <div className="cnd-actions">
        <StButton kind="primary" icon={texts.saveButton.icon} busy={busy} help={texts.saveHelp} name="sidebar_revision_save_submit" onClick={submit}>
          {texts.saveButton.label}
        </StButton>
      </div>
      {line ? <Notice kind={line.kind}>{line.text}</Notice> : null}
    </div>
  )
}

function ScenarioPopup(props: { onClose: () => void; onManagement: (() => void) | null }) {
  const queryClient = useQueryClient()
  const revision = useApp((state) => state.revision)
  // HOME 주요 Case 칩이 미리 고른 짝(지금 open_scenario_dialog_on — 「불러오기」 구획으로).
  const [preselect] = useState(takeScenarioPopupPreselect)
  const [scenario, setScenario] = useState<string | null>(preselect?.scenario ?? null)
  const [picked, setPicked] = useState<string | null>(preselect?.revision ?? null)
  const [failure, setFailure] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<string | null>(preselect ? 'load' : null)
  const [discard, setDiscard] = useState(false)
  const picker = useScenarioPicker({ revision, period: null }, scenario, true)
  const edits = useScenarioEdits(revision, true)
  const data = picker.data
  const state = edits.data
  const chosen = picked && data?.revisions.some((item) => item.id === picked) ? picked : (data?.seed ?? null)
  // 저장하지 않은 편집이 있으면 저장 구획으로 연다(지금 open_scenario_dialog — 남기려는 사람이 먼저 할 일이 저장이다).
  const modes = state?.can_save ? state.texts.modes : null
  const shown = modes ? (mode === 'load' ? modes[0] : mode && modes.includes(mode) ? mode : state?.unsaved ? modes[1] : modes[0]) : null
  const saving = Boolean(modes && shown === modes[1])
  const gated = needsDiscard(state)
  // 팝업이 떠 있는 동안 참 — 보내는 중인 칸 고침을 기다리다 팝업을 닫으면 그 불러오기를 그만둔다(confirmLoad wanted).
  const present = useRef(true)
  useEffect(() => {
    present.current = true
    return () => {
      present.current = false
    }
  }, [])

  // 「편집 되돌리기」 — 그 탭의 저장하지 않은 편집(두 화면)을 버리고 올라와 있는 리비전 그대로 둔다(지금 scenario_status
  // `discard_unsaved_scenario_changes` → 「저장하지 않은 편집을 버렸습니다.」 · 팝업 닫기).
  const reset = async () => {
    if (!state) return
    setBusy(true)
    setFailure(null)
    try {
      await discardScenarioEdits(queryClient)
      if (state.texts.reset_done) {
        alertsStore.getState().ingest([noticeAlert({ kind: 'success', text: state.texts.reset_done })], currentPage())
      }
      props.onClose()
    } catch (error) {
      setFailure(error instanceof ApiError ? (error.detail ?? '되돌리지 못했습니다.') : '되돌리지 못했습니다.')
    } finally {
      setBusy(false)
    }
  }

  const load = async () => {
    if (!chosen || !data || (gated && !discard)) return
    setBusy(true)
    setFailure(null)
    try {
      const done = await confirmLoad(queryClient, data.picked, chosen, gated && discard, () => present.current)
      if (!done) return
      // 확인한 불러오기 — 서버 편집본(두 화면)을 먼저 버린다(지금 load_saved_revision 이 활성 시나리오를 새로 짓는 것).
      if (gated) await discardScenarioEdits(queryClient)
      activateLoaded(queryClient, done)
      alertsStore.getState().ingest(done.notices.map(noticeAlert), currentPage())
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
      props.onClose()
    } catch (error) {
      setFailure(error instanceof ApiError ? (error.detail ?? '불러오지 못했습니다.') : '불러오지 못했습니다.')
    } finally {
      setBusy(false)
    }
  }

  // 고른 뒤 아래서 누른다 — 「불러오기」 · 「변경을 버리고 불러오기」 확인 · 거절 글은 팝업 아래 작업 줄(붙박이 — 리비전이 많아 몸이 굴러도
  // 창 아래 끝에 선다) 맨 앞(보드 답 D2-POPUP P3 · G-08 · 규격 K1).
  const loadRow =
    data && !data.empty && !(saving && state) ? (
      <>
        {failure ? <Notice kind="error">{failure}</Notice> : null}
        {gated && state ? (
          <Checkbox label={state.texts.discard} checked={discard} onChange={setDiscard} name="sidebar_discard_unsaved_changes" />
        ) : null}
        <div className="cnd-actions">
          <StButton
            kind="primary"
            icon="download"
            busy={busy}
            disabled={!chosen || (gated && !discard)}
            help={!chosen ? data.texts.no_revision_help : gated && !discard ? (state?.texts.discard_lock ?? null) : null}
            name="sidebar_load_revision"
            onClick={load}
          >
            {data.texts.load}
          </StButton>
          {state?.unsaved && state.texts.reset ? (
            <StButton icon="restart_alt" busy={busy} help={state.texts.reset_help ?? null} name="sidebar_reset_active_scenario" onClick={reset}>
              {state.texts.reset}
            </StButton>
          ) : null}
        </div>
      </>
    ) : null

  return (
    <Dialog
      look="stl"
      size="md"
      title={data?.title ?? '시나리오·리비전'}
      icon="layers"
      open
      onClose={props.onClose}
      name="sidebar_scenario_dialog"
      footer={loadRow}
    >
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
              {modes && shown ? (
                <Segmented label="구획" labelHidden options={modes} value={shown} onChange={setMode} name="sidebar_scenario_dialog_mode" />
              ) : null}
              {saving && state ? (
                <SaveSection state={state} onSaved={props.onClose} />
              ) : (
                <>
                  {state?.pending.length ? (
                    <Caption>
                      <Badge color="orange">{state.texts.savePendingBadge}</Badge> {state.pending.join(', ')}
                      {state.texts.pending_notice}
                    </Caption>
                  ) : null}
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
          )}
        </>
      ) : picker.isError ? (
        <Notice kind="error">불러오지 못했습니다</Notice>
      ) : (
        <LoadingLine />
      )}
    </Dialog>
  )
}

function PeriodPopup(props: { onClose: () => void }) {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const bounds = usePeriodBounds({ revision, period: null }, true)
  const data = bounds.data
  return (
    <Dialog look="stl" size="sm" title={data?.title ?? '조회기간'} icon="date_range" open onClose={props.onClose} name="sidebar_period_dialog">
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
      ) : bounds.isPending ? (
        <LoadingLine />
      ) : null}
    </Dialog>
  )
}

export function ConditionPopups(props: { open: ConditionSlug | null; activeScreen: string; onClose: () => void; onGo: (screen: string) => void }) {
  const me = useMe()
  // 화면 판정 — 「이 등급으로 보기」 를 따르는 화면 등급(지금 viewer_can). 옛 서버 답(screen_grade 없음)은 실제 등급.
  const canRename = me.data ? (me.data.screen_grade ?? me.data.grade) !== 'viewer' : false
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
  if (props.open === 'equipment') return <EquipmentPopup activeScreen={props.activeScreen} onClose={props.onClose} />
  return null
}


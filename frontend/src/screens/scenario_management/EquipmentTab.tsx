// Purpose: 「설비 시나리오」 탭 — 설비 시나리오 표(이름 · 상태 · 최신 · 리비전 수 · 저장된 배치 차이 · 올라와 있음) · 「설비 시나리오」 고르기 · 리비전 표 · 수 줄 · 「리비전」 고르기 · 「이 리비전 불러오기」 팝오버.
// 고른 쌍은 이 탭의 브라우저 값
// (결정 7 — id 둘)이고, 불러오기는 서버가 합쳐지는지 본 뒤 바꾼다 — 바꾼 쌍은 모든 창구 요청에 실려(api/client.ts) 설비 화면 ·
// 계산 · 저장이 그 쌍을 따른다. 저장하지 않은 설비 편집이 있으면 「변경을 버리고 불러오기」 확인을 받는다. 설비 시나리오 쓰기
// 여섯(이름 · 배치 차이 지우기 · 되돌리기 · 새 시나리오 · 리비전명 · 공식 지정)과 옛 배포 흔적 이어 쓰기는 EquipmentWrites —
// 쓰기 뒤 리비전 상자를 새 리비전에 두고, 이 탭이 그 시나리오를 보고 있고 미저장 편집이 없으면 쌍도 옮긴다(서버 follow).
// 거절은 탭 맨 위 칸과 알림창에 선다(지금 `_refused`).
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { ARCHIVE_KEY } from '../../api/equipmentArchive.ts'
import { TOOLS_KEY, useEquipmentTools, type ClearToken, type EquipmentTools, type WriteOutcome } from '../../api/equipmentScenario.ts'
import {
  discardEquipmentEdits,
  equipmentViewPath,
  fetchEquipmentActivation,
  noticeAlert,
  useEquipmentEdits,
  useEquipmentView,
} from '../../api/scenarioMgmt.ts'
import type { AlertNote, TableBlock } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { blockPointer, DataTable } from '../../ui/DataTable.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Checkbox, Notice as Place, Popover, Select, StButton } from '../../ui/stlike/stlike.tsx'
import { announce, errorText, SCREEN, TITLE } from './common.ts'
import { ArchiveWrites } from './EquipmentArchive.tsx'
import { EquipmentCompare } from './EquipmentCompare.tsx'
import { LegacyTrace, RevisionWrites, ScenarioWrites } from './EquipmentWrites.tsx'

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
  const [refused, setRefused] = useState<string | null>(null)
  const queryClient = useQueryClient()
  const view = useEquipmentView(pair, picked, true, version)
  const edits = useEquipmentEdits(props.active)
  const gated = Boolean(edits.data?.unsaved)
  const data = view.data
  const texts = data?.texts ?? {}
  const revisionItemsNow = data?.revisions ?? []
  const revisionNow =
    revisionPick && revisionItemsNow.some((item) => item.id === revisionPick) ? revisionPick : (data?.revision_default ?? null)
  // 「배치 차이 모두 지우기」 확인 체크(켠 값 — 그 시나리오 최신에 묶임)는 이 탭이 쥔다 — 다시 받는 순간 실어 보내(질의 키 밖) 그 사이
  // 최신이 바뀌었으면 체크가 풀린 까닭을 받는다(지금 CLEAR_LAYOUT_AGREED_KEY → clear_layout_unchecked_notice). 까닭 한 줄은 한
  // 회차만 선다 — 사람의 다음 조작(시나리오 · 리비전 고르기 · 체크 · 쓰기)까지. 지울 것이 남았으면 팝오버 안 체크 칸 위, 단추째
  // 사라졌으면 고르기 줄 아래 칸. 같은 누름이 부른 다시 받기(목록 · 확인 글)는 걷지 않는다.
  const [clearHeld, setClearHeldState] = useState<ClearToken | null>(null)
  const clearSeen = useRef<ClearToken | null>(null)
  const setClearHeld = (token: ClearToken | null) => {
    clearSeen.current = token
    setClearHeldState(token)
  }
  const [clearNote, setClearNote] = useState<{ text: string; clearable: boolean } | null>(null)
  // 이 탭이 보관을 누른 시나리오와 그때의 세대 — 답이 와 세대가 오를 때까지 「견주기」 가 그것을 기준으로 부르지 않는다(그 뒤는 목록을 다시
  // 받는 동안의 잠금이 잇는다).
  const [archiving, setArchiving] = useState<{ scenario: string; version: number } | null>(null)
  // 새로 받은 확인 글마다(지금 회차) — 쥔 체크가 그 시나리오 · 최신의 것이 아니면 놓고, 실어 보낸 체크 값으로 체크가 풀린 까닭이
  // 실려 왔으면 그 한 줄을 세운다.
  const onToolsAnswer = (answer: EquipmentTools, sent: ClearToken | null) => {
    const scenario = answer.scenario
    const held = clearSeen.current
    const ready = scenario?.clear?.kind === 'ready' ? scenario.clear : null
    if (held && (!ready || ready.token.scenario !== held.scenario || ready.token.latest !== held.latest)) setClearHeld(null)
    const unchecked = sent ? (scenario?.clear_unchecked ?? null) : null
    if (unchecked) setClearNote({ text: unchecked, clearable: Boolean(scenario?.clearable) })
  }
  const tools = useEquipmentTools(
    pair,
    data?.picked ?? null,
    revisionNow,
    props.active && Boolean(data),
    version,
    () => clearSeen.current,
    onToolsAnswer,
  )

  // 쓰기 뒤 — 알림창(성공 · 경고)과, 그 시나리오를 보던 탭의 쌍 옮기기, 리비전 상자를 새 리비전에. 거절은 탭 맨 위 칸 + 알림창.
  // 서버가 답했으면 결과가 무엇이든 팝오버를 닫고 다시 받는다(지금 _written · _refused — 세대를 올려 칸을 새로 세운다).
  const onWriteDone = (outcome: WriteOutcome, close: () => void): string | null => {
    if (!outcome.ok) setArchiving(null)
    if (!outcome.ok && outcome.lost) {
      // 답을 받지 못했다(서버가 썼는지 모름) — 팝오버 · 확인 체크 · 칸을 그대로 두어 같은 내용으로 다시 누르면 같은 열쇠로 첫 쓰기의
      // 답을 받게 한다(EquipmentWrites useWrite). 다시 받지 않는다 — 확인 글 값(token)이 바뀌면 칸이 새로 서 같은 쓰기를 다시 보낼 수 없다.
      setClearNote(null)
      setRefused(outcome.message)
      alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: outcome.message })], { title: TITLE, href: SCREEN })
      return null
    }
    if (!outcome.ok && (outcome.code === 'unchecked' || outcome.code === 'unchecked_gone')) {
      // 체크를 켠 사이 그 시나리오 최신이 바뀌어 누름을 쓰지 않았다 — 지금은 그 회차에 체크가 풀린 새 칸과 까닭 한 줄을 그리고
      // 알림창 · 탭 맨 위 거절 칸에는 내지 않는다. 지울 것이 남았으면 팝오버를 연 채(체크 칸 위), 단추째 사라졌으면 고르기 줄 아래.
      setClearHeld(null)
      setClearNote({ text: outcome.message, clearable: outcome.code === 'unchecked' })
      if (outcome.code === 'unchecked_gone') close()
      void queryClient.invalidateQueries({ queryKey: ['scenario_management', 'equipment'] })
      void queryClient.invalidateQueries({ queryKey: TOOLS_KEY })
      return null
    }
    // 다른 쓰기(성공 · 거절)는 지금 _written · _refused 처럼 쥔 확인 체크를 놓는다(CLEAR_LAYOUT_AGREED_KEY pop · 체크 key 의 세대 올림).
    setClearNote(null)
    setClearHeld(null)
    if (!outcome.ok) {
      setRefused(outcome.message)
      alertsStore.getState().ingest([noticeAlert({ kind: 'error', text: outcome.message })], { title: TITLE, href: SCREEN })
      close()
      setVersion((before) => before + 1)
      return null
    }
    const { reply } = outcome
    const beside = reply.notices.filter((item) => item.place === 'beside')
    if (beside.length && beside.length === reply.notices.length) return beside.map((item) => item.text).join(' ')
    setRefused(null)
    announce(reply.notices)
    if (reply.pick_revision) setRevisionPick(reply.pick_revision)
    if (reply.follow) {
      appStore.getState().setEquipment({ scenario: reply.follow.scenario_id, revision: reply.follow.schedule_revision_id })
      void queryClient.invalidateQueries({ predicate: (query) => !STABLE_KEYS.has(String(query.queryKey[0])) })
    } else {
      // 설비 시나리오 목록 · 공식 발행이 바뀌었다 — 그 목록을 읽는 다른 화면 값도 다시 받게(머리 띠 · 설비 시나리오 줄 · 저장 안 한 편집
      // 때문에 옛 리비전에 남은 탭의 잠금).
      void queryClient.invalidateQueries({ queryKey: ['shell'] })
      void queryClient.invalidateQueries({ queryKey: ['equipment'] })
      void queryClient.invalidateQueries({ queryKey: ['available_equipment_status'] })
    }
    close()
    setVersion((before) => before + 1)
    return null
  }

  // 다른 시나리오를 고른 뒤 그 값이 오기 전(앞 값을 쥔 동안)에는 불러오기 · 쓰기를 잠근다 — 앞 시나리오에 닿지 않게.
  const settling = view.isPlaceholderData
  const chosenScenario = data?.picked ?? null
  const leaving = archiving !== null && archiving.version === version && archiving.scenario === chosenScenario

  // 견주던 리비전이 사라졌다(남이 보관 · 영구 삭제) — 시나리오 목록과 그 확인 글을 다시 받는다.
  const reloadList = useCallback(() => {
    for (const queryKey of [['scenario_management', 'equipment'], TOOLS_KEY, ARCHIVE_KEY]) void queryClient.invalidateQueries({ queryKey })
  }, [queryClient])

  useEffect(() => {
    if (!data || !props.active) return
    const notes = (data.blocks[`${VIEW}/alerts`] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [data, props.active])

  if (view.isError) return <Place kind="error">{errorText(view.error)}</Place>
  if (!data) return view.isLoading ? <LoadingLine /> : null
  if (data.empty) return <Caption>{data.empty}</Caption>
  const scenarios = data.blocks[`${VIEW}/scenarios`] as TableBlock | undefined
  const revisions = data.blocks[`${VIEW}/revisions`] as TableBlock | undefined
  const revisionItems = data.revisions ?? []
  const chosenRevision =
    revisionPick && revisionItems.some((item) => item.id === revisionPick) ? revisionPick : (data.revision_default ?? null)
  const scenarioName = data.scenarios.find((item) => item.id === chosenScenario)?.name ?? ''
  // 표 도구 막대 CSV — 설비 화면 내려받기 등급부터(지금 grade_ui.toolbar_scope). 지금 보이는 값을 낸 주소(서버가 고른 시나리오)로 다시 짓는다.
  const csvSource = data.export ? equipmentViewPath(pair, data.picked ?? null) : null
  const revisionNo = revisionItems.find((item) => item.id === chosenRevision)?.no

  const load = async (close: () => void) => {
    if (!chosenScenario || (gated && !discard)) return
    setBusy(true)
    setFailure(null)
    try {
      const done = await fetchEquipmentActivation(chosenScenario, chosenRevision)
      // 확인한 불러오기 — 저장하지 않은 설비 편집(설비 마스터 · Space 배치)을 먼저 버린다(지금 DISCARD_KEY).
      if (gated) {
        await discardEquipmentEdits(done.scenario_id)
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

  const toolData = !settling && tools.data && tools.data.scenario?.id === chosenScenario ? tools.data : undefined

  return (
    <div className="smg-equipment" data-key="equipment_scenario_tab">
      {refused ? <Place kind="error">{refused}</Place> : null}
      <LegacyTrace key={`legacy-${version}`} tool={tools.data?.legacy ?? null} onDone={onWriteDone} />
      {scenarios ? (
        <DataTable
          screen={SCREEN}
          name="equipment_scenarios"
          table={scenarios}
          label="설비 시나리오"
          csv={csvSource ? { src: csvSource, ptr: blockPointer(`${VIEW}/scenarios`) } : null}
        />
      ) : null}
      <div className="smg-actions smg-bottom">
        <Select
          label={texts.scenario ?? '설비 시나리오'}
          options={data.scenarios.map((item) => ({ value: item.id, label: item.name }))}
          value={chosenScenario}
          onChange={(value) => {
            setPicked(value)
            setRevisionPick(null)
            setClearNote(null)
          }}
          name="equipment_scenario_manage_scenario"
        />
        {toolData ? (
          <ScenarioWrites
            tools={toolData}
            generation={version}
            onDone={onWriteDone}
            clear={{
              held: clearHeld,
              set: (token) => {
                setClearHeld(token)
                setClearNote(null)
              },
              notice: clearNote?.clearable ? clearNote.text : null,
            }}
          />
        ) : null}
        <ArchiveWrites
          pair={pair}
          scenario={settling ? null : chosenScenario}
          active={props.active}
          generation={version}
          onArchive={(scenario) => setArchiving({ scenario, version })}
          onDone={onWriteDone}
          onRestored={(id) => {
            setPicked(id)
            setRevisionPick(null)
          }}
        />
      </div>
      {/* 단추째 사라진 회차의 까닭 자리(지금 고르기 줄 아래 늘 서 있는 칸 — 알림이 생기고 빠져도 아래 줄이 밀리지 않는 빈 칸). */}
      {clearNote && !clearNote.clearable ? (
        <div data-key="equipment_scenario_manage_clear_layout_gone">
          <Place kind="warning" icon="sync_problem">
            {clearNote.text}
          </Place>
        </div>
      ) : null}
      {revisions ? (
        <>
          {/* 표 도구 막대 띄움 — 막대가 표 위로 솟아 바로 위 줄 오른쪽 끝 팝오버 단추(「시나리오 이름 바꾸기」)를 덮지 않게(지금
              REVISION_TABLE_TOOLBAR_CLEARANCE — st.space 24px). */}
          <div className="capa-table-room" aria-hidden="true" />
          <DataTable
            screen={SCREEN}
            name="equipment_revisions"
            table={revisions}
            label="리비전"
            csv={csvSource ? { src: csvSource, ptr: blockPointer(`${VIEW}/revisions`) } : null}
          />
          {data.count_line ? <Caption>{data.count_line}</Caption> : null}
          <Select
            label={texts.revision ?? '리비전'}
            options={revisionItems.map((item) => ({ value: item.id, label: item.label }))}
            value={chosenRevision}
            onChange={(value) => {
              setRevisionPick(value)
              setClearNote(null)
            }}
            name="equipment_scenario_manage_revision"
          />
          <div className="smg-actions">
            <Popover label={texts.load ?? '이 리비전 불러오기'} icon="download" name="equipment_scenario_manage_load" disabled={settling}>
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
            {toolData && toolData.revision?.id === chosenRevision ? (
              <RevisionWrites tools={toolData} generation={version} onDone={onWriteDone} />
            ) : null}
          </div>
          {chosenScenario ? (
            <EquipmentCompare
              base={{ scenario: chosenScenario, revision: chosenRevision }}
              newest={revisionItems.every((item) => item.no <= (revisionNo ?? 0))}
              active={props.active && !settling && !leaving}
              version={version}
              onGone={reloadList}
            />
          ) : null}
        </>
      ) : data.empty_revisions ? (
        <Caption>{data.empty_revisions}</Caption>
      ) : null}
    </div>
  )
}

// Purpose: 「Capa 시나리오」 탭 — 「시나리오 작업」 고르기(목록 관리 · 복제 · 월 머지 · 연도 Shift · 부대공정 얹기 — 등급 · 활성 판에 따라 서버가 고른 목록) · 「저장 전 변경 n건」 알약 · 복제 대상 값 글(줄 오른쪽 끝)과 그 작업의 본문.
// 목록 초안(이름 · 차례 고침 · 연 줄 · 고른 리비전)은 브라우저 화면 값이다(아침 물음 Q2 권장 「가」) — 바뀔 때마다
// 서버가 지금 저장본에 맞춘 표 · 수 · 막힘을 준다(`POST /scenario-mgmt/list`).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo } from 'react'
import {
  CHECK_TARGET_KIND,
  EMPTY_DRAFT,
  useCloneCaption,
  useListView,
  type ListBlock,
  type ListDraft,
  type ScenarioView,
} from '../../api/scenarioMgmt.ts'
import type { GotoTarget } from '../../api/types.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { Badge, Caption, Segmented } from '../../ui/stlike/stlike.tsx'
import { ClonePanel } from './ClonePanel.tsx'
import { announce, block, SCREEN, splitIcon } from './common.ts'
import { ExtraPanel } from './ExtraPanel.tsx'
import { ListManagement } from './ListManagement.tsx'
import { MergePanel } from './MergePanel.tsx'
import { ShiftPanel } from './ShiftPanel.tsx'

const LIST_MODE = '목록 관리'
const CLONE_MODE = '복제'
const SHIFT_MODE = '연도 Shift'
const MERGE_MODE = '월 머지'
const EXTRA_MODE = '부대공정 얹기'
const SIDE_CHECK = '점검'

/** 「그 화면으로」 가 적어 둔 대상(알림 줄이 든 시나리오 · 리비전 + 누른 때). */
export type GotoArrival = GotoTarget & { at: number }

function sameDraft(a: ListDraft, b: ListDraft): boolean {
  return JSON.stringify(a) === JSON.stringify(b)
}

export function CapaTab(props: { view: ScenarioView }) {
  const { view } = props
  const queryClient = useQueryClient()
  const revision = useApp((state) => state.revision)
  const [mode, setMode] = useScreenValue<string>(SCREEN, 'mode', LIST_MODE)
  const [draft, setDraft] = useScreenValue<ListDraft>(SCREEN, 'draft', EMPTY_DRAFT)
  const [version, setVersion] = useScreenValue<number>(SCREEN, 'list_version', 0)
  const modes = view.ui.modes
  const current = modes.includes(mode) ? mode : LIST_MODE
  const listMode = current === LIST_MODE
  const listed = useListView({ revision, period: null }, draft, listMode, version)
  const caption = useCloneCaption({ revision, period: null }, current === CLONE_MODE)

  // 서버가 맞춘 초안(연 줄 · 고른 리비전 씨앗 · 사라진 고침을 뺀 것)을 이 화면 초안으로 — 같은 답은 새 키에도 심어
  // 다시 묻지 않는다.
  useEffect(() => {
    const data = listed.data
    if (!data || listed.isPlaceholderData) return
    if (data.gone > 0) {
      announce([{ kind: 'warning', text: `그 사이 보관 · 삭제된 시나리오의 고침 ${data.gone.toLocaleString()}건을 버렸습니다.` }])
    }
    if (!sameDraft(data.draft, draft)) {
      queryClient.setQueryData(['scenario_management', 'list', revision, data.draft, version], { ...data, gone: 0 })
      setDraft(data.draft)
    }
  }, [listed.data, listed.isPlaceholderData, draft, setDraft, queryClient, revision, version])

  // 경고 줄 「그 화면으로」 의 대상 — 이 탭 · 목록 관리 · 「점검」 칸을 열고 그 시나리오 · 리비전을 고른다(지금 alert_center
  // `_on_goto` → `queue_check_target` → `_aim_at_check_target`). 한 번 쓰고 비운다 — 같은 줄을 다시 누르면 다시, 손으로 연
  // 「점검」 칸은 고름을 옮기지 않는다. 그 사이 보관 · 삭제된 시나리오면 조용히 버린다(연 시나리오 · 고름은 그대로).
  const [arrival, setArrival] = useScreenValue<GotoArrival | null>(SCREEN, 'goto_target', null)
  useEffect(() => {
    if (!arrival || arrival.kind !== CHECK_TARGET_KIND) return
    const capa = view.ui.tabs.find((text) => splitIcon(text).label === 'Capa 시나리오')
    if (capa) writeScreenValue(SCREEN, 'tab', capa)
    if (!listMode) {
      setMode(LIST_MODE)
      return
    }
    const data = listed.data
    if (!data || listed.isPlaceholderData) return
    setArrival(null)
    writeScreenValue(SCREEN, 'side', SIDE_CHECK)
    writeScreenValue(SCREEN, 'side_collapsed', false)
    const ids = block<ListBlock>(data.blocks, 'list')?.ids ?? []
    if (!ids.includes(arrival.scenario)) return
    setDraft({ ...draft, opened: arrival.scenario, picked: arrival.revision })
  }, [arrival, setArrival, listMode, setMode, listed.data, listed.isPlaceholderData, draft, setDraft, view.ui.tabs])

  const pending = listed.data?.pending ?? view.pending
  const refresh = useMemo(
    () => () => {
      setVersion(version + 1)
      void queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    },
    [queryClient, setVersion, version],
  )

  return (
    <div className="smg-capa" data-key="scenario_capa_tab">
      <div className="smg-mode-row">
        <Segmented label="시나리오 작업" labelHidden options={modes} value={current} onChange={setMode} name="scenario_page_mode" />
        {listMode && pending > 0 ? (
          <Badge color="orange" icon="edit_note">
            저장 전 변경 {pending.toLocaleString()}건
          </Badge>
        ) : null}
        {current === CLONE_MODE && caption.data ? <Caption className="smg-row-value">{caption.data.caption}</Caption> : null}
      </div>
      {listMode ? (
        <ListManagement view={view} listed={listed.data} draft={draft} setDraft={setDraft} refresh={refresh} />
      ) : current === CLONE_MODE ? (
        <ClonePanel texts={view.ui.texts} />
      ) : current === SHIFT_MODE ? (
        <ShiftPanel texts={view.ui.texts} canCreate={view.ui.can.create} />
      ) : current === MERGE_MODE ? (
        <MergePanel texts={view.ui.texts} canCreate={view.ui.can.create} />
      ) : current === EXTRA_MODE ? (
        <ExtraPanel texts={view.ui.texts} />
      ) : (
        <Caption>{view.ui.texts.next_wave}</Caption>
      )}
    </div>
  )
}

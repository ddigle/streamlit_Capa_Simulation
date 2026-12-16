// Purpose: 설비 마스터 탭 — 지금 equipment_master_tab 의 꼴.
// 맨 위 줄(표 고르기 · 설비 시나리오 알약 · 저장 전 변경 수) → 잠긴 회차의 「배치 잠김」 표지(풍선이 까닭) → 테두리 하나 안
// 두 칸(MasterFrame — 왼쪽: 불러오기 줄(Loader — 줄 끝 메뉴 「엑셀·CSV」 · 빈 상자) + 39칸 표(MasterGrid) 또는 작은 편집표(기존
// 보유대수 — Baseline) / 오른쪽: 칸막이 ·
// 「호기 상세 · 새 호기 · 저장 전 변경 · 저장 이력」 고르기 · 본문). 편집본은 서버가 번호 뒤에 들고(결정 7 — /equipment/drafts),
// 칸 고침 · 붙여넣기 · 한꺼번에 고치기 · 지우기 · 되살리기 · 「호기 추가」 · 되돌리기는 지금 op 낱말 그대로 보내 바뀐 줄만 받는다.
// 표 · 상세 조작 결과는 알림창 · Alarm 으로만(지금 queue_flash popup_only), 막힌 「호기 추가」 · 가져오기 못 찾음은 그 칸 머리,
// 저장 결과 · 거절은 저장 단추 아래(같은 글이 알림창에도). 비가동 일정 작은 편집표 · 메뉴 「엑셀·CSV」 · 팝업 「엑셀·CSV로
// 한꺼번에」 는 부품 파일(DowntimeTable · DataMenu · ImportDialog)이고, 「한 단계 되돌리기」 는 …/undo 창구(일괄 삭제 되살리기 ·
// 적용 전 비가동 편집 먼저 넣기)로 보낸다.
import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { EQUIPMENT_RELOADED_EVENT, followPair, moveEquipmentPair, noteEquipmentEdits } from '../../api/equipmentScenario.ts'
import { invalidateSharedData } from '../../api/queries.ts'
import { lostAnswer, ResendKey } from '../../api/write.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { localEditsStore, useDropLocalEditsOnUnmount } from '../../state/localEdits.ts'
import { rebuiltNoticeId } from '../../state/rebuiltNotice.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { Help } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Badge, Notice, Help as StlHelp } from '../../ui/stlike/stlike.tsx'
import { Help as TipHelp } from '../../ui/Tip.tsx'
import { DRAFT_MOVED_EVENT, DRAFT_REOPENED_EVENT, isDraftMoved, SCREEN, send, type ViewData } from './api.ts'
import { Baseline } from './Baseline.tsx'
import { Segmented } from './controls.tsx'
import { DataMenu } from './DataMenu.tsx'
import { DowntimeTable } from './DowntimeTable.tsx'
import { IMPORT_ASK } from './FirstData.tsx'
import { noteTableSwitch } from './gridCarry.ts'
import { ImportDialog } from './ImportDialog.tsx'
import { Loader, type LoadBody } from './Loader.tsx'
import { MasterChanges } from './MasterChanges.tsx'
import { MasterGrid } from './MasterGrid.tsx'
import { initialFold, MasterFrame } from './MasterSide.tsx'
import {
  flash,
  MT,
  SIDES,
  TABLES,
  type ChangesPayload,
  type CopyReply,
  type DraftPayload,
  type FlashKind,
  type LayoutInfo,
  type HeadMark,
  type HeadMarks,
  type LoaderPayload,
  type MasterRow,
  type NewDraft,
  type OpsReply,
  type SideName,
  type Summary,
  type TableName,
} from './masterTypes.ts'
import { NewUnit } from './NewUnit.tsx'
import { SaveHistory } from './SaveHistory.tsx'
import { staleTable, type SideReply, type Unapplied } from './tables.ts'
import { TITLE } from './text.ts'
import { UnitDetail } from './UnitDetail.tsx'
import './master.css'

// 머리 변경 칩 맨 위 글 — 지금 change_summary 의 작은 편집표 줄(「가용설비 적용 전」).
const SMALL_EDITS_TOP = '가용설비 적용 전'

const T = {
  table: '표',
  changes: '저장 전 변경',
  unmerged: '일정 없이 엶',
  discarded: '저장하지 않은 설비 편집을 모두 버리고 저장본으로 다시 열었습니다.',
  pending: '다음 판에서 옮깁니다 — 연결 대기',
  newUnit: '새 호기',
  headHelp:
    '표 — 설비 마스터 · 기존 보유대수 · 비가동 일정 가운데 고칠 표를 고릅니다. 일정 칸(시나리오)은 이 설비 시나리오에만, 나머지 칸(공통)은 모든 설비 시나리오에 함께 저장됩니다.',
} as const

function failure(error: unknown): string {
  return error instanceof ApiError ? (error.detail ?? MT.failed) : MT.failed
}

/** 알림창에 올릴 실패 글 — 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다(null — 다시 열기 · 쌍 옮김 알림이 맡는다). */
function failureNote(error: unknown): string | null {
  return isDraftMoved(error) ? null : failure(error)
}

type SaveResult = { kind: FlashKind; text: string }
// saveResult — 쌍 옮김을 처음 알아챈 「리비전 저장」 거절 뒤 새 쌍으로 다시 선 표가 한 번 이어 받는 저장 구획 결과 줄(알림은 거절 답이 한 번).
export type Opened = DraftPayload & { saveHelp?: string; result?: { kind: FlashKind; text: string } | null; saveResult?: SaveResult | null }
// 쌍을 새 리비전으로 옮긴 제 저장 뒤 다시 선 표가 이어 받는 저장 결과 글(저장 구획 단추 아래 한 줄 — 쌍이 바뀌면 이 표를 새 쌍으로
// 다시 세운다). 다시 선 표가 한 번 읽고 걷는다.
const CARRIED_RESULT = 'master.carriedResult'

/** 편집본 전체 답을 들이고 그 답이 한 번 싣는 결과 글(표 밖이 표의 되돌리기를 비움 — 서버가 꺼내 비운 것)을 알림창에 넣는다.
 *  알림 줄마다 id 가 달라 같은 회차의 다른 결과 글(저장 거절 등)을 덮지 않는다. */
export function adoptWithResult(payload: Opened, adopt: (payload: Opened) => void): void {
  adopt(payload)
  if (payload.result) flash(payload.result.text, payload.result.kind)
}

/** 제 저장 뒤 — 쌍을 옮기는 저장(follow)이면 결과 글을 다시 설 표에 넘기고 쌍을 먼저 옮긴다(그 질의 낡힘이 다시 받는 보기 ·
 *  껍데기가 새 쌍으로 간다 — 옛 쌍으로 먼저 받으면 방금 저장한 최신을 낡음으로 세어 EQ-19 가 선다). 아니면 공용 저장본을 읽는
 *  질의를 낡힌다. */
export async function settleOwnSave(
  queryClient: QueryClient,
  follow: { scenario_id: string; schedule_revision_id: string } | null | undefined,
  result: SaveResult,
): Promise<void> {
  if (follow) {
    writeScreenValue(SCREEN, CARRIED_RESULT, result)
    followPair(queryClient, follow)
    return
  }
  await invalidateSharedData(queryClient)
}
// op 창구 답 — 「한 단계 되돌리기」 창구(…/undo)는 같은 꼴에 알림 줄 · 비가동 표 다시 읽기 표지를 더 싣는다.
type StepReply = OpsReply & { notices?: AlertNote[]; tableChanged?: boolean }

/** 머리 표지 — 지금 st.caption(":material/…: 한 마디", help=…) 꼴(아이콘 · 한 마디 · 풍선 표지). 무엇이 잠겼고 어떻게 푸는지는
 *  풍선이다(설계 규칙 UI-TXT-01 · UI-INP-07). */
function HeadMarkView(props: { mark: HeadMark; testId: string }) {
  return (
    <p className="st-caption eqm-mark" data-testid={props.testId}>
      {props.mark.icon ? <Icon name={props.mark.icon} /> : null}
      <span>{props.mark.text}</span>
      <StlHelp text={props.mark.help} />
    </p>
  )
}

export function Master(props: { data: ViewData | undefined; onDirty: (dirty: boolean) => void }) {
  const { onDirty } = props
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState<Opened | null>(null)
  const [rows, setRows] = useState<MasterRow[]>([])
  const [changes, setChanges] = useState<ChangesPayload | null>(null)
  const [summary, setSummary] = useState<Summary | null>(null)
  const [marks, setMarks] = useState<HeadMarks | null>(null)
  const [loader, setLoader] = useState<LoaderPayload | null>(null)
  // 머리 줄 배치 칸 재료(표 고르기 풍선 · 「배치 잠김」 표지) — 열기 · op 답이 싣는다.
  const [layout, setLayout] = useState<LayoutInfo | null>(null)
  const [rev, setRevState] = useState(0)
  // 마지막으로 받은 편집본 판 — 그리기를 기다리지 않고 읽는다(「리비전 저장」 이 앞 op 답을 기다린 뒤 보낼 내용을 정한다).
  const revNow = useRef(0)
  const setRev = useCallback((value: number) => {
    revNow.current = value
    setRevState(value)
  }, [])
  // 「리비전 저장」 열쇠 — 같은 내용(편집본 번호 · 판 · 변경 메모 · 저장자)이면 같은 저장이다. 답이 끊긴 누름 뒤 같은 내용으로 다시
  // 누르면 같은 열쇠로 보내 첫 저장의 답(다시 연 편집본 · 새 리비전)을 받는다(ResendKey). 내용이 바뀌었거나 서버가 답한 뒤에는 새 열쇠다.
  const [resend] = useState(() => new ResendKey())
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<SaveResult | null>(() => readScreenValue<SaveResult | null>(SCREEN, CARRIED_RESULT, null))
  useEffect(() => writeScreenValue(SCREEN, CARRIED_RESULT, null), [])
  const [note, setNote] = useState('')
  const [savedBy, setSavedBy] = useScreenValue<string>(SCREEN, 'master.savedBy', '')
  const [table, setTable] = useScreenValue<TableName>(SCREEN, 'master.table', TABLES[0])
  const [side, setSide] = useScreenValue<SideName>(SCREEN, 'master.side', SIDES[0])
  const [folded, setFolded] = useState(initialFold)
  const [detailId, setDetailId] = useState<string | null>(null)
  // 「호기 추가」 뒤 표를 굴려 넣은 호기를 맨 위에 보인다(MasterGrid reveal).
  const [reveal, setReveal] = useState<{ id: string; seq: number } | null>(null)
  const [newDraft, setNewDraft] = useState<NewDraft>({ seq: 0, values: [] })
  const [newNote, setNewNote] = useState<string | null>(null)
  // 서버가 초안을 바꿔 준 회차(「호기 추가」 뒤 남긴 초안 · 가져오기)마다 오른다 — 「새 호기」 칸의 친 글 · 만진 칸을 걷는다.
  const [newGen, setNewGen] = useState(0)
  const [detailNote, setDetailNote] = useState<string | null>(null)
  const [baselineDirty, setBaselineDirty] = useState(false)
  // 비가동 일정 작은 편집표 — 적용 전 편집(탭 점) · 편집본이 표 밖에서 바뀐 횟수(다시 읽기) · 되돌리기 전에 넣을 편집.
  const [tableDirty, setTableDirty] = useState(false)
  const [tableEpoch, setTableEpoch] = useState(0)
  const [importOpen, setImportOpen] = useState(false)
  // Main 첫 데이터 안내 단추가 청한 「엑셀·CSV로 한꺼번에」 팝업(지금 _open_master_import — 탭 ① 로 가 같은 팝업). 닫으면 걷는다.
  const [importAsk, setImportAsk] = useScreenValue(SCREEN, IMPORT_ASK, false)
  // 표에서 줄을 고른 동안 — 불러오기 줄 · 메뉴를 숨기고 고른 줄 띠가 그 자리에 선다(지금 html[data-emg-sel]).
  const [selecting, setSelecting] = useState(false)
  const flushTable = useRef<(() => Unapplied | null) | null>(null)
  const queue = useRef<Promise<unknown>>(Promise.resolve())
  // 「한 단계 되돌리기」 · Ctrl+Z 누름 하나에 한 단계 — 앞 누름의 답이 오기 전에 온 누름은 같은 누름으로 보고 버린다(지금
  // 더블클릭이 옛 화면의 같은 누름 세대를 실어 되돌리지도 알리지도 않는 것과 같다). 답이 온 뒤 누르면 한 단계 더 되돌린다.
  const undoing = useRef(false)
  // 옛 번호 요청의 답(200 draftMoved — 편집본이 다른 저장본에서 다시 섬)을 받은 편집본 번호. 같은 줄(queue)에 이미 선 뒤 요청은 보내지
  // 않는다 — 다시 연 표가 이어 받고, 옛 번호로 보내면 닫힌 번호(404)로 오류 줄이 선다.
  const retired = useRef(new Set<string>())
  const retire = useCallback((id: string, error: unknown): boolean => {
    if (!isDraftMoved(error)) return false
    retired.current.add(id)
    return true
  }, [])

  // 정렬해 둔 설비 마스터 줄 차례를 다시 지을 때(편집본 전체를 들인 때 — 불러오기 · 저장 · 다시 열기 · 모두 버리기 · 가져오기)마다 오른다.
  // 「저장 전 변경」 고르기의 다시 받기는 올리지 않는다(grid-25 — 칸 고침 · 되돌리기와 함께 줄 차례 붙듦).
  const [orderGen, setOrderGen] = useState(0)
  const adopt = useCallback((payload: Opened, keepOrder = false) => {
    if (!keepOrder) setOrderGen((value) => value + 1)
    setDraft(payload)
    setRows(payload.grid.rows)
    setChanges(payload.changes)
    setSummary(payload.summary)
    setLoader(payload.loader)
    setLayout(payload.layout ?? null)
    setRev(payload.rev)
    setMarks(payload.marks ?? null)
    if (payload.saveResult) setResult(payload.saveResult)
    if (payload.notice) {
      // 다시 세운 알림은 Space 와 한 벌(지금 discarded_notice) — 알림창은 짧은 글, Alarm 은 전문. id 는 Space 와 같은 「EQ-05:<편집본
      // 번호>」(space_status rebuiltNoticeId) — 번호는 표 손잡이(draft_id)가 아니라 다시 세운 그 탭 설비 편집본 번호(noticeId — Space
      // meta.draftId 와 같은 값)라, 같은 편집본을 Space 와 설비 마스터가 함께 받아도 이 탭에서 한 번만 선다(지금 앱은 다시 세운 회차에 한 번).
      const short = payload.noticeShort ?? payload.notice
      const id = rebuiltNoticeId(payload.noticeId ?? payload.draft_id)
      alertsStore
        .getState()
        .ingest([{ id, code: 'EQ-05', kind: 'event', level: 'check', short, full: payload.notice }], {
          title: TITLE,
          href: SCREEN,
        })
    }
  }, [setRev])

  // 편집본을 연다 — 화면이 보일 때마다(살려 둔 화면은 effect 가 다시 돈다), 같은 탭의 다른 요청이 설비 편집본을 새 저장본에서
  // 다시 세워 옛 번호가 거절됐을 때(draft_moved), 같은 쌍을 버릴 편집 없이 다시 불러왔을 때(서버가 다시 서 쥔 번호를 모를 수 있다).
  // 편집본은 그 탭 하나(설비 마스터 · Space 배치)라 Space 가 옮긴 자리도 여기 선다.
  // 다시 열 때(처음 연 뒤) 표 밖(Space 이름 바꿈 · 버리기 · 다시 세움)이 편집본을 바꿨으면(번호 · 판이 다름) 비가동 일정 작은 편집표도
  // 다시 읽는다. 바뀐 것이 없으면 다시 읽지 않는다 — 숨었다 돌아온 화면의 적용 전 편집이 그대로 남는다(R8 — 표지와 같이 산다).
  const openedOnce = useRef(false)
  // 이 화면이 마지막으로 받은 편집본 번호 · 판(열기 · op · 저장 답 모두) — 다시 열 때 견준다.
  const held = useRef<{ id: string | null; rev: number | null }>({ id: null, rev: null })
  useEffect(() => {
    held.current = { id: draft?.draft_id ?? null, rev }
  }, [draft, rev])
  const reopen = useCallback(
    (alive: () => boolean) =>
      send<Opened & { unreadable?: boolean }>('POST', '/equipment/drafts')
        .then((payload) => {
          // 설비 DB 를 읽지 못한 회차 — 화면이 「데이터 Error」 자리로 바뀌어 이 표는 곧 내려간다(알림은 화면 값 창구의 EQ-09 하나).
          if (!alive() || payload.unreadable) return
          const before = held.current
          adopt(payload)
          const moved = before.id !== payload.draft_id || before.rev !== payload.rev
          if (openedOnce.current && moved) setTableEpoch((value) => value + 1)
          openedOnce.current = true
          if (payload.result) flash(payload.result.text, payload.result.kind)
        })
        .catch((error: unknown) => {
          if (alive()) flash(failure(error), 'error')
        }),
    [adopt],
  )
  useEffect(() => {
    let alive = true
    void reopen(() => alive)
    const onMoved = () => void reopen(() => alive)
    // 남의 저장 뒤 첫 조작의 답이 실은 다시 연 편집본(others-save (나)) — 다시 묻지 않고 들인다. 옛 번호는 닫혔으니 줄에 선 뒤 요청을
    // 보내지 않게 걷고(retired), 비가동 일정 작은 편집표도 새 번호로 다시 읽는다. 알림은 들이는 길 그대로 — 버린 편집이 있으면 EQ-05
    // (Space 와 한 id), 없으면 「… 다시 열었습니다」 결과 글 한 번.
    const onReopened = (event: Event) => {
      const payload = (event as CustomEvent<Opened>).detail
      if (!alive || !payload) return
      const before = held.current.id
      if (before && before !== payload.draft_id) retired.current.add(before)
      adoptWithResult(payload, adopt)
      setTableEpoch((value) => value + 1)
      openedOnce.current = true
    }
    window.addEventListener(DRAFT_MOVED_EVENT, onMoved)
    window.addEventListener(EQUIPMENT_RELOADED_EVENT, onMoved)
    window.addEventListener(DRAFT_REOPENED_EVENT, onReopened)
    return () => {
      alive = false
      window.removeEventListener(DRAFT_MOVED_EVENT, onMoved)
      window.removeEventListener(EQUIPMENT_RELOADED_EVENT, onMoved)
      window.removeEventListener(DRAFT_REOPENED_EVENT, onReopened)
    }
  }, [reopen, adopt])
  // 이 표가 편집본을 바꾸면(op · 작은 편집표 · 가져오기 · 버리기 · 저장) Space 현황이 다음에 보일 때 편집본 상자 · 도면 · 편집기를 다시
  // 받게 한다 — 같은 편집본이라 「설비 마스터 다른 편집 n건」 · 편집기 세대가 바뀐다(살려 둔 화면은 보일 때 낡은 질의를 다시 받는다).
  const seenRev = useRef<number | null>(null)
  useEffect(() => {
    if (seenRev.current !== null && seenRev.current !== rev) void queryClient.invalidateQueries({ queryKey: ['space'] })
    seenRev.current = rev
  }, [rev, queryClient])

  const pending = summary ? (summary.pending ?? summary.total) : 0
  // 비가동 일정 적용 전 편집은 그 표를 고른 동안만 산다(표 고르기를 바꾸면 걷힌다 — 지금 small_editor_edits).
  const downtimeDirty = tableDirty && table === TABLES[2]
  // 작은 편집표 둘의 적용 전 편집 — 바깥 틀 머리 변경 칩 · 화면 탭 점 · 떠나기 확인 · 화면 탭 × 확인에도 싣는다(지금
  // change_summary 의 small_editor_edits 줄 · page_unsaved_marks · leave_notice). 화면을 정말 내려놓을 때만 걷는다.
  const baselineOpen = baselineDirty && table === TABLES[1]
  useEffect(() => {
    const editors: string[] = []
    if (baselineOpen) editors.push(TABLES[1])
    if (downtimeDirty) editors.push(TABLES[2])
    localEditsStore.getState().set(SCREEN, editors.length ? { page: TITLE, names: editors, top: SMALL_EDITS_TOP } : null)
  }, [baselineOpen, downtimeDirty])
  // 화면 · 안쪽 탭을 옮겨 숨으면 표지를 남기고, 정말 내려놓을 때(화면 탭을 닫음 · 편집본이 바뀌어 다시 지음)만 걷는다.
  const root = useRef<HTMLDivElement>(null)
  useDropLocalEditsOnUnmount(SCREEN, root)
  // 서버 편집본의 미저장(머리 수 · 못 읽은 칸)이 생기거나 사라지면 사이드바 미저장 배지 · 머리 띠 꼬리 · 확인 판정을 다시 묻는다.
  // 화면 탭 점(dirty)은 적용 전 편집으로 먼저 서 있을 수 있어(비가동 일정만 고친 뒤 적용) 그 깃발만으로는 늦다(D1).
  const serverUnsaved = Boolean(pending || summary?.overlay)
  const lastUnsaved = useRef<boolean | null>(null)
  useEffect(() => {
    if (lastUnsaved.current === serverUnsaved) return
    lastUnsaved.current = serverUnsaved
    noteEquipmentEdits(queryClient)
  }, [serverUnsaved, queryClient])
  useEffect(
    () => onDirty(Boolean(pending || summary?.overlay || baselineDirty || downtimeDirty)),
    [pending, summary, baselineDirty, downtimeDirty, onDirty],
  )

  // 「저장 전 변경」 을 고르면 편집본 모양을 다시 받는다 — 남의 저장으로 낡은 세션이 됐으면 고칠 것 줄 · 머리 표지가 그때 선다(지금
  // 앱은 고른 회차가 다시 그린다). 보낸 op 줄 뒤에 묻는다. 그 사이 편집본이 다시 섰으면(200 draftMoved) send 가 다시 열게 한다.
  const chooseSide = useCallback(
    (next: SideName) => {
      setSide(next)
      if (next !== '저장 전 변경' || !draft) return
      const id = draft.draft_id
      void queue.current.then(async () => {
        try {
          const payload = await send<Opened>('GET', `/equipment/drafts/${id}`)
          // 고른 칸의 다시 받기는 정렬해 둔 줄 차례를 다시 짓지 않는다(grid-25).
          adopt(payload, true)
          if (payload.result) flash(payload.result.text, payload.result.kind)
        } catch {
          // 거절은 다시 열기 길(DRAFT_MOVED_EVENT)이 맡는다 — 고른 칸은 그대로.
        }
      })
    },
    [draft, adopt, setSide],
  )

  const openSide = useCallback(
    (next: SideName) => {
      setSide(next)
      setFolded(false)
    },
    [setSide],
  )
  const openDetail = useCallback(
    (id: string) => {
      setDetailId(id)
      setDetailNote(null)
      openSide('호기 상세')
    },
    [openSide],
  )

  // 바뀐 줄만 받아 덮는다(옮김 지도 · 순서 · 오른쪽 칸 · 수 · 결과 글) — op 창구와 「한 단계 되돌리기」 창구가 같은 꼴이다.
  const takeReply = useCallback(
    (reply: StepReply) => {
      setRows((current) => {
        const byId = new Map(current.map((row) => [row.id, row]))
        for (const [from, to] of Object.entries(reply.moved)) {
          const row = byId.get(from)
          if (row) byId.set(to, { ...row, id: to })
        }
        for (const row of reply.rows) byId.set(row.id, row)
        return reply.order.map((id) => byId.get(id)).filter((row): row is MasterRow => Boolean(row))
      })
      setDetailId((current) => (current && reply.moved[current] ? reply.moved[current] : current))
      setChanges(reply.changes)
      setSummary(reply.summary)
      setRev(reply.rev)
      if (reply.marks) setMarks(reply.marks)
      if (reply.loader) setLoader(reply.loader)
      if (reply.toastAt === 'new') setNewNote(reply.toast)
      else flash(reply.toast, reply.toastKind)
      if (reply.notices?.length) alertsStore.getState().ingest(reply.notices, { title: TITLE, href: SCREEN })
      if (reply.tableChanged) setTableEpoch((value) => value + 1)
      if (reply.layout) setLayout(reply.layout)
      // 배치 칸 판정이 바뀌었다(마지막 배치 편집을 걷어 찍힘이 걷힘 등) — 표의 칸 잠금까지 편집본 전체를 다시 받는다.
      if (reply.layoutMoved) void reopen(() => true)
      const added = reply.added.at(-1)
      if (added) {
        if (reply.keptDraft) {
          setNewDraft(reply.keptDraft)
          setNewGen((current) => current + 1)
        }
        setNewNote(null)
        openDetail(added[0])
        setReveal((current) => ({ id: added[0], seq: (current?.seq ?? 0) + 1 }))
      }
    },
    [openDetail, reopen, setRev],
  )

  // op 는 한 줄로 차례차례 보낸다(답이 오면 다음 — 서버가 정본, 바뀐 줄만 받아 덮는다).
  const sendOps = useCallback(
    (ops: Record<string, unknown>[]) => {
      if (!draft) return
      const run = queue.current.then(async () => {
        // 앞 요청이 옛 번호 답을 받은 편집본이면 보내지 않는다 — 서버가 쓰지 않을 편집이다(지금 앱은 그 회차 편집을 버린다).
        if (retired.current.has(draft.draft_id)) return
        try {
          takeReply(await send<StepReply>('POST', `/equipment/drafts/${draft.draft_id}/ops`, { ops: ops.map((op) => ({ ...op, base: draft.base })) }))
        } catch (error) {
          if (retire(draft.draft_id, error)) return
          flash(failure(error), 'error')
        }
      })
      queue.current = run
      return run
    },
    [draft, takeReply, retire],
  )

  // 「한 단계 되돌리기」 — 표 단계가 없으면 그 아래 일괄 삭제를 되살리고, 비가동 일정 적용 전 편집은 서버가 필요할 때 먼저
  // 넣는다(지금 _undo_step · defer_grid_undo · restore_bulk_deletion). 같은 줄(queue)로 보낸다.
  const undo = useCallback(() => {
    if (!draft || undoing.current) return
    undoing.current = true
    const unapplied = flushTable.current?.() ?? null
    const run = queue.current.then(async () => {
      try {
        // 앞 요청이 옛 번호 답을 받은 편집본이면 보내지 않는다 — 이 이른 끝도 finally 를 지나 누름 표지를 푼다(다시 연 표의
        // 되돌리기가 서게).
        if (retired.current.has(draft.draft_id)) return
        const body = unapplied ? { base: draft.base, ...unapplied } : { base: draft.base }
        takeReply(await send<StepReply>('POST', `/equipment/drafts/${draft.draft_id}/undo`, body))
      } catch (error) {
        if (retire(draft.draft_id, error)) return
        flash(failure(error), staleTable(error) ? 'warning' : 'error')
        // 적용 전 편집이 나온 표가 그 사이 바뀌었다 — 표를 다시 읽는다.
        if (staleTable(error)) setTableEpoch((value) => value + 1)
      } finally {
        undoing.current = false
      }
    })
    queue.current = run
  }, [draft, takeReply, retire])

  // 작은 편집표 · 팝업이 편집본을 바꾼 답의 오른쪽 칸 · 수.
  const onTableSide = useCallback((reply: SideReply) => {
    setSummary(reply.summary as Summary)
    setChanges(reply.changes as ChangesPayload)
    setRev(reply.rev)
  }, [setRev])
  const onImported = useCallback(
    (payload: unknown) => {
      adopt(payload as Opened)
      setTableEpoch((value) => value + 1)
    },
    [adopt],
  )

  const load = useCallback(
    async (body: Record<string, unknown>) => {
      if (!draft) return
      await queue.current
      if (retired.current.has(draft.draft_id)) return
      try {
        const payload = await send<Opened>('POST', `/equipment/drafts/${draft.draft_id}/load`, body)
        adopt(payload)
        if (payload.result) flash(payload.result.text, payload.result.kind)
      } catch (error) {
        if (retire(draft.draft_id, error)) return
        flash(failure(error), 'error')
      }
    },
    [draft, adopt, retire],
  )

  const discard = useCallback(async () => {
    if (!draft) return
    await queue.current
    if (retired.current.has(draft.draft_id)) return
    try {
      adopt(await send<Opened>('POST', `/equipment/drafts/${draft.draft_id}/discard`))
      setTableEpoch((value) => value + 1)
      setResult({ kind: 'info', text: T.discarded })
      flash(T.discarded, 'info')
    } catch (error) {
      if (retire(draft.draft_id, error)) return
      flash(failure(error), 'error')
    }
  }, [draft, adopt, retire])

  // 「최신 rN 불러오기(변경 버림)」 — 사이드바 팝업과 같은 길(쌍을 그 설비 시나리오 최신으로 옮기고 저장 안 한 설비 편집을 버림 —
  // 지금 render_load_latest_button). 옮기면 쌍이 바뀌어 이 표가 새 쌍으로 다시 선다(실패 글은 알림창 · Alarm).
  const loadLatest = useCallback(async () => {
    const latest = marks?.loadLatest
    if (!latest || busy) return
    setBusy(true)
    await queue.current
    try {
      await moveEquipmentPair(queryClient, latest.scenario_id, latest.schedule_revision_id, true)
    } catch (error) {
      flash(failure(error), 'error')
    } finally {
      setBusy(false)
    }
  }, [marks, busy, queryClient])

  const save = useCallback(async () => {
    if (!draft || busy) return
    setBusy(true)
    await queue.current
    if (retired.current.has(draft.draft_id)) {
      setBusy(false)
      return
    }
    const body = { note, saved_by: savedBy }
    const key = resend.take(JSON.stringify([draft.draft_id, revNow.current, body]))
    try {
      const answer = await send<{
        saved: boolean
        message: string
        kind?: FlashKind
        draft?: Opened
        // 막는 오류로 쓰지 않은 답의 같은 편집본 모양(고칠 것 줄 · 머리 표지 · 칸 잠금 — 낡은 세션을 이 누름이 처음 알아챔).
        view?: Opened
        follow?: { scenario_id: string; schedule_revision_id: string } | null
        equipmentSaved?: boolean
      }>(
        'POST',
        `/equipment/drafts/${draft.draft_id}/save`,
        body,
        '',
        // 같은 열쇠로 다시 오면 서버가 쓰지 않고 첫 답을 준다(지금 stage_own_save_carry).
        { 'Idempotency-Key': key },
      )
      resend.settle(false)
      const kind: FlashKind = answer.saved ? 'success' : (answer.kind ?? 'info')
      setResult({ kind, text: answer.message })
      flash(answer.message, kind)
      if (!answer.saved && answer.view) adoptWithResult(answer.view, adopt)
      // 저장하지 않은 답이 새 편집본을 싣는 때 — 이 누름이 남의 저장을 처음 알아채 다시 연 표(버림 알림)이거나, FAB 만 썼다. 어느
      // 쪽이든 저장본이 바뀌었다 — 껍데기 설비 줄(공식 vN) · 다른 화면도 다시 받게 한다(지금 앱은 그 회차에 사이드바를 새로 그린다).
      if (!answer.saved && !answer.equipmentSaved && answer.draft) {
        adoptWithResult(answer.draft, adopt)
        setTableEpoch((value) => value + 1)
        void invalidateSharedData(queryClient)
      }
      // FAB 만 거부되고 설비 쪽은 썼다 — 표 · 쌍 · 다른 화면은 저장에 성공한 것과 같다(Space 「배치 저장」 과 같은 길).
      if ((answer.saved || answer.equipmentSaved) && answer.draft) {
        const reopened = answer.draft
        adoptWithResult(reopened, adopt)
        setTableEpoch((value) => value + 1)
        setNote('')
        // 저장 뒤 상세 id 를 새 저장본 id 로(새 호기 n:X → s:X — 지금 save_id_map).
        setDetailId((current) => {
          if (!current?.startsWith('n:')) return current
          const saved = `s:${current.slice(2)}`
          return reopened.grid.rows.some((row) => row.id === saved) ? saved : null
        })
        // 설비 저장본은 Space · 공정 Capa 상세 · 제약 시뮬레이션 · 필요 단축도 읽는다 — 모두 다시 받게. 새 편집본 번호로
        // 한 번 그린 뒤에 낡힌다(닫힌 옛 편집본 번호의 상세 · 작은 편집표 질의를 다시 부르지 않게). 쌍을 든 탭은 저장한 새
        // 리비전으로 먼저 옮긴다(지금 앱 — 저장한 세션이 새 리비전으로) — 이 표는 새 쌍으로 다시 서고(서버가 새 쌍으로 다시 연 같은
        // 편집본 — 불러온 줄 그대로) 결과 글을 이어 받는다.
        await new Promise((resolve) => setTimeout(resolve, 0))
        await settleOwnSave(queryClient, answer.follow, { kind, text: answer.message })
      }
    } catch (error) {
      resend.settle(lostAnswer(error))
      // 옛 번호 요청의 답 — 저장 구획 결과 줄도 알림도 두지 않는다(다시 연 표 · 쌍 옮김 알림이 맡는다).
      if (retire(draft.draft_id, error)) return
      const text = failure(error)
      setResult({ kind: 'error', text })
      flash(text, 'error')
    } finally {
      setBusy(false)
    }
  }, [draft, busy, note, savedBy, adopt, queryClient, retire, resend])

  const copy = useCallback(
    async (body: Record<string, unknown>) => {
      if (!draft) return
      try {
        const reply = await send<CopyReply>('POST', `/equipment/drafts/${draft.draft_id}/new-unit/copy`, body)
        if (reply.found && reply.draft) {
          setNewDraft(reply.draft)
          setNewGen((current) => current + 1)
          setNewNote(null)
          flash(reply.result, 'success')
          openSide('새 호기')
        } else {
          if (reply.draft) setNewDraft(reply.draft)
          if (reply.target === 'new') setNewNote(reply.toast ?? null)
          else setDetailNote(reply.toast ?? null)
        }
      } catch (error) {
        flash(failureNote(error), 'error')
      }
    },
    [draft, openSide],
  )

  const grid = draft?.grid ?? null
  const readOnly = draft?.editable === false
  const canSave = draft?.downtimeEditable !== false
  // 「새 호기」 칸은 설비 마스터를 고치는 등급에만, 「저장 전 변경」 칸은 비가동 일정이라도 고치는 등급에만 선다(지금
  // hidden_sides — 열람은 쌓을 변경이 없다).
  const sides = useMemo(
    () => SIDES.filter((item) => !(readOnly && item === '새 호기') && !(!canSave && item === '저장 전 변경')),
    [readOnly, canSave],
  )
  const shownSide: SideName = sides.includes(side) ? side : SIDES[0]

  const left =
    table === TABLES[0] ? (
      <>
        <Loader
          loader={loader}
          ready={Boolean(draft)}
          readOnly={readOnly}
          selecting={selecting}
          onLoad={(body: LoadBody) => void load(body)}
          onClear={() => void load({ clear: true })}
          onImport={() => setImportOpen(true)}
          onNew={() => openSide('새 호기')}
          menu={draft && draft.downtimeEditable !== false ? <DataMenu draftId={draft.draft_id} visible onImport={() => setImportOpen(true)} /> : null}
        />
        {/* 불러온 줄이 없으면 표를 그리지 않는다 — 빈 상자는 불러오기 줄 몫(지금 grid.js — 빈 표는 숨김). */}
        {grid && rows.length ? (
          <MasterGrid
            grid={grid}
            rows={rows}
            onOps={sendOps}
            readOnly={readOnly}
            openId={shownSide === '호기 상세' ? detailId : null}
            onOpen={openDetail}
            onUnload={(ids) => void load({ unload: ids })}
            onRefuse={(text) => flash(text, 'warning')}
            onSelecting={setSelecting}
            onUndo={undo}
            reveal={reveal}
            orderGen={orderGen}
            masterNames={loader?.names}
          />
        ) : null}
      </>
    ) : table === TABLES[1] && draft ? (
      <Baseline
        draftId={draft.draft_id}
        rev={rev}
        onDirty={setBaselineDirty}
        onApplied={(reply) => {
          setSummary(reply.summary)
          setChanges(reply.changes)
          setRev(reply.rev)
        }}
      />
    ) : table === TABLES[2] && draft ? (
      <DowntimeTable draftId={draft.draft_id} epoch={tableEpoch} onSide={onTableSide} onDirty={setTableDirty} flushRef={flushTable} />
    ) : (
      <div className="eq-wait">{T.pending}</div>
    )

  let body = null
  if (draft && shownSide === '호기 상세') {
    body = (
      <>
        {detailNote ? (
          <output className="eqm-note">
            <span>{detailNote}</span>
            <button type="button" className="eqm-icon" aria-label={MT.closeNote} title={MT.closeNote} onClick={() => setDetailNote(null)}>
              <Icon name="close" />
            </button>
          </output>
        ) : null}
        <UnitDetail
          draftId={draft.draft_id}
          rev={rev}
          rowId={detailId}
          onOps={sendOps}
          onCopy={(id) => void copy({ id })}
          onGoto={(unit) => {
            // 「비가동 일정 표에서 고치기」 — 표 고르기를 그 표로, 그 표 설비명 거르기를 그 이름으로(그 표는 다른 갈래 몫).
            writeScreenValue(SCREEN, 'master.downtimeFilter', unit ? [unit] : [])
            if (table === TABLES[0]) noteTableSwitch()
            setTable(TABLES[2])
          }}
        />
      </>
    )
  } else if (draft && shownSide === '새 호기') {
    body = (
      <NewUnit
        key={newGen}
        draftId={draft.draft_id}
        rev={rev}
        draft={newDraft}
        setDraft={setNewDraft}
        note={newNote}
        onCloseNote={() => setNewNote(null)}
        onAdd={(next) => {
          setNewNote(null)
          void sendOps([{ op: 'add', draftSeq: next.seq, draft: next.values }])
        }}
        onCopy={(query, current) => void copy({ query, draft: current })}
      />
    )
  } else if (draft && shownSide === '저장 전 변경') {
    body = (
      <MasterChanges
        changes={changes}
        onOps={sendOps}
        onOpen={(id) => {
          if (!rows.some((row) => row.id === id)) void load({ ids: [id] })
          openDetail(id)
        }}
        canSave={canSave}
        note={note}
        setNote={setNote}
        savedBy={savedBy}
        setSavedBy={setSavedBy}
        busy={busy}
        saveHelp={draft.saveHelp ?? ''}
        onUndo={undo}
        onDiscard={() => void discard()}
        onSave={() => void save()}
        result={result}
        loadLatest={marks?.loadLatest ?? null}
        onLoadLatest={() => void loadLatest()}
      />
    )
  } else if (draft) {
    body = <SaveHistory draftId={draft.draft_id} />
  }

  return (
    <div className="eq-master" data-testid="equipment-master" ref={root}>
      <div className="eq-row eq-master-head">
        <Segmented
          options={TABLES}
          value={table}
          onChange={(value) => {
            if (value !== table && table === TABLES[0]) noteTableSwitch()
            setTable(value as TableName)
          }}
          label={T.table}
          testId="equipment_master_table_v1"
        />
        {/* 표 고르기 곁 ⓘ — 지금 st.caption(help=) 풍선(공용 풍선 부품: Streamlit 풍선 모습 · 마크다운 · 마우스 1초 · 초점 0.8초 · Esc 닫힘). */}
        <span data-testid="equipment_master_head_help">
          <TipHelp text={layout?.headHelp ?? T.headHelp} buttonClassName="eqm-head-help" />
        </span>
        {/* 설비 시나리오 알약은 두지 않는다 — 사이드바 「설비 시나리오」 줄 · 머리 띠 둘째 줄과 같은 값(지금 UI-TXT-07,
            11-09 상단 띠 재고). 일정 없이 연 회차의 표지와 저장 전 변경 수(1건 이상일 때만 주황 배지)만 선다. */}
        {draft?.session.unmerged ? (
          <Badge color="gray" icon="event_busy">
            {T.unmerged}
          </Badge>
        ) : null}
        <span className="eq-head-count" data-testid="equipment_master_change_count">
          {pending ? (
            <Badge color="orange" icon="edit_note">
              {`${T.changes} ${pending.toLocaleString()}건`}
            </Badge>
          ) : null}
        </span>
        {/* 남이 이 시나리오에 일정을 저장해 지금 보는 리비전이 낡았다 — 자리에는 표지 한 마디, 무엇이 잠겼고 어떻게 푸는지는 풍선 ·
            상태 알림 EQ-19(지금 _render_head — 늘 서 있는 칸 안). */}
        <span className="eq-head-mark">{marks?.stale ? <HeadMarkView mark={marks.stale} testId="equipment_master_stale_mark" /> : null}</span>
      </div>
      {/* 배치 편집이 잠긴 회차 — 머리 줄 아래 표지 한 마디, 무엇이 잠기는지와 까닭은 풍선(지금 _render_notices 의
          LAYOUT_LOCK_MARK · layout_lock_help — Space 현황 표지와 같은 꼴, UI-TXT-01 · UI-INP-07). */}
      {layout?.mark ? (
        <p className="capa-caption eqm-layout-lock" data-testid="equipment_master_layout_lock">
          {layout.mark.icon ? <Icon name={layout.mark.icon} /> : null}
          <span>{layout.mark.text}</span>
          <Help text={layout.lock} />
        </p>
      ) : null}
      {/* 비활성 층으로 옮긴 호기 — 막지 않는 경고(지금 _render_notices 의 inactive_floor_warnings · st.warning 아이콘 block).
          이름 · 사유는 쓴 글자 그대로(지금 마크다운 막음 뒤 보이는 글). */}
      {(marks?.inactive ?? []).map((text, index) => (
        <div key={index} className="eqm-inactive" data-testid="equipment_master_inactive_warning">
          <Notice kind="warning" icon="block">
            {text}
          </Notice>
        </div>
      ))}
      <MasterFrame left={left} sides={sides} side={shownSide} onSide={chooseSide} folded={folded} onFold={setFolded}>
        {body}
      </MasterFrame>
      <ImportDialog
        open={importOpen || importAsk}
        draftId={draft?.draft_id ?? null}
        onClose={() => {
          setImportOpen(false)
          setImportAsk(false)
        }}
        onApplied={onImported}
      />
    </div>
  )
}

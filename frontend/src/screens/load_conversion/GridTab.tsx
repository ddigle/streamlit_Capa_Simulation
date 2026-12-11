// Purpose: 생산 계획 PKG PLAN · 수율 탭 — 표 위 작업 줄 · 알림 칸 · 편집 표(바닥 EditGrid)를 그린다.
// PKG PLAN · 수율 탭 — 표 위 작업 줄(「변경사항 적용」 · 「Excel 붙여넣기」 · 「⋯」(가상 제품 등록 — PKG PLAN 만) · 「편집 취소」
// (고친 칸 · 붙여넣기 대기가 있을 때) · 「고칠 칸 n개」)과 그 아래 알림 칸, 편집 표(바닥 EditGrid — 칸 고침은 바닥 창구 /grid-drafts
// 로 바로 감 · 표 도구 막대(찾기 · 되돌리기 · 다시 실행 · 칸 폭 맞춤 · 「적용 전 (n)」 · 전체 화면)). 넓은 창에서는 막대가 작업 줄 오른쪽에
// 함께 선다(지금 plan_grid.LAYOUTS · edit_grid.one_line_style — 작업 줄 뒤에 알림 칸이 서면 풀린다). 「변경사항 적용」 은 잠그지 않는다 — 누른 때 보내지 않은 고침이 서버에 닿은 뒤 판정하고,
// 고친 칸도 붙여넣기 대기도 없으면 아무것도 하지 않는다(UI-INP-07 「누른 회차에 판정」). 적용 · 붙여넣기 · 등록은 편집본(ws)을 바꾸고,
// 응답이 그 표의 새 편집본을 싣는다(양식이 같으면 같은 초안).
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import type { AlertNote } from '../../api/types.ts'
import { draftTransport, EditGrid, GridStore, OpSender, type DraftState } from '../../grid/index.ts'
import { HideColumnsButton, useHiddenColumns } from '../../grid/view/HideColumns.tsx'
import { GridServerError, postScreen } from '../../grid/model/server.ts'
import { alertsStore } from '../../state/alerts.ts'
import { Icon } from '../../ui/Icon.tsx'
import { TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'
import { useOneLine } from '../../ui/oneLine.ts'
import {
  applyGrid,
  discardGrid,
  gridStamp,
  openGrid,
  PLAN,
  PlanApiError,
  SCREEN,
  TABLE_PATH,
  YIELD,
  type GridReply,
  type Notice,
  type Period,
  type ScreenTexts,
  type TableId,
  type WsSummary,
  uncountedDemand,
} from './api.ts'
import { PasteDialog, useForgetOnHide, VirtualProductDialog } from './dialogs.tsx'
import { StateBox } from '../../ui/StateBox.tsx'
import { newMonthColumns } from '../../ui/newColumns.ts'
import { staleMark } from '../../ui/stale.ts'
import { usePopoverDismiss } from '../../ui/modal.ts'

type Loaded = { store: GridStore; sender: OpSender; draftId: string; stamp: string }
type GridStop = NonNullable<GridReply['stopMark']> | { failed: string }

const GRID_HEIGHT = 500
// 표 도구 막대 칸 폭 저장 열쇠의 호스트(지금 plan_grid_keys.HOSTS).
const GRID_HOSTS: Readonly<Record<TableId, string>> = { RQ_PKG_PLAN: 'plan_grid', RQ_YLD: 'yield_grid' }
const LEVELS: Readonly<Record<Notice['kind'], AlertNote['level']>> = { success: 'info', info: 'info', warning: 'check', error: 'error' }
const CODES: Readonly<Record<Notice['kind'], string>> = { success: 'FL-01', info: 'FL-02', warning: 'FL-03', error: 'FL-04' }

/** 알림창 · Alarm 으로만 가는 동작 결과(지금 queue_flash(popup_only=True) — FL-0n 사건 알림). */
export function flashAlert(notice: Notice, title: string): void {
  const note: AlertNote = {
    id: `${SCREEN}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    code: CODES[notice.kind],
    kind: 'event',
    level: LEVELS[notice.kind],
    short: notice.text,
    full: notice.text,
  }
  alertsStore.getState().ingest([note], { title, href: SCREEN })
}

function adopt(previous: Loaded | null, state: DraftState & { stamp?: string }): Loaded | null {
  if (!state.shell) return previous
  const stamp = state.stamp ?? ''
  if (previous && previous.draftId === state.draft_id) {
    if (previous.stamp === stamp) {
      // 같은 편집본(양식이 같음) — 보내지 않은 고침 · 미리보기를 지킨다.
      return previous
    }
    // 줄 차례만 바뀐 양식(표시순서) — 초안은 업무 키라 그대로, 껍데기만 새 차례로 갈아 끼운다.
    previous.store.replaceShell(state.shell)
    previous.store.replaceDraft(state.draft)
    previous.sender.reset(state)
    return { ...previous, stamp }
  }
  const store = new GridStore(state.shell)
  store.replaceDraft(state.draft)
  const sender = new OpSender(store, draftTransport(state.draft_id), { rev: state.rev, gen: state.gen, counts: state.counts })
  return { store, sender, draftId: state.draft_id, stamp }
}

export function GridTab(props: {
  table: TableId
  ws: WsSummary
  period: Period
  texts: ScreenTexts
  visible: boolean
  onWs: (ws: WsSummary) => void
  onCells: (table: string, cells: number) => void
}) {
  const { table, ws, period, texts, visible, onWs, onCells } = props
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  // 멈춘 자리 — 서버 멈춤은 마크 두 칸(글은 ST-20 알림으로만 — 지금 render_data_error), 창구를 못 부른 실패는 곁 오류 글.
  const [stopped, setStopped] = useState<GridStop | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [lockedCsv, setLockedCsv] = useState<string | null>(null)
  const [dialog, setDialog] = useState<'paste' | 'virtual' | null>(null)
  const [menu, setMenu] = useState(false)
  // 「···」 단추 풍선(지금 st.popover(help=MORE_HELP)) — 공용 풍선 부품(마우스 1초 · 초점 0.8초 · Esc 닫힘).
  const moreTip = useTip('center')
  // 「⋯」 팝오버 — 바깥 누름 · Esc 로 닫고 Esc 면 연 단추로(공용 팝오버 손잡이 — shell-17).
  const moreBox = useRef<HTMLDivElement>(null)
  const moreToggle = useRef<HTMLButtonElement>(null)
  const closeMore = useCallback(() => setMenu(false), [])
  usePopoverDismiss(menu, closeMore, moreBox, moreToggle)
  const [busy, setBusy] = useState(false)
  const [counting, setCounting] = useState(false)
  const seen = useRef<string | null>(null)
  // 마지막으로 다 받은 편집본 판 · 기간(stamp) — 그 뒤 판 · 기간이 바뀌어 다시 여는 동안 앞 표를 흐린다(아래 staleMark).
  const [readStamp, setReadStamp] = useState<string | null>(null)
  // 「다른 곳에서 바뀜」 거절을 받은 횟수 — 표를 다시 열어 그 답의 편집본 칸(지금 판)을 받는다(쥔 판으로 다시 누르면 또 거절된다).
  const [refusals, setRefusals] = useState(0)

  const take = useCallback(
    (reply: GridReply) => {
      if (reply.stopped) {
        setStopped(reply.stopMark ?? { failed: reply.stopped })
        setLoaded(null)
      } else if (reply.grid) {
        const grid = reply.grid
        setStopped(null)
        setLoaded((previous) => adopt(previous, grid))
      }
      setLockedCsv(reply.locked_csv?.label ?? null)
      if (reply.alerts?.length) alertsStore.getState().ingest(reply.alerts, { title: texts.title, href: SCREEN })
      onWs(reply.ws)
    },
    [onWs, texts.title],
  )

  // 보일 때 · 편집본 판이나 기간 · 공용 표시순서가 바뀌었을 때 · 「다른 곳에서 바뀜」 거절을 받았을 때 그 표 편집본을 다시 연다(같은
  // 양식이면 서버가 같은 초안을 돌려주고, 줄 차례만 바뀐 양식이면 초안을 제 업무 키 줄에 둔 채 새 차례로 — 지금 화면은 다음 회차에 새
  // 차례 양식을 그린다).
  const stamp = gridStamp(ws, period)
  useEffect(() => {
    if (!visible || seen.current === stamp) return
    let alive = true
    let settled = false
    seen.current = stamp
    openGrid(ws.ws, table, period)
      .then((reply) => {
        settled = true
        if (!alive) return
        take(reply)
        setReadStamp(stamp)
      })
      .catch((error: unknown) => {
        settled = true
        seen.current = null
        if (!alive) return
        setStopped({ failed: error instanceof Error ? error.message : String(error) })
        setReadStamp(stamp)
      })
    return () => {
      alive = false
      // 답이 오기 전에 걷혔으면(탭 · 화면을 옮김) 다음에 보일 때 다시 연다 — 버린 답 때문에 앞 표가 흐린 채 남지 않게.
      if (!settled && seen.current === stamp) seen.current = null
    }
    // oxlint-disable-next-line react/exhaustive-effect-dependencies -- refusals 는 거절이 seen 을 비운 표지다.
  }, [visible, stamp, ws.ws, table, period, take, refusals])

  // 화면 · 탭이 숨으면 열린 팝업을 잊는다 — 닫지 않고 떠난 팝업이 돌아와 저절로 뜨지 않게(지금 forget_page_dialogs).
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect
    if (!visible) setDialog(null)
  }, [visible])
  useForgetOnHide(() => {
    setDialog(null)
    setMenu(false)
  })

  const sender = loaded?.sender ?? null
  const subscribe = useMemo(() => (sender ? sender.subscribe.bind(sender) : () => () => {}), [sender])
  const snapshot = useMemo(() => (sender ? sender.snapshot.bind(sender) : () => null), [sender])
  const status = useSyncExternalStore(subscribe, snapshot)
  const cells = status?.counts.cells ?? 0
  const errors = status?.counts.errors ?? 0
  useEffect(() => onCells(table, cells), [onCells, table, cells])

  const fail = useCallback(
    (error: unknown) => {
      const text = error instanceof Error ? error.message : String(error)
      setNotice({ text, kind: 'error', icon: 'error' })
      if (error instanceof PlanApiError && (error.code === 'stale' || error.code === 'stale_ws' || error.code === 'stale_grid')) {
        seen.current = null
        setRefusals((count) => count + 1)
      }
    },
    [],
  )

  const apply = useCallback(async () => {
    if (!loaded || busy) return
    await loaded.sender.settled()
    const now = loaded.sender.snapshot()
    if (now.state === 'refused') return
    setBusy(true)
    try {
      const reply = await applyGrid(ws.ws, table, { draft_id: loaded.draftId, expected_rev: now.rev, expected_epoch: ws.epoch }, period)
      if (reply.noop) return
      if (reply.refusal) {
        // 막힌 적용 — 작업 줄 아래 알림 칸에 오류로(지금 plan_grid.refuse). 시나리오 · 초안은 그대로다.
        setNotice({ text: reply.refusal.text, kind: 'error', icon: 'error' })
        onWs(reply.ws)
        return
      }
      take(reply)
      setNotice(reply.notice ?? null)
      if (table === PLAN) {
        // 소요대수에 들지 않은 수요 — 적용 알림 칸에 셈 표시만 두고 결과는 알림창으로(ST-04 — 자리에는 그리지 않음).
        setCounting(true)
        uncountedDemand(ws.ws)
          .then((done) => alertsStore.getState().ingest(done.alerts, { title: texts.title, href: SCREEN }))
          .catch(() => undefined)
          .finally(() => setCounting(false))
      }
    } catch (error) {
      fail(error)
    } finally {
      setBusy(false)
    }
  }, [loaded, busy, ws.ws, ws.epoch, table, period, take, fail, onWs, texts.title])

  // 적용 되돌리기(grid-09 apply-undo (가)) — 적용한 바로 뒤 빈 이력의 되돌리기. 서버가 그 적용 칸을 앞 값으로 다시 적용하고 새 편집 표를 준다
  // (알림창 한 줄). 그 사이 칸 고침 · 다른 적용이 끼었으면 거절 — 「되돌릴 편집이 없습니다」(false).
  const undoApply = useCallback(async (): Promise<boolean> => {
    if (!loaded || busy) return false
    await loaded.sender.settled()
    setBusy(true)
    try {
      const reply = await postScreen<GridReply>(`/plan/workspaces/${ws.ws}/grids/${TABLE_PATH[table]}/undo-apply`, {
        draft_id: loaded.draftId,
        expected_epoch: ws.epoch,
        ...(period ? { from: String(period[0]), to: String(period[1]) } : {}),
      })
      take(reply)
      setNotice(null)
      if (reply.notice) flashAlert(reply.notice, texts.title)
      return true
    } catch (error) {
      if (error instanceof GridServerError && error.code === 'nothing') return false
      fail(error)
      return true
    } finally {
      setBusy(false)
    }
  }, [loaded, busy, ws.ws, ws.epoch, table, period, take, fail, texts.title])

  const discard = useCallback(async () => {
    if (!loaded || busy) return
    await loaded.sender.settled()
    setBusy(true)
    try {
      const reply = await discardGrid(ws.ws, table, { draft_id: loaded.draftId, expected_epoch: ws.epoch }, period)
      if (reply.grid && reply.grid.draft_id === loaded.draftId) {
        loaded.store.applyPatch(reply.grid.patch ?? [])
        loaded.store.replaceDraft(reply.grid.draft)
        loaded.sender.reset(reply.grid)
      }
      take(reply)
      setNotice(null)
    } catch (error) {
      fail(error)
    } finally {
      setBusy(false)
    }
  }, [loaded, busy, ws.ws, ws.epoch, table, period, take, fail])

  const changed = (reply: GridReply) => {
    take(reply)
    if (reply.notice) setNotice(reply.notice)
    setDialog(null)
  }

  const pending = cells > 0 || (table === PLAN && ws.staged)
  const prefix = table === PLAN ? 'pkg_plan' : 'yield'
  // 작업 줄이 작업 칸의 끝 칸일 때만 한 줄(알림 칸 · 셈 표지가 그 뒤에 서면 풀린다). 작업 칸과 그리드 칸 사이는 0.
  const [actionRow, oneLine] = useOneLine(texts.oneLine?.[table], !stopped && !notice && !counting, 0)
  // 다시 여는 동안(조회기간 · 편집본 판이 바뀜) 작업 줄 · 표를 0.3초 뒤 흐린다 — 지금 앱은 회차 동안 PKG PLAN · 수율 작업 줄 · 편집 표가
  // 낡음으로 흐린 채 같은 자리에 선다(ui/stale.ts). 처음 열기는 흐릴 앞 표가 없다.
  const reopening = loaded !== null && readStamp !== stamp
  // 열 숨김 — 작업 줄 「열 n개 숨김」 과 편집 표가 같은 기억(이 브라우저 · 표마다 — grid-21).
  const columns = useHiddenColumns(GRID_HOSTS[table], loaded?.store ?? null)
  return (
    <div
      className="capa-plan-grid"
      data-key={`${prefix}_scope`}
      aria-busy={reopening || undefined}
      data-stale={staleMark({ isFetching: reopening, data: loaded ?? undefined })}
    >
      <div className="capa-plan-actions" data-key={`${prefix}_actions`}>
        {stopped ? (
          'failed' in stopped ? (
            <div className="capa-data-error" role="alert">
              {stopped.failed}
            </div>
          ) : stopped.mark ? (
            // 상태 그릇의 못 그림 상태 — 마크 둘이 그 표 상자 높이 그릇 안에 선다(수율 표가 서지 못할 때 — 아래 자리가 표가 설 때와 같다).
            <StateBox state="error" height={GRID_HEIGHT} dataKey={`${prefix}_state`} mark={{ code: 'ST-20', text: stopped.mark, next: stopped.next, dataKey: null }} />
          ) : (
            <p className="capa-empty-line">{stopped.line}</p>
          )
        ) : (
          <div ref={actionRow} className="capa-plan-action-row" data-key={`${prefix}_action_row`}>
            {/* 단추 풍선은 지금 st.button(help=) 의 Streamlit 풍선 — 공용 풍선(title 아님). */}
            <Tipped text={texts.applyHelp[table] ?? ''}>
              <button
                type="button"
                className="capa-button capa-button-primary"
                data-key={table === PLAN ? 'apply_pkg_plan_changes' : 'apply_yield_changes'}
                onClick={() => void apply()}
              >
                <Icon name={texts.apply.icon} />
                {texts.apply.label}
              </button>
            </Tipped>
            <button
              type="button"
              className="capa-button"
              data-key={table === PLAN ? 'open_plan_paste' : 'open_yield_paste'}
              onClick={() => setDialog('paste')}
            >
              <Icon name={texts.paste.icon} />
              {texts.paste.label}
            </button>
            {table === PLAN ? (
              <div className="capa-st-popover" ref={moreBox}>
                {/* 지금 st.popover("", icon=more_horiz) — 아이콘 뒤 펼침 세모(열면 expand_less)가 붙는 팝오버 단추(공용 .capa-popover-toggle 자리). */}
                <button
                  ref={moreToggle}
                  type="button"
                  className="capa-button capa-popover-toggle"
                  aria-label={texts.more.help}
                  aria-describedby={texts.more.help ? moreTip.id : undefined}
                  aria-expanded={menu}
                  data-key="pkg_plan_more"
                  onClick={() => setMenu(!menu)}
                  {...(texts.more.help ? moreTip.handlers : {})}
                >
                  <Icon name={texts.more.icon} />
                  <Icon name={menu ? 'expand_less' : 'expand_more'} />
                </button>
                {texts.more.help ? <TipBubble tip={moreTip} text={texts.more.help} /> : null}
                {menu ? (
                  <div className="capa-st-popover-body" role="menu">
                    <button
                      type="button"
                      role="menuitem"
                      className="capa-button capa-button-stretch"
                      data-key="open_virtual_product"
                      onClick={() => {
                        setMenu(false)
                        setDialog('virtual')
                      }}
                    >
                      <Icon name={texts.virtual.icon} />
                      {texts.virtual.label}
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}
            {loaded ? <HideColumnsButton store={loaded.store} texts={loaded.store.shell.texts ?? null} columns={columns} dataKey={`${prefix}_hide_cols`} /> : null}
            {pending ? (
              <Tipped text={texts.discardHelp[table] ?? ''}>
                <button
                  type="button"
                  className="capa-button"
                  data-key={table === PLAN ? 'discard_pkg_plan_edits' : 'discard_yield_edits'}
                  onClick={() => void discard()}
                >
                  <Icon name={texts.discard.icon} />
                  {texts.discard.label}
                </button>
              </Tipped>
            ) : null}
            {pending && errors ? <span className="capa-st-red">{texts.errors.replace('{n}', errors.toLocaleString('ko-KR'))}</span> : null}
          </div>
        )}
        {notice ? (
          <div className="capa-st-alert" data-kind={notice.kind} role={notice.kind === 'error' ? 'alert' : 'status'}>
            {notice.icon ? <Icon name={notice.icon} /> : null}
            <span>{notice.text}</span>
          </div>
        ) : null}
        {counting ? <output className="capa-st-spinner" aria-label={texts.counting} /> : null}
      </div>
      <div className="capa-plan-grid-box" data-key={`${prefix}_grid_box`} data-one-line={oneLine ? true : undefined} style={oneLine}>
        {!loaded && !stopped ? <StateBox state="loading" height={GRID_HEIGHT} dataKey={`${prefix}_state`} /> : null}
        {loaded ? (
          <EditGrid
            store={loaded.store}
            sender={loaded.sender}
            label={table === PLAN ? texts.tabs[1]?.[1] ?? '' : texts.tabs[2]?.[1] ?? ''}
            height={GRID_HEIGHT}
            fitHeight
            toolbar
            widthHost={GRID_HOSTS[table]}
            hiddenCols={columns.hidden}
            onUndoApply={undoApply}
            pendingCols={reopening ? newMonthColumns(loaded.store.shell.valueCols, period, true) : undefined}
          />
        ) : null}
      </div>
      {lockedCsv && table === YIELD ? (
        <a className="capa-button" href={`/api/v1/views/load-conversion/locked-yield.csv?source=draft:${ws.ws}`} data-key="download_locked_yield_csv">
          <Icon name="download" />
          {lockedCsv}
        </a>
      ) : null}
      {dialog === 'paste' ? (
        <PasteDialog
          table={table}
          ws={ws}
          period={period}
          texts={texts}
          dropsEdits={cells > 0}
          onDone={changed}
          onClose={() => setDialog(null)}
        />
      ) : null}
      {dialog === 'virtual' ? (
        <VirtualProductDialog ws={ws} period={period} texts={texts} onDone={changed} onClose={() => setDialog(null)} />
      ) : null}
    </div>
  )
}

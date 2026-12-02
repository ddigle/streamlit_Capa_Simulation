// Purpose: 편집 표 시제품 시연(개발용 경로 — 화면 목록에 넣지 않는다).
// 주소 질의로 고른다:
//   ?mode=server&table=RQ_UPEH|RQ_RUN_RATE — 서버 편집본(/api/v1/grid-drafts)으로 합성 DB 의 기준 정보 표 한 장을 고친다.
//   ?mode=local&rows=1000 — 서버 없이 합성 큰 표(그리기 · 스크롤 확인). &readonly=1 이면 읽기 전용.
import { Activity, useCallback, useEffect, useMemo, useState, useSyncExternalStore } from 'react'
import { OpSender, type Counts } from '../history/sender.ts'
import { applyDraft, discardDraft, draftTransport, GridServerError, openDraft } from '../model/server.ts'
import { GridStore } from '../model/store.ts'
import { EditGrid } from '../view/EditGrid.tsx'
import { LocalTransport, syntheticShell } from './localTransport.ts'

interface Loaded {
  store: GridStore
  sender: OpSender
  draftId: string | null
  title: string
}

const EMPTY: Counts = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }

function params(): URLSearchParams {
  return new URLSearchParams(typeof window === 'undefined' ? '' : window.location.search)
}

declare global {
  interface Window {
    // 머리 없는 브라우저 확인이 저장소 · 보내기 상태를 읽는 자리(시연 쪽만).
    capaGridDemo?: Loaded
    // 머리 없는 브라우저 확인이 초점을 옮기지 않고 표를 숨기는(Activity — 화면 탭을 뒤로 가기로 옮긴 꼴) 손잡이(시연 쪽만).
    capaGridDemoHide?: (hidden: boolean) => void
  }
}

function localDemo(rows: number): Loaded {
  const shell = syntheticShell(rows)
  const store = new GridStore(shell)
  const made = { store, sender: new OpSender(store, new LocalTransport(shell), { rev: 0, gen: 'local', counts: EMPTY }), draftId: null, title: shell.title }
  window.capaGridDemo = made
  return made
}

export function GridDemo() {
  const query = params()
  const mode = query.get('mode') === 'local' ? 'local' : 'server'
  const table = query.get('table') ?? 'RQ_UPEH'
  const rows = Math.min(Math.max(Number(query.get('rows') ?? 1000) || 1000, 1), 50_000)
  const [readOnly, setReadOnly] = useState(query.get('readonly') === '1')
  const [loaded, setLoaded] = useState<Loaded | null>(() => (mode === 'local' ? localDemo(rows) : null))
  const [message, setMessage] = useState(mode === 'local' ? '' : '불러오는 중')

  useEffect(() => {
    let alive = true
    if (mode === 'local') return
    openDraft(table)
      .then((state) => {
        if (!alive || !state.shell) return
        const store = new GridStore(state.shell)
        store.replaceDraft(state.draft)
        const made = {
          store,
          sender: new OpSender(store, draftTransport(state.draft_id), { rev: state.rev, gen: state.gen, counts: state.counts }),
          draftId: state.draft_id,
          title: `${state.shell.title} · 리비전 ${state.revision_id.slice(0, 8)} · ${state.period[0]}–${state.period[1]}`,
        }
        window.capaGridDemo = made
        setLoaded(made)
        setMessage('')
      })
      .catch((error: unknown) => setMessage(error instanceof GridServerError ? error.message : '서버에 닿지 않았습니다'))
    return () => {
      alive = false
    }
  }, [mode, table])

  return (
    <main className="cg-demo">
      <h1>편집 표 시제품</h1>
      {loaded ? <DemoBody loaded={loaded} readOnly={readOnly} setReadOnly={setReadOnly} onMessage={setMessage} /> : null}
      <output className="cg-demo-message">{message}</output>
    </main>
  )
}

function DemoBody(props: { loaded: Loaded; readOnly: boolean; setReadOnly: (value: boolean) => void; onMessage: (text: string) => void }) {
  const { loaded, readOnly, setReadOnly, onMessage } = props
  const { store, sender, draftId } = loaded
  const subscribe = useMemo(() => sender.subscribe.bind(sender), [sender])
  const snapshot = useMemo(() => sender.snapshot.bind(sender), [sender])
  const status = useSyncExternalStore(subscribe, snapshot)
  const [hidden, setHidden] = useState(false)
  useEffect(() => {
    window.capaGridDemoHide = setHidden
    return () => {
      delete window.capaGridDemoHide
    }
  }, [])

  // 두 단추는 누른 때의 고침(편집기를 연 채 · Enter 직후)이 서버에 닿은 뒤 판정한다(UI-INP-07 — 잠긴 단추에 닿아 누름이 버려지지
  // 않게 늘 켜 둔다). 고친 칸이 없으면 아무것도 하지 않는다(알리지도 않는다).
  const discard = useCallback(async () => {
    if (!draftId) return
    await sender.settled()
    const now = sender.snapshot()
    if (now.state === 'refused' || !now.counts.cells) return
    try {
      const state = await discardDraft(draftId)
      store.applyPatch(state.patch ?? [])
      sender.reset(state)
      onMessage('편집을 버렸습니다')
    } catch (error) {
      onMessage(error instanceof GridServerError ? error.message : '서버에 닿지 않았습니다')
    }
  }, [draftId, store, sender, onMessage])

  const apply = useCallback(async () => {
    if (!draftId) return
    await sender.settled()
    const now = sender.snapshot()
    if (now.state === 'refused' || !now.counts.cells) return
    try {
      const state = await applyDraft(draftId, now.rev)
      if (state.shell) store.replaceShell(state.shell)
      sender.reset(state)
      onMessage(`${state.applied_cells ?? 0}칸을 편집본에 적용했습니다 — 저장은 아직입니다`)
    } catch (error) {
      onMessage(error instanceof GridServerError ? error.message : '서버에 닿지 않았습니다')
    }
  }, [draftId, store, sender, onMessage])

  const editable = !readOnly && Boolean(draftId) && status.state !== 'refused'
  return (
    <section aria-label={loaded.title}>
      <p className="cg-demo-title">{loaded.title}</p>
      <div className="cg-demo-tools">
        <button type="button" onClick={() => sender.undo()} disabled={readOnly || !status.counts.undo}>
          되돌리기
        </button>
        <button type="button" onClick={() => sender.redo()} disabled={readOnly || !status.counts.redo}>
          다시 실행
        </button>
        <button type="button" onClick={() => void apply()} disabled={!editable}>
          변경사항 적용
        </button>
        {status.counts.cells || status.pending ? (
          <button type="button" onClick={() => void discard()} disabled={!editable}>
            편집 취소
          </button>
        ) : null}
        <label>
          <input type="checkbox" checked={readOnly} onChange={(event) => setReadOnly(event.target.checked)} /> 읽기 전용
        </label>
        <span className="cg-demo-rev" data-rev={status.rev}>
          판 {status.rev}
        </span>
      </div>
      <Activity mode={hidden ? 'hidden' : 'visible'}>
        <EditGrid store={store} sender={sender} readOnly={readOnly} label={loaded.title} height={520} />
      </Activity>
    </section>
  )
}

// Purpose: 커뮤니티 화면 — 아이디를 정해 들어가면 같은 출처 게임 문서(/village.html)를 창 하나로 띄우고 통로 · 다리를 쥔다. 저장된 아이디가 있으면 폼 없이 바로 들어가고, 거절되면 폼(거절 글은 입력 곁).
// 화면이 숨으면(<Activity hidden> — effect 정리) 통로를 닫고(leave) 게임에 숨김을 알리며, 다시 보이면 그 아이디로 조용히 다시 들어간다
// (다른 창에 옮겨 갔거나 · 꺼졌거나 · 아이디가 거절된 뒤는 아니다). 통로 · 다리 물건은 화면 수명 동안 하나 — 폴링으로 물러선 것이 숨었다
// 보여도 남는다. 다리는 게임 창을 띄우기 전에 세우고, 탭을 닫으면 바깥 틀이 걷는다(AppShell). 게임 창은 처음 들어간 뒤에만 띄운다
// (게임이 부팅 때 me() 를 읽는다).
// 들어가기는 저장(store.ts)이 열린 뒤다 — 서버 저장이면 서버의 별명으로 바로 들어가고(별명은 서버 · 이 브라우저 · 폼 차례), 아직 못 읽었으면 가운데 판이 기다린다.
// 숨거나 문서가 닫힐 때는 저장이 먼저 마지막 판을 보낸 뒤 통로를 닫는다. 앞뒤로 가기로 되살아난 문서는 숨었다 다시 보인 것과 똑같이 다룬다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { useMe } from '../../api/client.ts'
import { appPath } from '../../api/root.ts'
import { StateBox } from '../../ui/StateBox.tsx'
import { createVillageBridge, installVillageBridge } from './bridge.ts'
import { ConnectionMark, type Mark } from './ConnectionMark.tsx'
import { focusFrame, forwardFrameInput } from './frameInput.ts'
import { IdForm } from './IdForm.tsx'
import { identityOf, saveName, savedName, type Identity } from './identity.ts'
import { STATUS_QUERY_KEY } from './status.ts'
import { VillageStore } from './store.ts'
import { COMMUNITY_TEXT } from './texts.ts'
import { CommunityTransport, defaultDeps, type TransportDeps } from './transport.ts'
import './community.css'

/** 게임 문서 주소(Vite 둘째 입구 frontend/village.html). */
export const VILLAGE_PATH = appPath('/village.html')

/** 들어가 이어진 아이디 — 이어지지 않았으면 null. */
function joinedName(state: { connected: boolean; me: unknown; name: string | null }): string | null {
  return state.connected && state.me ? state.name : null
}

export function CommunityScreen(props: { deps?: Partial<TransportDeps> | undefined }) {
  const me = useMe().data
  const client = useQueryClient()
  const [identity, setIdentity] = useState<Identity | null>(null)
  const [renaming, setRenaming] = useState(false)
  // 폼에서 보낸 아이디와 그때의 나(세션 열쇠) — 그 뒤 새 나가 오면 이 보냄이 끝난 것이다(끊겨도 나는 남아 끝남이 풀리지 않는다).
  const [sent, setSent] = useState<{ name: string; from: string | null } | null>(null)
  const [held] = useState(() => {
    const keys: { identity: Identity | null } = { identity: null }
    const { now, random, setTimer, clearTimer } = { ...defaultDeps(), ...props.deps }
    const store: VillageStore = new VillageStore({
      post: (path, body, keepalive) => transport.post(path, body, keepalive),
      stepAside: (kind) => transport.stepAside(kind),
      reconnect: () => transport.reconnect(),
      now,
      random,
      setTimer,
      clearTimer,
    })
    const transport = new CommunityTransport({
      key: () => keys.identity?.deviceKey ?? null,
      // 허브가 꺼짐을 알리면 상태를 다시 묻는다 — 꺼짐이 서면 바깥 틀이 이 탭을 걷고 HOME 을 연다.
      onOff: () => void client.invalidateQueries({ queryKey: STATUS_QUERY_KEY }),
      gate: () => store.gate(),
      onMoved: () => store.stop(),
      ...props.deps,
    })
    const village = createVillageBridge({
      transport,
      saveKey: () => keys.identity?.saveKey ?? '',
      store,
      onRename: () => {
        setSent(null)
        setRenaming(true)
      },
    })
    return { keys, transport, village, store }
  })
  const { keys, transport, village, store } = held
  const state = useSyncExternalStore(transport.subscribe, transport.getState)
  const phase = useSyncExternalStore(store.subscribe, store.getPhase)
  const shut = useSyncExternalStore(store.subscribe, store.getShut)
  // 저장이 열렸다 — 서버 저장(ready)이거나 브라우저 저장(off)이다. 그 전에는 들어가지도 폼을 세우지도 않는다.
  const opened = phase === 'ready' || phase === 'off'
  const frame = useRef<HTMLIFrameElement>(null)
  // 앞 그림에서 게임 창이 서 있었고 폼 · 가운데 판이 그 앞을 막았나 — 막음이 걷히면 초점을 게임으로 돌린다.
  const lastBlock = useRef({ shown: false, blocked: false })
  const root = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!me) return undefined
    let live = true
    void identityOf(me).then((found) => {
      if (!live) return
      // 다시 보일 때마다 이 효과가 다시 돈다 — 같은 열쇠면 그 물건을 두어 아래 들어가기 효과가 한 번 더 돌지 않게.
      const before = keys.identity
      if (before && before.saveKey === found.saveKey && before.deviceKey === found.deviceKey) return
      keys.identity = found
      setIdentity(found)
    })
    return () => {
      live = false
    }
  }, [me, keys])

  // 되살아난 문서 — 신원 물건을 새로 지어 아래 보임 · 들어가기 효과를 다시 돌린다.
  useEffect(() => {
    const back = (event: PageTransitionEvent) => {
      if (event.persisted) setIdentity((before) => before && { ...before })
    }
    window.addEventListener('pageshow', back)
    return () => window.removeEventListener('pageshow', back)
  }, [])

  // 보임 · 숨음 — 보이면 다리를 세우고 저장을 열며, 숨으면(탭 닫기 포함) 마지막 판을 보내고 통로를 닫고 게임에 알린다. 저장이 먼저다 — 게임은
  // 보임을 듣는 자리에서 판을 적을 수 있고(날 넘김), 그것이 떠나는 저장으로 나가면 안 된다.
  useEffect(() => {
    if (!identity) return undefined
    installVillageBridge(window, village.bridge)
    store.start(identity)
    village.setHidden(false)
    const last = () => store.leave()
    window.addEventListener('pagehide', last)
    return () => {
      window.removeEventListener('pagehide', last)
      store.leave()
      transport.leave()
      village.setHidden(true)
    }
  }, [identity, store, transport, village])

  // 저장이 열린 뒤 · 다시 보일 때마다 그 아이디로 들어간다.
  useEffect(() => {
    if (!identity || !opened) return
    const now = transport.getState()
    const want = now.name ?? store.name ?? savedName(identity.saveKey)
    if (want && !now.refusal && now.status !== 'moved' && now.status !== 'off') transport.enter(want)
  }, [identity, opened, store, transport])

  // 들어가 이어지면 그 사람 아이디로 적어 둔다.
  const joined = joinedName(state)
  useEffect(() => {
    if (identity && joined) saveName(identity.saveKey, joined)
  }, [identity, joined])

  const gameShown = state.me !== null
  // 게임 창이 서 있는 동안 창 안의 F8 · Esc · 누름을 바깥 틀에 넘긴다. 게임을 누른 채 화면이 숨으면(브라우저 「뒤로」) 초점은 저절로 나오지 않아
  // 글쇠와 F8 이 숨은 게임으로 가므로, 걷을 때 게임 창에서 뺀다 — 이 효과가 쥔 창으로 본다(걷을 때 ref 는 이미 비었다).
  useEffect(() => {
    const node = frame.current
    if (!gameShown || !node) return undefined
    const stop = forwardFrameInput(node)
    return () => {
      stop()
      if (document.activeElement === node) node.blur()
    }
  }, [gameShown])

  const saved = identity ? (store.name ?? savedName(identity.saveKey)) : null
  // 보낸 아이디로 새로 들어갔나 — 한 번 들어가면 뒤의 끊김 · 숨김 · 다른 창으로 풀리지 않는다.
  const sentDone = sent !== null && state.me !== null && state.me.peer !== sent.from && state.refusal === null
  // 아이디 바꾸기 폼은 보낸 아이디로 들어가면 닫힌다.
  const renameOpen = renaming && !sentDone
  // 폼에서 처음 들어가는 동안은 폼을 두고 단추만 흐린다(거절이면 그 자리에 글).
  const firstWait = sent !== null && state.me === null && !state.ended
  // 서버 저장에서 다른 곳이 이어받았으면 폼을 보내도 문이 거절한다 — 폼을 걷고 판의 「여기서 다시 하기」 를 먼저 누르게 한다.
  const taken = phase === 'ready' && state.status === 'moved' && !state.ended
  const formOpen = identity !== null && opened && !taken && (renameOpen || firstWait || state.refusal !== null || (state.name === null && saved === null))
  const busy = sent !== null && !sentDone && state.refusal === null && !state.ended
  // 허브 글이 먼저, 비었으면 갈래 글.
  const refusal = state.refusal ? state.refusal.message || COMMUNITY_TEXT.refusal[state.refusal.code] || null : null
  // 다른 창 · 꽉 참은 가운데 판. 게임 창이 선 뒤의 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 머리 띠가 다리의 status() 로 그린다 — 화면이
  // 그 위에 표지를 또 겹치면 게임 머리 단추를 가린다.
  const entered = state.name !== null && state.refusal === null && !state.ended
  const marked = taken || (entered && !renameOpen && (state.status === 'moved' || state.status === 'full'))
  // 저장된 아이디로 들어가는 동안(게임 창이 아직 없음) — 표지를 그릴 게임 머리가 없으니 가운데 판이 「다시 붙는 중」 을 맡는다.
  const waiting = !formOpen && !gameShown && entered && state.status === 'retry'
  // 저장이 닫힌 채거나 쥔 판이 낡았을 수 있는데 문의 답이 아직이다(「여기서 다시 하기」 · 다시 보임 · 서버가 차례표를 모름) — 게임을 만지지 못하게 둔다.
  const reopening = !formOpen && gameShown && entered && shut && state.status === 'retry'
  const blocked = formOpen || marked || reopening
  let mark: Mark | null = null
  if (phase === 'broken') mark = 'broken'
  else if (!opened) mark = state.ended || state.status === 'off' ? null : 'load'
  else if (marked) mark = taken ? 'taken' : state.status === 'full' ? 'full' : 'moved'
  else if (reopening) mark = 'load'
  else if (waiting) mark = 'retry'
  useEffect(() => {
    const was = lastBlock.current
    lastBlock.current = { shown: gameShown, blocked }
    if (!(was.shown && was.blocked && gameShown && !blocked)) return
    // 초점이 이 화면 안(걷힌 폼 · 판)이나 빈 곳일 때만 게임 창으로 — 꽉 참이 저절로 풀리는 동안 사람이 연 바깥 판(Alarm 등)의 초점을 빼앗지 않는다.
    const active = document.activeElement
    if (active === null || active === document.body || root.current?.contains(active)) focusFrame(frame.current)
  }, [gameShown, blocked])

  if (!identity) return <StateBox state="loading" />
  return (
    <div ref={root} className="cm-root" data-testid="community-screen">
      {formOpen ? (
        <IdForm
          key={renameOpen ? 'rename' : 'enter'}
          initial={renameOpen ? (state.me?.name ?? state.name ?? '') : (state.name ?? '')}
          refusal={refusal}
          busy={busy}
          onSubmit={(name) => {
            setSent({ name, from: transport.getState().me?.peer ?? null })
            transport.enter(name, true)
          }}
          onCancel={
            renameOpen
              ? () => {
                  setRenaming(false)
                  // 바꾸려던 아이디가 거절돼 끊겼으면 적어 둔 아이디로 다시 들어간다.
                  const back = savedName(identity.saveKey)
                  if (!transport.getState().connected && back) transport.enter(back)
                }
              : undefined
          }
        />
      ) : null}
      {gameShown ? (
        // 게임은 같은 출처 문서이고 부모의 다리(window.capaVillage)를 읽어야 서서 sandbox 를 걸지 않는다 — allow-scripts 만 걸면 출처가 null 이
        // 되어 다리 · 웹소켓 출처 확인이 막히고, allow-same-origin 을 함께 두면 칸막이가 되지 않는다(모듈 창과 같은 판단). 남이 보낸 글은 게임이
        // textContent · fillText 로만 그린다(tests/test_village_game_files.py 가 지킨다).
        // oxlint-disable-next-line react/iframe-missing-sandbox
        <iframe
          ref={frame}
          className="cm-frame"
          data-testid="community-frame"
          title={COMMUNITY_TEXT.frameTitle}
          src={VILLAGE_PATH}
          hidden={formOpen}
          // 가운데 판이 선 동안은 게임이 입력을 받지 않는다(끊긴 채 친 말이 보낸 것처럼 남지 않게).
          inert={marked || reopening || undefined}
        />
      ) : null}
      {mark ? (
        <ConnectionMark
          mark={mark}
          onBack={() => {
            if (mark === 'broken') {
              store.start(identity)
              return
            }
            if (mark === 'taken') {
              // 닫히기 앞에 연 폼은 버린다 — 그 폼에 남은 별명이 그사이 다른 곳에서 바꾼 별명을 되돌린다.
              setRenaming(false)
              setSent(null)
              store.takeOver()
            }
            if (state.name) transport.enter(state.name)
          }}
        />
      ) : null}
    </div>
  )
}

export default function CommunityPage() {
  return <CommunityScreen />
}

// Purpose: 모듈 화면 창(R1 — 모듈 화면만 새 앱 안 창) — 새 서버 /m 아래 Streamlit 손님(module_window_page.py)을 창(iframe)으로 띄운다.
// 모듈마다 창 하나(L44 권장): 같은 모듈의 화면 탭 여럿이 한 창을 나눠 쓰고, 탭을 고르면 창 안 화면만 바꾼다(부모 메시지
// REQUEST_PAGE_CHANGE — 서버가 host-config 를 이 출처 하나로 좁혀 둔다). 세션이 하나라 모듈 화면끼리 ctx.key 칸을 지금처럼 나눈다.
// 창은 탭 칸(ScreenHost) 밖 한 자리에 모듈 id 로 두고 보임만 바꾼다 — 창을 옮기면 다시 읽혀 세션이 사라진다. 탭을 떠나도,
// 그 모듈의 마지막 탭을 닫아도 창은 숨어서 살아 있다 — 새로고침 전까지 모듈 값이 남는다(C21 — 지금 앱 session_state 처럼). 창 차례는
// 처음 연 차례라 탭 차례를 바꿔도 창을 옮기지 않는다. 테마를 바꾸면 창을 새 테마로 다시 읽는다 — 지금 앱 테마 단추도 새로고침이다.
// 알림 다리: 창 문서의 표지(data-capa-alerts — 지금 alerts.emit 그대로)를 회차가 끝날 때 · 창 문서가 바뀐 뒤 조금 있다 읽어 이 앱 알림
// 칸에 싣는다(같은 출처). 같은 표지는 두 번 싣지 않는다. 보이지 않는 창(탭을 떠났거나 마지막 탭을 닫음)은 싣지 않는다 — 지금 앱은 그
// 모듈 화면이 돌지 않아 알림이 나지 않는다(8차 D5). 숨은 동안 선 상태 알림은 열쇠마다 마지막 것만 쥐었다가 창이 다시 보일 때 싣고
// (지금 앱은 돌아온 회차가 그 상태를 다시 냄), 사건 알림은 버린다(지금 앱에는 그 회차가 없다).
// 숨은 창은 자동 새로 고침(st.fragment run_every)도 멈춘다(C24 (가)) — 창 문서가 제 시계를 창 요소의 hidden 동안 거르고
// (서버 module_window.PAUSE_SCRIPT), 창이 다시 보이면 여기서 창 문서의 capaShown() 을 불러 거른 시계를 한 번 바로 돌린 뒤 제
// 간격대로 잇는다 — 지금 앱이 떠난 화면을 돌리지 않다가 돌아온 회차에서 이어 세는 것과 같다. 세션은 그대로라 값(C21)은 남는다.
// 운영 꼴(장부 I1 — 통합인증 켜짐): 창 문서의 사람 입력은 부모 문서까지 오르지 않으므로 창 문서의 입력(pointerdown · keydown ·
// wheel · touchstart, 사람 입력만)을 들어 이 문서에 MODULE_INPUT_EVENT 로 알린다 — 바깥 틀의 로그인 연장 판정이 그것도 센다. 창 안
// Streamlit 은 제 오류 창을 띄우지 않고(서버 host-config blockErrorDialogs) 연결 끊김 · 다시 붙음 · 오류 창 메시지를 부모에게
// 보낸다 — 그것을 MODULE_CONNECTION_EVENT 로 알려 바깥 틀 띠 하나가 맡는다(창마다 띠를 세우지 않는다).
import { useEffect, useRef, useState } from 'react'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useModuleBox, type ModulePage } from './api.ts'

const MARKER = 'data-capa-alerts'

/** 창 안 사람 입력 — 이 문서(window)에 내는 사건 이름. detail 은 { module }. 바깥 틀의 로그인 연장 판정이 사람 입력으로 센다. */
export const MODULE_INPUT_EVENT = 'capa:module-input'
/** 창 연결 · 오류 창 — 이 문서(window)에 내는 사건 이름. detail 은 ModuleConnectionDetail. 바깥 틀 띠가 맡는다. */
export const MODULE_CONNECTION_EVENT = 'capa:module-connection'
/** 듣는 사람 입력 — 지금 앱 로그인 연장(components/sso_refresh.USE_EVENTS)과 같은 넷. */
export const INPUT_EVENTS = ['pointerdown', 'keydown', 'wheel', 'touchstart'] as const
/** 창 안 입력을 알리는 가장 짧은 사이 — 굴림처럼 잦은 입력을 다 알리지 않는다(연장 차례는 바깥 판정이 정한다). */
export const INPUT_FORWARD_GAP_MS = 1000

/** 창 연결 사건 — lost(연결 끊김 · retrying 이면 다시 붙는 중), back(끊겼다 다시 붙음), error(창 안 Streamlit 이 띄우려던 오류 창 —
 *  제목 error · 글 message, 「Connection error」 는 다시 붙기를 그만둔 것). */
export type ModuleConnectionDetail =
  | { module: string; state: 'lost'; retrying: boolean }
  | { module: string; state: 'back' }
  | { module: string; state: 'error'; error: string; message: string }

/** 창 주소 — 이 앱 테마를 싣는다(파이썬 색 ?theme= · Streamlit 위젯 색 embed_options=<테마>_theme — [theme] · [theme.dark]).
 *  위젯 테마를 늘 못박는다 — 비우면 Streamlit 이 운영체제 테마를 따라 앱과 갈릴 수 있다. */
export function frameSrc(base: string, address: string, theme: 'light' | 'dark'): string {
  return `${base}/${address}?embed=true&theme=${theme}&embed_options=${theme}_theme`
}

export type GuestPage = { urlPathname?: string | null; pageScriptHash?: string }

/** 손님이 알린 화면 목록에서 그 주소의 화면 해시(없으면 null). */
export function hashOf(pages: readonly GuestPage[], address: string): string | null {
  return pages.find((page) => page.urlPathname === address)?.pageScriptHash ?? null
}

/** 창 문서의 알림 표지 가운데 지난번과 값이 바뀐 것만 알림 목록으로 — 같은 표지를 두 번 싣지 않는다. */
export function freshNotes(doc: Document, seen: WeakMap<Element, string>): AlertNote[] {
  const notes: AlertNote[] = []
  for (const element of doc.querySelectorAll(`[${MARKER}]`)) {
    const value = element.getAttribute(MARKER) ?? ''
    if (seen.get(element) === value) continue
    seen.set(element, value)
    try {
      const parsed: unknown = JSON.parse(value)
      if (Array.isArray(parsed)) {
        for (const note of parsed) if (note && typeof note === 'object') notes.push(note as AlertNote)
      }
    } catch {
      // 꼴이 깨진 표지는 버린다(지금 alert_center 도 읽지 못한 표지를 건너뛴다).
    }
  }
  return notes
}

/** 켜진 모듈 화면이 아닌 모듈 주소(꺼짐 · 실패 · 모르는 화면)로 연 탭의 사건 알림(FL-02 — 지금 missing_page). 꺼지거나 실패한
 *  모듈이면 서버가 지은 그 모듈 글(이름 · 담당), 아니면 바깥 틀 「없는 화면 주소」 글. 전문의 {path} 는 연 주소다. */
export function missingModuleNote(
  address: string,
  moduleId: string | null,
  off: Readonly<Record<string, { short: string; full: string }>>,
  missing: { code: string; level: AlertNote['level']; short: string; full: string },
): AlertNote {
  const own = moduleId ? off[moduleId] : undefined
  return {
    code: missing.code,
    kind: 'event',
    level: missing.level,
    short: (own?.short ?? missing.short).replace('{path}', address),
    full: (own?.full ?? missing.full).replace('{path}', address),
    scope: `missing:${address}`,
  }
}

type GuestMessage = {
  type?: string
  appPages?: GuestPage[]
  currentPageName?: string
  scriptRunState?: string
  attemptingToReconnect?: boolean
  error?: unknown
  message?: unknown
}

/** 창 하나를 모는 것 — 손님 메시지 · 화면 바꾸기 · 알림 표지 읽기. 화면이 주는 값(want · visible …)은 그림마다 옮겨 둔다. */
export class FrameDriver {
  frame: HTMLIFrameElement | null = null
  guestPages: GuestPage[] = []
  /** 창이 지금 보이는 화면 — 처음은 창을 연 주소(그 화면을 다시 청하지 않게). */
  current: string | null
  constructor(first: string | null = null) {
    this.current = first
  }
  asked: string | null = null
  seen = new WeakMap<Element, string>()
  want = ''
  visible = false
  pages: ReadonlyMap<string, ModulePage> = new Map()
  follow: (address: string) => void = () => {}
  /** 이 창의 모듈 id — 바깥에 알리는 사건의 detail. */
  module = ''
  /** 사람 입력인가 — 브라우저가 낸 입력만(isTrusted). 시험이 바꿔 끼운다. */
  trusted: (event: Event) => boolean = (event) => event.isTrusted
  /** 지금 시각(ms) — 시험이 바꿔 끼운다. */
  now: () => number = () => Date.now()

  private observer: MutationObserver | null = null
  private timer: number | null = null
  /** 숨은 동안 읽은 상태 알림(코드 | 범위 → 마지막 표지) — 창이 다시 보일 때 싣는다. */
  private held = new Map<string, AlertNote>()
  /** 입력을 듣는 창 문서 — 창이 다시 읽히면 새 문서로 옮긴다. */
  private inputDoc: Document | null = null
  private lastInput = Number.NEGATIVE_INFINITY
  /** 연결이 끊겼다고 알린 뒤인가 — 다시 붙을 때만 back 을 알린다(처음 붙음은 알리지 않는다). */
  private lost = false

  private readonly onInput = (event: Event): void => {
    if (!this.trusted(event)) return
    const now = this.now()
    if (now - this.lastInput < INPUT_FORWARD_GAP_MS) return
    this.lastInput = now
    window.dispatchEvent(new CustomEvent(MODULE_INPUT_EVENT, { detail: { module: this.module } }))
  }

  private tell(detail: ModuleConnectionDetail): void {
    window.dispatchEvent(new CustomEvent<ModuleConnectionDetail>(MODULE_CONNECTION_EVENT, { detail }))
  }

  /** 창 문서가 바뀌면(표지가 그려지면) 조금 뒤 표지를 다시 읽는다 — 회차 끝 메시지가 표지를 그리기 전에 올 때가 있다. 창 문서의
   *  사람 입력도 듣는다(로그인 연장 — MODULE_INPUT_EVENT). */
  watch(): void {
    this.stop()
    const doc = this.frame?.contentDocument
    if (!doc?.documentElement) return
    for (const name of INPUT_EVENTS) doc.addEventListener(name, this.onInput, { capture: true, passive: true })
    this.inputDoc = doc
    const view = doc.defaultView ?? window
    this.observer = new view.MutationObserver(() => {
      if (this.timer !== null) window.clearTimeout(this.timer)
      this.timer = window.setTimeout(() => {
        this.timer = null
        this.scan()
      }, 150)
    })
    this.observer.observe(doc.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: [MARKER] })
  }

  stop(): void {
    for (const name of INPUT_EVENTS) this.inputDoc?.removeEventListener(name, this.onInput, { capture: true })
    this.inputDoc = null
    this.observer?.disconnect()
    this.observer = null
    if (this.timer !== null) window.clearTimeout(this.timer)
    this.timer = null
  }

  scan(): void {
    const doc = this.frame?.contentDocument
    if (!doc) return
    const fresh = freshNotes(doc, this.seen)
    const stateKey = (note: AlertNote) => `${note.code}|${note.scope ?? ''}`
    if (!this.visible) {
      for (const note of fresh) if (note.kind === 'state') this.held.set(stateKey(note), note)
      return
    }
    // 숨은 동안 쥔 상태 알림 — 같은 열쇠가 이번에 새로 오면 새 것만.
    const latest = new Set(fresh.filter((note) => note.kind === 'state').map(stateKey))
    const notes = [...[...this.held.values()].filter((note) => !latest.has(stateKey(note))), ...fresh]
    this.held.clear()
    if (!notes.length) return
    const here = this.pages.get(this.current ?? this.want)
    // 알림 줄의 화면 칸은 탭 이름(지금 alerts.note_page(tab_label) — 「 (구현중)」 을 뗀 글).
    alertsStore.getState().ingest(notes, { title: here?.tab_label ?? here?.title ?? '', href: here?.href ?? this.want })
  }

  /** 창이 다시 보일 때 — 숨은 동안 거른 자동 새로 고침을 한 번 바로 돌린다(창 문서의 capaShown — 서버 PAUSE_SCRIPT). 다른
   *  화면을 청해 둔 참이면 부르지 않는다 — 화면을 바꾸는 회차가 그 시계를 걷고 새 화면을 처음부터 돌린다. */
  resume(): void {
    if (this.asked !== null) return
    try {
      const guest = this.frame?.contentWindow as (Window & { capaShown?: () => void }) | null | undefined
      if (typeof guest?.capaShown === 'function') guest.capaShown()
    } catch {
      // 창 문서를 못 읽으면(다시 읽는 중) 다음 시계가 제 간격에 이어 돈다.
    }
  }

  ask(target: string): void {
    const guest = this.frame?.contentWindow
    const hash = hashOf(this.guestPages, target)
    // 청해 둔 화면이 있으면 그것과 견준다 — 빨리 두 번 바꾼 탭이 앞 청의 답(SET_CURRENT_PAGE_NAME)에 끌려가지 않게.
    if (!guest || !hash || (this.asked ?? this.current) === target) return
    this.asked = target
    guest.postMessage({ stCommVersion: 1, type: 'REQUEST_PAGE_CHANGE', pageScriptHash: hash }, window.location.origin)
  }

  receive(event: MessageEvent<GuestMessage>): void {
    if (event.source !== this.frame?.contentWindow || event.origin !== window.location.origin) return
    const data = event.data
    if (!data || typeof data !== 'object') return
    if (data.type === 'SET_APP_PAGES' && Array.isArray(data.appPages)) {
      this.guestPages = data.appPages
      if (this.visible) this.ask(this.want)
    } else if (data.type === 'SET_CURRENT_PAGE_NAME') {
      const name = data.currentPageName ?? ''
      this.current = name
      if (this.asked === name) this.asked = null
      if (!this.visible || this.asked !== null || name === this.want) return
      // 창 안에서 옮겨 간 화면(st.switch_page · st.page_link) — 이 모듈 화면이면 그 탭을 연다. 아니면 고른 탭으로 되돌린다.
      if (this.pages.has(name)) this.follow(name)
      else this.ask(this.want)
    } else if (data.type === 'SCRIPT_RUN_STATE_CHANGED' && data.scriptRunState !== 'running') {
      this.scan()
    } else if (data.type === 'WEBSOCKET_DISCONNECTED') {
      this.lost = true
      this.tell({ module: this.module, state: 'lost', retrying: data.attemptingToReconnect !== false })
    } else if (data.type === 'WEBSOCKET_CONNECTED' && this.lost) {
      this.lost = false
      this.tell({ module: this.module, state: 'back' })
    } else if (data.type === 'CLIENT_ERROR_DIALOG') {
      this.tell({ module: this.module, state: 'error', error: String(data.error ?? ''), message: String(data.message ?? '') })
    }
  }
}

function ModuleFrame(props: {
  module: string
  base: string
  address: string
  visible: boolean
  theme: 'light' | 'dark'
  pages: ReadonlyMap<string, ModulePage>
  onFollow: (address: string) => void
}) {
  const { address, visible, pages, onFollow } = props
  // 창은 처음 연 주소의 화면으로 선다(모는 것은 그 주소를 지금 화면으로 들고 시작한다).
  const driver = useRef(new FrameDriver(address))
  // 처음 연 주소로 한 번만 짓는다 — src 가 바뀌면 창이 다시 읽힌다.
  const [src] = useState(() => frameSrc(props.base, address, props.theme))

  useEffect(() => {
    const held = driver.current
    held.want = address
    held.visible = visible
    held.pages = pages
    held.follow = onFollow
    held.module = props.module
  })

  useEffect(() => {
    const held = driver.current
    const onMessage = (event: MessageEvent<GuestMessage>) => held.receive(event)
    window.addEventListener('message', onMessage)
    return () => {
      window.removeEventListener('message', onMessage)
      held.stop()
    }
  }, [])

  // 이 모듈의 탭을 고르면 창 안 화면을 그 탭으로 — 창이 보일 때 숨은 동안 거른 자동 새로 고침을 잇고 표지도 다시 읽는다(숨은
  // 동안 낸 알림).
  useEffect(() => {
    if (!visible) return
    driver.current.ask(address)
    driver.current.resume()
    driver.current.scan()
  }, [visible, address])

  return (
    // 손님은 같은 출처에서 스크립트를 돌려야 서고(websocket · 저장소), 부모가 창 문서의 알림 표지를 읽는다 — sandbox 에
    // allow-scripts 와 allow-same-origin 을 함께 두면 칸막이가 되지 않아 걸지 않는다(모듈은 지금도 코어와 한 프로세스다).
    // oxlint-disable-next-line react/iframe-missing-sandbox
    <iframe
      ref={(element) => {
        driver.current.frame = element
      }}
      className="capa-module-frame"
      data-testid="module-frame"
      data-module={props.module}
      title={pages.get(address)?.title ?? address}
      src={src}
      hidden={!visible}
      allow="clipboard-write; fullscreen"
      allowFullScreen
      onLoad={() => {
        driver.current.watch()
        driver.current.scan()
      }}
    />
  )
}

/** 창을 둔 모듈 하나 — 창에 넘기는 화면 주소(지금 탭 · 그 모듈의 첫 탭, 탭이 없으면 마지막으로 넘긴 주소). */
export type HeldWindow = { module: string; address: string }
/** 창을 둔 모듈들(처음 연 차례)과 그 창들을 지은 테마. */
export type HeldWindows = { theme: 'light' | 'dark'; windows: readonly HeldWindow[] }

/** 창을 둘 모듈 — 열린 탭이 있는 모듈과, 이 화면 수명에서 연 적이 있어 탭을 모두 닫은 모듈(C21 — 숨겨 두고 새로고침 전까지 값을
 *  지킴). 차례는 처음 연 차례 그대로이고 새 모듈은 끝에 붙는다 — 창(iframe)은 문서 안에서 자리를 옮기면 다시 읽혀 세션이 사라지므로
 *  탭 차례를 따르지 않는다. 걷는 것은 둘뿐이다: 켜진 모듈 화면 목록에서 빠진 모듈, 그리고 테마를 바꿀 때 열린 탭이 없는 모듈(창은
 *  어차피 새 테마로 다시 읽혀 값이 처음으로 돌아간다 — 보지 않는 세션을 새로 세우지 않는다). 바뀐 것이 없으면 앞 값을 그대로 준다. */
export function heldWindows(
  previous: HeldWindows,
  tabs: readonly string[],
  active: string,
  pages: ReadonlyMap<string, ModulePage>,
  theme: 'light' | 'dark',
): HeldWindows {
  const tabbed = new Map<string, string>()
  for (const key of tabs) {
    const page = pages.get(key)
    if (page && !tabbed.has(page.module)) tabbed.set(page.module, key)
  }
  const activeModule = pages.get(active)?.module
  if (activeModule !== undefined && tabs.includes(active)) tabbed.set(activeModule, active)
  const known = new Set([...pages.values()].map((page) => page.module))
  const themeChanged = previous.theme !== theme
  const windows: HeldWindow[] = []
  for (const held of previous.windows) {
    const address = tabbed.get(held.module)
    if (!known.has(held.module) || (address === undefined && themeChanged)) continue
    windows.push({ module: held.module, address: address ?? held.address })
  }
  for (const [module, address] of tabbed) {
    if (!windows.some((held) => held.module === module)) windows.push({ module, address })
  }
  const same =
    !themeChanged &&
    windows.length === previous.windows.length &&
    windows.every(
      (held, index) => held.module === previous.windows[index]?.module && held.address === previous.windows[index]?.address,
    )
  return same ? previous : { theme, windows }
}

/** 모듈 창들 — 바깥 틀 본문(capa-shell-body)에 탭 칸과 나란히 둔다(어느 모듈에 창을 두나는 heldWindows). 보이는 창은 지금 탭의
 *  모듈 창 하나이고, 숨은 창이 머문 화면은 그대로다(다시 고르면 · 다시 열면 고른 탭 화면으로 바꾼다). */
export function ModuleWindows(props: {
  tabs: readonly string[]
  active: string
  theme: 'light' | 'dark'
  onFollow: (address: string) => void
}) {
  const data = useModuleBox().data
  // 창을 둔 모듈은 그림 사이에 기억한다 — 탭을 모두 닫은 모듈도 남겨야 해서 지금 탭만으로는 셀 수 없다. 앞 값에서 다음 값을 그림
  // 중에 맞춘다(React 의 「앞 그림의 값으로 상태 맞추기」 꼴) — 효과에서 맞추면 닫은 뒤 첫 그림에서 창이 빠져 세션이 끝난다.
  const [held, setHeld] = useState<HeldWindows>(() => ({ theme: props.theme, windows: [] }))
  const pages = new Map((data?.box?.pages ?? []).map((page) => [page.href, page]))
  const next = heldWindows(held, props.tabs, props.active, pages, props.theme)
  if (next !== held) setHeld(next)
  if (!data?.box) return null
  const activeModule = pages.get(props.active)?.module ?? null
  return (
    <>
      {next.windows.map(({ module, address }) => (
        <ModuleFrame
          key={`${module}:${props.theme}`}
          module={module}
          base={data.window.base}
          address={address}
          visible={module === activeModule}
          theme={props.theme}
          pages={pages}
          onFollow={props.onFollow}
        />
      ))}
    </>
  )
}

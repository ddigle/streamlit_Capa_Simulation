// Purpose: Streamlit 부품 다리 흉내(최소) — 지금 Space 편집기(editor.js)를 다시 짓지 않고 그대로 얹는다.
// Streamlit 1.63 Components v2 가 하는 일과 같은 차례다: 칸에 그림자 뿌리를 달고(isolate_styles), 그 안에 html 조각 하나와
// 등록 css 를 둔 묶음 칸을 넣는다. js 모듈을 불러 기본 내보내기를 data 가 바뀔 때마다 같은 그림자 뿌리로 다시 부른다. 정리
// 함수는 마지막 실행이 돌려준 것 하나만 쥐고 칸을 내릴 때만 부른다(데이터가 바뀌어 다시 부를 때는 부르지 않는다).
// setStateValue 는 상태 값 묶음에 합쳐 알리고, setTriggerValue 는 이름 · 값 하나를 알린다(이름을 가리지 않고 그대로 넘긴다).
//
// 두 군데만 Streamlit 과 다르게 싣는다 — 화면 묶음 머리 권고 `Content-Security-Policy: default-src 'self'`(창구 설계 12장)
// 아래에서도 서게: js 는 Blob 주소 대신 같은 출처 파일(창구가 지문 붙은 주소로 냄)로 부르고, css 는 <style> 대신 만든
// 서식표(adoptedStyleSheets — 지원하지 않는 브라우저만 <style>)로 단다. 편집기가 받는 것(뿌리 · data · 콜백)은 같다.
import { API_PREFIX, getJson } from '../api/client.ts'
import { throughWatch } from '../api/lostAnswer.ts'

/** 창구 등록 글 — html · css · 지문 · 모듈 주소(`/api/v1` 아래, 지문이 들어 있다). */
export type EditorAssets = { html: string; css: string; digest: string; module: string }

export type EditorData = Record<string, unknown>

/** React 판 주인이 섬에 넘기는 켬 깃발 — data `reactFlags`(창구 `/space/editor/flags` — `api/space_editor.py` `ISLAND_FLAGS`, 개편 1차
 *  views-35 · 36 · 38). 기본 모듈 부르기(`loadEditorModule`)가 한 번 받아 섬 data 에 얹는다. 지금 앱 부품은 이 칸을 넘기지 않아 섬이 지금
 *  꼴이다(보기 · 편집 응답의 부품 data 는 지금 앱과 통째로 같다). */
export type IslandFlags = { evenGap?: boolean; selectPane?: boolean; distance?: boolean; saveRow?: boolean; hostLock?: boolean; words?: boolean }

/** 저장 줄 깃발(`saveRow`) — 화면 저장 줄이 섬의 숨은 「적용」 · 「처음 상태로」 를 누르는 그림자 뿌리 사건 이름(editor.js `HOST_COMMAND` 와
 *  같은 글). detail 은 `{ act }` 하나다. */
export const ISLAND_COMMAND = 'capa-island-command'

/** 저장 줄이 섬에 보내는 누름 — 'apply' = 「적용」, 'reset' = 「처음 상태로」(줄 이름 「편집 취소」), 'focus' = 도면에 초점(섬
 *  단축키가 바로 산다 — 메뉴가 걷혀 초점이 갈 곳을 잃었을 때). 'stay' = 층을 열지 않기로 함(화면이 묻는 확인창을 걷음 — 섬이 적어 둔
 *  「… 여는 중…」 을 걷는다. 보기에서도 듣는다). */
export type IslandCommand = 'apply' | 'reset' | 'focus' | 'stay'

/** 섬 편집기가 저장 줄에 알리는 적용 전 상태(상태 값 `edits` — 그린 epoch 의 것만 쓴다). `cell` 은 「호기 정보」 창 칸이 열려 있음(줄을
 *  누르면 그 칸이 확정된다). */
export type IslandEdits = { epoch: string; changed: number; applyLock: string; resetLock: string; cell: boolean }

/** 상태 값 하나를 적용 전 상태로 읽는다(꼴이 어긋나면 null). */
export function islandEdits(value: unknown): IslandEdits | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  const raw = value as Record<string, unknown>
  if (typeof raw['epoch'] !== 'string' || typeof raw['changed'] !== 'number') return null
  return {
    epoch: raw['epoch'],
    changed: raw['changed'],
    applyLock: typeof raw['applyLock'] === 'string' ? raw['applyLock'] : '',
    resetLock: typeof raw['resetLock'] === 'string' ? raw['resetLock'] : '',
    cell: raw['cell'] === true,
  }
}

/** 섬 층 보기가 알리는 고른 호기(상태 값 `chosen` — 저장 줄이 있는 주인에게만, 그린 epoch 의 것만 쓴다). 고른 호기가 없으면 id 가 null 이다. */
export type IslandChosen = { epoch: string; id: string | null }

/** 상태 값 하나를 고른 호기로 읽는다(꼴이 어긋나면 null). */
export function islandChosen(value: unknown): IslandChosen | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null
  const raw = value as Record<string, unknown>
  if (typeof raw['epoch'] !== 'string') return null
  return { epoch: raw['epoch'], id: typeof raw['id'] === 'string' && raw['id'] ? raw['id'] : null }
}

/** data 의 켬 깃발(없으면 빈 묶음 — 모두 꺼짐). */
export function islandFlags(data: EditorData): IslandFlags {
  const raw = data['reactFlags']
  return raw && typeof raw === 'object' && !Array.isArray(raw) ? (raw as IslandFlags) : {}
}

/** 진입 함수 한 번이 부품에 넘긴 것 — 창구 `editor` 칸 꼴. */
export type EditorCall = { key: string; data: EditorData; events: string[] }

export type IslandEvent =
  | { kind: 'state'; name: string; value: unknown; state: Readonly<Record<string, unknown>> }
  | { kind: 'trigger'; name: string; value: unknown }

export type ComponentArgs = {
  name: string
  key: string
  data: EditorData
  parentElement: ShadowRoot | HTMLElement
  setStateValue: (name: string, value: unknown) => void
  setTriggerValue: (name: string, value: unknown) => void
}

export type Cleanup = (() => void) | void | undefined | null

export type EditorModule = { default: (component: ComponentArgs) => Cleanup | Promise<Cleanup> }

export type ModuleLoader = (assets: EditorAssets) => Promise<EditorModule>

/** Streamlit 이 이 부품을 등록한 이름 — sourceURL · name 칸에 그대로 쓴다. */
export const COMPONENT_NAME = 'capa_space_layout_editor'

/** 등록 js 의 같은 출처 주소. */
export function moduleUrl(assets: EditorAssets): string {
  return `${API_PREFIX}${assets.module}`
}

/** 모듈 하나를 부르는 길 — 기본은 브라우저 동적 import(시험이 바꾼다). */
export type ModuleImporter = (url: string) => Promise<unknown>

const browserImport: ModuleImporter = (url) => import(/* @vite-ignore */ url)

/** 같은 출처 주소의 등록 js 를 모듈로 불러오는 길을 짓는다(지문마다 한 번 — 실패하면 다음에 다시). 파일을 받지 못하면(동적 import 는
 *  fetch 감싸개를 지나지 않는다) 같은 주소를 감싸개로 다시 받아 다른 창구 요청과 같은 쉬운 한 문장 · 세션 띠 표지로 바꾼다
 *  (api/lostAnswer `throughWatch` — 편집기 자리에 브라우저 영어 원문이 남지 않게). */
export function sameOriginLoader(importer: ModuleImporter = browserImport): ModuleLoader {
  const cache = new Map<string, Promise<EditorModule>>()
  return (assets) => {
    const known = cache.get(assets.digest)
    if (known) return known
    const url = moduleUrl(assets)
    const loading = importer(url).then(
      (loaded: unknown) => {
        const candidate = loaded as Partial<EditorModule> | null
        if (!candidate || typeof candidate.default !== 'function') {
          throw new Error('JS module does not have a default export function.')
        }
        return candidate as EditorModule
      },
      async (error: unknown) => {
        throw await throughWatch(url, error)
      },
    )
    cache.set(assets.digest, loading)
    loading.catch(() => cache.delete(assets.digest))
    return loading
  }
}

/** 켬 깃발을 얹은 모듈 — 얹은 깃발과 밑 모듈을 쥐어 주인이 깃발 하나를 걷을 수 있다(`withoutSaveRow`). */
type FlaggedModule = EditorModule & { flags: IslandFlags; base: EditorModule }

/** 켬 깃발을 섬 data 에 얹은 모듈 — 기본 내보내기를 부를 때마다 data 에 `reactFlags` 를 더한다. 깃발이 비면 모듈 그대로다. */
export function flaggedModule(module: EditorModule, flags: IslandFlags): EditorModule {
  if (!Object.keys(flags).length) return module
  const flagged: FlaggedModule = {
    default: (component) => module.default({ ...component, data: { ...component.data, reactFlags: flags } }),
    flags,
    base: module,
  }
  return flagged
}

/** 저장 줄이 없는 주인의 섬 — 얹은 켬 깃발에서 `saveRow` 만 걷는다(섬 「적용」 · 「처음 상태로」 가 제자리에 서고 첫 줄 칸 `lead` 를
 *  두지 않는다). 다른 깃발은 그대로고, 그 깃발이 없으면 모듈 그대로다. */
export function withoutSaveRow(module: EditorModule): EditorModule {
  const flagged = module as Partial<FlaggedModule>
  if (!flagged.flags?.saveRow || !flagged.base) return module
  const rest: IslandFlags = { ...flagged.flags }
  delete rest.saveRow
  return flaggedModule(flagged.base, rest)
}

/** 저장 줄이 있는 주인의 섬 — 창구 답과 상관없이(켬 깃발을 못 받아 빈 묶음이거나 `saveRow` 를 빼고 줘도) `saveRow` 는 얹는다. 저장 줄 · 「배치 편집」 켜기 칸(`lead`)은 주인
 *  화면의 짜임이라 창구 답에 기대지 않는다(못 받으면 켜기가 섬 칸에 비치지 않아 편집으로 들어갈 길이 없었다 — 지금 앱 켜기는 늘 보인다).
 *  다른 깃발은 받은 그대로다(못 받으면 꺼진 채 — 섬은 지금 꼴). */
export function withSaveRow(module: EditorModule): EditorModule {
  const flagged = module as Partial<FlaggedModule>
  if (flagged.flags?.saveRow) return module
  return flaggedModule(flagged.base ?? module, { ...flagged.flags, saveRow: true })
}

/** 모듈 부르기에 켬 깃발 받기를 잇는다 — 둘 다 오면 깃발을 얹은 모듈. */
export function withIslandFlags(load: ModuleLoader, flags: () => Promise<IslandFlags>): ModuleLoader {
  return (assets) => Promise.all([load(assets), flags()]).then(([module, on]) => flaggedModule(module, on))
}

let flagsOnce: Promise<IslandFlags> | null = null

/** 창구 켬 깃발을 한 번 받는다 — 못 받으면 빈 묶음(섬은 지금 꼴)이고 다음 부르기에 다시 묻는다. */
export function fetchIslandFlags(): Promise<IslandFlags> {
  flagsOnce ??= getJson<unknown>('/space/editor/flags').then(
    (flags) => islandFlags({ reactFlags: flags }),
    () => {
      flagsOnce = null
      return {}
    },
  )
  return flagsOnce
}

/** 기본 모듈 부르기 — 같은 출처 파일 + 창구 켬 깃발(React 판 주인). */
export const loadEditorModule: ModuleLoader = withIslandFlags(sameOriginLoader(), fetchIslandFlags)

/** 그림자 뿌리에 등록 css 를 단다 — 만든 서식표(CSP style-src 'self' 아래에서도 선다), 못 쓰면 <style>. */
function adoptCss(root: ShadowRoot, shell: HTMLElement, css: string): void {
  const Sheet = typeof CSSStyleSheet === 'function' ? CSSStyleSheet : null
  if (Sheet && 'replaceSync' in Sheet.prototype && Array.isArray(root.adoptedStyleSheets)) {
    const sheet = new Sheet()
    sheet.replaceSync(css)
    root.adoptedStyleSheets = [...root.adoptedStyleSheets, sheet]
    return
  }
  const style = document.createElement('style')
  style.textContent = css
  shell.appendChild(style)
}

/** 칸에 그림자 뿌리 · html · css 를 한 번 세운다. 이미 섰으면(같은 칸에 다시 부름) 그대로 쓴다. */
export function mountShell(host: HTMLElement, assets: EditorAssets): ShadowRoot {
  const root = host.shadowRoot ?? host.attachShadow({ mode: 'open' })
  if (Array.from(root.children).some((child) => child.hasAttribute('data-island-shell'))) return root
  const shell = document.createElement('div')
  shell.dataset['islandShell'] = assets.digest
  const body = document.createElement('div')
  try {
    body.appendChild(document.createRange().createContextualFragment(assets.html))
  } catch {
    body.innerHTML = assets.html
  }
  shell.appendChild(body)
  adoptCss(root, shell, assets.css)
  root.appendChild(shell)
  return root
}

/** 섬 하나의 다리 — 상태 값 묶음 · 마지막 정리 함수 · 실행 차례를 쥔다. */
export class IslandBridge {
  readonly key: string
  private state: Record<string, unknown> = {}
  private cleanup: Cleanup = null
  private disposed = false
  private emit: (event: IslandEvent) => void

  constructor(key: string, emit: (event: IslandEvent) => void = () => undefined) {
    this.key = key
    this.emit = emit
  }

  /** 이벤트 받는 쪽을 바꾼다(화면이 다시 그려져 받는 함수가 새로 와도 섬은 그대로). */
  listen(emit: (event: IslandEvent) => void): void {
    this.emit = emit
  }

  /** 상태 값 묶음(브라우저가 setStateValue 로 보낸 것 — 지금 화면의 부품 상태 칸). */
  get stateValue(): Readonly<Record<string, unknown>> {
    return this.state
  }

  /** 기본 내보내기를 이 data 로 부른다. 정리 함수는 마지막 것만 쥐고 앞 것은 부르지 않는다(Streamlit 과 같음). */
  async run(module: EditorModule, parentElement: ShadowRoot | HTMLElement, data: EditorData): Promise<void> {
    if (this.disposed) return
    const result = await module.default({
      name: COMPONENT_NAME,
      key: this.key,
      data,
      parentElement,
      setStateValue: (name, value) => {
        if (this.disposed) return
        this.state = { ...this.state, [name]: value }
        this.emit({ kind: 'state', name, value, state: this.state })
      },
      setTriggerValue: (name, value) => {
        if (this.disposed) return
        this.emit({ kind: 'trigger', name, value })
      },
    })
    if (this.disposed) {
      // 기다리는 사이에 칸을 내렸다 — 방금 단 리스너를 곧바로 걷는다.
      if (typeof result === 'function') result()
      return
    }
    this.cleanup = result
  }

  /** 칸을 내린다 — 마지막 정리 함수를 한 번 부른다. 다시 세우면(`revive`) 다음 run 이 리스너를 다시 단다. */
  teardown(): void {
    const last = this.cleanup
    this.cleanup = null
    if (typeof last === 'function') {
      try {
        last()
      } catch (error) {
        console.error('Failed to run custom component cleanup', error)
      }
    }
  }

  /** 숨겼다 다시 보일 때 · StrictMode 가 다시 세울 때 — 상태 값 묶음은 그대로 둔다. */
  revive(): void {
    this.disposed = false
  }

  dispose(): void {
    this.teardown()
    this.disposed = true
  }
}
